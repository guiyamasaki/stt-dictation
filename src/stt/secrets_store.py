"""Chave da API guardada no Cofre do Windows (DPAPI), nunca em texto puro.

O DPAPI cifra com a conta do usuario: outro usuario do mesmo PC nao consegue ler,
e sem a senha do Windows nao da pra decifrar. Nao precisa de pywin32.
"""
from __future__ import annotations

import ctypes
import logging
import os
from ctypes import wintypes
from pathlib import Path

from . import paths

log = logging.getLogger(__name__)

CRYPTPROTECT_UI_FORBIDDEN = 0x01
_TAM_MINIMO_CHAVE = 20


class _BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


_crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

_crypt32.CryptProtectData.argtypes = [
    ctypes.POINTER(_BLOB), wintypes.LPCWSTR, ctypes.POINTER(_BLOB),
    ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_BLOB),
]
_crypt32.CryptProtectData.restype = wintypes.BOOL

_crypt32.CryptUnprotectData.argtypes = [
    ctypes.POINTER(_BLOB), ctypes.POINTER(ctypes.c_wchar_p), ctypes.POINTER(_BLOB),
    ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_BLOB),
]
_crypt32.CryptUnprotectData.restype = wintypes.BOOL

_kernel32.LocalFree.argtypes = [ctypes.c_void_p]
_kernel32.LocalFree.restype = ctypes.c_void_p


def _entrada(dados: bytes) -> tuple[_BLOB, ctypes.Array]:
    buf = ctypes.create_string_buffer(dados, len(dados))
    blob = _BLOB(len(dados), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    return blob, buf


def _saida(blob: _BLOB) -> bytes:
    try:
        return ctypes.string_at(blob.pbData, blob.cbData)
    finally:
        _kernel32.LocalFree(blob.pbData)


def proteger(texto: str) -> bytes:
    """Cifra um texto com o DPAPI da conta atual."""
    bruto = texto.encode("utf-8")
    entrada, _keep = _entrada(bruto)
    saida = _BLOB()
    ok = _crypt32.CryptProtectData(
        ctypes.byref(entrada), "STT Dictation", None, None, None,
        CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(saida),
    )
    if not ok:
        raise OSError(ctypes.get_last_error(), "CryptProtectData falhou")
    return _saida(saida)


def desproteger(dados: bytes) -> str:
    """Decifra um blob do DPAPI da conta atual."""
    entrada, _keep = _entrada(dados)
    saida = _BLOB()
    ok = _crypt32.CryptUnprotectData(
        ctypes.byref(entrada), None, None, None, None,
        CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(saida),
    )
    if not ok:
        raise OSError(ctypes.get_last_error(), "CryptUnprotectData falhou")
    return _saida(saida).decode("utf-8")


# ── chave da API ─────────────────────────────────────────────────────────
def salvar_chave(chave: str, caminho: Path | None = None) -> Path:
    chave = chave.strip()
    if len(chave) < _TAM_MINIMO_CHAVE:
        raise ValueError("chave curta demais — confira se colou tudo")
    caminho = caminho or paths.arquivo_chave()
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_bytes(proteger(chave))
    log.info("chave guardada no cofre (%s bytes cifrados)", caminho.stat().st_size)
    return caminho


def ler_chave(caminho: Path | None = None) -> str | None:
    """Ordem: variavel de ambiente GROQ_API_KEY, depois o cofre cifrado."""
    do_ambiente = os.getenv("GROQ_API_KEY", "").strip()
    if do_ambiente:
        return do_ambiente
    caminho = caminho or paths.arquivo_chave()
    if not caminho.exists():
        return None
    try:
        return desproteger(caminho.read_bytes()).strip() or None
    except Exception as e:
        log.error("nao consegui decifrar a chave do cofre: %s", e)
        return None


def tem_chave(caminho: Path | None = None) -> bool:
    return bool(ler_chave(caminho))


def apagar_chave(caminho: Path | None = None) -> None:
    caminho = caminho or paths.arquivo_chave()
    if caminho.exists():
        caminho.unlink()
        log.info("chave apagada do cofre")


def mascarar(chave: str | None) -> str:
    """Versao segura pra mostrar na tela: gsk_abcd...wxyz."""
    if not chave:
        return "(sem chave)"
    if len(chave) <= 12:
        return chave[:4] + "…"
    return f"{chave[:8]}…{chave[-4:]}"
