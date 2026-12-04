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


# ── cadeia de microfones (quando o escolhido nao esta disponivel) ────────
# Caso real: headset Bluetooth desligado. O Windows tira o aparelho da lista, mas
# a config continua apontando para ele (ou o padrao do sistema era ele) — e o app
# parava no "nao consegui abrir o microfone" em vez de usar o microfone do notebook.
PALAVRAS_FANTASMA = (
    "mapeador de som", "sound mapper", "driver de captura de som primário",
    "primary sound capture", "mixagem estéreo", "stereo mix", "what u hear",
    "loopback", "alto-falante", "speaker", "monitor of",
)
PALAVRAS_INTERNO = (
    "microfone", "microphone", "grupo de microfones", "microphone array",
    "realtek", "intel", "smart sound", "internal",
)


def _ignorado(nome: str) -> bool:
    """True para entrada que nao serve como microfone de ditado (mapeador, loopback)."""
    n = nome.lower()
    return any(p in n for p in PALAVRAS_FANTASMA)


def _nota_interno(nome: str) -> int:
    """0 = parece microfone interno, 1 = outros, 2 = mapeador/loopback. Menor e' melhor."""
    if _ignorado(nome):
        return 2
    n = nome.lower()
    return 0 if any(p in n for p in PALAVRAS_INTERNO) else 1


def _existe_entrada(indice: int | None) -> bool:
    """True se o indice ainda e' um aparelho de entrada de verdade AGORA."""
    if indice is None or not isinstance(indice, int) or indice < 0:
        return False
    try:
        return int(sd.query_devices(indice).get("max_input_channels", 0)) > 0
    except Exception:
        return False


def cadeia_de_dispositivos(escolha: str | None = None) -> list[int]:
    """Ordem de tentativa quando o microfone preferido nao abre.

    1. o que a config pediu (se ainda existir)
    2. o padrao do Windows, validado contra a lista viva
    3. microfones internos (o do notebook), MME primeiro
    4. qualquer outra entrada valida
    """
    cadeia: list[int] = []

    escolhido = resolver_dispositivo(escolha)
    if _existe_entrada(escolhido):
        cadeia.append(int(escolhido))

    padrao = microfone_padrao()
    if _existe_entrada(padrao) and not _ignorado(_nome_dispositivo(padrao)):
        cadeia.append(int(padrao))

    vivos = [d for d in listar_dispositivos() if not _ignorado(d.nome)]
    vivos.sort(key=lambda d: (_nota_interno(d.nome), d.api_indice != 0, d.indice))
    cadeia += [d.indice for d in vivos]

    vistos: set[int] = set()
    unicos: list[int] = []
    for i in cadeia:
        if i not in vistos:
            vistos.add(i)
            unicos.append(i)
    return unicos


def _nome_dispositivo(indice: int | None) -> str:
    if indice is None:
        return ""
    try:
        return str(sd.query_devices(indice)["name"])
    except Exception:
        return ""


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

    O sounddevice guarda o padrao numa cache montada no momento do import. Essa cache
    continua com o numero antigo quando o Windows troca de aparelho (headset Bluetooth
    desligado) — e como a lista RENUMERA quando um aparelho sai, o numero antigo pode
    passar a apontar para OUTRO microfone. Validar so o indice nao pega isso (foi o que
    aconteceu no teste de 22/10: o indice 1 do headset virou o microfone do notebook).
    Por isso a consulta ao vivo vem primeiro, e a cache so serve de reserva.
    """
    try:
        atual = int(sd.default._default_device[0])
    except Exception as e:
        log.warning("nao consegui consultar o microfone padrao no PortAudio: %s", e)
        atual = -1

    if atual >= 0 and _existe_entrada(atual):
        try:
            cache = sd.default.device
            if not (isinstance(cache, (list, tuple)) and int(cache[0]) == atual):
                # alinha a cache (outros caminhos do app leem sd.default)
                sd.default.device = [atual, int(sd.default._default_device[1])]
                log.info("cache do microfone padrao estava em %r; alinhada para %s",
                         cache, atual)
        except Exception as e:
            log.debug("nao consegui alinhar a cache do microfone padrao: %s", e)
        return atual

    # sem resposta ao vivo: aceita a cache, mas so se ela apontar para entrada valida
    try:
        padrao = sd.default.device[0]
    except Exception as e:
        log.warning("nao consegui ler o microfone padrao: %s", e)
        return None
    if _existe_entrada(padrao):
        log.info("padrao ao vivo indisponivel (%s); usando a cache (%s)", atual, padrao)
        return int(padrao)
    log.warning("nenhum microfone padrao valido (ao vivo=%s, cache=%r)", atual, padrao)
    return None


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
        # True quando o microfone preferido nao abriu e o app caiu no reserva
        self._usou_fallback = False
        # pedido de troca de microfone que chegou no meio de um ditado
        self._troca_pendente = False
        self._dispositivo_em_uso: int | None = None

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
    def _candidatos(self) -> list[int]:
        """Ordem de tentativa: o preferido primeiro, depois a cadeia de reserva."""
        cadeia: list[int] = []
        if _existe_entrada(self.dispositivo):
            cadeia.append(int(self.dispositivo))
        for i in cadeia_de_dispositivos(None):
            if i not in cadeia:
                cadeia.append(i)
        return cadeia

    def _preferido(self) -> int | None:
        """Qual aparelho o app *queria* usar (para saber se caiu no reserva)."""
        if _existe_entrada(self.dispositivo):
            return int(self.dispositivo)
        return microfone_padrao()

    def _abrir_stream(self) -> bool:
        preferido = self._preferido()
        candidatos = self._candidatos()
        recarregado = False
        posicao = 0
        while posicao < len(candidatos):
            dispositivo = candidatos[posicao]
            try:
                self._stream = sd.InputStream(
                    samplerate=self.sr, channels=1, dtype="float32",
                    blocksize=self._bloco, device=dispositivo,
                )
                self._stream.start()
                self._erro = None
                self._dispositivo_em_uso = dispositivo
                self._usou_fallback = dispositivo != preferido
                if self._usou_fallback:
                    log.warning(
                        "microfone preferido indisponivel (%s); usando '%s' (dispositivo=%s)",
                        preferido, _nome_dispositivo(dispositivo), dispositivo,
                    )
                else:
                    log.info("microfone aberto: '%s' (dispositivo=%s)",
                             _nome_dispositivo(dispositivo), dispositivo)
                return True
            except Exception as e:
                self._erro = str(e)
                self._stream = None
                log.info("nao abriu o microfone %s (%s)", dispositivo, e)
                if not recarregado:
                    # pode ser lista velha do PortAudio: o aparelho pode ter aparecido agora
                    log.info("recarregando a lista de dispositivos de audio e reavaliando")
                    recarregar_dispositivos()
                    recarregado = True
                    candidatos = self._candidatos()
                    posicao = 0
                    continue
                posicao += 1
        log.error("nenhum microfone abriu (ultimo erro: %s)", self._erro)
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

    def definir_dispositivo(self, dispositivo: int | None) -> None:
        """Troca o microfone sem reiniciar o app (a proxima gravacao ja usa o novo).

        Antes o dispositivo era resolvido uma unica vez no __init__: salvar outro
        microfone na janela nao mudava nada ate fechar e abrir o app.
        """
        with self._lock:
            if dispositivo == self.dispositivo:
                return
            self.dispositivo = dispositivo
            gravando = self._gravando
            if gravando:
                # nao corta o ditado em andamento: a troca vale do proximo em diante
                self._troca_pendente = True
                log.info("microfone sera trocado depois deste ditado (dispositivo=%s)", dispositivo)
                return
        self._quer_stream = False
        self._fechar_stream()
        log.info("microfone trocado para dispositivo=%s", dispositivo)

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
            trocar = self._troca_pendente
            self._troca_pendente = False
        if trocar:
            # microfone pedido durante a fala: fecha agora, ainda com o audio ja capturado
            self._quer_stream = False
            self._fechar_stream()
        if not buf:
            return np.zeros(0, dtype=np.float32)
        return np.concatenate(buf).astype(np.float32)

    def gravando(self) -> bool:
        with self._lock:
            return self._gravando

    def erro(self) -> str | None:
        return self._erro

    def usou_fallback(self) -> bool:
        """True quando o microfone preferido nao abriu e o app caiu no reserva."""
        return self._usou_fallback

    def dispositivo_em_uso(self) -> int | None:
        """Indice do microfone que esta realmente captando (None = nenhum aberto)."""
        return self._dispositivo_em_uso
