"""Teclas de atalho: segurar-para-falar, cancelar e sair.

Pegadinha aprendida na pratica: `keyboard.add_hotkey` NAO dispara o callback de
soltura quando voce registra a mesma tecla duas vezes (uma pra pressionar, outra
pra soltar) — o segundo registro nao vale. Por isso aqui usamos UM unico hook
global e decidimos na mao o que e "pressionar" e o que e "soltar".
"""
from __future__ import annotations

import logging
import threading

import keyboard

log = logging.getLogger(__name__)


def _analisar(hotkey: str) -> tuple[list[str], set[int], str]:
    """Devolve (nomes dos modificadores, codigos da tecla final, nome da tecla final)."""
    partes = [p.strip().lower() for p in hotkey.split("+") if p.strip()]
    if not partes:
        raise ValueError("atalho vazio")
    passos = keyboard.parse_hotkey(hotkey)
    if len(passos) != 1:
        raise ValueError("use um atalho simples (ex: f4 ou ctrl+alt+d)")
    final = set(passos[0][-1])
    return partes[:-1], final, keyboard.normalize_name(partes[-1])


def validar(hotkey: str) -> tuple[bool, str]:
    """Confere se a tecla existe antes de salvar na config."""
    hotkey = (hotkey or "").strip()
    if not hotkey:
        return False, "Escolha uma tecla."
    try:
        _analisar(hotkey)
    except ValueError as e:
        return False, str(e)
    except Exception:
        return False, f"'{hotkey}' não é uma tecla válida."
    return True, "ok"


MODIFICADORES = ("ctrl", "alt", "shift", "windows")


def modificador_extra(mods_configurados: list[str], pressionado=None) -> bool:
    """True se ha modificador apertado que nao faz parte do atalho.

    Sem essa checagem, um atalho sem modificador (o padrao `f4`) dispara tambem em
    **Alt+F4** (fechar janela), Ctrl+F4 (fechar aba no Excel/Word) e Shift+F4 — o app
    bipava, gravava e respondia "muito curto" no meio de fechar uma janela.
    """
    alvo = {m.lower() for m in (mods_configurados or [])}
    if pressionado is None:
        pressionado = keyboard.is_pressed
    try:
        return any(pressionado(m) for m in MODIFICADORES if m not in alvo)
    except Exception:
        # sem gancho ativo nao da para saber: nao bloqueia o ditado por isso
        return False


class Atalhos:
    """Registra as teclas globais. Nada e suprimido: a tecla continua chegando
    nos jogos e programas, igual ao comportamento da primeira versao."""

    def __init__(self) -> None:
        self.ao_pressionar = None
        self.ao_soltar = None
        self.ao_cancelar = None
        self.ao_sair = None
        self._hotkey = ""
        self._mods: list[str] = []
        self._final: set[int] = set()
        self._nome_final = ""
        self._mods_sair: list[str] = []
        self._final_sair: set[int] = set()
        self._pressionado = False
        self._pausado = False
        self._hook = None
        self._lock = threading.Lock()

    # ── registro ─────────────────────────────────────────────────────────
    def registrar(
        self,
        hotkey: str,
        ao_pressionar,
        ao_soltar,
        ao_cancelar=None,
        tecla_sair: str = "ctrl+shift+q",
        ao_sair=None,
    ) -> None:
        self.ao_pressionar = ao_pressionar
        self.ao_soltar = ao_soltar
        self.ao_cancelar = ao_cancelar
        self.ao_sair = ao_sair
        self._hotkey = hotkey.strip().lower()
        self._mods, self._final, self._nome_final = _analisar(self._hotkey)
        self._mods_sair, self._final_sair, _ = _analisar(tecla_sair)
        self._hook = keyboard.hook(self._evento)
        log.info("teclas registradas: falar=%s (mods=%s), sair=%s",
                 self._hotkey, self._mods or "nenhum", tecla_sair)

    def trocar_hotkey(self, novo: str) -> bool:
        ok, motivo = validar(novo)
        if not ok:
            log.error("tecla recusada: %s", motivo)
            return False
        novo = novo.strip().lower()
        antigo = self._hotkey
        self._mods, self._final, self._nome_final = _analisar(novo)
        self._hotkey = novo
        with self._lock:
            self._pressionado = False
        log.info("tecla de falar alterada: %s -> %s", antigo, novo)
        return True

    def parar(self) -> None:
        try:
            if self._hook is not None:
                keyboard.unhook(self._hook)
            keyboard.unhook_all()
        except Exception as e:
            log.debug("erro ao soltar o gancho de teclado: %s", e)
        self._hook = None
        log.info("gancho de teclado removido")

    # ── pausa (usada enquanto a interface captura a tecla nova) ──────────
    def pausar(self) -> None:
        with self._lock:
            self._pressionado = False
        self._pausado = True
        log.debug("atalhos pausados")

    def retomar(self) -> None:
        self._pausado = False
        log.debug("atalhos reativados")

    # ── decisao ──────────────────────────────────────────────────────────
    def _mods_pressionados(self, mods: list[str]) -> bool:
        if not mods:
            return True
        try:
            return all(keyboard.is_pressed(m) for m in mods)
        except Exception:
            return False

    def _disparar(self, funcao) -> None:
        if funcao is None:
            return
        threading.Thread(target=funcao, daemon=True).start()

    def _evento(self, e) -> None:
        try:
            if self._pausado:
                return
            tipo = e.event_type
            # sair do app (ctrl+shift+q)
            if (tipo == "down" and e.scan_code in self._final_sair
                    and self._mods_pressionados(self._mods_sair)):
                self._disparar(self.ao_sair or self.ao_cancelar)
                return
            # cancelar a gravacao (Esc)
            if tipo == "down" and e.name == "esc" and self.ao_cancelar is not None:
                self._disparar(self.ao_cancelar)
                return
            # a tecla de falar
            if e.scan_code not in self._final and e.name != self._nome_final:
                return
            if tipo == "down":
                with self._lock:
                    if self._pressionado:      # repique de tecla segurada
                        return
                    if not self._mods_pressionados(self._mods):
                        return
                    if modificador_extra(self._mods):
                        # Alt+F4, Ctrl+F4, Shift+F4... nao sao ditado
                        log.debug("tecla de falar ignorada: modificador extra pressionado")
                        return
                    self._pressionado = True
                self._disparar(self.ao_pressionar)
            elif tipo == "up":
                with self._lock:
                    if not self._pressionado:
                        return
                    self._pressionado = False
                self._disparar(self.ao_soltar)
        except Exception:
            log.exception("erro no gancho de teclado")
