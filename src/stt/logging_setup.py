"""Log rotativo em %APPDATA%\\STTDictation\\stt.log."""
from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler

from . import paths

FORMATO = "%(asctime)s.%(msecs)03d %(levelname)-7s %(name)s: %(message)s"
DATA = "%d/%m %H:%M:%S"
_JA_CONFIGURADO = False


def configurar(nivel: int = logging.INFO, com_console: bool = False) -> None:
    global _JA_CONFIGURADO
    if _JA_CONFIGURADO:
        return
    raiz = logging.getLogger()
    raiz.setLevel(nivel)

    arquivo = RotatingFileHandler(
        paths.arquivo_log(), maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    arquivo.setFormatter(logging.Formatter(FORMATO, DATA))
    raiz.addHandler(arquivo)

    if com_console:
        console = logging.StreamHandler(sys.stdout)
        console.setFormatter(logging.Formatter(FORMATO, DATA))
        raiz.addHandler(console)

    # a lib groq loga cada requisicao HTTP em INFO; deixa so o que interessa
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    _JA_CONFIGURADO = True
