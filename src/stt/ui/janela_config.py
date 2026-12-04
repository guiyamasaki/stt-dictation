"""Janela de configuracoes do STT Dictation.

POC com tkinter + sv-ttk (tema moderno do Windows 11). Tudo fica dentro do app:
ate o guia dos parametros e uma aba, nao um arquivo solto.

Regra de thread: tkinter SO pode ser tocado na thread principal. A bandeja roda
em outra thread e pede a janela atraves de uma fila que a thread principal le
com `after()`.
"""
from __future__ import annotations

import logging
import os
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, scrolledtext, ttk

from .. import __version__, atualizacao, audio, config_doc, metricas, paths, secrets_store
from .. import config as cfg_mod
from . import estilo

log = logging.getLogger(__name__)

URL_CHAVES = "https://console.groq.com/keys"
PADRAO_MIC = "(padrão do Windows)"
# ~10 s de poll (150 ms por passo) esperando a resposta do GitHub antes de desistir.
_TENTATIVAS_VERSAO = 67

IDIOMAS = {
    "Português (Brasil)": "pt",
    "Detectar sozinho": "",
    "Inglês": "en",
    "Espanhol": "es",
}
MODELOS_ROTULO = {
    "Turbo — mais rápido (recomendado)": "whisper-large-v3-turbo",
    "Large v3 — mais preciso": "whisper-large-v3",
}
TEMAS = {
    "Automático (segue o Windows)": "auto",
    "Escuro": "dark",
    "Claro": "light",
}
MODOS_ROTULO = {
    "paste": "Só colar o texto",
    "paste_enter": "Colar e apertar Enter",
    "copy_only": "Só copiar (eu colo na mão)",
}


class JanelaConfig(tk.Toplevel):
    """A janela de configuracoes em si."""

    def __init__(self, master: tk.Tk, app) -> None:
        super().__init__(master)
        self.app = app
        self.cfg = app.cfg
        self.title("STT Dictation — Configurações")
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self.fechar)

        self._construir_estilo()
        self._construir()
        self.carregar_dos_dados()
        self._centralizar()

    # ── estilo ───────────────────────────────────────────────────────────
    def _construir_estilo(self) -> None:
        estilo.aplicar(self, self.app.cfg.theme)

    def _centralizar(self) -> None:
        self.update_idletasks()
        largura, altura = self.winfo_width(), self.winfo_height()
        x = (self.winfo_screenwidth() - largura) // 2
        y = (self.winfo_screenheight() - altura) // 3
        self.geometry(f"+{x}+{y}")

    def fechar(self) -> None:
        log.info("janela de configuracoes fechada")
        self.destroy()

    # ── construcao ───────────────────────────────────────────────────────
    def _construir(self) -> None:
        self.abas = ttk.Notebook(self)
        self.abas.pack(fill="both", expand=True, padx=10, pady=(10, 0))
        self._aba_ditado()
        self._aba_audio()
        self._aba_chave()
        self._aba_estatisticas()
        self._aba_sistema()

        rodape = ttk.Frame(self, padding=(12, 10))
        rodape.pack(fill="x")
        ttk.Button(rodape, text="Restaurar padrões", command=self.restaurar_padroes).pack(side="left")
        self.status = ttk.Label(rodape, text="", foreground=estilo.VERDE)
        self.status.pack(side="left", padx=12)
        ttk.Button(rodape, text="Salvar", style="Accent.TButton",
                   command=self.salvar).pack(side="right")
        ttk.Button(rodape, text="Cancelar", command=self.fechar).pack(side="right", padx=(0, 8))

    def _linha(self, pai, rotulo: str, ajuda: str = "") -> ttk.Frame:
        quadro = ttk.Frame(pai)
        quadro.pack(fill="x", pady=(6, 0))
        ttk.Label(quadro, text=rotulo, width=22, anchor="w").pack(side="left")
        return quadro

    def _ajuda(self, pai, texto: str) -> None:
        ttk.Label(pai, text=texto, foreground=estilo.CINZA, wraplength=520,
                  justify="left").pack(fill="x", pady=(0, 4))

    # ── aba 1: ditado ────────────────────────────────────────────────────
    def _aba_ditado(self) -> None:
        aba = ttk.Frame(self.abas, padding=14)
        self.abas.add(aba, text="  Ditado  ")

        linha = self._linha(aba, "Tecla para falar")
        self.var_hotkey = tk.StringVar()
        ttk.Entry(linha, textvariable=self.var_hotkey, width=18).pack(side="left")
        self.botao_tecla = ttk.Button(linha, text="Trocar tecla…", command=self.capturar_tecla)
        self.botao_tecla.pack(side="left", padx=8)
        self._ajuda(aba, "Segure essa tecla para falar e solte quando terminar.")

        ttk.Separator(aba).pack(fill="x", pady=10)
        ttk.Label(aba, text="Depois de transcrever").pack(anchor="w")
        self.var_modo = tk.StringVar()
        for valor, rotulo in MODOS_ROTULO.items():
            ttk.Radiobutton(aba, text=rotulo, value=valor, variable=self.var_modo).pack(anchor="w", pady=2)

        ttk.Separator(aba).pack(fill="x", pady=10)
        linha = self._linha(aba, "Idioma")
        self.var_idioma = tk.StringVar()
        ttk.Combobox(linha, textvariable=self.var_idioma, state="readonly",
                     values=list(IDIOMAS), width=24).pack(side="left")
        linha = self._linha(aba, "Modelo")
        self.var_modelo = tk.StringVar()
        ttk.Combobox(linha, textvariable=self.var_modelo, state="readonly",
                     values=list(MODELOS_ROTULO), width=32).pack(side="left")

        ttk.Separator(aba).pack(fill="x", pady=10)
        ttk.Label(aba, text="Nomes próprios e jargões").pack(anchor="w")
        self._ajuda(aba, "Escreva aqui os nomes que você usa muito (jogos, marcas, pessoas). "
                         "Isso ajuda muito o Whisper a acertar.")
        self.txt_contexto = tk.Text(aba, height=4, width=62, wrap="word")
        self.txt_contexto.pack(fill="x")

        ttk.Separator(aba).pack(fill="x", pady=10)
        ttk.Label(aba, text="Correções (aquilo que ele insiste em errar)").pack(anchor="w")
        self._ajuda(aba, "Uma regra por linha, no formato  errado = certo.  "
                         "Ex:  Dira = Jira.  Vale a palavra inteira, sem ligar para "
                         "maiúsculas, e dá para corrigir duas palavras juntas:  "
                         "de Giaji = DigiAge.  É regra, não sugestão: o resultado é sempre igual.")
        self.txt_correcoes = tk.Text(aba, height=4, width=62, wrap="word")
        self.txt_correcoes.pack(fill="x")

    # ── aba 2: audio ─────────────────────────────────────────────────────
    def _aba_audio(self) -> None:
        aba = ttk.Frame(self.abas, padding=14)
        self.abas.add(aba, text="  Áudio  ")

        linha = self._linha(aba, "Microfone")
        self.var_mic = tk.StringVar()
        self.combo_mic = ttk.Combobox(linha, textvariable=self.var_mic, state="readonly", width=40)
        self.combo_mic.pack(side="left")
        ttk.Button(linha, text="↻", width=3, command=self.recarregar_mics).pack(side="left", padx=6)

        # teste de microfone: 3 segundos gravando, com barra de nivel
        linha_teste = ttk.Frame(aba)
        linha_teste.pack(fill="x", pady=(8, 0))
        self.botao_mic = ttk.Button(linha_teste, text="Testar o microfone (3 s)",
                                    command=self.testar_microfone)
        self.botao_mic.pack(side="left")
        self.barra_mic = ttk.Progressbar(linha_teste, length=190, maximum=100)
        self.barra_mic.pack(side="left", padx=10)
        self.aviso_mic = ttk.Label(aba, text="Diga alguma coisa durante o teste.",
                                   foreground=estilo.CINZA)
        self.aviso_mic.pack(anchor="w", pady=(6, 0))
        self._resultado_mic: tuple[float, str | None] | None = None

        ttk.Separator(aba).pack(fill="x", pady=10)
        self.var_beep = tk.BooleanVar()
        ttk.Checkbutton(aba, text="Tocar um bipe quando o microfone começar a captar",
                        variable=self.var_beep).pack(anchor="w")
        self._ajuda(aba, "É o sinal de \"pode falar\": aperte a tecla, espere o bipe e só então comece a falar.")

        linha = self._linha(aba, "Volume do bipe")
        self.var_volume = tk.DoubleVar()
        self.escala = ttk.Scale(linha, from_=0, to=100, variable=self.var_volume,
                                command=lambda _=None: self._atualizar_volume())
        self.escala.pack(side="left", fill="x", expand=True)
        self.rotulo_volume = ttk.Label(linha, text="5%", width=6)
        self.rotulo_volume.pack(side="left", padx=6)

        linha = self._linha(aba, "Tom / duração")
        self.var_tom = tk.IntVar()
        ttk.Spinbox(linha, from_=200, to=2000, increment=50, width=7,
                    textvariable=self.var_tom).pack(side="left")
        ttk.Label(linha, text="Hz   ").pack(side="left")
        self.var_ms = tk.IntVar()
        ttk.Spinbox(linha, from_=20, to=500, increment=10, width=7,
                    textvariable=self.var_ms).pack(side="left")
        ttk.Label(linha, text=" ms").pack(side="left")
        ttk.Button(linha, text="Testar bipe", command=self.testar_bipe).pack(side="left", padx=10)

        ttk.Separator(aba).pack(fill="x", pady=10)
        ttk.Label(aba, text="Microfone depois de soltar a tecla").pack(anchor="w")
        self._ajuda(aba, "Deixe em 0 para fechar o microfone na hora — em headset Bluetooth isso "
                         "devolve o áudio bom imediatamente. Valores acima de 0 deixam o ditado "
                         "seguinte instantâneo, mas mantêm o áudio em modo de voz nesse tempo.")
        linha = self._linha(aba, "Manter aberto por")
        self.var_quente = tk.IntVar()
        ttk.Spinbox(linha, from_=0, to=60, width=7, textvariable=self.var_quente).pack(side="left")
        ttk.Label(linha, text=" segundos  (0 = fechar na hora)").pack(side="left")

    # ── aba 3: chave ─────────────────────────────────────────────────────
    def _aba_chave(self) -> None:
        aba = ttk.Frame(self.abas, padding=14)
        self.abas.add(aba, text="  Chave da API  ")

        ttk.Label(aba, text="Sua chave da Groq").pack(anchor="w")
        self._ajuda(aba, "Cada pessoa usa a própria chave. Ela fica guardada cifrada pelo Windows "
                         "(Cofre/DPAPI) — nunca em arquivo de texto.")
        linha = self._linha(aba, "Chave atual")
        self.var_chave = tk.StringVar()
        ttk.Entry(linha, textvariable=self.var_chave, width=34,
                  state="readonly").pack(side="left")
        ttk.Button(linha, text="Trocar chave…", command=self.trocar_chave).pack(side="left", padx=8)

        linha = ttk.Frame(aba)
        linha.pack(fill="x", pady=12)
        ttk.Button(linha, text="Testar chave", command=self.testar_chave).pack(side="left")
        self.rotulo_chave = ttk.Label(linha, text="", wraplength=380, justify="left")
        self.rotulo_chave.pack(side="left", padx=10)

        ttk.Separator(aba).pack(fill="x", pady=10)
        ttk.Label(aba, text="Como conseguir a sua chave").pack(anchor="w")
        passos = (
            "1. Abra o site da Groq (botão abaixo) e crie uma conta grátis.\n"
            "2. Entre em \"API Keys\" e clique em \"Create API Key\".\n"
            "3. Copie a chave (começa com gsk_) — ela só aparece uma vez.\n"
            "4. Clique em \"Trocar chave…\" aqui e cole."
        )
        ttk.Label(aba, text=passos, justify="left").pack(anchor="w", pady=(4, 8))
        ttk.Button(aba, text="Abrir console.groq.com", command=lambda: webbrowser.open(URL_CHAVES)).pack(anchor="w")

    # ── aba 4: estatisticas ──────────────────────────────────────────────
    def _aba_estatisticas(self) -> None:
        aba = ttk.Frame(self.abas, padding=14)
        self.abas.add(aba, text="  Estatísticas  ")

        self.lbl_uso = ttk.Label(aba, text="", justify="left")
        self.lbl_uso.pack(anchor="w", pady=(0, 10))

        self.var_cota = tk.IntVar(value=0)
        self.var_audio_dia = tk.IntVar(value=0)
        linha = self._linha(aba, "Pedidos hoje")
        ttk.Progressbar(linha, maximum=100, variable=self.var_cota, length=240).pack(side="left")
        self.lbl_cota = ttk.Label(linha, text="")
        self.lbl_cota.pack(side="left", padx=8)
        linha = self._linha(aba, "Áudio hoje")
        ttk.Progressbar(linha, maximum=100, variable=self.var_audio_dia, length=240).pack(side="left")
        self.lbl_audio_dia = ttk.Label(linha, text="")
        self.lbl_audio_dia.pack(side="left", padx=8)

        ttk.Separator(aba).pack(fill="x", pady=10)
        self.var_metricas = tk.BooleanVar()
        ttk.Checkbutton(aba, text="Contar o uso dos ditados",
                        variable=self.var_metricas).pack(anchor="w")
        self._ajuda(aba, "Guarda só números: data, duração do áudio, número de pedidos e tempo de "
                         "resposta. O que você fala nunca vai para esse arquivo. É o que mostra o "
                         "quanto da cota gratuita da Groq (100 pedidos e 2 h de áudio por dia) já foi "
                         "usado. Sem isso, não dá para saber se você está perto do limite.")

        linha = ttk.Frame(aba)
        linha.pack(fill="x", pady=(8, 0))
        ttk.Button(linha, text="Atualizar", command=self.atualizar_estatisticas).pack(side="left")
        ttk.Button(linha, text="Abrir métricas", command=self._abrir_metricas).pack(side="left", padx=8)

        ttk.Separator(aba).pack(fill="x", pady=10)
        linha = ttk.Frame(aba)
        linha.pack(fill="x")
        ttk.Label(linha, text="Somar com outros PCs", width=22, anchor="w").pack(side="left")
        self.var_pasta = tk.StringVar()
        ttk.Entry(linha, textvariable=self.var_pasta, width=34).pack(side="left")
        ttk.Button(linha, text="Escolher…", command=self._escolher_pasta).pack(side="left", padx=6)
        ttk.Button(linha, text="Limpar",
                   command=lambda: self.var_pasta.set("")).pack(side="left")
        self._ajuda(aba, "Usa o app em mais de um PC? Escolha uma pasta comum aos dois (uma do OneDrive "
                         "serve). Cada PC grava o próprio arquivo dentro dela e o resumo soma todos — é o "
                         "que importa, porque a cota de 100 por dia é da sua conta, não da máquina. "
                         "Vazio = conta só este PC.")
        self.lbl_compartilhado = ttk.Label(aba, text="", foreground=estilo.CINZA, wraplength=520,
                                           justify="left")
        self.lbl_compartilhado.pack(anchor="w", pady=(4, 0))

        self.atualizar_estatisticas()

    def atualizar_estatisticas(self) -> None:
        """Le o contador e mostra. Nunca deixa a janela cair por causa da leitura."""
        try:
            r = metricas.resumo()
        except Exception:
            log.exception("falha lendo as metricas")
            self.lbl_uso.configure(text="Ainda não consegui ler as métricas.")
            return
        self.lbl_uso.configure(text=metricas.texto(r))
        self.var_cota.set(min(100, r.cota_pct))
        self.var_audio_dia.set(min(100, r.audio_pct))
        self.lbl_cota.configure(text=f"{r.hoje_pedidos} de {metricas.COTA_PEDIDOS_DIA}")
        self.lbl_audio_dia.configure(
            text=f"{metricas.duracao(r.hoje_audio_s)} de {metricas.duracao(metricas.COTA_AUDIO_DIA_S)}")
        base = metricas.pasta_compartilhada()
        if base is None:
            self.lbl_compartilhado.configure(text="")
        else:
            maquina = metricas.arquivo_da_maquina()
            self.lbl_compartilhado.configure(
                text=f"Somando com os outros PCs de: {base}  (este PC grava em {maquina.name if maquina else '?'})")

    def _escolher_pasta(self) -> None:
        """Pasta comum entre os PCs (OneDrive, Drive, rede)."""
        escolhida = filedialog.askdirectory(
            title="Pasta comum para somar o contador entre os PCs",
            initialdir=self.var_pasta.get() or str(paths.pasta_dados()),
            mustexist=True,
        )
        if escolhida:
            self.var_pasta.set(escolhida)

    def _abrir_metricas(self) -> None:
        """Abre o arquivo de métricas no programa padrão (Bloco de Notas, Excel…)."""
        caminho = metricas.arquivo()
        if not caminho.exists():
            messagebox.showinfo("Métricas", "Ainda não há nenhum ditado contado.")
            return
        try:
            os.startfile(caminho)
        except Exception:
            log.exception("nao consegui abrir o arquivo de metricas")
            messagebox.showinfo("Métricas", f"Arquivo: {caminho}")

    # ── aba 5: sistema ───────────────────────────────────────────────────
    def _aba_sistema(self) -> None:
        aba = ttk.Frame(self.abas, padding=14)
        self.abas.add(aba, text="  Sistema  ")

        linha = self._linha(aba, "Aparência")
        self.var_tema = tk.StringVar()
        combo = ttk.Combobox(linha, textvariable=self.var_tema, state="readonly", width=30,
                             values=list(TEMAS))
        combo.pack(side="left")
        combo.bind("<<ComboboxSelected>>", lambda _e: self._trocar_tema_na_hora())
        self._ajuda(aba, "No automático, o app acompanha o tema do Windows.")

        ttk.Separator(aba).pack(fill="x", pady=10)
        self.var_autostart = tk.BooleanVar()
        ttk.Checkbutton(aba, text="Iniciar junto com o Windows",
                        variable=self.var_autostart).pack(anchor="w")
        self.var_historico = tk.BooleanVar()
        ttk.Checkbutton(aba, text="Guardar o histórico dos ditados",
                        variable=self.var_historico).pack(anchor="w", pady=(4, 0))
        self._ajuda(aba, "O histórico fica num arquivo na pasta de dados (desligado por padrão).")

        ttk.Separator(aba).pack(fill="x", pady=10)
        linha = ttk.Frame(aba)
        linha.pack(fill="x", pady=(0, 4))
        ttk.Button(linha, text="Abrir pasta de dados", command=self.app.abrir_pasta).pack(side="left")
        ttk.Button(linha, text="Abrir log", command=self.app.abrir_log).pack(side="left", padx=8)
        ttk.Button(linha, text="Rodar diagnóstico", command=self.rodar_diagnostico).pack(side="left")
        ttk.Button(linha, text="Guia técnico dos parâmetros",
                   command=self.mostrar_guia).pack(side="left", padx=8)

        ttk.Separator(aba).pack(fill="x", pady=10)
        linha = ttk.Frame(aba)
        linha.pack(fill="x")
        ttk.Label(linha, text=f"STT Dictation — versão {__version__}",
                  foreground=estilo.CINZA).pack(side="left")
        self.btn_versao = ttk.Button(linha, text="Verificar atualizações",
                                     command=self.verificar_versao)
        self.btn_versao.pack(side="left", padx=10)

        self.lbl_versao = ttk.Label(aba, text="", foreground=estilo.CINZA, wraplength=520,
                                    justify="left")
        self.lbl_versao.pack(anchor="w", pady=(4, 0))
        self._url_release = atualizacao.URL_RELEASES
        self.btn_abrir_release = ttk.Button(aba, text="Abrir página do release",
                                           command=lambda: webbrowser.open(self._url_release))

    # ── verificar versao publicada ───────────────────────────────────────
    def verificar_versao(self) -> None:
        """Pergunta ao GitHub em segundo plano: a janela nao pode travar esperando a rede.

        A thread da rede **nao toca em widget nenhum** (Tk nao e thread-safe): ela so guarda a
        resposta em `self._versao_info`, e quem le e mostra e' a thread da interface, num poll
        com `after()`. Sem isso, o resultado chegava e a tela continuava em "Consultando…".
        """
        self.btn_versao.configure(state="disabled")
        self.btn_abrir_release.pack_forget()
        self.lbl_versao.configure(text="Consultando o GitHub…", foreground=estilo.CINZA)
        self._versao_info: object = "pendente"
        threading.Thread(target=self._buscar_versao, daemon=True).start()
        self._esperar_versao(0)

    def _buscar_versao(self) -> None:
        self._versao_info = atualizacao.buscar_ultima()

    def _esperar_versao(self, tentativas: int) -> None:
        """Poll na thread da interface (cada passo ~150 ms, teto de ~10 s)."""
        try:
            if not self.winfo_exists():
                return
        except Exception:
            return
        if self._versao_info == "pendente":
            if tentativas >= _TENTATIVAS_VERSAO:
                self._mostrar_versao(None)
                return
            self.after(150, lambda: self._esperar_versao(tentativas + 1))
            return
        self._mostrar_versao(self._versao_info)  # type: ignore[arg-type]

    def _mostrar_versao(self, info: dict | None) -> None:
        self.btn_versao.configure(state="normal")
        if info is None:
            self.lbl_versao.configure(
                text="Não consegui verificar agora (sem internet?). O ditado não depende disso.",
                foreground=estilo.CINZA)
            return
        if atualizacao.mais_nova(__version__, info["tag"]):
            self._url_release = info["url"]
            self.lbl_versao.configure(
                text=f"Existe versão mais nova: {info['tag']} — a sua é {__version__}.",
                foreground=estilo.LARANJA)
            self.btn_abrir_release.pack(anchor="w", pady=(6, 0))
        else:
            self.lbl_versao.configure(text=f"Você está na versão mais nova ({__version__}).",
                                      foreground=estilo.VERDE)

    # ── valores ──────────────────────────────────────────────────────────
    def carregar_dos_dados(self) -> None:
        c = self.cfg
        self.var_hotkey.set(c.hotkey.upper())
        self.var_modo.set(c.paste_mode if c.paste_mode in MODOS_ROTULO else "paste")
        self.var_idioma.set(next((k for k, v in IDIOMAS.items() if v == c.language), "Português (Brasil)"))
        self.var_modelo.set(next((k for k, v in MODELOS_ROTULO.items() if v == c.model),
                                 "Turbo — mais rápido (recomendado)"))
        self.txt_contexto.delete("1.0", "end")
        self.txt_contexto.insert("1.0", c.context_prompt)
        self.txt_correcoes.delete("1.0", "end")
        self.txt_correcoes.insert("1.0", c.correcoes)

        self.recarregar_mics()
        self.var_beep.set(c.beep)
        self.var_volume.set(round(c.beep_volume * 100))
        self.rotulo_volume.configure(text=f"{round(c.beep_volume * 100)}%")
        self.var_tom.set(c.beep_freq_hz)
        self.var_ms.set(c.beep_ms)
        self.var_quente.set(c.warm_seconds)

        self.var_chave.set(secrets_store.mascarar(secrets_store.ler_chave()))
        self.var_autostart.set(c.start_with_windows)
        self.var_historico.set(c.save_history)
        self.var_metricas.set(c.salvar_metricas)
        self.var_pasta.set(c.pasta_metricas)
        self.var_tema.set(next((k for k, v in TEMAS.items() if v == c.theme),
                               "Automático (segue o Windows)"))

    def recarregar_mics(self) -> None:
        nomes = [PADRAO_MIC]
        vistos = set()
        for d in audio.listar_dispositivos():
            if d.nome not in vistos:
                vistos.add(d.nome)
                nomes.append(d.nome)
        self.combo_mic.configure(values=nomes)
        atual = self.cfg.input_device.strip()
        escolhido = next((n for n in nomes if atual and atual.lower() in n.lower()), PADRAO_MIC)
        self.var_mic.set(escolhido)

    def _atualizar_volume(self) -> None:
        self.rotulo_volume.configure(text=f"{round(self.var_volume.get())}%")

    def _coletar(self) -> cfg_mod.Config:
        mic = self.var_mic.get()
        return self.cfg.com(
            hotkey=self.var_hotkey.get(),
            paste_mode=self.var_modo.get(),
            language=IDIOMAS.get(self.var_idioma.get(), "pt"),
            model=MODELOS_ROTULO.get(self.var_modelo.get(), cfg_mod.MODELOS[0]),
            context_prompt=self.txt_contexto.get("1.0", "end").strip(),
            correcoes=self.txt_correcoes.get("1.0", "end").strip(),
            input_device="" if mic == PADRAO_MIC else mic,
            beep=bool(self.var_beep.get()),
            beep_volume=round(self.var_volume.get()) / 100.0,
            beep_freq_hz=self.var_tom.get(),
            beep_ms=self.var_ms.get(),
            warm_seconds=int(self.var_quente.get()),
            theme=TEMAS.get(self.var_tema.get(), "auto"),
            start_with_windows=bool(self.var_autostart.get()),
            save_history=bool(self.var_historico.get()),
            salvar_metricas=bool(self.var_metricas.get()),
            pasta_metricas=self.var_pasta.get().strip(),
        )

    # ── acoes ────────────────────────────────────────────────────────────
    def capturar_tecla(self) -> None:
        """Desliga os atalhos, le a proxima tecla apertada e volta."""
        import keyboard

        self.botao_tecla.configure(text="Aperte a tecla…", state="disabled")
        self.status.configure(text="", foreground=estilo.VERDE)

        def _ler():
            self.app.suspender_atalhos()
            try:
                tecla = keyboard.read_hotkey(suppress=False)
            except Exception:
                log.exception("falha capturando a tecla")
                tecla = ""
            finally:
                self.app.retomar_atalhos()
            self.after(0, lambda: self._tecla_capturada(tecla))

        threading.Thread(target=_ler, daemon=True).start()

    def _tecla_capturada(self, tecla: str) -> None:
        self.botao_tecla.configure(text="Trocar tecla…", state="normal")
        if not tecla:
            self.status.configure(text="não consegui ler a tecla", foreground=estilo.VERMELHO)
            return
        from .. import hotkeys
        ok, motivo = hotkeys.validar(tecla)
        if not ok:
            self.status.configure(text=motivo, foreground=estilo.VERMELHO)
            return
        self.var_hotkey.set(tecla.upper())
        self.status.configure(text=f"tecla definida: {tecla.upper()}", foreground=estilo.VERDE)

    def testar_microfone(self) -> None:
        """Grava 3 s e mostra o nivel — para o usuario ver se o microfone esta entrando.

        A gravacao roda numa thread; o Tk so e tocado na thread principal (pela barra).
        """
        if self.app.gravador.gravando():
            self.aviso_mic.config(text="Solte a tecla de falar antes de testar.",
                                  foreground=estilo.LARANJA)
            return

        self.botao_mic.state(["disabled"])
        self.barra_mic["value"] = 0
        self.aviso_mic.config(text="Gravando... fale alguma coisa agora.",
                              foreground=estilo.CINZA)
        self._resultado_mic = None
        segundos = 3.0

        def trabalho() -> None:
            try:
                self._resultado_mic = (audio.medir_pico(self.app.cfg.input_device, segundos), None)
            except Exception as e:  # microfone ocupado, desconectado, sem permissao...
                log.warning("teste de microfone falhou: %s", e)
                self._resultado_mic = (0.0, str(e))

        threading.Thread(target=trabalho, daemon=True).start()
        self._acompanhar_mic(segundos)

    def _acompanhar_mic(self, segundos: float) -> None:
        """Anima a barra enquanto grava e, quando o resultado chega, mostra o veredito."""
        if self._resultado_mic is None:
            self.barra_mic["value"] = (float(self.barra_mic["value"]) + 8) % 100
            self.after(200, lambda: self._acompanhar_mic(segundos))
            return

        pico, erro = self._resultado_mic
        self.botao_mic.state(["!disabled"])
        if erro:
            self.barra_mic["value"] = 0
            self.aviso_mic.config(text=f"Não consegui abrir o microfone: {erro}",
                                  foreground=estilo.VERMELHO)
            return

        # limiares amarrados ao guard de silencio: o teste tem que concordar com o
        # que o app realmente aceita como fala
        limite = max(0.005, self.app.cfg.silence_threshold)
        self.barra_mic["value"] = min(100.0, pico / max(0.02, limite * 3) * 100)
        if pico >= max(0.02, limite * 3):
            self.aviso_mic.config(text=f"Captou bem (nível {pico * 100:.0f}%). Está pronto para usar.",
                                  foreground=estilo.VERDE)
        elif pico >= limite:
            self.aviso_mic.config(
                text=f"Captou, mas baixinho (nível {pico * 100:.1f}%). Chegue mais perto do "
                     f"microfone ou aumente o ganho no Windows.",
                foreground=estilo.LARANJA)
        elif audio.microfone_esta_mudo(pico):
            self.aviso_mic.config(
                text="O microfone abriu mas não está entregando som nenhum. Desligue e ligue o "
                     "headset: o áudio dele pode estar normal, o microfone é que trava.",
                foreground=estilo.VERMELHO)
        else:
            self.aviso_mic.config(
                text="Não captou nada. Confira se o microfone certo está escolhido acima.",
                foreground=estilo.VERMELHO)

    def testar_bipe(self) -> None:
        audio.beep(self.var_tom.get(), self.var_ms.get(),
                   round(self.var_volume.get()) / 100.0)

    def testar_chave(self) -> None:
        self.rotulo_chave.configure(text="testando…", foreground=estilo.CINZA)

        def _testar():
            from .. import transcribe
            chave = secrets_store.ler_chave()
            ok, msg = transcribe.testar_chave(chave or "")
            cor = estilo.VERDE if ok else estilo.VERMELHO
            self.after(0, lambda: self.rotulo_chave.configure(text=msg, foreground=cor))

        threading.Thread(target=_testar, daemon=True).start()

    def trocar_chave(self) -> None:
        """Pede a chave nova numa janelinha simples."""
        janela = tk.Toplevel(self)
        janela.title("Nova chave da Groq")
        janela.resizable(False, False)
        janela.transient(self)
        janela.grab_set()
        estilo.titulo_escuro(janela)
        quadro = ttk.Frame(janela, padding=16)
        quadro.pack(fill="both", expand=True)
        ttk.Label(quadro, text="Cole a chave nova (começa com gsk_):").pack(anchor="w")
        var = tk.StringVar()
        entrada = ttk.Entry(quadro, textvariable=var, width=54, show="•")
        entrada.pack(fill="x", pady=8)
        entrada.focus_set()
        aviso = ttk.Label(quadro, text="", foreground=estilo.VERMELHO)
        aviso.pack(anchor="w")

        def _salvar():
            try:
                secrets_store.salvar_chave(var.get())
            except Exception as e:
                aviso.configure(text=str(e))
                return
            from .. import transcribe
            ok, msg = transcribe.testar_chave(secrets_store.ler_chave() or "")
            self.var_chave.set(secrets_store.mascarar(secrets_store.ler_chave()))
            self.rotulo_chave.configure(text=msg, foreground=estilo.VERDE if ok else estilo.VERMELHO)
            self.app.chave = secrets_store.ler_chave()
            janela.destroy()

        botoes = ttk.Frame(quadro)
        botoes.pack(fill="x", pady=(4, 0))
        ttk.Button(botoes, text="Salvar", style="Accent.TButton", command=_salvar).pack(side="right")
        ttk.Button(botoes, text="Cancelar", command=janela.destroy).pack(side="right", padx=8)

    def _trocar_tema_na_hora(self) -> None:
        """Troca a aparencia assim que voce escolhe, sem precisar salvar."""
        escolhido = TEMAS.get(self.var_tema.get(), "auto")
        real = estilo.aplicar(self, escolhido)
        log.info("aparencia trocada na hora: %s (aplicado %s)", escolhido, real)

    def mostrar_guia(self) -> None:
        """Guia tecnico numa janela separada — nao precisa ficar exposto na aba."""
        janela = tk.Toplevel(self)
        janela.title("Guia técnico dos parâmetros")
        janela.geometry("740x540")
        estilo.titulo_escuro(janela, estilo.resolver(self.app.cfg.theme) == "dark")
        caixa = scrolledtext.ScrolledText(janela, wrap="word")
        caixa.pack(fill="both", expand=True)
        caixa.insert("1.0", config_doc.gerar_markdown(self.app.cfg))
        caixa.configure(state="disabled")

    def rodar_diagnostico(self) -> None:
        from ..app import diagnostico

        def _rodar():
            diagnostico()
            caminho = paths.pasta_dados() / "diagnostico.txt"
            texto = caminho.read_text(encoding="utf-8") if caminho.exists() else "(sem relatório)"
            janela = tk.Toplevel(self)
            janela.title("Diagnóstico")
            janela.geometry("680x420")
            estilo.titulo_escuro(janela)
            caixa = scrolledtext.ScrolledText(janela, wrap="word")
            caixa.pack(fill="both", expand=True)
            caixa.insert("1.0", texto)
            caixa.configure(state="disabled")

        threading.Thread(target=_rodar, daemon=True).start()

    def restaurar_padroes(self) -> None:
        if not messagebox.askyesno("Restaurar padrões",
                                   "Voltar todas as opções para o padrão de fábrica?"):
            return
        self.cfg = cfg_mod.Config()
        self.carregar_dos_dados()
        self.status.configure(text="padrões restaurados (clique em Salvar)", foreground=estilo.LARANJA)

    def salvar(self) -> None:
        novo = self._coletar()
        try:
            self.app.aplicar_config(novo)
        except Exception as e:
            log.exception("falha salvando a configuracao")
            messagebox.showerror("Erro ao salvar", f"Não consegui salvar:\n{e}")
            return
        self.status.configure(text="salvo!", foreground=estilo.VERDE)
        self.after(900, self.fechar)
