"""Detector de fala (VAD) simples, sem dependencia nova.

Por que existe
--------------
O Whisper **inventa texto** quando recebe trecho sem fala: "Legenda Adriana
Zanotto", "Legenda por Sonia Ruberti", "Obrigado.", "E ai". Sao creditos de
legenda que existem nos dados de treino dele (discussao openai/whisper#1606) e
aparecem justamente quando alguem dita por muito tempo e o fim da gravacao fica
em silencio.

Reproduzido em 22/10/2026 com audio sintetico (TTS pt-BR + silencio), no mesmo
modelo e parametros do app (whisper-large-v3-turbo, language=pt):

| Audio enviado                             | Resultado                                      |
|-------------------------------------------|------------------------------------------------|
| 12 s de silencio puro                     | "E ai"                                         |
| 41,6 s de fala + 10 s de silencio         | fala + "Legenda por Sonia Ruberti"             |
| 41,6 s de fala + 25 s de silencio         | fala + "Legenda Adriana Zanotto"               |
| 41,6 s de fala + 25 s de ruido de fundo   | fala + "E ai"                                  |
| 41,6 s de fala + 25 s de silencio, cortado pelo VAD | fala, limpa                          |

A guarda antiga (`pico < silence_threshold`) olha o pico do trecho INTEIRO: num
ditado longo com fala no comeco o pico continua alto, entao ela nunca barra o
caso real. A metadados do proprio modelo tambem nao ajuda: no segmento alucinado
o `no_speech_prob` veio **0** (medido nas reproducoes acima).

O que faz
---------
Mede RMS por quadro, estima o piso de ruido da propria gravacao, marca os
quadros com fala e devolve so o pedaco entre o primeiro e o ultimo (com folga).
Se nao houver fala, devolve vazio e o app nem chama a API.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np

log = logging.getLogger(__name__)

QUADRO_MS = 20          # granularidade da analise
FATOR_SOBRE_PISO = 3.0  # fala = RMS acima de 3x o piso de ruido...
PISO_MINIMO = 0.0008    # ...e acima deste piso absoluto (medido: silencio de sala boa ~0.0002)
FOLGA_MS = 200          # sobra de audio antes/depois da fala (nao corta ataque de palavra)
MIN_FALA_MS = 120       # menos que isso e' clique/estalo, nao fala


@dataclass
class Resultado:
    """O que o VAD achou: o audio aproveitavel e as contas que levaram ate ele."""

    audio: np.ndarray
    tem_fala: bool
    fala_s: float          # segundos de fala detectados
    piso: float            # piso de ruido estimado
    cortado_s: float       # segundos de silencio removidos das pontas

    def resumo(self) -> str:
        return (f"fala {self.fala_s:.2f}s, piso {self.piso:.5f}, "
                f"cortou {self.cortado_s:.2f}s" + ("" if self.tem_fala else " (SEM FALA)"))


def quadros_rms(pcm: np.ndarray, sr: int, quadro_ms: int = QUADRO_MS) -> np.ndarray:
    """RMS de cada quadro do audio (a base de tudo aqui)."""
    x = np.asarray(pcm, dtype=np.float32).reshape(-1)
    tamanho = max(1, int(sr * quadro_ms / 1000))
    n = len(x) // tamanho
    if n == 0:
        return np.zeros(0, dtype=np.float32)
    return np.sqrt((x[: n * tamanho].reshape(n, tamanho) ** 2).mean(axis=1))


def piso_de_ruido(rms: np.ndarray) -> float:
    """Piso de ruido da propria gravacao (o quintil mais baixo do sinal).

    Assim o detector se adapta: microfone silencioso tem piso ~0.00003, headset
    Bluetooth com chiado tem piso maior, e os dois funcionam sem ajuste manual.
    """
    if len(rms) == 0:
        return 0.0
    return float(np.percentile(rms, 20))


def analisar(
    pcm: np.ndarray,
    sr: int,
    folga_ms: int = FOLGA_MS,
    piso_minimo: float = PISO_MINIMO,
    fator: float = FATOR_SOBRE_PISO,
    min_fala_ms: int = MIN_FALA_MS,
) -> Resultado:
    """Corta o silencio das pontas e diz se sobrou fala."""
    x = np.asarray(pcm, dtype=np.float32).reshape(-1)
    if len(x) == 0:
        return Resultado(np.zeros(0, dtype=np.float32), False, 0.0, 0.0, 0.0)

    rms = quadros_rms(x, sr)
    piso = piso_de_ruido(rms)
    if len(rms) == 0:
        return Resultado(x, False, 0.0, piso, 0.0)

    limite = max(piso * fator, piso_minimo)
    com_fala = rms > limite
    # fala curta demais e' clique do microfone (o Whisper adora inventar em cima disso)
    if com_fala.sum() * QUADRO_MS < min_fala_ms:
        return Resultado(np.zeros(0, dtype=np.float32), False,
                         float(com_fala.sum() * QUADRO_MS / 1000.0), piso, len(x) / sr)

    indices = np.flatnonzero(com_fala)
    tamanho = max(1, int(sr * QUADRO_MS / 1000))
    folga = int(folga_ms / QUADRO_MS) + 1
    primeiro = max(0, int(indices[0]) - folga) * tamanho
    ultimo = min(len(rms), int(indices[-1]) + folga + 1) * tamanho
    recorte = x[primeiro:ultimo]

    fala_s = float(com_fala.sum() * QUADRO_MS / 1000.0)
    cortado_s = max(0.0, (len(x) - len(recorte)) / sr)
    return Resultado(recorte, True, fala_s, piso, cortado_s)
