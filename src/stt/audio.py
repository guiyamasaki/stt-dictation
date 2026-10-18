"""Captura de audio: microfones, stream "quente" com pre-roll e bipe de aviso.

Por que o stream fica quente: em headset Bluetooth, abrir o microfone obriga o
fone a sair do modo de alta qualidade (A2DP) e entrar no modo de voz (HFP), o que
leva de 0,3 a 0,8 s. Se a gente abrisse o mic so no instante da tecla, as primeiras
palavras se perderiam. Mantendo o stream aberto por alguns segundos depois de cada
ditado, a segunda frase ja sai instantanea.
"""
from __future__ import annotations

import collections
import io
import logging
import threading
import time
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import sounddevice as sd

log = logging.getLogger(__name__)

SR = 16000            # taxa que o Whisper quer
BLOCO_MS = 50         # tamanho do bloco lido do microfone


@dataclass
class Dispositivo:
    indice: int
    nome: str
    api: str
    api_indice: int
    sr_padrao: int
    padrao: bool

    def rotulo(self) -> str:
        return f"{self.nome}  [{self.api}]" + ("  (padrão do Windows)" if self.padrao else "")


def listar_dispositivos() -> list[Dispositivo]:
    """Todos os microfones que o Windows expoe."""
    # microfone_padrao() consulta ao vivo e conserta a cache se ela tiver congelado
    padrao = microfone_padrao()
    saida: list[Dispositivo] = []
    for i, d in enumerate(sd.query_devices()):
        if d.get("max_input_channels", 0) <= 0:
            continue
        api_indice = int(d.get("hostapi", 0))
        try:
            api = sd.query_hostapis(api_indice)["name"]
        except Exception:
            api = "?"
        saida.append(Dispositivo(
            indice=i, nome=str(d["name"]), api=str(api), api_indice=api_indice,
            sr_padrao=int(d.get("default_samplerate", 44100)), padrao=(i == padrao),
        ))
    return saida


def resolver_dispositivo(escolha: str | None) -> int | None:
    """Converte o nome salvo na config no indice do sounddevice (None = padrao)."""
    if not escolha or not escolha.strip():
        return None
    alvo = escolha.strip().lower()
    candidatos = [d for d in listar_dispositivos() if alvo in d.nome.lower()]
    if not candidatos:
        log.warning("microfone '%s' nao encontrado, usando o padrao", escolha)
        return None
    # prefere o MME (mais compativel), depois o padrao do Windows, depois o primeiro
    candidatos.sort(key=lambda d: (d.api_indice != 0, not d.padrao, d.indice))
    return candidatos[0].indice


def medir_pico(dispositivo: int | str | None = None, segundos: float = 3.0) -> float:
    """Grava um trecho curto e devolve o pico (0.0 a 1.0).

    Serve para o teste de microfone da janela: o usuario ve se o microfone escolhido
    esta realmente captando som, em vez de descobrir so quando ditar.
    """
    # A config guarda o microfone pelo NOME (ou string vazia = "padrao do Windows").
    # Passar string vazia adiante faz o sounddevice procurar por nome e explodir com
    # "Multiple input devices found for ''" — entao resolve para indice aqui.
    if isinstance(dispositivo, str):
        dispositivo = resolver_dispositivo(dispositivo)
    if dispositivo is None:
        padrao = sd.default.device[0]
        dispositivo = padrao if isinstance(padrao, int) and padrao >= 0 else None
    log.info("teste de microfone: dispositivo=%s (padrao do sistema=%s)",
             dispositivo, sd.default.device[0])
    blocos = max(1, int(segundos * SR))
    dados = sd.rec(blocos, samplerate=SR, channels=1, dtype="int16", device=dispositivo)
    sd.wait()
    if dados is None or dados.size == 0:
        return 0.0
    return float(np.abs(dados).max()) / 32768.0


def _tom_wav(frequencia: int = 700, ms: int = 80, volume: float = 0.15, sr: int = 44100) -> bytes:
    """Gera um bipe suave em memoria: senoide com ataque e decaimento.

    O `winsound.Beep` do sistema nao aceita volume e soa estridente. Aqui o
    volume e o timbre sao propriedades do proprio som gerado.
    """
    n = max(1, int(sr * ms / 1000))
    t = np.arange(n) / sr
    ataque = np.clip(t / 0.005, 0.0, 1.0)                  # 5 ms de subida (tira o "clique")
    decaimento = np.exp(-5.0 * t / max(0.001, ms / 1000.0))  # cai suave
    onda = np.sin(2 * np.pi * frequencia * t) * ataque * decaimento * max(0.0, volume)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(onda, -1.0, 1.0) * 32767).astype(np.int16).tobytes())
    return buf.getvalue()


def _arquivo_bipe(frequencia: int, ms: int, volume: float) -> Path:
    """Grava o bipe uma vez em disco (o PlaySound assincrono exige arquivo)."""
    from . import paths
    caminho = paths.pasta_dados() / f"bipe-{frequencia}-{ms}-{int(volume * 100)}.wav"
    if not caminho.exists():
        caminho.write_bytes(_tom_wav(frequencia, ms, volume))
    return caminho


def beep(frequencia: int = 700, ms: int = 80, volume: float = 0.15) -> None:
    """Bipe curto de aviso ("pode falar"). Nao bloqueia o app. volume=0 = mudo."""
    if volume <= 0:
        return

    def _tocar():
        try:
            import winsound
            caminho = _arquivo_bipe(int(frequencia), int(ms), float(volume))
            winsound.PlaySound(
                str(caminho),
                winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
            )
        except Exception as e:  # sem placa de som, sem beep — vida que segue
            log.debug("beep falhou: %s", e)

    threading.Thread(target=_tocar, daemon=True).start()


# Abaixo disso o microfone nao esta entregando audio de verdade (mudo, headset com o mic
# desligado, perfil Bluetooth fora). Nao se confunde com "ninguem falou": o silencio de uma
# sala com microfone bom mede ~0.0002, e um microfone morto mede zero digital (~0.00003).
SILENCIO_DIGITAL = 0.0001


def microfone_esta_mudo(pico: float) -> bool:
    """True quando o nivel indica microfone mudo/desligado, e nao apenas falta de fala."""
    return pico < SILENCIO_DIGITAL


def microfone_padrao() -> int | None:
    """Indice do microfone padrao do sistema, consultado AO VIVO.

    O sounddevice guarda o padrao numa cache montada no momento do import. Quando o app
    sobe antes do audio do Windows terminar de subir (caso classico: boot com headset
    Bluetooth), essa cache fica com -1 — e -1 quer dizer "nenhum dispositivo" para o
    PortAudio. A partir dali falha TUDO que usa o padrao: abrir o stream, o teste de
    microfone e ate a consulta da lista. Aqui a gente le o valor vivo e conserta a cache.
    """
    try:
        padrao = sd.default.device[0]
    except Exception as e:
        log.warning("nao consegui ler o microfone padrao: %s", e)
        return None
    if isinstance(padrao, int) and padrao >= 0:
        return padrao

    # cache invalida (-1 ou None): pergunta direto ao PortAudio, que responde na hora
    try:
        atual = int(sd.default._default_device[0])
    except Exception as e:
        log.warning("nao consegui consultar o microfone padrao no PortAudio: %s", e)
        return None
    if atual < 0:
        return None
    try:
        # conserta entrada e saida de uma vez (as duas podem ter congelado em -1)
        sd.default.device = [atual, int(sd.default._default_device[1])]
        log.info("cache do microfone padrao estava invalida (%r); corrigida para %s",
                 padrao, atual)
    except Exception as e:
        log.warning("nao consegui corrigir a cache do microfone padrao: %s", e)
    return atual


def recarregar_dispositivos() -> None:
    """Faz o PortAudio reenumerar os dispositivos de audio.

    Necessario quando o aparelho aparece DEPOIS do app subir (headset Bluetooth conectado
    depois do boot): o PortAudio monta a lista uma vez e nao percebe sozinho. So pode ser
    chamado quando nao existe stream aberto.
    """
    try:
        sd._terminate()
        sd._initialize()
        log.info("lista de dispositivos de audio recarregada")
    except Exception as e:
        log.warning("nao consegui recarregar a lista de dispositivos de audio: %s", e)


class Gravador:
    """Dono unico do stream de entrada.

    Uma thread fica lendo o microfone e enchendo um buffer circular (pre-roll).
    Quando `iniciar()` e chamado, tudo que ja estava no buffer entra junto — assim
    nao se perde o comeco da fala.
    """

    def __init__(
        self,
        dispositivo: int | None = None,
        sr: int = SR,
        pre_roll_ms: int = 700,
        warm_seconds: int = 25,
        max_seconds: int = 120,
    ) -> None:
        self.sr = sr
        self.dispositivo = dispositivo
        self.warm_seconds = warm_seconds
        self.max_seconds = max_seconds
        self._bloco = max(1, int(sr * BLOCO_MS / 1000))
        self._pre_max = max(1, int(pre_roll_ms / BLOCO_MS))

        self._lock = threading.RLock()
        self._pre: collections.deque = collections.deque(maxlen=self._pre_max)
        self._buf: list[np.ndarray] = []
        self._gravando = False
        self._beepado = False
        self._quer_stream = False
        self._ultima_gravacao = 0.0
        self._fim = threading.Event()
        self._thread: threading.Thread | None = None
        self._stream: sd.InputStream | None = None
        self._erro: str | None = None
        self._beep_params: tuple[int, int, float] = (700, 80, 0.15)
        # True depois que o mic entregou audio real pelo menos uma vez
        self.ja_captou = threading.Event()

    # ── ciclo de vida ────────────────────────────────────────────────────
    def abrir(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._fim.clear()
        self._thread = threading.Thread(target=self._loop, name="audio", daemon=True)
        self._thread.start()
        log.info("gravador iniciado (device=%s, sr=%s, pre-roll=%sms)",
                 self.dispositivo, self.sr, self._pre_max * BLOCO_MS)

    def fechar(self) -> None:
        self._fim.set()
        self._quer_stream = False
        if self._thread:
            self._thread.join(timeout=3)
        self._fechar_stream()
        log.info("gravador encerrado")

    # ── stream ───────────────────────────────────────────────────────────
    def _abrir_stream(self) -> bool:
        for tentativa in (1, 2):
            dispositivo = self.dispositivo
            if dispositivo is None:
                # resolve SEMPRE na hora: "padrao do Windows" pode mudar (headset conectado
                # depois do boot, ou outro aparelho escolhido no Windows)
                dispositivo = microfone_padrao()
            try:
                self._stream = sd.InputStream(
                    samplerate=self.sr, channels=1, dtype="float32",
                    blocksize=self._bloco, device=dispositivo,
                )
                self._stream.start()
                self._erro = None
                log.info("microfone aberto (dispositivo=%s)",
                         dispositivo if dispositivo is not None else "padrao do sistema")
                return True
            except Exception as e:
                self._erro = str(e)
                self._stream = None
                if tentativa == 1:
                    # pode ser lista velha do PortAudio: o aparelho pode ter aparecido agora
                    log.info("nao abriu o microfone (%s); recarregando a lista e tentando de novo", e)
                    recarregar_dispositivos()
                    continue
                log.exception("nao consegui abrir o microfone")
                return False
        return False

    def _fechar_stream(self) -> None:
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
                log.info("microfone liberado")
            except Exception as e:
                log.debug("erro ao fechar stream: %s", e)
            self._stream = None

    def _loop(self) -> None:
        while not self._fim.is_set():
            if self._stream is None:
                if not self._quer_stream:
                    time.sleep(0.05)
                    continue
                if not self._abrir_stream():
                    self._quer_stream = False
                    time.sleep(1.0)
                    continue

            try:
                dados, _ = self._stream.read(self._bloco)
            except Exception as e:
                log.exception("erro lendo o microfone")
                self._erro = str(e)
                self._fechar_stream()
                time.sleep(0.2)
                continue

            agora = time.monotonic()
            bloco = np.asarray(dados, dtype=np.float32).reshape(-1)
            if float(np.abs(bloco).max()) > 0.0:
                self.ja_captou.set()

            avisar = False
            excesso = False
            with self._lock:
                self._pre.append((agora, bloco.copy()))
                if self._gravando:
                    self._buf.append(bloco.copy())
                    self._ultima_gravacao = agora
                    if not self._beepado:
                        # primeiro audio real chegando: e agora que da pra falar
                        self._beepado = True
                        avisar = True
                    excesso = len(self._buf) * BLOCO_MS / 1000 > self.max_seconds

            if avisar and self._usar_beep:
                beep(*self._beep_params)
            if excesso:
                log.warning("gravacao passou de %ss, cortando", self.max_seconds)
                with self._lock:
                    self._gravando = False

            # esquenta o mic por um tempo depois do uso e depois libera de verdade
            if (not self._gravando and self._quer_stream
                    and agora - self._ultima_gravacao > self.warm_seconds):
                log.info("esfriando o microfone (%ss parado)", self.warm_seconds)
                self._quer_stream = False
                self._fechar_stream()

        self._fechar_stream()

    # ── API usada pelo app ───────────────────────────────────────────────
    def definir_bipe(self, frequencia: int, ms: int, volume: float) -> None:
        """Ajusta o bipe sem reiniciar o app."""
        self._beep_params = (int(frequencia), int(ms), float(volume))

    def definir_aquecimento(self, segundos: int) -> None:
        """0 = solta o microfone assim que a tecla e solta (audio volta na hora)."""
        self.warm_seconds = max(0, int(segundos))

    def iniciar(self, usar_beep: bool = True) -> None:
        """Comeca a gravar (ja incluindo o pre-roll)."""
        with self._lock:
            self._usar_beep = usar_beep
            corte = time.monotonic() - (self._pre_max * BLOCO_MS / 1000)
            self._buf = [b for (t, b) in self._pre if t >= corte]
            self._gravando = True
            self._beepado = False
        self._quer_stream = True
        log.info("gravando (pre-roll: %d blocos)", len(self._buf))
        if self._stream is None and self._erro:
            log.error("gravando sem microfone: %s", self._erro)

    def parar(self) -> np.ndarray:
        """Para a gravacao e devolve o audio acumulado."""
        with self._lock:
            self._gravando = False
            self._ultima_gravacao = time.monotonic()
            buf, self._buf = self._buf, []
        if not buf:
            return np.zeros(0, dtype=np.float32)
        return np.concatenate(buf).astype(np.float32)

    def gravando(self) -> bool:
        with self._lock:
            return self._gravando

    def erro(self) -> str | None:
        return self._erro
