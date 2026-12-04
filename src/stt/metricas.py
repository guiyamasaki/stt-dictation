"""Contador de uso: quantos pedidos, quanto audio e quanto tempo, por dia.

Nao guarda NADA do que foi falado — so numeros: quando, quantos segundos de audio,
quantos pedidos foram feitos, se deu certo e quanto demorou. E' o que permite ver o
quanto do teto do plano gratuito da Groq ja foi usado, e se o uso esta subindo.

Uma linha por ditado que chegou a sair para a API (audio sem fala nao entra), em
`%APPDATA%\\STTDictation\\metricas.jsonl` (ou na pasta `dados` no modo portatil).
"""
from __future__ import annotations

import json
import logging
import re
import socket
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from . import config, paths

log = logging.getLogger(__name__)

# Teto do plano gratuito da Groq, por organizacao, desde 14/12/2026.
# (antes: 2.000 pedidos/dia, 20/min, 2 h de audio/hora e 8 h/dia)
COTA_PEDIDOS_DIA = 100
COTA_PEDIDOS_MIN = 10
COTA_AUDIO_DIA_S = 7200
COTA_AUDIO_HORA_S = 1800

DIAS_GUARDADOS = 180
LIMITE_BYTES = 2_000_000

RESULTADOS = ("ok", "erro", "cota")


class Coletor:
    """Conta os envios e o tempo de um ditado, para registrar no fim.

    O numero de envios nao e' sempre 1: cada nova tentativa depois de um 429 ou de
    uma falha de rede e' outro pedido na conta da Groq, e precisa aparecer na conta.
    """

    def __init__(self) -> None:
        self.envios = 0
        self.inicio = time.monotonic()

    def enviado(self) -> None:
        self.envios += 1

    def decorrido_ms(self) -> int:
        return int((time.monotonic() - self.inicio) * 1000)


@dataclass
class Resumo:
    """Os numeros que interessam, ja somados (o que a aba de estatisticas mostra)."""

    agora: datetime
    hoje_ditados: int = 0
    hoje_pedidos: int = 0
    hoje_audio_s: float = 0.0
    hoje_erros: int = 0
    ultima_hora_pedidos: int = 0
    ultima_hora_audio_s: float = 0.0
    periodo_dias: int = 7
    periodo_ditados: int = 0
    periodo_audio_s: float = 0.0
    periodo_erros: int = 0
    dias_com_uso: int = 0
    media_ditados_dia: float = 0.0
    media_audio_min_dia: float = 0.0
    media_audio_s: float = 0.0
    media_ms: int = 0
    ritmo_por_hora: float = 0.0
    pico_dia: str = ""
    pico_pedidos: int = 0
    pico_audio_s: float = 0.0
    arquivo: Path | None = None

    # ── o que a interface le ─────────────────────────────────────────────
    @property
    def cota_pct(self) -> int:
        return round(100 * self.hoje_pedidos / COTA_PEDIDOS_DIA)

    @property
    def audio_pct(self) -> int:
        return round(100 * self.hoje_audio_s / COTA_AUDIO_DIA_S)

    @property
    def hora_pct(self) -> int:
        return round(100 * self.ultima_hora_pedidos / COTA_PEDIDOS_MIN)

    @property
    def horario_estimado(self) -> str:
        """Hora em que o teto de hoje seria atingido, no ritmo do dia. Vazio se nao da."""
        if self.ritmo_por_hora <= 0 or self.hoje_pedidos >= COTA_PEDIDOS_DIA:
            return ""
        falta = COTA_PEDIDOS_DIA - self.hoje_pedidos
        horas = falta / self.ritmo_por_hora
        alvo = self.agora + timedelta(hours=horas)
        if alvo.date() != self.agora.date():
            return ""
        return alvo.strftime("%H:%M")


def arquivo(caminho: Path | None = None) -> Path:
    return caminho or paths.pasta_dados() / "metricas.jsonl"


def pasta_compartilhada(pasta: Path | str | None = None) -> Path | None:
    """Pasta comum entre PCs (OneDrive, Drive, rede). None = contagem so local.

    A cota da Groq e' **por organizacao**, nao por maquina: ditando no notebook e no
    PC, cada um contava so o proprio uso e nenhum dos dois via o total. Com a pasta
    comum, cada PC grava o SEU arquivo (`metricas-<maquina>.jsonl`) e a leitura soma
    todos — sem conflito de sincronizacao, porque ninguem escreve no arquivo do outro.
    """
    if pasta is None:
        try:
            bruto = config.Config.carregar().pasta_metricas
        except Exception:
            bruto = ""
        pasta = bruto
    if not pasta:
        return None
    candidato = Path(str(pasta)).expanduser()
    # pasta que nao existe agora (offline, pendrive fora) nao pode derrubar a leitura
    return candidato if candidato.is_dir() else None


def _nome_da_maquina() -> str:
    try:
        bruto = socket.gethostname().strip().lower()
    except Exception:
        bruto = ""
    return re.sub(r"[^a-z0-9._-]", "-", bruto) or "pc"


def arquivo_da_maquina(pasta: Path | str | None = None) -> Path | None:
    """Arquivo deste PC dentro da pasta compartilhada (None se nao ha pasta)."""
    base = pasta_compartilhada(pasta)
    if base is None:
        return None
    return base / f"metricas-{_nome_da_maquina()}.jsonl"


def _arquivos_a_ler(caminho: Path | None = None, pasta: Path | str | None = None) -> list[Path]:
    alvos = [arquivo(caminho)]
    # arquivo explicito (teste) so puxa a pasta compartilhada se ela for passada de proposito
    if pasta is not None or caminho is None:
        base = pasta_compartilhada(pasta)
        if base is not None:
            alvos += sorted(base.glob("metricas-*.jsonl"))
    vistos: set[Path] = set()
    unicos: list[Path] = []
    for alvo in alvos:
        try:
            chave = alvo.resolve()
        except OSError:
            chave = alvo
        if chave in vistos:
            continue
        vistos.add(chave)
        unicos.append(alvo)
    return unicos


def registrar(
    coletor: Coletor,
    audio_s: float,
    resultado: str,
    modelo: str = "",
    caminho: Path | None = None,
) -> None:
    """Grava um ditado. Silencioso de proposito: medir nunca pode atrapalhar ditar."""
    if coletor.envios <= 0:
        return
    destino = arquivo(caminho)
    linha = {
        # hora local, sem fuso: e' o relogio que o usuario ve na tela
        "t": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "audio_s": round(float(audio_s), 2),
        "envios": int(coletor.envios),
        "ms": coletor.decorrido_ms(),
        "modelo": modelo,
        "resultado": resultado if resultado in RESULTADOS else "ok",
    }
    destinos = [arquivo(caminho)]
    if caminho is None:
        compartilhado = arquivo_da_maquina()
        if compartilhado is not None:
            destinos.append(compartilhado)
    texto = json.dumps(linha, ensure_ascii=False, separators=(",", ":")) + "\n"
    for destino in destinos:
        try:
            destino.parent.mkdir(parents=True, exist_ok=True)
            with destino.open("a", encoding="utf-8") as f:
                f.write(texto)
        except Exception as e:
            log.warning("nao consegui gravar as métricas em %s: %s", destino, e)


def _podar(destino: Path) -> None:
    """Arquivo grande: mantem so os ultimos DIAS_GUARDADOS dias."""
    try:
        if not destino.exists() or destino.stat().st_size <= LIMITE_BYTES:
            return
        limite = datetime.now() - timedelta(days=DIAS_GUARDADOS)
        mantidas = []
        for registro in ler(destino, podar=False):
            if registro["quando"] >= limite:
                mantidas.append(json.dumps({
                    "t": registro["quando"].strftime("%Y-%m-%dT%H:%M:%S"),
                    "audio_s": registro["audio_s"],
                    "envios": registro["envios"],
                    "ms": registro["ms"],
                    "modelo": registro["modelo"],
                    "resultado": registro["resultado"],
                }, ensure_ascii=False, separators=(",", ":")))
        destino.write_text("\n".join(mantidas) + ("\n" if mantidas else ""), encoding="utf-8")
        log.info("metricas podadas: %d registros mantidos", len(mantidas))
    except Exception as e:
        log.warning("nao consegui podar as metricas: %s", e)


def ler(caminho: Path | None = None, podar: bool = True, pasta: Path | str | None = None) -> list[dict]:
    """Le os registros (local + arquivos dos outros PCs). Linha estragada e' ignorada."""
    registros: list[dict] = []
    vistos: set[str] = set()
    for destino in _arquivos_a_ler(caminho, pasta):
        if podar:
            _podar(destino)
        if not destino.exists():
            continue
        try:
            conteudo = destino.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            log.warning("nao consegui ler as métricas (%s): %s", destino, e)
            continue
        for linha in conteudo.splitlines():
            linha = linha.strip()
            if not linha or linha in vistos:
                # dedupe: o mesmo ditado pode estar no arquivo local e no compartilhado
                continue
            vistos.add(linha)
            try:
                dado = json.loads(linha)
                quando = datetime.strptime(dado["t"], "%Y-%m-%dT%H:%M:%S")
            except Exception as e:
                # medir nunca pode derrubar o app: a linha estragada fica de fora e o log sabe
                log.debug("linha de metrica ignorada (%s): %.60s", e, linha)
                continue
            registros.append({
                "quando": quando,
                "audio_s": float(dado.get("audio_s") or 0.0),
                "envios": int(dado.get("envios") or 1),
                "ms": int(dado.get("ms") or 0),
                "modelo": str(dado.get("modelo") or ""),
                "resultado": str(dado.get("resultado") or "ok"),
            })
    return registros


def resumo(dias: int = 7, agora: datetime | None = None, caminho: Path | None = None,
           pasta: Path | str | None = None) -> Resumo:
    """Soma o uso de hoje, da ultima hora e do periodo, e compara com o teto da Groq."""
    agora = agora or datetime.now()
    registros = ler(caminho, pasta=pasta)
    r = Resumo(agora=agora, periodo_dias=dias, arquivo=arquivo(caminho))

    hoje = agora.date()
    # janela de N dias = hoje + os N-1 anteriores (nao N dias para tras, que dariam N+1 datas)
    inicio_periodo = (agora - timedelta(days=max(1, dias) - 1)).replace(
        hour=0, minute=0, second=0, microsecond=0)
    uma_hora_atras = agora - timedelta(hours=1)
    por_dia: dict[date, list[dict]] = {}

    latencias: list[int] = []
    for reg in registros:
        quando = reg["quando"]
        por_dia.setdefault(quando.date(), []).append(reg)
        if quando.date() == hoje:
            r.hoje_ditados += 1
            r.hoje_pedidos += reg["envios"]
            r.hoje_audio_s += reg["audio_s"]
            if reg["resultado"] != "ok":
                r.hoje_erros += 1
        if quando >= uma_hora_atras:
            r.ultima_hora_pedidos += reg["envios"]
            r.ultima_hora_audio_s += reg["audio_s"]
        if quando >= inicio_periodo:
            r.periodo_ditados += 1
            r.periodo_audio_s += reg["audio_s"]
            if reg["resultado"] != "ok":
                r.periodo_erros += 1
            if reg["ms"] > 0:
                latencias.append(reg["ms"])

    r.dias_com_uso = sum(1 for dia, lista in por_dia.items() if dia >= inicio_periodo.date() and lista)
    if r.periodo_ditados:
        # divide pelos dias em que houve ditado: fim de semana parado nao e' "uso baixo"
        base = max(1, r.dias_com_uso)
        r.media_ditados_dia = r.periodo_ditados / base
        r.media_audio_min_dia = r.periodo_audio_s / base / 60
        r.media_audio_s = r.periodo_audio_s / r.periodo_ditados
    if latencias:
        r.media_ms = int(sum(latencias) / len(latencias))

    # dia mais pesado do periodo (o que mais chegou perto do teto)
    for dia, lista in por_dia.items():
        if dia < inicio_periodo.date():
            continue
        pedidos = sum(reg["envios"] for reg in lista)
        if pedidos > r.pico_pedidos:
            r.pico_pedidos = pedidos
            r.pico_dia = dia.strftime("%d/%m")
            r.pico_audio_s = sum(reg["audio_s"] for reg in lista)

    horas_decorridas = agora.hour + agora.minute / 60
    if horas_decorridas >= 0.5:
        r.ritmo_por_hora = r.hoje_pedidos / horas_decorridas
    return r


def duracao(segundos: float) -> str:
    """Duracao em portugues: '45 s', '3 min', '3 min 12 s'."""
    total = round(segundos)
    if total < 60:
        return f"{total} s"
    if total % 60 == 0:
        return f"{total // 60} min"
    return f"{total // 60} min {total % 60:02d} s"


def _dec(valor: float, casas: int = 1) -> str:
    """Numero com virgula decimal (o ponto e' do Python, nao do leitor)."""
    return f"{valor:.{casas}f}".replace(".", ",")


def _prazo(n: int, singular: str, plural: str) -> str:
    """'1 dia' / '2 dias' — sem o '1 dias' que aparecia na aba."""
    return singular if n == 1 else plural


def texto(r: Resumo) -> str:
    """Resumo legivel — a mesma frase no terminal e na aba de estatisticas."""
    linhas = [
        f"Hoje ({r.agora:%d/%m}): {r.hoje_ditados} ditados · {duracao(r.hoje_audio_s)} de áudio · "
        f"{r.hoje_pedidos} de {COTA_PEDIDOS_DIA} pedidos ({r.cota_pct}% da cota)",
        f"Última hora: {r.ultima_hora_pedidos} de {COTA_PEDIDOS_MIN} pedidos · "
        f"{duracao(r.ultima_hora_audio_s)} de {duracao(COTA_AUDIO_HORA_S)} de áudio",
        f"Média ({r.dias_com_uso} {_prazo(r.dias_com_uso, 'dia', 'dias')} com uso): "
        f"{_dec(r.media_ditados_dia)} ditados/dia · "
        f"{_dec(r.media_audio_min_dia)} min/dia · {_dec(r.media_audio_s)} s por ditado",
    ]
    if r.pico_dia:
        linhas.append(f"Dia mais pesado: {r.pico_dia} com {r.pico_pedidos} pedidos "
                      f"({round(100 * r.pico_pedidos / COTA_PEDIDOS_DIA)}% da cota) e "
                      f"{duracao(r.pico_audio_s)}")
    if r.media_ms:
        linhas.append(f"Tempo médio de resposta: {_dec(r.media_ms / 1000)} s"
                      + (f" · falhas no período: {r.periodo_erros}" if r.periodo_erros else ""))
    if r.ritmo_por_hora:
        ritmo = f"Ritmo de hoje: ~{_dec(r.ritmo_por_hora)} pedidos por hora"
        if r.horario_estimado:
            ritmo += f" — nesse ritmo o teto de {COTA_PEDIDOS_DIA} chega às {r.horario_estimado}"
        linhas.append(ritmo)
    return "\n".join(linhas)
