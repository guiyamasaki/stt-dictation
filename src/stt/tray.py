"""Icone na bandeja do sistema com menu e estados."""
from __future__ import annotations

import logging
import threading

from PIL import Image, ImageDraw

from . import paths

log = logging.getLogger(__name__)

ESTADOS = {
    "pronto": ("icone.png", "STT — Pronto"),
    "gravando": ("gravando.png", "STT — Gravando…"),
    "processando": ("processando.png", "STT — Transcrevendo…"),
    "erro": ("gravando.png", "STT — Erro"),
}


def _icone_padrao(cor=(100, 180, 255, 255)) -> Image.Image:
    i = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(i)
    d.ellipse([18, 8, 46, 40], fill=cor)
    d.rectangle([26, 40, 38, 50], fill=cor)
    d.rectangle([22, 48, 42, 54], fill=cor)
    return i


def carregar(nome: str) -> Image.Image:
    caminho = paths.asset(nome)
    if caminho.exists():
        try:
            return Image.open(caminho)
        except Exception as e:
            log.debug("nao consegui abrir %s: %s", caminho, e)
    cor = (255, 120, 120, 255) if "gravando" in nome else (100, 180, 255, 255)
    return _icone_padrao(cor)


class Bandeja:
    """Envolve o pystray. O app fala com ele so por aqui."""

    def __init__(self, app) -> None:
        self.app = app
        self._tray = None
        self._estado = "pronto"
        self._texto_extra = ""
        self._pronto = threading.Event()
        self._imagens = {nome: carregar(arq) for nome, (arq, _) in ESTADOS.items()}

    # ── ciclo de vida ────────────────────────────────────────────────────
    def iniciar(self) -> None:
        import pystray

        self._tray = pystray.Icon(
            "stt_dictation", self._imagens["pronto"], self._titulo(),
            self._menu(pystray),
        )
        threading.Thread(target=self._tray.run, name="bandeja", daemon=True).start()
        log.info("bandeja criada")

    def parar(self) -> None:
        if self._tray is not None:
            try:
                self._tray.stop()
            except Exception as e:
                log.debug("erro ao fechar a bandeja: %s", e)

    # ── estados ──────────────────────────────────────────────────────────
    def _titulo(self) -> str:
        base = ESTADOS.get(self._estado, ESTADOS["pronto"])[1]
        if self._texto_extra:
            return f"{base} — {self._texto_extra}"
        return f"{base} ({self.app.cfg.hotkey.upper()} para falar)"

    def estado(self, estado: str, texto_extra: str = "") -> None:
        self._estado = estado if estado in ESTADOS else "erro"
        self._texto_extra = texto_extra
        if self._tray is not None:
            try:
                self._tray.title = self._titulo()
                self._tray.icon = self._imagens[self._estado]
            except Exception as e:
                log.debug("erro atualizando a bandeja: %s", e)

    def notificar(self, mensagem: str, titulo: str = "STT Dictation") -> None:
        """Mostra um balao na bandeja (so para avisos que o usuario precisa ver)."""
        if self._tray is None:
            return
        try:
            self._tray.notify(mensagem, titulo)
            log.info("notificacao: %s", mensagem)
        except Exception as e:
            log.debug("nao consegui mostrar a notificacao: %s", e)

    # ── menu ─────────────────────────────────────────────────────────────
    def _menu(self, pystray):
        M = pystray.MenuItem
        S = pystray.Menu.SEPARATOR

        def com_thread(fn):
            def _acao(icon, item):
                threading.Thread(target=fn, daemon=True).start()
            return _acao

        return pystray.Menu(
            M(lambda item: f"{self._titulo()}", None, enabled=False),
            S,
            M("Configurações…", com_thread(self.app.abrir_janela), default=True),
            M("Abrir config.json (avançado)", com_thread(self.app.abrir_config)),
            M("Guia das configurações", com_thread(self.app.abrir_guia)),
            M("Assistente de primeira execução", com_thread(self.app.abrir_assistente)),
            M("Recarregar configuração", com_thread(self.app.recarregar_config)),
            M("Testar chave da Groq", com_thread(self.app.testar_chave)),
            M("Testar bipe", com_thread(self.app.testar_bipe)),
            S,
            M("Iniciar com o Windows", com_thread(self.app.alternar_autostart),
              checked=lambda item: self.app.cfg.start_with_windows),
            M("Histórico dos ditados", com_thread(self.app.alternar_historico),
              checked=lambda item: self.app.cfg.save_history),
            S,
            M("Abrir pasta de dados", com_thread(self.app.abrir_pasta)),
            M("Abrir log", com_thread(self.app.abrir_log)),
            S,
            M("Sair", com_thread(self.app.pedir_saida)),
        )
