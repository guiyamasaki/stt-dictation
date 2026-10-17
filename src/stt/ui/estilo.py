"""Aparencia das janelas: tema, cores e o cabecalho escuro.

Fica tudo aqui para nao sair espalhando cor e fonte pelos arquivos.
O cabecalho (barra de titulo) e desenhado pelo Windows, nao pelo tkinter —
por isso precisa da API do DWM para acompanhar o tema escuro.
"""
from __future__ import annotations

import ctypes
import logging
import tkinter as tk
from ctypes import wintypes
from tkinter import ttk

from .. import paths

log = logging.getLogger(__name__)

# ── cores (usadas nos avisos das janelas) ────────────────────────────────
CINZA = "#888888"
VERDE = "#2e7d32"
VERMELHO = "#c62828"
LARANJA = "#ef6c00"

# ── fontes ───────────────────────────────────────────────────────────────
FONTE_TITULO = ("Segoe UI", 15, "bold")

# no Windows 11 o atributo e o 20; em builds mais antigos, 19
_DWMWA_DARK = 20
_DWMWA_DARK_ANTIGO = 19

_dwm = ctypes.WinDLL("dwmapi")
_dwm.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD,
                                      ctypes.c_void_p, wintypes.DWORD]
_dwm.DwmSetWindowAttribute.restype = ctypes.c_long

_user32 = ctypes.WinDLL("user32")
_user32.GetParent.argtypes = [wintypes.HWND]
_user32.GetParent.restype = wintypes.HWND


def tema_do_windows() -> str:
    """Le se o Windows esta no modo escuro (para o app seguir o sistema)."""
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as k:
            escuro = winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
        return "dark" if escuro else "light"
    except Exception as e:
        log.debug("nao consegui ler o tema do Windows: %s", e)
        return "light"


def resolver(tema: str | None) -> str:
    """Converte o valor da configuracao no tema real: 'auto' segue o Windows."""
    if tema == "dark":
        return "dark"
    if tema == "light":
        return "light"
    return tema_do_windows()


def titulo_escuro(janela: tk.Misc, escuro: bool = True) -> bool:
    """Deixa a barra de titulo do Windows escura (DWM). Precisa da janela ja criada."""
    try:
        hwnd = _user32.GetParent(wintypes.HWND(janela.winfo_id()))
        if not hwnd:
            hwnd = wintypes.HWND(janela.winfo_id())
        valor = ctypes.c_int(1 if escuro else 0)
        resultado = -1
        for atributo in (_DWMWA_DARK, _DWMWA_DARK_ANTIGO):
            resultado = _dwm.DwmSetWindowAttribute(
                hwnd, atributo, ctypes.byref(valor), ctypes.sizeof(valor))
            if resultado == 0:
                log.debug("cabecalho escuro aplicado (atributo %s)", atributo)
                return True
        log.info("nao consegui escurecer o cabecalho (retorno %s)", resultado)
        return False
    except Exception as e:
        log.warning("erro ao escurecer o cabecalho: %s", e)
        return False


def definir_consciencia_dpi() -> str:
    """Avisa o Windows que o app cuida da escala da tela por conta propria.

    Sem isso, em tela de alta resolucao (notebook) o Windows estica a janela e tudo
    fica borrado. PRECISA ser chamado antes de criar qualquer janela.
    """
    try:
        if _user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):   # por monitor v2
            return "por monitor (v2)"
    except Exception as exc:
        log.debug("detalhe ignorado de proposito: %s", exc)
    try:
        if ctypes.WinDLL("shcore").SetProcessDpiAwareness(2) == 0:       # por monitor
            return "por monitor"
    except Exception as exc:
        log.debug("detalhe ignorado de proposito: %s", exc)
    try:
        if _user32.SetProcessDPIAware():                                 # ciente do sistema
            return "ciente do sistema"
    except Exception as exc:
        log.debug("detalhe ignorado de proposito: %s", exc)
    return "sem ajuste"


def _ajustar_escala(janela: tk.Misc) -> None:
    """Ajusta as fontes do tkinter ao DPI real da tela."""
    try:
        pixels_por_polegada = janela.winfo_fpixels("1i")
        janela.tk.call("tk", "scaling", pixels_por_polegada / 72.0)
        log.info("escala da tela: %.0f dpi (tk scaling %.2f)",
                 pixels_por_polegada, pixels_por_polegada / 72.0)
    except Exception as e:
        log.debug("nao consegui ajustar a escala: %s", e)


def _icone(janela: tk.Misc) -> None:
    try:
        caminho = paths.asset("icone.ico")
        if caminho.exists():
            janela.iconbitmap(str(caminho))
    except Exception as e:
        log.debug("nao consegui trocar o icone da janela: %s", e)


def aplicar(janela: tk.Misc, tema: str | None = None) -> str:
    """Aplica o tema, o icone e o cabecalho. Devolve o tema que foi realmente aplicado."""
    real = resolver(tema)
    try:
        import sv_ttk
        sv_ttk.set_theme(real)
    except Exception as e:
        log.warning("tema moderno indisponivel, usando o padrao: %s", e)
        try:
            ttk.Style().theme_use("vista")
        except Exception as exc:
            log.debug("detalhe ignorado de proposito: %s", exc)
    _icone(janela)
    _ajustar_escala(janela)
    # espera a janela existir de verdade antes de falar com o Windows
    janela.after(30, lambda: titulo_escuro(janela, real == "dark"))
    log.info("tema aplicado: %s", real)
    return real
