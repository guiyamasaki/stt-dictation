"""Envio do audio para o Whisper da Groq, com retry e cancelamento."""
from __future__ import annotations

import io
import logging
import re
import threading
import wave

import numpy as np

from . import config as cfg_mod
from .audio import SR

log = logging.getLogger(__name__)

TENTATIVAS = 4


def para_wav(pcm: np.ndarray, sr: int = SR) -> io.BytesIO:
    """Empacota o audio float32 (-1..1) num WAV 16 bits mono em memoria."""
    pcm = np.asarray(pcm, dtype=np.float32).reshape(-1)
    pcm = np.clip(pcm, -1.0, 1.0)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((pcm * 32767.0).astype(np.int16).tobytes())
    buf.seek(0)
    return buf


def _cliente(chave: str):
    from groq import Groq
    return Groq(api_key=chave)


def _espera_sugerida(erro: Exception, tentativa: int) -> float:
    """Respeita Retry-After se vier; senao backoff exponencial."""
    resposta = getattr(erro, "response", None)
    if resposta is not None:
        try:
            valor = resposta.headers.get("retry-after")
            if valor:
                return max(1.0, min(30.0, float(valor)))
        except Exception as exc:
            log.debug("detalhe ignorado de proposito: %s", exc)
    return float(min(2 ** tentativa, 20))


def transcrever(
    pcm: np.ndarray,
    cfg: cfg_mod.Config,
    chave: str,
    cancelar: threading.Event | None = None,
    sr: int = SR,
) -> str:
    """Devolve o texto transcrito. Levanta a ultima excecao se todas falharem."""
    wav = para_wav(pcm, sr)
    client = _cliente(chave)
    parametros = {
        "file": ("audio.wav", wav),
        "model": cfg.model,
        "response_format": "text",
    }
    if cfg.language:
        parametros["language"] = cfg.language
    if cfg.context_prompt.strip():
        parametros["prompt"] = cfg.context_prompt.strip()

    ultimo_erro: Exception | None = None
    for tentativa in range(1, TENTATIVAS + 1):
        if cancelar is not None and cancelar.is_set():
            log.info("transcricao cancelada antes de enviar")
            return ""
        try:
            log.info("enviando %.1fs de audio (tentativa %d, modelo %s)",
                     len(pcm) / sr, tentativa, cfg.model)
            resultado = client.audio.transcriptions.create(**parametros)
            texto = resultado if isinstance(resultado, str) else str(getattr(resultado, "text", resultado))
            return texto.strip()
        except Exception as e:
            ultimo_erro = e
            status = getattr(e, "status_code", None)
            if status == 429:
                espera = _espera_sugerida(e, tentativa)
                log.warning("limite de requisicoes, aguardando %.1fs", espera)
                if cancelar is not None and cancelar.wait(espera):
                    return ""
                continue
            if status is not None and 400 <= status < 500:
                # chave errada, audio invalido, modelo inexistente: repetir nao ajuda
                log.exception("erro definitivo da API (%s)", status)
                raise
            if tentativa == TENTATIVAS:
                break
            espera = float(2 ** tentativa)
            log.warning("falha na tentativa %d (%s), repetindo em %.0fs", tentativa, e, espera)
            if cancelar is not None and cancelar.wait(espera):
                return ""
    if ultimo_erro is None:
        raise RuntimeError("transcricao falhou sem erro registrado")
    raise ultimo_erro


# ── creditos de legenda que o Whisper inventa no silencio ────────────────
# Nao e' bug do app: e' alucinacao conhecida do Whisper em trecho sem fala
# (discussao openai/whisper#1606). O VAD evita a causa; isto aqui e' a rede de
# seguranca para o que escapar. Casa o COMEÇO da frase, entao "Legenda Adriana
# Zanotto" e "Legenda por Sonia Ruberti" caem, mas uma frase sua que so mencione
# a palavra legenda no meio continua passando.
ARTEFATOS_PADRAO: tuple[str, ...] = (
    r"^(legenda|legendas|legendado|legendada|legendar)\b",
    r"^(subtitles?|subtitulado|subtitulos|sous-titres|subs)\b",
    r"amara\.org",
    r"fema\.gov",
    r"^(muito\s+)?obrigad[oa]\s+por\s+assistir",
    r"^(thanks?\s+for\s+watching|thank\s+you\s+for\s+watching)",
    r"^(se\s+)?inscreva(-?se)?\b",
    r"^(curta|deixe\s+o\s+like)\b.*(canal|v[ií]deo)",
    r"^(revis[ãa]o|tradu[çc][ãa]o)\s+(de\s+|e\s+)?legendas",
    r"^[aá]udio\s+transcrito\s+por",
)


def _sem_acento(texto: str) -> str:
    """Minusculas e sem acento, para comparar com os padroes sem depender de grafia."""
    import unicodedata

    sem = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in sem if not unicodedata.combining(c))


# Pontuacao que sobra no fim da frase — em escapes para nao depender de caractere
# ambiguo no arquivo (reticencias, travessao, aspas curvas).
PONTUACAO_FINAL = " \t.,!?:;-\u2026\u2013\u2014\"'()[]{}\u201c\u201d\u2018\u2019"


def limpar_artefatos(texto: str, extras: str = "") -> tuple[str, int]:
    """Tira frases que sao credito de legenda inventado pelo Whisper.

    Devolve o texto limpo e quantas frases sairam. Se sobrar vazio, o app trata
    como "nada reconhecido" em vez de colar a invencao.

    `extras` sao padroes a mais, um por linha (config do usuario); linhas vazias
    ou com # sao ignoradas.
    """
    if not texto or not texto.strip():
        return texto, 0

    padroes = list(ARTEFATOS_PADRAO)
    for linha in (extras or "").splitlines():
        linha = linha.strip()
        if linha and not linha.startswith("#"):
            padroes.append(linha)
    compilados = []
    for p in padroes:
        try:
            compilados.append(re.compile(p, re.IGNORECASE))
        except re.error as e:
            log.warning("padrao de artefato invalido (%s): %s", p, e)

    # quebra em frases: fim de frase ou linha nova
    pedacos = re.split(r"(?<=[.!?…:;])\s+|\n+", texto)
    mantidos: list[str] = []
    removidos = 0
    for pedaco in pedacos:
        limpo = pedaco.strip()
        if not limpo:
            continue
        alvo = _sem_acento(limpo).rstrip(PONTUACAO_FINAL)
        if any(c.search(alvo) for c in compilados):
            removidos += 1
            log.info("artefato de silencio removido (%d caracteres)", len(limpo))
            continue
        mantidos.append(limpo)
    return " ".join(mantidos).strip(), removidos


def aplicar_correcoes(texto: str, correcoes: str) -> tuple[str, int]:
    """Aplica as regras "errado = certo" escritas pelo usuario.

    Devolve o texto corrigido e quantas substituicoes aconteceram. Regras mais longas
    primeiro, para "de Giaji" vencer "Giaji". Casa palavra inteira (sem tocar em pedaco
    de outra palavra) e nao diferencia maiusculas. Linhas vazias ou com # sao ignoradas.
    """
    if not texto or not correcoes or not correcoes.strip():
        return texto, 0

    regras: list[tuple[str, str]] = []
    for linha in correcoes.splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        errado, _, certo = linha.partition("=")
        errado, certo = errado.strip(), certo.strip()
        if errado and certo:
            regras.append((errado, certo))
    if not regras:
        return texto, 0

    regras.sort(key=lambda par: len(par[0]), reverse=True)

    quantas = 0
    for errado, certo in regras:
        padrao = re.compile(r"(?<!\w)" + re.escape(errado) + r"(?!\w)", re.IGNORECASE)
        # funcao no lugar da string: o "certo" nao passa por interpretacao de escape
        texto, n = padrao.subn(lambda _m, _c=certo: _c, texto)
        quantas += n
    return texto, quantas


def explicar_erro(erro: Exception) -> str:
    """Traduz a falha para uma frase que o usuario entende."""
    status = getattr(erro, "status_code", None)
    if status in (401, 403):
        return "A chave da Groq foi recusada. Confira a chave nas configurações."
    if status == 429:
        return "A Groq recusou por excesso de pedidos. Tente de novo em alguns segundos."
    if status is not None and 400 <= status < 500:
        return f"A Groq recusou o pedido ({status})."
    # A falha de rede quase nunca esta na exception de cima: vem embrulhada
    # (ex.: APIConnectionError -> ConnectError). Entao percorre a cadeia.
    pistas: list[str] = []
    atual: BaseException | None = erro
    for _ in range(6):
        if atual is None:
            break
        pistas.append(type(atual).__name__)
        pistas.append(str(atual))
        atual = atual.__cause__ or atual.__context__
    texto = " ".join(pistas).lower()
    if any(p in texto for p in ("connection", "connect", "timeout", "timed out",
                                "unreachable", "network", "socket", "getaddrinfo",
                                "ssl", "temporary failure", "name resolution")):
        return "Parece que a internet caiu ou a Groq não respondeu."
    if status is not None:
        return f"A Groq respondeu com um erro ({status})."
    return f"Não consegui transcrever ({type(erro).__name__})."


def testar_chave(chave: str) -> tuple[bool, str]:
    """Usada pelo assistente e pelo botao 'Testar chave'."""
    if not chave or len(chave.strip()) < 20:
        return False, "A chave parece incompleta."
    try:
        modelos = [m.id for m in _cliente(chave.strip()).models.list().data]
    except Exception as e:
        status = getattr(e, "status_code", None)
        if status in (401, 403):
            return False, "Chave recusada pela Groq — confira se copiou ela inteira."
        if status == 429:
            return False, "A Groq recusou por excesso de pedidos. Tente de novo em alguns segundos."
        return False, f"Não consegui falar com a Groq: {type(e).__name__}"
    if not any("whisper" in m for m in modelos):
        return False, "A chave funcionou, mas não vi os modelos de transcrição. Confira a conta na Groq."
    return True, f"Chave válida! {len(modelos)} modelos disponíveis."
