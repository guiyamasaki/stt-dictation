"""Onde cada coisa mora no disco (config, chave, log, historico, assets)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

NOME_PASTA = "STTDictation"


def pasta_dados() -> Path:
    """%APPDATA%\\STTDictation — config, chave cifrada, log e historico."""
    base = os.getenv("APPDATA")
    p = (Path(base) / NOME_PASTA) if base else (Path.home() / f".{NOME_PASTA.lower()}")
    p.mkdir(parents=True, exist_ok=True)
    return p


def arquivo_config() -> Path:
    return pasta_dados() / "config.json"


def arquivo_chave() -> Path:
    return pasta_dados() / "key.bin"


def arquivo_log() -> Path:
    return pasta_dados() / "stt.log"


def arquivo_historico() -> Path:
    return pasta_dados() / "historico.txt"


def arquivo_explicado() -> Path:
    """Guia legivel com todos os parametros de configuracao."""
    return pasta_dados() / "config-explicado.md"


def raiz_projeto() -> Path:
    """Raiz do repositorio em modo script; pasta do exe em modo congelado."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def asset(nome: str) -> Path:
    """Caminho de um arquivo em assets/ (funciona tambem dentro do PyInstaller)."""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", raiz_projeto()))
        cand = base / "assets" / nome
        if cand.exists():
            return cand
    return raiz_projeto() / "assets" / nome
