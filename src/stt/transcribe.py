"""Envio do audio para o Whisper da Groq, com retry e cancelamento."""
from __future__ import annotations

import io
import logging
import re
import threading
import wave
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import numpy as np

from . import config as cfg_mod
from .audio import SR

log = logging.getLogger(__name__)

TENTATIVAS = 4

# Destino fixo da API. Deliberadamente fora do ambiente: `GROQ_BASE_URL` e lido pelo
# SDK e permitiria redirecionar audio+chave para outro host sem o usuario perceber.
URL_GROQ = "https://api.groq.com"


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
    """Cliente da Groq com destino FIXO.

    Sem `base_url` explicito, o SDK le `GROQ_BASE_URL` do ambiente: um `setx` de
    terceiro (ou um instalador mal-intencionado) mandaria todo o audio — e a chave —
    para outro host, inclusive por http. Aqui o destino nao vem de fora do codigo.
    """
    from groq import Groq
    return Groq(api_key=chave, base_url=URL_GROQ)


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


class CotaEsgotada(Exception):
    """A cota do provedor acabou: repetir dentro da mesma janela nao adianta.

    Existe porque 429 nao quer dizer uma coisa so. Estourar o limite POR MINUTO se
    resolve esperando alguns segundos; estourar a cota DO DIA nao — e o app precisa
    dizer isso ao usuario em vez de repetir quatro vezes e mostrar "tente de novo em
    alguns segundos", que nunca vai funcionar.
    """

    def __init__(self, mensagem: str, volta_em_s: float | None = None):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.volta_em_s = volta_em_s
        # mesma forma de erro de API (o resto do app le status_code)
        self.status_code = 429


# "2m59.56s", "1h2m3s", "7.66s" — o formato que a Groq usa nos cabecalhos de reset
_DURACAO = re.compile(r"(\d+(?:\.\d+)?)\s*([dhms])")
_UNIDADES = {"d": 86400.0, "h": 3600.0, "m": 60.0, "s": 1.0}

# Sinais de cota do DIA (pedidos ou audio) — o que nao volta em segundos.
_MARCA_DIA = ("per day", "daily", "por dia", "audio seconds per day")
# Sinais de cota de AUDIO POR HORA (volta dentro da hora).
_MARCA_HORA_AUDIO = ("audio seconds per hour", "por hora", "per hour")
# Siglas das colunas (RPD = pedidos/dia, ASD = audio/dia, ASH = audio/hora).
_SIGLA_DIA = re.compile(r"\b(rpd|asd)\b")
_SIGLA_HORA = re.compile(r"\bash\b")


def _segundos(texto: str) -> float | None:
    """Converte a duracao do cabecalho em segundos. None se nao der para ler."""
    if not texto:
        return None
    total = 0.0
    achou = False
    for valor, unidade in _DURACAO.findall(str(texto).lower()):
        achou = True
        total += float(valor) * _UNIDADES[unidade]
    return total if achou else None


def _texto_do_erro(erro: Exception) -> str:
    """Junta tudo que o erro traz em texto, para procurar a causa da recusa."""
    partes = [str(erro), str(getattr(erro, "body", "") or ""), str(getattr(erro, "message", "") or "")]
    resposta = getattr(erro, "response", None)
    if resposta is not None:
        partes.append(str(getattr(resposta, "text", "") or "")[:2000])
    return " ".join(partes).lower()


def _cabecalhos(erro: Exception) -> dict:
    resposta = getattr(erro, "response", None)
    return dict(getattr(resposta, "headers", None) or {})


def _cota_esgotada(erro: Exception) -> tuple[str, float | None] | None:
    """Classifica o 429. Devolve ('dia'|'hora', segundos ate voltar) ou None.

    None = limite por minuto (ou indeterminado): vale a pena esperar e repetir.
    """
    cabecalhos = {k.lower(): v for k, v in _cabecalhos(erro).items()}
    texto = _texto_do_erro(erro)
    reset = _segundos(cabecalhos.get("x-ratelimit-reset-requests", ""))
    if reset is None:
        # a mensagem costuma dizer "Please try again in 12m34.5s"
        achado = re.search(r"try again in ([0-9dhms.\s]+)", texto)
        if achado:
            reset = _segundos(achado.group(1))

    if any(m in texto for m in _MARCA_HORA_AUDIO) or _SIGLA_HORA.search(texto):
        return "hora", reset
    if any(m in texto for m in _MARCA_DIA) or _SIGLA_DIA.search(texto):
        return "dia", reset
    # Sem texto util: zero pedidos restantes e reset longo = cota do dia estourada.
    restantes = str(cabecalhos.get("x-ratelimit-remaining-requests", "")).strip()
    if restantes == "0" and (reset or 0) > 300:
        return "dia", reset
    return None


def _hora_de_volta(volta_em_s: float | None) -> str:
    """Hora local (HH:MM) em que a cota volta. Sem informacao, meia-noite UTC."""
    agora = datetime.now(UTC)
    if volta_em_s is None:
        alvo = (agora + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        alvo = agora + timedelta(seconds=volta_em_s)
    return alvo.astimezone().strftime("%H:%M")


def _mensagem_cota(tipo: str, volta_em_s: float | None) -> str:
    hora = _hora_de_volta(volta_em_s)
    if tipo == "hora":
        return (f"A Groq limita 30 minutos de áudio por hora no plano gratuito. "
                f"Tente de novo por volta das {hora}.")
    return (f"A cota da Groq acabou por hoje: o plano gratuito dá 100 ditados e 2 horas de áudio "
            f"por dia. Ela volta por volta das {hora}.")


def transcrever(
    pcm: np.ndarray,
    cfg: cfg_mod.Config,
    chave: str,
    cancelar: threading.Event | None = None,
    sr: int = SR,
    ao_enviar: Callable[[], None] | None = None,
) -> str:
    """Devolve o texto transcrito. Levanta a ultima excecao se todas falharem.

    `ao_enviar` e' chamado a cada pedido que sai de verdade (as novas tentativas
    contam como pedido na cota da Groq) — e' assim que o contador de uso sabe
    quantos pedidos foram gastos num ditado.
    """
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
            if ao_enviar is not None:
                ao_enviar()
            resultado = client.audio.transcriptions.create(**parametros)
            texto = resultado if isinstance(resultado, str) else str(getattr(resultado, "text", resultado))
            return texto.strip()
        except Exception as e:
            ultimo_erro = e
            status = getattr(e, "status_code", None)
            if status == 429:
                # Nem todo 429 e' passageiro: cota do dia estourada nao volta em segundos.
                esgotada = _cota_esgotada(e)
                if esgotada is not None:
                    tipo, volta_em_s = esgotada
                    log.warning("cota da Groq esgotada (%s), volta em %s",
                                tipo, f"{volta_em_s:.0f}s" if volta_em_s else "?")
                    raise CotaEsgotada(_mensagem_cota(tipo, volta_em_s), volta_em_s) from e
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
    if isinstance(erro, CotaEsgotada):
        return erro.mensagem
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
