"""Orquestracao: junta microfone, teclas, transcricao, colagem e bandeja."""
from __future__ import annotations

import argparse
import logging
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path

import numpy as np

from . import (
    audio,
    autostart,
    config_doc,
    history,
    hotkeys,
    inject,
    logging_setup,
    metricas,
    paths,
    secrets_store,
    single_instance,
    transcribe,
    vad,
)
from . import (
    config as cfg_mod,
)
from .tray import Bandeja

log = logging.getLogger(__name__)

try:
    from .ui.assistente import Assistente
    from .ui.janela_config import JanelaConfig
    _ERRO_UI: Exception | None = None
except Exception as _e:   # sem interface o app continua funcionando como bandeja
    JanelaConfig = None
    Assistente = None
    _ERRO_UI = _e

IDLE, GRAVANDO, PROCESSANDO = "idle", "gravando", "processando"

# --- interface ligada ao app ---
# Pasta da versao 1 (que guardava a chave em texto puro). Fica no perfil do usuario
# que roda o app — nao no do autor do programa.
CHAVE_ANTIGA = Path.home() / "STTDictation" / "groq_key.txt"


def migrar_chave_antiga() -> bool:
    """Se o cofre esta vazio mas existe a chave em texto puro da versao 1, importa."""
    if secrets_store.tem_chave() or not CHAVE_ANTIGA.exists():
        return False
    try:
        chave = CHAVE_ANTIGA.read_text(encoding="utf-8").strip()
        if len(chave) < 20:
            return False
        secrets_store.salvar_chave(chave)
        log.info("chave da versao 1 importada para o cofre do Windows")
        return True
    except Exception:
        log.exception("falha importando a chave antiga")
        return False


class App:
    def __init__(self, cfg: cfg_mod.Config, chave: str, abrir_no_inicio: bool = False,
                 assistente: bool = False) -> None:
        self.cfg = cfg
        self.chave = chave
        self.gravador = audio.Gravador(
            dispositivo=audio.resolver_dispositivo(cfg.input_device),
            pre_roll_ms=cfg.pre_roll_ms,
            warm_seconds=cfg.warm_seconds,
            max_seconds=cfg.max_duration_s,
        )
        self.gravador.definir_bipe(cfg.beep_freq_hz, cfg.beep_ms, cfg.beep_volume)
        self.atalhos = hotkeys.Atalhos()
        self.bandeja = Bandeja(self)
        self._trava = threading.Lock()
        self._estado = IDLE
        self._cancelar = threading.Event()
        self._saindo = threading.Event()
        self._root: tk.Tk | None = None
        self._janela = None
        self._pedidos: queue.Queue[str] = queue.Queue()
        self._ultimo_aviso_mudo = 0.0
        self._ultimo_aviso_fallback = 0.0
        self._abrir_no_inicio = abrir_no_inicio
        self._abrir_assistente_no_inicio = assistente
        self._assistente = None

    # ── tecla ────────────────────────────────────────────────────────────
    def ao_pressionar(self) -> None:
        with self._trava:
            if self._estado != IDLE:
                log.debug("ignorando tecla: estado=%s", self._estado)
                return
            self._estado = GRAVANDO
        self._cancelar.clear()
        self.gravador.iniciar(usar_beep=self.cfg.beep)
        self.bandeja.estado("gravando", f"solte {self.cfg.hotkey.upper()} quando terminar")

    def ao_soltar(self) -> None:
        with self._trava:
            if self._estado != GRAVANDO:
                return
            self._estado = PROCESSANDO
        threading.Thread(target=self._processar, name="processar", daemon=True).start()

    def _avisar_microfone_mudo(self, pico: float) -> None:
        """Avisa que o microfone esta aberto mas sem entregar som (no maximo 1x a cada 5 min)."""
        agora = time.monotonic()
        if agora - self._ultimo_aviso_mudo < 300:
            return
        self._ultimo_aviso_mudo = agora
        log.warning("microfone entregando silencio digital (pico %.5f) — provavel mudo/desconexao",
                    pico)
        self.bandeja.notificar(
            "O microfone está aberto mas não está entregando som nenhum. Desligue e ligue o "
            "headset — o áudio continua saindo, mas o microfone dele às vezes trava — ou "
            "desconecte e conecte o Bluetooth de novo."
        )

    def _avisar_fallback(self) -> None:
        """Conta que o microfone escolhido nao estava disponivel (no maximo 1x a cada 5 min).

        Antes o app simplesmente avisava que nao conseguiu abrir o microfone e ficava
        parado; agora ele ja esta captando pelo reserva, e o aviso so explica qual.
        """
        agora = time.monotonic()
        if agora - self._ultimo_aviso_fallback < 300:
            return
        self._ultimo_aviso_fallback = agora
        em_uso = audio._nome_dispositivo(self.gravador.dispositivo_em_uso()) or "outro microfone"
        log.info("microfone reserva em uso: %s", em_uso)
        self.bandeja.estado("pronto", "microfone reserva")
        self.bandeja.notificar(
            f"O microfone escolhido não está disponível — estou usando \"{em_uso}\". "
            "Pode ditar normalmente. Quando o headset voltar, ele é usado de novo."
        )

    def cancelar_gravacao(self) -> None:
        with self._trava:
            if self._estado == IDLE:
                return
            log.info("cancelado pelo usuario (Esc)")
            self._cancelar.set()
            self._estado = IDLE
        self.gravador.parar()
        self.bandeja.estado("pronto", "cancelado")

    # ── trabalho ─────────────────────────────────────────────────────────
    def _processar(self) -> None:
        try:
            pcm = self.gravador.parar()
            duracao = len(pcm) / audio.SR
            if self._cancelar.is_set():
                return

            # caiu no microfone reserva? avisa uma vez (o app ja esta captando)
            if self.gravador.usou_fallback():
                self._avisar_fallback()

            # microfone ausente/desconectado: avisa em vez de so dizer "audio curto"
            erro_microfone = self.gravador.erro()
            if erro_microfone and duracao < self.cfg.min_duration_s:
                log.warning("microfone com problema: %s", erro_microfone)
                self.bandeja.estado("erro", "microfone indisponível")
                self.bandeja.notificar("Não consegui abrir o microfone. Confira se o headset está "
                                       "conectado e escolhido nas configurações — depois é só apertar "
                                       "a tecla de novo (não precisa reiniciar o app).")
                return
            if not self.chave:
                log.warning("ditado sem chave configurada — abra as configuracoes")
                self.bandeja.estado("erro", "sem chave configurada")
                self.bandeja.notificar("Falta configurar a sua chave da Groq para poder ditar.")
                return
            if duracao < self.cfg.min_duration_s:
                log.info("audio curto demais (%.2fs), ignorado", duracao)
                self.bandeja.estado("pronto", "muito curto")
                return

            # Segurança contra alucinação: o Whisper inventa frases em silêncio
            # (ex: "Legenda por ..."). Se ninguém falou, nem gasta uma chamada de API.
            pico = float(np.abs(pcm).max()) if len(pcm) else 0.0
            if pico < self.cfg.silence_threshold:
                log.info("audio sem fala (pico %.5f < %.4f), ignorado",
                         pico, self.cfg.silence_threshold)
                if audio.microfone_esta_mudo(pico):
                    # nao e' "ninguem falou": o microfone nao esta entregando som nenhum
                    self.bandeja.estado("erro", "microfone mudo?")
                    self._avisar_microfone_mudo(pico)
                else:
                    self.bandeja.estado("pronto", "sem fala")
                return
            log.info("volume da fala: pico %.3f em %.1fs", pico, duracao)

            # VAD: corta o silencio das pontas antes de enviar. Sem isso, ditado longo
            # com cauda de silencio faz o Whisper inventar credito de legenda no fim
            # (medido: 41,6s de fala + 25s de silencio -> "Legenda Adriana Zanotto").
            if self.cfg.vad:
                achado = vad.analisar(
                    pcm, audio.SR,
                    folga_ms=self.cfg.vad_folga_ms,
                    piso_minimo=self.cfg.vad_piso_min,
                )
                if not achado.tem_fala:
                    log.info("vad: sem fala (%s), nem envio", achado.resumo())
                    self.bandeja.estado("pronto", "sem fala")
                    return
                if achado.cortado_s > 0.05:
                    log.info("vad: %s — de %.1fs para %.1fs",
                             achado.resumo(), duracao, len(achado.audio) / audio.SR)
                pcm = achado.audio
                duracao = len(pcm) / audio.SR

            self.bandeja.estado("processando", f"{duracao:.1f}s de áudio")
            # contador de uso: quantos pedidos e quantos segundos de audio saíram
            coletor = metricas.Coletor()
            try:
                texto = transcribe.transcrever(pcm, self.cfg, self.chave, self._cancelar,
                                               ao_enviar=coletor.enviado)
            except Exception as e:
                log.exception("falha na transcricao")
                resultado = "cota" if isinstance(e, transcribe.CotaEsgotada) else "erro"
                self._registrar_uso(coletor, duracao, resultado)
                explicacao = transcribe.explicar_erro(e)
                self.bandeja.estado("erro", explicacao)
                self.bandeja.notificar(explicacao)
                return
            self._registrar_uso(coletor, duracao, "ok")

            # Rede de seguranca do VAD: o que escapou de credito de legenda sai aqui.
            if self.cfg.filtrar_artefatos:
                texto, artefatos = transcribe.limpar_artefatos(texto, self.cfg.artefatos)
                if artefatos:
                    log.info("removi %d frase(s) de credito de legenda inventada", artefatos)

            texto, quantas_correcoes = transcribe.aplicar_correcoes(texto, self.cfg.correcoes)
            if quantas_correcoes:
                # privacidade: registra SO a quantidade — as regras podem ter nome de cliente
                log.info("apliquei %d correcao(oes) de vocabulario", quantas_correcoes)

            if self._cancelar.is_set() or not texto:
                log.info("nada transcrito (vazio ou cancelado)")
                self.bandeja.estado("pronto", "nada reconhecido")
                return

            # privacidade: o log NAO guarda o que voce ditou, so o tamanho.
            # Quem quiser o texto liga o "historico dos ditados" nas configuracoes.
            log.info("transcrito: %d caracteres", len(texto))
            modo = self.cfg.paste_mode
            try:
                resultado = inject.injetar(texto, modo, self._cancelar)
            except Exception:
                log.exception("falha ao colar")
                aviso = ("Não consegui colar o texto (o programa em foco pode estar como "
                         "administrador). O texto ficou na área de transferência.")
                self.bandeja.estado("erro", "falha ao colar")
                self.bandeja.notificar(aviso)
                return

            if self.cfg.save_history:
                history.registrar(texto, modo)
            self.bandeja.estado("pronto", resultado)
        finally:
            with self._trava:
                self._estado = IDLE
            threading.Timer(2.5, lambda: self.bandeja.estado("pronto")).start()

    def _registrar_uso(self, coletor: metricas.Coletor, duracao: float, resultado: str) -> None:
        """Grava o uso do ditado (so numeros) para a aba de estatisticas.

        Nunca atrapalha o ditado: se a gravacao falhar, o texto ja foi colado do
        mesmo jeito — `metricas.registrar` engole o erro e so avisa no log.
        """
        if not self.cfg.salvar_metricas:
            return
        metricas.registrar(coletor, duracao, resultado, self.cfg.model)

    # ── acoes do menu ────────────────────────────────────────────────────
    def abrir_config(self) -> None:
        caminho = paths.arquivo_config()
        if not caminho.exists():
            self.cfg.salvar()
        os.startfile(caminho)
        log.info("abrindo config: %s", caminho)

    def abrir_guia(self) -> None:
        """Abre o guia legivel com todos os parametros e o valor atual de cada um."""
        try:
            config_doc.escrever(self.cfg)
        except Exception as e:
            log.warning("nao consegui gerar o guia: %s", e)
        caminho = paths.arquivo_explicado()
        os.startfile(caminho)
        log.info("abrindo guia das configuracoes: %s", caminho)

    def recarregar_config(self) -> None:
        novo = cfg_mod.Config.carregar()
        mudou_tecla = novo.hotkey != self.cfg.hotkey
        self.cfg = novo
        if mudou_tecla:
            self.atalhos.trocar_hotkey(novo.hotkey)
        self.gravador.definir_bipe(novo.beep_freq_hz, novo.beep_ms, novo.beep_volume)
        self.gravador.definir_aquecimento(novo.warm_seconds)
        self.gravador.definir_dispositivo(audio.resolver_dispositivo(novo.input_device))
        try:
            config_doc.escrever(novo)
        except Exception as e:
            log.debug("nao consegui atualizar o guia: %s", e)
        self.bandeja.estado("pronto", "config recarregada")
        log.info("config recarregada (tecla=%s, modo=%s, bipe=%.2f, mic quente=%ss)",
                 novo.hotkey, novo.paste_mode, novo.beep_volume, novo.warm_seconds)

    def testar_chave(self) -> None:
        ok, msg = transcribe.testar_chave(self.chave)
        log.info("teste de chave: %s", msg)
        self.bandeja.estado("pronto" if ok else "erro", msg)

    def testar_bipe(self) -> None:
        audio.beep(self.cfg.beep_freq_hz, self.cfg.beep_ms, self.cfg.beep_volume)
        log.info("bipe de teste: %d Hz, %d ms, volume %.2f",
                 self.cfg.beep_freq_hz, self.cfg.beep_ms, self.cfg.beep_volume)
        self.bandeja.estado("pronto", f"bipe a {int(self.cfg.beep_volume * 100)}% do volume")

    def alternar_autostart(self) -> None:
        novo = not self.cfg.start_with_windows
        try:
            autostart.definir(novo)
        except Exception:
            log.exception("falha ao configurar autostart")
            self.bandeja.estado("erro", "falha no autostart")
            return
        self.cfg = self.cfg.com(start_with_windows=novo)
        self.cfg.salvar()
        self.bandeja.estado("pronto", "inicia com o Windows" if novo else "não inicia com o Windows")

    def alternar_historico(self) -> None:
        novo = not self.cfg.save_history
        self.cfg = self.cfg.com(save_history=novo)
        self.cfg.salvar()
        log.info("historico %s", "ligado" if novo else "desligado")
        self.bandeja.estado("pronto", "histórico ligado" if novo else "histórico desligado")

    def abrir_pasta(self) -> None:
        os.startfile(paths.pasta_dados())

    def abrir_log(self) -> None:
        caminho = paths.arquivo_log()
        if caminho.exists():
            subprocess.Popen(["notepad.exe", str(caminho)])

    # ── ciclo de vida ────────────────────────────────────────────────────
    def rodar(self) -> int:
        self.bandeja.iniciar()
        self.gravador.abrir()
        # mantem a chave Run do Windows coerente com a config (fonte da verdade)
        try:
            if self.cfg.start_with_windows != autostart.esta_ativo():
                autostart.definir(self.cfg.start_with_windows)
                log.info("autostart sincronizado com a config: %s", self.cfg.start_with_windows)
        except Exception:
            log.exception("nao consegui sincronizar o autostart")
        # guia legivel com todos os parametros (sempre atualizado)
        try:
            config_doc.escrever(self.cfg)
        except Exception as e:
            log.debug("nao consegui gerar o guia das configuracoes: %s", e)
        self.atalhos.registrar(
            self.cfg.hotkey, self.ao_pressionar, self.ao_soltar, self.cancelar_gravacao
        )
        self.bandeja.estado("pronto")
        log.info("STT Dictation pronto | tecla=%s | modo=%s | modelo=%s | bipe=%d Hz vol %.2f | mic quente=%ss",
                 self.cfg.hotkey, self.cfg.paste_mode, self.cfg.model,
                 self.cfg.beep_freq_hz, self.cfg.beep_volume, self.cfg.warm_seconds)
        self._iniciar_interface()
        if self._abrir_no_inicio:
            self._abrir_janela()
        elif self._abrir_assistente_no_inicio:
            self._abrir_assistente()
        try:
            self._root.mainloop() if self._root is not None else self._esperar_sem_interface()
        except KeyboardInterrupt:
            log.info("interrompido pelo teclado")
        finally:
            self.encerrar()
        return 0

    def _esperar_sem_interface(self) -> None:
        while not self._saindo.is_set():
            time.sleep(0.3)

    # ── interface grafica (tkinter so na thread principal) ───────────────
    def _iniciar_interface(self) -> None:
        if JanelaConfig is None:
            log.error("interface grafica indisponivel, seguindo so com a bandeja: %s", _ERRO_UI)
            return
        self._root = tk.Tk()
        self._root.withdraw()
        self._root.title("STT Dictation")
        # com pythonw o stderr some: erro dentro de um callback precisa ir para o log
        self._root.report_callback_exception = self._erro_na_interface
        self._root.after(150, self._ler_pedidos)
        log.info("interface pronta (janela escondida)")

    def _erro_na_interface(self, tipo, valor, tb) -> None:
        log.error("erro dentro da interface: %s: %s", tipo.__name__, valor,
                  exc_info=(tipo, valor, tb))

    def _ler_pedidos(self) -> None:
        """Le os pedidos que a bandeja (outra thread) deixou na fila."""
        try:
            while True:
                pedido = self._pedidos.get_nowait()
                if pedido == "config":
                    self._abrir_janela()
                elif pedido == "assistente":
                    self._abrir_assistente()
                elif pedido == "sair":
                    self.encerrar()
                    return
        except queue.Empty:
            pass
        if not self._saindo.is_set() and self._root is not None:
            self._root.after(150, self._ler_pedidos)

    def _abrir_janela(self) -> None:
        """So pode ser chamado na thread principal do Tk."""
        if self._root is None:
            return
        if self._janela is not None and self._janela.winfo_exists():
            self._janela.deiconify()
            self._janela.lift()
            self._janela.focus_force()
            return
        try:
            self._janela = JanelaConfig(self._root, self)
            log.info("janela de configuracoes aberta")
        except Exception:
            log.exception("falha abrindo as configuracoes")

    def abrir_janela(self) -> None:
        """Chamado pela bandeja (outra thread) — enfileira para a principal."""
        self._pedidos.put("config")

    def _abrir_assistente(self) -> None:
        """Assistente de primeira execucao (thread principal do Tk)."""
        if self._root is None or Assistente is None:
            log.error("assistente indisponivel: %s", _ERRO_UI)
            return
        if self._assistente is not None and self._assistente.winfo_exists():
            self._assistente.lift()
            return
        try:
            self._assistente = Assistente(self._root, self, ao_terminar=self._encerrar_assistente)
            log.info("assistente de primeira execucao aberto")
        except Exception:
            log.exception("falha abrindo o assistente")

    def abrir_assistente(self) -> None:
        """Pedido vindo da bandeja."""
        self._pedidos.put("assistente")

    def _encerrar_assistente(self) -> None:
        """Fecha o assistente aplicando o que foi escolhido."""
        if self._assistente is None:
            return
        try:
            self._assistente.aplicar()
        except Exception:
            log.exception("nao consegui aplicar as escolhas do assistente")
        self.chave = secrets_store.ler_chave() or self.chave
        self._assistente = None

    def pedir_saida(self) -> None:
        self._pedidos.put("sair")

    # ── acoes usadas pela janela ─────────────────────────────────────────
    def suspender_atalhos(self) -> None:
        self.atalhos.pausar()

    def retomar_atalhos(self) -> None:
        self.atalhos.retomar()

    def aplicar_config(self, novo: cfg_mod.Config) -> None:
        """Salva e aplica na hora tudo que a janela mudou."""
        novo.salvar()
        self.cfg = novo
        self.atalhos.trocar_hotkey(novo.hotkey)
        self.gravador.definir_bipe(novo.beep_freq_hz, novo.beep_ms, novo.beep_volume)
        self.gravador.definir_aquecimento(novo.warm_seconds)
        self.gravador.definir_dispositivo(audio.resolver_dispositivo(novo.input_device))
        try:
            autostart.definir(novo.start_with_windows)
        except Exception:
            log.exception("nao consegui ajustar o autostart")
        try:
            config_doc.escrever(novo)
        except Exception as e:
            log.debug("nao consegui atualizar o guia: %s", e)
        self.bandeja.estado("pronto", "configurações salvas")
        log.info("config aplicada pela interface (tecla=%s, modo=%s, bipe=%.2f, mic quente=%ss)",
                 novo.hotkey, novo.paste_mode, novo.beep_volume, novo.warm_seconds)

    def encerrar(self) -> None:
        if self._saindo.is_set():
            return
        self._saindo.set()
        log.info("encerrando...")
        try:
            self.atalhos.parar()
        finally:
            self.gravador.fechar()
            self.bandeja.parar()
            if self._root is not None:
                try:
                    self._root.quit()
                except Exception as exc:
                    log.debug("detalhe ignorado de proposito: %s", exc)


def diagnostico() -> int:
    """Checa o ambiente e escreve um relatorio. Nao abre janela nem registra teclas."""
    import importlib

    from . import __version__

    linhas = [
        f"STT Dictation {__version__}",
        f"Python {sys.version.split()[0]}",
        f"Executavel: {sys.executable}",
        f"Empacotado (exe): {bool(getattr(sys, 'frozen', False))}",
        f"Pasta de dados: {paths.pasta_dados()}",
        "",
        "Bibliotecas:",
    ]
    ok = True
    for nome in ("tkinter", "sounddevice", "numpy", "keyboard", "pyperclip", "pystray", "PIL", "groq"):
        try:
            mod = importlib.import_module(nome)
            versao = getattr(mod, "__version__", "")
            linhas.append(f"  OK    {nome} {versao}".rstrip())
        except Exception as e:
            linhas.append(f"  FALHA {nome}: {type(e).__name__}: {e}")
            ok = False

    try:
        import tkinter as tk
        raiz = tk.Tk()
        raiz.withdraw()
        linhas.append(f"  OK    janela do Tk {tk.TkVersion} (interface grafica funciona)")
        raiz.destroy()
    except Exception as e:
        linhas.append(f"  FALHA janela do Tk: {type(e).__name__}: {e}")
        ok = False

    linhas.append("")
    linhas.append("Audio:")
    try:
        dispositivos = audio.listar_dispositivos()
        padrao = audio.resolver_dispositivo(None)
        linhas.append(f"  OK    {len(dispositivos)} microfones encontrados")
        for d in dispositivos[:8]:
            linhas.append(f"        #{d.indice} {d.rotulo()}")
        linhas.append(f"        resolvido para o app: {'padrao do Windows' if padrao is None else padrao}")
    except Exception as e:
        linhas.append(f"  FALHA listando microfones: {type(e).__name__}: {e}")
        ok = False

    linhas += [
        "",
        "Chave e sistema:",
        f"  chave da Groq: {secrets_store.mascarar(secrets_store.ler_chave())}",
        f"  chave veio do ambiente: {bool(os.getenv('GROQ_API_KEY', '').strip())}",
        f"  inicia com o Windows: {autostart.esta_ativo()}",
        f"  configuracao: {paths.arquivo_config()} ({'existe' if paths.arquivo_config().exists() else 'padroes'})",
        f"  outra copia rodando: {single_instance.ja_esta_rodando()}",
    ]

    relatorio = "\n".join(linhas)
    print(relatorio)
    try:
        destino = paths.pasta_dados() / "diagnostico.txt"
        destino.write_text(relatorio + "\n", encoding="utf-8")
        print(f"\nrelatorio salvo em {destino}")
    except Exception as e:
        print(f"nao consegui salvar o relatorio: {e}")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="stt-dictation", description="Ditado por voz (Groq/Whisper)")
    ap.add_argument("--console", action="store_true", help="também mostra o log no terminal")
    ap.add_argument("--config", action="store_true", help="abre as configurações ao iniciar")
    ap.add_argument("--assistente", action="store_true",
                    help="abre o assistente de primeira execução ao iniciar")
    ap.add_argument("--diagnostico", action="store_true",
                    help="checa bibliotecas, microfones e chave, e sai (não registra teclas)")
    args = ap.parse_args(argv)

    from . import __version__
    logging_setup.configurar(com_console=args.console)

    # Tem que vir ANTES de qualquer janela. Sem isso, em tela de alta resolucao o
    # Windows estica a interface e tudo fica borrado.
    from .ui import estilo
    log.info("consciencia de DPI: %s", estilo.definir_consciencia_dpi())

    if args.diagnostico:
        return diagnostico()
    log.info("=== STT Dictation %s ===", __version__)

    if single_instance.ja_esta_rodando():
        print("O STT Dictation já está rodando — veja o ícone na bandeja do sistema.")
        return 0

    if migrar_chave_antiga():
        print("Sua chave da versão anterior foi importada para o Cofre do Windows.")

    cfg = cfg_mod.Config.carregar()
    chave = secrets_store.ler_chave()
    if not chave:
        log.warning("nenhuma chave configurada — abrindo o assistente de primeira execução")
        print("Sem chave configurada: abrindo o assistente.")
        return App(cfg, "", assistente=True).rodar()

    ok, msg = transcribe.testar_chave(chave)
    log.info("chave: %s", msg)
    if not ok:
        log.warning("chave recusada: %s", msg)
        print(f"Atenção: {msg}")

    return App(cfg, chave, abrir_no_inicio=args.config, assistente=args.assistente).rodar()


if __name__ == "__main__":
    raise SystemExit(main())
