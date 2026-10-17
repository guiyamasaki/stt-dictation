"""Historico dos ditados (opcional, desligado por padrao)."""
from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from . import paths

log = logging.getLogger(__name__)

LIMITE_BYTES = 2_000_000


def registrar(texto: str, origem: str = "ditado", caminho: Path | None = None) -> None:
    if not texto:
        return
    caminho = caminho or paths.arquivo_historico()
    try:
        if caminho.exists() and caminho.stat().st_size > LIMITE_BYTES:
            antigo = caminho.with_suffix(".1.txt")
            if antigo.exists():
                antigo.unlink()
            caminho.rename(antigo)
        linha = f"{datetime.now():%Y-%m-%d %H:%M:%S}\t[{origem}]\t{texto}\n"
        with caminho.open("a", encoding="utf-8") as f:
            f.write(linha)
    except Exception as e:
        log.warning("nao consegui gravar o historico: %s", e)


def ultimos(quantidade: int = 50, caminho: Path | None = None) -> list[str]:
    caminho = caminho or paths.arquivo_historico()
    if not caminho.exists():
        return []
    try:
        linhas = caminho.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        return []
    return linhas[-quantidade:]
