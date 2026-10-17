"""Iniciar junto com o Windows (chave Run do usuario, sem admin)."""
from __future__ import annotations

import logging
import sys
import winreg
from pathlib import Path

from . import paths

log = logging.getLogger(__name__)

CHAVE_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
NOME = "STTDictation"


def _comando() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    python = Path(sys.executable)
    pythonw = python.with_name("pythonw.exe")
    exe = pythonw if pythonw.exists() else python
    launcher = paths.raiz_projeto() / "run.py"
    return f'"{exe}" "{launcher}"'


def esta_ativo() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN) as k:
            valor, _ = winreg.QueryValueEx(k, NOME)
            return bool(valor)
    except FileNotFoundError:
        return False
    except OSError as e:
        log.debug("erro lendo autostart: %s", e)
        return False


def ativar() -> None:
    cmd = _comando()
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, CHAVE_RUN, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, NOME, 0, winreg.REG_SZ, cmd)
    log.info("autostart ativado: %s", cmd)


def desativar() -> None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, NOME)
        log.info("autostart desativado")
    except FileNotFoundError:
        pass
    except OSError as e:
        log.debug("nao havia autostart pra remover: %s", e)


def definir(ligado: bool) -> None:
    ativar() if ligado else desativar()
