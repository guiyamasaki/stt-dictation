"""Checagem de versao nova no GitHub — sem dependencia nova (urllib da biblioteca padrao).

O app e um `.exe` congelado: cada biblioteca a mais engorda o instalador. `urllib` da stdlib
resolve uma chamada GET simples e nao entra no PyInstaller como dependencia extra.

Regra de ouro: **checar versao nunca pode atrapalhar o ditado**. Qualquer falha (sem rede,
GitHub fora, resposta estranha) vira `None` e a tela diz "nao consegui verificar".
"""
from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

log = logging.getLogger(__name__)

REPO = "guiyamasaki/stt-dictation"
URL_API = f"https://api.github.com/repos/{REPO}/releases/latest"
URL_RELEASES = f"https://github.com/{REPO}/releases"
TIMEOUT = 5
_CABECALHOS = {
    "User-Agent": "STT-Dictation (Windows)",
    "Accept": "application/vnd.github+json",
}


def _tupla(versao: str) -> tuple[int, ...]:
    """'v2.10.3' -> (2, 10, 3). Sufixo (`-beta`) e lixo depois do numero sao ignorados."""
    limpa = versao.strip().lstrip("vV")
    limpa = limpa.split("-")[0].split("+")[0]
    partes: list[int] = []
    for pedaco in limpa.split("."):
        if not pedaco.isdigit():
            break
        partes.append(int(pedaco))
    return tuple(partes)


def mais_nova(atual: str, publicada: str | None) -> bool:
    """True se `publicada` for mais nova que `atual`.

    Compara numero por numero (2.10 > 2.9, coisa que comparacao de texto erraria) e trata
    versao ilegivel como "nao ha nada novo" — nunca vale oferecer atualizacao por engano.
    """
    if not publicada:
        return False
    a, p = _tupla(atual), _tupla(publicada)
    if not a or not p:
        return False
    tamanho = max(len(a), len(p))
    return a + (0,) * (tamanho - len(a)) < p + (0,) * (tamanho - len(p))


def buscar_ultima(timeout: int = TIMEOUT, url: str = URL_API, abrir=None) -> dict | None:
    """Devolve {'tag', 'nome', 'url'} do ultimo release, ou None se nao deu para saber."""
    abrir = abrir or urllib.request.urlopen
    # URL fixa, https, definida neste arquivo — nao vem do usuario nem de config.
    pedido = urllib.request.Request(url, headers=_CABECALHOS)  # noqa: S310
    try:
        with abrir(pedido, timeout=timeout) as resposta:
            dados = json.loads(resposta.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        log.warning("nao consegui verificar a versao publicada: %s", e)
        return None
    if not isinstance(dados, dict):
        return None
    tag = str(dados.get("tag_name") or "").strip()
    if not tag:
        return None
    return {
        "tag": tag,
        "nome": str(dados.get("name") or tag),
        "url": str(dados.get("html_url") or URL_RELEASES),
    }
