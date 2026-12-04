"""Varre os arquivos versionados atras de dado pessoal que nao pode ir para o repo publico.

Roda antes de commitar (e dentro do autoteste):

    python tools/checar_vazamentos.py

Sai com codigo 1 se achar alguma coisa. As regras NAO contem nome de maquina nem de usuario
deste computador — se contivessem, o proprio fiscal viraria o vazamento.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

# Nomes de usuario do Windows que sao genericos e podem aparecer.
USUARIOS_PERMITIDOS = {
    "<usuario>", "Public", "Todos os Usuários", "Usuário Padrão", "Default User", "All Users",
}
# Dominios de e-mail que sao publicos por natureza.
EMAILS_PERMITIDOS = ("users.noreply.github.com", "example.com", "example.org")

REGRAS: list[tuple[str, re.Pattern[str]]] = [
    ("chave de API", re.compile(r"\b(?:gsk|ghp|gho|ghu|sk|AKIA)[_-][A-Za-z0-9]{16,}")),
    ("chave privada", re.compile(r"BEGIN [A-Z ]*PRIVATE KEY")),
    ("e-mail pessoal", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("caminho de usuario", re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+([A-Za-z0-9._-]+)")),
    ("cpf", re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b")),
]

BINARIOS = (".png", ".ico", ".jpg", ".jpeg", ".gif", ".exe", ".zip", ".dll", ".wav", ".pfx")


def versionados(raiz: Path) -> list[str]:
    saida = subprocess.run(["git", "ls-files"], cwd=raiz, capture_output=True, text=True, check=True)
    return [linha for linha in saida.stdout.splitlines() if linha.strip()]


def _texto(caminho: Path) -> str | None:
    bruto = caminho.read_bytes()
    if b"\x00" in bruto[:2000]:
        return None
    return bruto.decode("utf-8", "replace")


def encontrar(raiz: Path | None = None) -> list[tuple[str, int, str, str]]:
    """Devolve [(arquivo, linha, regra, trecho)] — lista vazia significa repo limpo."""
    raiz = raiz or RAIZ
    achados: list[tuple[str, int, str, str]] = []
    for rel in versionados(raiz):
        if rel.lower().endswith(BINARIOS):
            continue
        caminho = raiz / rel
        if not caminho.exists():
            continue
        conteudo = _texto(caminho)
        if conteudo is None:
            continue
        for numero, linha in enumerate(conteudo.splitlines(), 1):
            for nome, regra in REGRAS:
                for achado in regra.finditer(linha):
                    texto = achado.group(0)
                    if nome == "e-mail pessoal" and any(d in texto for d in EMAILS_PERMITIDOS):
                        continue
                    if nome == "caminho de usuario":
                        usuario = achado.group(1)
                        if usuario in USUARIOS_PERMITIDOS:
                            continue
                    achados.append((rel, numero, nome, texto))
    return achados


def main() -> int:
    achados = encontrar()
    if not achados:
        print(f"limpo: {len(versionados(RAIZ))} arquivos versionados, nada pessoal encontrado")
        return 0
    print(f"{len(achados)} achado(s):\n")
    for rel, numero, regra, texto in achados:
        print(f"  {rel}:{numero}  [{regra}]  {texto}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
