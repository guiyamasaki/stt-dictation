"""Escrever o texto no programa que estiver em foco.

Estrategia: guarda a area de transferencia, coloca o texto, manda Ctrl+V e devolve
o conteudo antigo depois que a colagem terminou.
"""
from __future__ import annotations

import logging
import threading
import time

import keyboard
import pyperclip

log = logging.getLogger(__name__)

ATRASO_ANTES_DO_CTRL_V = 0.05
ATRASO_ANTES_DO_ENTER = 0.18
ATRASO_RESTAURO = 0.7   # tempo pro programa em foco terminar de colar


class AreaTransferencia:
    """Salva e devolve o conteudo da area de transferencia."""

    def __init__(self) -> None:
        self._salvo: str | None = None
        self._tinha = False

    def salvar(self) -> None:
        try:
            self._salvo = pyperclip.paste()
            self._tinha = True
        except Exception as e:
            log.debug("nao consegui ler a area de transferencia: %s", e)
            self._salvo = ""
            self._tinha = False

    def restaurar(self) -> None:
        if not self._tinha:
            return
        try:
            pyperclip.copy(self._salvo or "")
        except Exception as e:
            log.debug("nao consegui restaurar a area de transferencia: %s", e)


def injetar(
    texto: str,
    modo: str = "paste",
    cancelar: threading.Event | None = None,
    atraso_restauro: float = ATRASO_RESTAURO,
) -> str:
    """Coloca o texto onde o cursor estiver. Devolve uma descricao do que fez.

    modo: paste       -> cola e devolve a area de transferencia antiga
          paste_enter -> cola, aperta Enter e devolve a area de transferencia
          copy_only   -> so copia (a area de transferencia fica com o texto)
    """
    if not texto:
        return "vazio"

    if modo == "copy_only":
        pyperclip.copy(texto)
        log.info("texto copiado (modo copiar-apenas)")
        return "copiado"

    area = AreaTransferencia()
    area.salvar()
    pyperclip.copy(texto)
    time.sleep(ATRASO_ANTES_DO_CTRL_V)
    keyboard.send("ctrl+v")
    log.info("texto colado (%d caracteres)", len(texto))

    if modo == "paste_enter":
        time.sleep(ATRASO_ANTES_DO_ENTER)
        keyboard.send("enter")
        log.info("Enter enviado")

    # espera a colagem terminar antes de devolver o conteudo antigo
    if cancelar is not None:
        cancelar.wait(atraso_restauro)
    else:
        time.sleep(atraso_restauro)
    area.restaurar()
    return "colado"
