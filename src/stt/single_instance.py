"""Impede duas copias do app rodando ao mesmo tempo.

Sem isso, dois icones na bandeja = duas teclas registradas = cada frase
transcrita e colada duas vezes.
"""
from __future__ import annotations

import ctypes
import logging
from ctypes import wintypes

log = logging.getLogger(__name__)

NOME_MUTEX = "Local\\STTDictation_instancia_unica"
ERROR_ALREADY_EXISTS = 183

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32.CreateMutexW.restype = wintypes.HANDLE

# mantem o handle vivo enquanto o processo existir
_handle = None


def ja_esta_rodando() -> bool:
    """True se outra copia ja segura o mutex."""
    global _handle
    ctypes.set_last_error(0)
    handle = _kernel32.CreateMutexW(None, False, NOME_MUTEX)
    erro = ctypes.get_last_error()
    if not handle:
        log.warning("nao consegui criar o mutex (erro %s); seguindo sem trava", erro)
        return False
    if erro == ERROR_ALREADY_EXISTS:
        _kernel32.CloseHandle(handle)
        log.info("ja existe uma instancia rodando")
        return True
    _handle = handle
    return False
