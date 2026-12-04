"""Assistente de primeira execucao: 4 passos, pensado para pessoa leiga.

Abre sozinho quando o app nao encontra a chave da API. Leva a pessoa do zero
ate estar ditando: boas-vindas -> tecla -> chave da Groq -> teste.
"""
from __future__ import annotations

import logging
import subprocess
import threading
import tkinter as tk
import webbrowser
from tkinter import ttk

from .. import hotkeys, secrets_store
from . import estilo
from .janela_config import MODOS_ROTULO

log = logging.getLogger(__name__)

URL_CHAVES = "https://console.groq.com/keys"


class Assistente(tk.Toplevel):
    """Janela do assistente. Segue a mesma regra: tkinter so na thread principal."""

    def __init__(self, master: tk.Tk, app, ao_terminar=None) -> None:
        super().__init__(master)
        self.app = app
        self.ao_terminar = ao_terminar
        self.cfg = app.cfg
        self.indice = 0
        self._largura, self._altura = 640, 480

        self.title("Bem-vindo ao STT Dictation")
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self.fechar)

        estilo.aplicar(self, self.app.cfg.theme)

        self.corpo = ttk.Frame(self, padding=22)
        self.corpo.pack(fill="both", expand=True)

        rodape = ttk.Frame(self, padding=(22, 0, 22, 18))
        rodape.pack(fill="x")
        self.rotulo_passo = ttk.Label(rodape, text="")
        self.rotulo_passo.pack(side="left")
        self.botao_concluir = ttk.Button(rodape, text="Avançar", style="Accent.TButton",
                                         command=self.avancar)
        self.botao_concluir.pack(side="right")
        self.botao_voltar = ttk.Button(rodape, text="Voltar", command=self.voltar, state="disabled")
        self.botao_voltar.pack(side="right", padx=(0, 8))

        self.mostrar_passo()
        self._centralizar()

    # ── utilidades ───────────────────────────────────────────────────────
    def _centralizar(self) -> None:
        self.update_idletasks()
        x = (self.winfo_screenwidth() - self._largura) // 2
        y = (self.winfo_screenheight() - self._altura) // 3
        self.geometry(f"{self._largura}x{self._altura}+{x}+{y}")

    def fechar(self) -> None:
        if self.ao_terminar:
            self.ao_terminar()
        self.destroy()

    def _limpar(self) -> None:
        for filho in self.corpo.winfo_children():
            filho.destroy()

    def _titulo(self, texto: str, sub: str = "") -> None:
        ttk.Label(self.corpo, text=texto, font=estilo.FONTE_TITULO).pack(anchor="w")
        if sub:
            ttk.Label(self.corpo, text=sub, wraplength=560, justify="left",
                      foreground=estilo.CINZA).pack(anchor="w", pady=(4, 12))
        else:
            ttk.Label(self.corpo, text="").pack(anchor="w", pady=4)

    # ── navegacao ────────────────────────────────────────────────────────
    def mostrar_passo(self) -> None:
        self._limpar()
        [self._passo_boas_vindas, self._passo_tecla, self._passo_chave, self._passo_fim][self.indice]()
        self.rotulo_passo.configure(text=f"Passo {self.indice + 1} de 4")
        self.botao_voltar.configure(state="normal" if self.indice > 0 else "disabled")
        self.botao_concluir.configure(text="Concluir" if self.indice == 3 else "Avançar")

    def avancar(self) -> None:
        if self.indice == 3:
            self.fechar()
            return
        if self.indice == 2 and not secrets_store.tem_chave():
            self._aviso_chave.configure(
                text="Falta colar a chave da Groq para o app poder transcrever.")
            return
        self.indice += 1
        self.mostrar_passo()

    def voltar(self) -> None:
        if self.indice > 0:
            self.indice -= 1
            self.mostrar_passo()

    # ── passo 1 ──────────────────────────────────────────────────────────
    def _passo_boas_vindas(self) -> None:
        self._titulo("Bem-vindo ao STT Dictation",
                     "Escreva falando, em qualquer programa do Windows.")
        passos = (
            "Como usar:\n\n"
            "    1.  Segure a tecla escolhida (por padrão, F4)\n"
            "    2.  Espere o bipe — ele avisa que o microfone está captando\n"
            "    3.  Fale normalmente\n"
            "    4.  Solte a tecla\n\n"
            "O texto aparece onde estiver o cursor, alguns instantes depois.\n"
            "O microfone é desligado no mesmo instante em que você solta a tecla."
        )
        ttk.Label(self.corpo, text=passos, justify="left").pack(anchor="w", pady=(10, 0))
        ttk.Label(self.corpo, text="Atalhos: Esc cancela o que você está falando · "
                                   "Ctrl+Shift+Q encerra o app.",
                  foreground=estilo.CINZA, wraplength=560, justify="left").pack(anchor="w", pady=(16, 0))

    # ── passo 2 ──────────────────────────────────────────────────────────
    def _passo_tecla(self) -> None:
        self._titulo("Escolha a tecla para falar",
                     "Vale qualquer tecla ou combinação. F4 é o padrão e funciona bem.")

        linha = ttk.Frame(self.corpo)
        linha.pack(fill="x", pady=10)
        ttk.Label(linha, text="Tecla atual:").pack(side="left")
        self.var_tecla = tk.StringVar(value=self.cfg.hotkey.upper())
        ttk.Entry(linha, textvariable=self.var_tecla, width=16,
                  state="readonly").pack(side="left", padx=8)
        self.botao_tecla = ttk.Button(linha, text="Aperte a tecla nova…",
                                      command=self._capturar_tecla)
        self.botao_tecla.pack(side="left")

        self.rotulo_tecla = ttk.Label(self.corpo, text="", wraplength=560, justify="left")
        self.rotulo_tecla.pack(anchor="w")
        ttk.Label(self.corpo,
                  text="Dica: evite teclas que você já usa em jogos (F1 a F12 às vezes são usadas).",
                  foreground=estilo.CINZA, wraplength=560, justify="left").pack(anchor="w", pady=(12, 0))

    def _capturar_tecla(self) -> None:
        import keyboard

        self.botao_tecla.configure(text="Aperte agora…", state="disabled")

        def _ler():
            self.app.suspender_atalhos()
            try:
                tecla = keyboard.read_hotkey(suppress=False)
            except Exception:
                log.exception("falha capturando a tecla")
                tecla = ""
            finally:
                self.app.retomar_atalhos()
            self.after(0, lambda: self._tecla_lida(tecla))

        threading.Thread(target=_ler, daemon=True).start()

    def _tecla_lida(self, tecla: str) -> None:
        self.botao_tecla.configure(text="Aperte a tecla nova…", state="normal")
        if not tecla:
            self.rotulo_tecla.configure(text="Não consegui ler a tecla. Tente de novo.",
                                        foreground=estilo.VERMELHO)
            return
        ok, motivo = hotkeys.validar(tecla)
        if not ok:
            self.rotulo_tecla.configure(text=motivo, foreground=estilo.VERMELHO)
            return
        self.var_tecla.set(tecla.upper())
        self.cfg = self.cfg.com(hotkey=tecla)
        self.rotulo_tecla.configure(text=f"Pronto: {tecla.upper()} para falar.",
                                    foreground=estilo.VERDE)

    # ── passo 3 ──────────────────────────────────────────────────────────
    def _passo_chave(self) -> None:
        self._titulo("Conecte sua conta na Groq",
                     "O app usa o serviço da Groq para transformar voz em texto, com a sua chave. "
                     "Ela fica guardada cifrada pelo Windows — não fica em arquivo de texto.")

        guia = ttk.Frame(self.corpo)
        guia.pack(fill="x", pady=(4, 10))
        passos = (
            "1.  Clique no botão abaixo e crie uma conta grátis (ou entre na sua).\n"
            "2.  No menu, entre em \"API Keys\" e clique em \"Create API Key\".\n"
            "3.  Copie a chave (começa com gsk_) — ela só aparece uma vez.\n"
            "4.  Volte aqui, cole no campo e clique em Testar e salvar."
        )
        ttk.Label(guia, text=passos, justify="left").pack(anchor="w")
        ttk.Button(guia, text="Abrir console.groq.com",
                   command=lambda: webbrowser.open(URL_CHAVES)).pack(anchor="w", pady=(10, 0))

        linha = ttk.Frame(self.corpo)
        linha.pack(fill="x", pady=(10, 0))
        self.var_chave = tk.StringVar()
        entrada = ttk.Entry(linha, textvariable=self.var_chave, width=46, show="•")
        entrada.pack(side="left")
        entrada.focus_set()
        self.botao_salvar = ttk.Button(linha, text="Testar e salvar", command=self._salvar_chave)
        self.botao_salvar.pack(side="left", padx=8)

        self.rotulo_resultado = ttk.Label(self.corpo, text="", wraplength=560, justify="left")
        self.rotulo_resultado.pack(anchor="w", pady=(10, 0))
        self._aviso_chave = ttk.Label(self.corpo, text="", foreground=estilo.VERMELHO,
                                      wraplength=560, justify="left")
        self._aviso_chave.pack(anchor="w", pady=(8, 0))

        if secrets_store.tem_chave():
            self.rotulo_resultado.configure(
                text=f"Já existe uma chave guardada: {secrets_store.mascarar(secrets_store.ler_chave())} "
                     "— pode seguir, ou trocar colando outra.", foreground=estilo.VERDE)

    def _salvar_chave(self) -> None:
        valor = self.var_chave.get().strip()
        if not valor:
            self.rotulo_resultado.configure(text="Cole a chave no campo acima.", foreground=estilo.VERMELHO)
            return
        self.botao_salvar.configure(state="disabled", text="Testando…")
        self.rotulo_resultado.configure(text="Falando com a Groq…", foreground=estilo.CINZA)

        def _testar():
            from .. import transcribe
            ok, msg = transcribe.testar_chave(valor)
            if ok:
                try:
                    secrets_store.salvar_chave(valor)
                    self.app.chave = valor
                except Exception as e:
                    ok, msg = False, str(e)
            cor = estilo.VERDE if ok else estilo.VERMELHO
            self.after(0, lambda: self._fim_do_teste(ok, msg, cor))

        threading.Thread(target=_testar, daemon=True).start()

    def _fim_do_teste(self, ok: bool, msg: str, cor: str) -> None:
        self.botao_salvar.configure(state="normal", text="Testar e salvar")
        self.rotulo_resultado.configure(text=msg, foreground=cor)
        if ok:
            self._aviso_chave.configure(text="")
            self.var_chave.set("")

    # ── passo 4 ──────────────────────────────────────────────────────────
    def _passo_fim(self) -> None:
        self._titulo("Tudo pronto!", "Confira abaixo e faça um teste agora.")
        chave = secrets_store.mascarar(secrets_store.ler_chave())
        resumo = (
            f"Tecla para falar:  {self.cfg.hotkey.upper()}\n"
            f"Chave da Groq:  {chave}\n"
            f"Modo de entrega:  {MODOS_ROTULO.get(self.cfg.paste_mode, self.cfg.paste_mode)}\n"
            f"Microfone:  {'o padrão do Windows' if not self.cfg.input_device else self.cfg.input_device}\n"
            f"Iniciar com o Windows:  {'sim' if self.cfg.start_with_windows else 'não'}"
        )
        ttk.Label(self.corpo, text=resumo, justify="left").pack(anchor="w", pady=(4, 12))

        ttk.Label(self.corpo,
                  text="Para testar: clique no botão abaixo (abre o Bloco de Notas), segure a tecla, "
                       "espere o bipe, fale uma frase e solte. O texto deve aparecer lá.",
                  wraplength=560, justify="left").pack(anchor="w", pady=(4, 10))
        ttk.Button(self.corpo, text="Abrir o Bloco de Notas para testar",
                   command=lambda: subprocess.Popen(["notepad.exe"])).pack(anchor="w")

        ttk.Label(self.corpo,
                  text="Você pode mudar tudo isso depois pelo ícone na bandeja "
                       "(botão direito → Configurações…).",
                  foreground=estilo.CINZA, wraplength=560, justify="left").pack(anchor="w", pady=(16, 0))

    # ── encerramento ─────────────────────────────────────────────────────
    def aplicar(self) -> None:
        """Grava as escolhas do assistente na configuracao.

        Nao mexe em `start_with_windows`: o assistente nao pergunta isso, e antes ele
        gravava True na marra — a pessoa terminava o wizard e ganhava o app no boot
        sem ter pedido (logo depois de ler "Iniciar com o Windows: não").
        """
        novo = self.cfg.com()
        self.app.aplicar_config(novo)
