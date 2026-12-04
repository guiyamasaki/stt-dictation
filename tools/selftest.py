"""Auto-teste do nucleo do STT Dictation.

Roda sem microfone e sem clicar em nada:
    python tools/selftest.py
    python tools/selftest.py --wav amostra.wav    # testa tambem a transcricao
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "tools"))

from checar_vazamentos import encontrar as encontrar_vazamentos  # noqa: E402
from stt import (  # noqa: E402
    atualizacao,
    audio,
    autostart,
    config,
    config_doc,
    history,
    hotkeys,
    metricas,
    paths,
    secrets_store,
    single_instance,
    transcribe,
    vad,
)

FALHAS: list[str] = []


class _Resposta:
    """Imita o `response` do SDK: texto do corpo e cabecalhos."""

    def __init__(self, texto: str, cabecalhos: dict | None = None):
        self.text = texto
        self.headers = dict(cabecalhos or {})


class _ErroAPI(Exception):
    """Imita o APIStatusError da Groq (status, corpo e `response`)."""

    def __init__(self, corpo: str, cabecalhos: dict | None = None):
        super().__init__(corpo)
        self.status_code = 429
        self.body = corpo
        self.message = corpo
        self.response = _Resposta(corpo, cabecalhos)


def checar(nome: str, condicao: bool, detalhe: str = "") -> None:
    marca = "OK  " if condicao else "FALHA"
    print(f"[{marca}] {nome}" + (f" — {detalhe}" if detalhe else ""))
    if not condicao:
        FALHAS.append(nome)


def teste_config() -> None:
    print("\n== config ==")
    with tempfile.TemporaryDirectory() as td:
        caminho = Path(td) / "config.json"
        padrao = config.Config.carregar(caminho)
        checar("config ausente usa padroes", padrao.hotkey == "f4" and padrao.paste_mode == "paste")

        nova = padrao.com(hotkey=" F4 ", paste_mode="paste_enter", context_prompt="KCD, Roblox")
        nova.salvar(caminho)
        relida = config.Config.carregar(caminho)
        checar("round-trip salva e le", relida.hotkey == "f4" and relida.paste_mode == "paste_enter",
               f"hotkey={relida.hotkey} modo={relida.paste_mode}")
        checar("contexto preservado", relida.context_prompt == "KCD, Roblox")

        caminho.write_text('{"hotkey":"ctrl+alt+d","paste_mode":"inventado","model":"xpto","campo_novo":1}')
        tolerante = config.Config.carregar(caminho)
        checar("valores invalidos viram padrao",
               tolerante.paste_mode == "paste" and tolerante.model == config.MODELOS[0])
        checar("hotkey combinada sobrevive", tolerante.hotkey == "ctrl+alt+d")

        caminho.write_text("{isso nao e json")
        quebrada = config.Config.carregar(caminho)
        checar("json quebrado nao derruba o app", quebrada.hotkey == "f4")

        checar("atomicidade: nao sobrou .tmp",
               not list(Path(td).glob(".config-*.tmp")))

    print("\n== documentacao dos parametros ==")
    campos = config.documentacao()
    sem_doc = [c["nome"] for c in campos if not c["doc"]]
    checar("todo parametro tem explicacao", not sem_doc, f"{len(campos)} parametros"
           + (f" | sem doc: {sem_doc}" if sem_doc else ""))
    guia = config_doc.gerar_markdown(config.Config())
    faltando = [c["nome"] for c in campos if f"`{c['nome']}`" not in guia]
    checar("guia lista todos os parametros", not faltando, f"faltando: {faltando}" if faltando else "")
    checar("guia tem receitas rapidas", "Receitas rápidas" in guia)
    checar("guia nao mostra a chave da API", "gsk_" not in guia)


def teste_correcoes() -> None:
    print("\n== correcoes do texto (o que o Whisper insiste em errar)")
    regras = ("# comentario ignorado\nDira = Jira\nde Giaji = DigiAge\n"
              "DGiaji = DigiAge\nlinha sem sinal de igual\n")

    saida, n = transcribe.aplicar_correcoes("lancei horas no Dira e o de Giaji aprovou", regras)
    checar("corrige o nome errado", "Jira" in saida and "DigiAge" in saida, f'"{saida}"')
    checar("conta as substituicoes", n == 2, f"{n} substituicoes")

    saida2, _ = transcribe.aplicar_correcoes("DIRA, dira e Dira", regras)
    checar("nao diferencia maiusculas", saida2.count("Jira") == 3, f'"{saida2}"')

    saida3, _ = transcribe.aplicar_correcoes("o gira-gira girou e o gira parou no Dira", regras)
    checar("casa palavra inteira (nao estraga gira/girou)",
           "gira-gira" in saida3 and "girou" in saida3 and "Jira" in saida3, f'"{saida3}"')

    saida4, n4 = transcribe.aplicar_correcoes("texto limpo", "")
    checar("sem regras nao muda nada", saida4 == "texto limpo" and n4 == 0)

    saida5, _ = transcribe.aplicar_correcoes("o de Giaji novo", "Giaji = DigiAge\nde Giaji = DigiAge")
    checar("regra mais longa vence", saida5 == "o DigiAge novo", f'"{saida5}"')

    vazio, nv = transcribe.aplicar_correcoes("", regras)
    checar("texto vazio nao quebra", vazio == "" and nv == 0)

    # a lista pode ter nome de cliente: o parametro e' documentado, o CONTEUDO nao vaza
    nomes = [c["nome"] for c in config.documentacao()]
    checar("correcoes e' parametro documentado", "correcoes" in nomes)


def teste_microfone_mudo() -> None:
    """Diferencia 'ninguem falou' de 'microfone nao entrega audio' (valores medidos aqui)."""
    print("\n== microfone mudo x ninguem falou")
    checar("zero digital conta como mudo", audio.microfone_esta_mudo(0.00003))
    checar("pico 0.0 conta como mudo", audio.microfone_esta_mudo(0.0))
    checar("silêncio de sala com mic bom NAO conta como mudo",
           not audio.microfone_esta_mudo(0.0002))
    checar("fala normal NAO conta como mudo", not audio.microfone_esta_mudo(0.05))


def teste_cache_microfone() -> None:
    """A cache do padrao pode congelar em -1 (app sobe antes do Bluetooth) — tem que se virar.

    Esse foi um defeito real: depois de reiniciar o PC, o app nao abria mais o microfone
    e so voltava reiniciando. A causa era a cache do sounddevice com -1.
    """
    print("\n== cache do microfone padrao (o defeito do boot)")
    antes = [audio.sd.default.device[0], audio.sd.default.device[1]]
    try:
        audio.sd.default.device = [-1, -1]
        achado = audio.microfone_padrao()
        checar("cache estragada (-1) e' consertada", achado is not None and achado >= 0,
               f"devolveu {achado}")
        checar("cache fica valida depois do conserto", audio.sd.default.device[0] >= 0,
               f"ficou {audio.sd.default.device}")
        checar("microfone padrao aponta pra um aparelho de entrada de verdade",
               achado is None or any(
                   d.indice == achado for d in audio.listar_dispositivos()))
    finally:
        try:
            audio.sd.default.device = antes
        except Exception:
            audio.sd.default.device = [-1, -1]


def teste_vad() -> None:
    """O VAD corta o silencio das pontas e recusa audio sem fala.

    Esse e' o caso da "Legenda Adriana Zanotto": ditado longo com cauda de silencio.
    Reproduzido com a API real em 22/10/2026 — ver docs/notas-versao-2.3.0.md.
    """
    import numpy as np

    print("\n== vad (o Whisper inventando legenda no silencio)")
    sr = 16000
    fala = (np.sin(2 * np.pi * 220 * np.arange(sr * 2) / sr) * 0.2).astype(np.float32)
    silencio = np.zeros(sr * 5, dtype=np.float32)

    so_silencio = vad.analisar(silencio, sr)
    checar("silencio puro: sem fala", not so_silencio.tem_fala, so_silencio.resumo())

    com_cauda = vad.analisar(np.concatenate([fala, silencio]), sr)
    checar("fala + 5s de silencio: tem fala", com_cauda.tem_fala, com_cauda.resumo())
    checar("cauda de silencio foi cortada", com_cauda.cortado_s > 4.0,
           f"cortou {com_cauda.cortado_s:.1f}s")
    checar("sobrou so a fala (com folga)", len(com_cauda.audio) <= len(fala) + sr,
           f"{len(com_cauda.audio)/sr:.1f}s de {len(fala)/sr + 5:.1f}s")

    clique = vad.analisar(np.concatenate([silencio, fala[: sr // 20], silencio]), sr)
    checar("clique de 50ms nao conta como fala", not clique.tem_fala, clique.resumo())

    # chiado de headset Bluetooth: RMS baixo nao pode virar fala, e a cauda sai igual
    rng = np.random.default_rng(3)
    chiado = (rng.normal(0, 1, sr * 5) * 0.0004).astype(np.float32)
    ruidoso = vad.analisar(np.concatenate([fala, chiado]), sr)
    checar("chiado de fundo nao vira fala", ruidoso.tem_fala and ruidoso.cortado_s > 4.0,
           ruidoso.resumo())

    # silencio no meio tambem e' cortado? (nao: o VAD so corta as pontas, de proposito)
    meio = vad.analisar(np.concatenate([silencio, fala, silencio]), sr)
    checar("corta as duas pontas", meio.cortado_s > 8.0, meio.resumo())


def teste_artefatos() -> None:
    """Creditos de legenda inventados no silencio saem do texto, sem estragar o seu."""
    print("\n== creditos de legenda inventados no silencio")
    for invencao in ("Legenda Adriana Zanotto", "Legenda por Sônia Ruberti",
                     "Subtitles by Amara.org", "Obrigado por assistir",
                     "Se inscreva no canal", "www.fema.gov"):
        saida, quantas = transcribe.limpar_artefatos(invencao)
        checar(f"descarta {invencao!r}", saida == "" and quantas == 1, f"-> {saida!r}")

    texto = "Vou revisar o dashboard de horas do mês. Legenda Adriana Zanotto"
    saida, quantas = transcribe.limpar_artefatos(texto)
    checar("tira a legenda e mantem o seu texto",
           saida == "Vou revisar o dashboard de horas do mês." and quantas == 1,
           f"-> {saida!r}")

    legitimo = "A legenda do gráfico está errada, preciso ajustar o rótulo."
    saida, quantas = transcribe.limpar_artefatos(legitimo)
    checar("nao mexe em frase legitima com a palavra legenda",
           saida == legitimo and quantas == 0, f"-> {saida!r}")

    saida, quantas = transcribe.limpar_artefatos("Frase normal.", extras="^frase normal$")
    checar("padrao extra da config funciona", saida == "" and quantas == 1, f"-> {saida!r}")

    saida, _ = transcribe.limpar_artefatos("", extras="")
    checar("texto vazio continua vazio", saida == "")


def teste_cota_groq() -> None:
    """429 por minuto x 429 por dia: so o primeiro merece nova tentativa.

    Desde 14/12/2026 o plano gratuito da Groq da 100 pedidos por dia (era 2.000) e
    2 horas de audio por dia. Estourar isso e' definitivo ate a cota voltar — o app
    gastava as 4 tentativas com espera de 2+4+8 s e avisava "tente de novo em alguns
    segundos", que nunca ia funcionar.
    """
    print("\n== limite da Groq: por minuto x cota do dia")

    por_minuto = _ErroAPI(
        "Rate limit reached for whisper-large-v3-turbo in organization org_x on requests per "
        "minute (RPM): Limit 10, Used 10, Requested 1.",
        {"retry-after": "2"},
    )
    checar("limite por minuto continua passageiro",
           transcribe._cota_esgotada(por_minuto) is None)

    por_dia = _ErroAPI(
        "Rate limit reached for whisper-large-v3-turbo in organization org_x on requests per day "
        "(RPD): Limit 100, Used 100, Requested 1. Please try again in 2h13m20s.",
    )
    achado = transcribe._cota_esgotada(por_dia)
    checar("cota do dia e' reconhecida", achado is not None)
    if achado is not None:
        tipo, volta = achado
        checar("tipo do limite e' 'dia'", tipo == "dia", tipo)
        checar("hora da volta sai da mensagem",
               volta is not None and abs(volta - 8000) < 1, f"{volta}s")

    audio_hora = _ErroAPI(
        "Rate limit reached for whisper-large-v3-turbo on audio seconds per hour (ASH): "
        "Limit 1800, Used 1800, Requested 12.",
    )
    achado = transcribe._cota_esgotada(audio_hora)
    checar("limite de audio por hora e' reconhecido",
           achado is not None and achado[0] == "hora")

    so_cabecalho = _ErroAPI("429 too many requests", {
        "x-ratelimit-remaining-requests": "0",
        "x-ratelimit-reset-requests": "5h58m12.4s",
    })
    achado = transcribe._cota_esgotada(so_cabecalho)
    checar("cabecalho de cota zerada e' reconhecido",
           achado is not None and achado[0] == "dia",
           f"-> {achado}")
    checar("reset do cabecalho vira segundos",
           abs((transcribe._segundos("2m59.56s") or 0) - 179.56) < 0.01)

    aviso = transcribe.explicar_erro(transcribe.CotaEsgotada(
        transcribe._mensagem_cota("dia", 3600)))
    checar("aviso diz que a cota e' do dia e quando volta",
           "100 ditados" in aviso and "volta" in aviso, f"-> {aviso!r}")
    aviso = transcribe.explicar_erro(transcribe.CotaEsgotada(
        transcribe._mensagem_cota("hora", 900)))
    checar("aviso do audio por hora fala dos 30 minutos",
           "30 minutos" in aviso, f"-> {aviso!r}")

    # Comportamento real: cota do dia tem que levantar de primeira, sem repetir.
    import numpy as np

    tentativas = {"n": 0}

    class _Transcricoes:
        @staticmethod
        def create(**_kwargs):
            tentativas["n"] += 1
            raise por_dia

    class _Audio:
        transcriptions = _Transcricoes()

    class _ClienteFalso:
        audio = _Audio()

    original = transcribe._cliente
    transcribe._cliente = lambda _chave: _ClienteFalso()
    try:
        elevou = False
        try:
            transcribe.transcrever(np.zeros(1600, dtype=np.float32), config.Config(),
                                   "chave-de-teste")
        except transcribe.CotaEsgotada:
            elevou = True
        checar("cota do dia levanta de primeira (sem 4 tentativas)",
               elevou and tentativas["n"] == 1, f"tentativas={tentativas['n']}")
    finally:
        transcribe._cliente = original


def teste_metricas() -> None:
    """Contador de uso: soma por dia, cota da Groq e — o mais importante — nenhum texto."""
    print("\n== contador de uso (aba Estatísticas)")
    import json

    with tempfile.TemporaryDirectory() as td:
        caminho = Path(td) / "metricas.jsonl"

        # 1) registrar() grava so numeros, e nada de audio/fala
        coletor = metricas.Coletor()
        coletor.enviado()
        metricas.registrar(coletor, 12.5, "ok", "whisper-large-v3-turbo", caminho)
        linhas = caminho.read_text(encoding="utf-8").splitlines()
        checar("um ditado vira uma linha", len(linhas) == 1)
        campos = set(json.loads(linhas[0]))
        checar("registro guarda so numeros, nunca o texto",
               campos == {"t", "audio_s", "envios", "ms", "modelo", "resultado"},
               f"campos={sorted(campos)}")

        # 2) audio sem fala (nenhum envio) nao entra na conta
        vazio = metricas.Coletor()
        metricas.registrar(vazio, 3.0, "ok", "turbo", Path(td) / "sem_fala.jsonl")
        checar("audio nao enviado nao conta",
               not (Path(td) / "sem_fala.jsonl").exists())

        # 3) agregacao, com um arquivo montado a mao
        agora = datetime.now().replace(hour=15, minute=0, second=0, microsecond=0)

        def linha(quando, audio_s=12.0, envios=1, ms=1500, resultado="ok"):
            return json.dumps({"t": quando.strftime("%Y-%m-%dT%H:%M:%S"), "audio_s": audio_s,
                               "envios": envios, "ms": ms, "modelo": "turbo",
                               "resultado": resultado})

        registros = [
            linha(agora.replace(hour=9, minute=0), 12.0),
            linha(agora.replace(hour=9, minute=5), 10.0),
            # 14:50 com uma nova tentativa: 2 pedidos, dentro da ultima hora
            linha(agora.replace(hour=14, minute=50), 8.0, envios=2, resultado="erro"),
        ]
        ontem = agora - timedelta(days=1)
        for i in range(5):
            registros.append(linha(ontem.replace(hour=10 + i, minute=0), 6.0))
        registros.append(linha(agora - timedelta(days=10), 30.0))
        caminho.write_text("\n".join(registros) + "\n", encoding="utf-8")

        r = metricas.resumo(dias=7, agora=agora, caminho=caminho)
        checar("conta os ditados de hoje", r.hoje_ditados == 3, f"{r.hoje_ditados}")
        checar("nova tentativa conta como outro pedido", r.hoje_pedidos == 4, f"{r.hoje_pedidos}")
        checar("soma o audio do dia", abs(r.hoje_audio_s - 30.0) < 0.01, f"{r.hoje_audio_s}s")
        checar("conta as falhas", r.hoje_erros == 1, f"{r.hoje_erros}")
        checar("ultima hora so pega o que esta dentro dela",
               r.ultima_hora_pedidos == 2, f"{r.ultima_hora_pedidos}")
        checar("janela de 7 dias ignora o ditado antigo",
               r.periodo_ditados == 8, f"{r.periodo_ditados}")
        checar("cota de hoje em porcentagem", r.cota_pct == 4, f"{r.cota_pct}%")
        checar("audio de hoje em porcentagem", r.audio_pct == 0, f"{r.audio_pct}%")
        checar("media divide pelos dias com uso",
               r.dias_com_uso == 2 and abs(r.media_ditados_dia - 4.0) < 0.01,
               f"{r.dias_com_uso} dias, {r.media_ditados_dia}/dia")
        checar("pico acha o dia mais pesado", r.pico_pedidos == 5, f"{r.pico_dia}: {r.pico_pedidos}")
        checar("duracao media por ditado", abs(r.media_audio_s - 7.5) < 0.01, f"{r.media_audio_s}s")
        checar("ritmo do dia sai do uso de hoje", r.ritmo_por_hora > 0, f"{r.ritmo_por_hora}/h")

        resumo_txt = metricas.texto(r)
        checar("resumo mostra a cota de 100 e o dia mais pesado",
               "de 100 pedidos" in resumo_txt and "Dia mais pesado" in resumo_txt,
               resumo_txt.splitlines()[0])
        checar("resumo avisa quando o teto chega no ritmo do dia",
               "teto de 100 chega" in resumo_txt or r.horario_estimado == "", r.horario_estimado)

        # 3b) portugues de verdade: virgula decimal, plural e duracao por extenso
        checar("duracao por extenso",
               metricas.duracao(45) == "45 s" and metricas.duracao(180) == "3 min"
               and metricas.duracao(192) == "3 min 12 s",
               " / ".join(metricas.duracao(s) for s in (45, 180, 192)))
        checar("resumo usa virgula decimal, nao ponto",
               "," in resumo_txt and not re.search(r"\d\.\d", resumo_txt),
               resumo_txt.splitlines()[2])
        so_um_dia = Path(td) / "um_dia.jsonl"
        so_um_dia.write_text(linha(agora.replace(hour=11)) + "\n", encoding="utf-8")
        um_dia_txt = metricas.texto(metricas.resumo(dias=7, agora=agora, caminho=so_um_dia))
        checar("um dia so vira '1 dia com uso'",
               "1 dia com uso" in um_dia_txt, um_dia_txt.splitlines()[2])

        # 4) cota estourada: 100 pedidos hoje -> some a projecao e o texto diz 100%
        cheio = [*registros, linha(agora.replace(hour=8, minute=30), 5.0, envios=96)]
        caminho.write_text("\n".join(cheio) + "\n", encoding="utf-8")
        r = metricas.resumo(dias=7, agora=agora, caminho=caminho)
        checar("100 pedidos = 100% da cota", r.cota_pct == 100, f"{r.cota_pct}%")
        checar("cota cheia nao projeta horario", r.horario_estimado == "", r.horario_estimado)

        # 5) linha estragada nao derruba a leitura
        caminho.write_text("\n".join(cheio) + "\n{isso nao e json\n", encoding="utf-8")
        r = metricas.resumo(dias=7, agora=agora, caminho=caminho)
        checar("linha estragada e' ignorada", r.hoje_ditados == 4, f"{r.hoje_ditados}")


def teste_fallback_microfone() -> None:
    """Headset desligado: a cadeia tem que cair para o microfone do notebook."""
    print("\n== cadeia de microfones (headset desligado)")
    checar("mapeador de som fica fora", audio._ignorado("Mapeador de som da Microsoft - Input"))
    checar("mixagem estereo fica fora",
           audio._ignorado("Mixagem estéreo (Realtek HD Audio Stereo input)"))
    checar("headset Bluetooth NAO e' ignorado", not audio._ignorado("Headset (QCY H3)"))
    checar("microfone interno tem prioridade",
           audio._nota_interno("Microfone (Realtek HD Audio Mic input)") == 0)
    checar("indice inexistente nao passa por valido", not audio._existe_entrada(9999))
    checar("indice nenhum nao passa por valido", not audio._existe_entrada(None))

    cadeia = audio.cadeia_de_dispositivos("mic-que-nao-existe")
    checar("cadeia tem candidatos", len(cadeia) > 0, f"{cadeia}")
    checar("cadeia nao repete aparelho", len(cadeia) == len(set(cadeia)))
    checar("todo candidato e' entrada valida agora",
           all(audio._existe_entrada(i) for i in cadeia))
    nomes = [audio._nome_dispositivo(i).lower() for i in cadeia]
    checar("cadeia sem mapeador/loopback",
           not any(audio._ignorado(n) for n in nomes), f"{nomes[:3]}")


def teste_cofre() -> None:
    print("\n== cofre do Windows (DPAPI) ==")
    segredo = "gsk_teste_1234567890abcdefghij"
    blob = secrets_store.proteger(segredo)
    checar("cifra e decifra", secrets_store.desproteger(blob) == segredo,
           f"{len(blob)} bytes cifrados")
    checar("blob nao contem o texto puro", segredo.encode() not in blob)
    with tempfile.TemporaryDirectory() as td:
        caminho = Path(td) / "key.bin"
        secrets_store.salvar_chave(segredo, caminho)
        checar("chave gravada e lida", secrets_store.ler_chave(caminho) == segredo)
        checar("arquivo no disco esta cifrado", segredo.encode() not in caminho.read_bytes())
        secrets_store.apagar_chave(caminho)
        checar("chave apagada", not caminho.exists())
    checar("mascara nao mostra a chave inteira",
           "1234567890" not in secrets_store.mascarar(segredo), secrets_store.mascarar(segredo))
    try:
        secrets_store.salvar_chave("curta")
        checar("recusa chave curta demais", False)
    except ValueError:
        checar("recusa chave curta demais", True)


def teste_chave_instalada() -> None:
    print("\n== chave que ja esta na maquina ==")
    antiga = Path.home() / "STTDictation" / "groq_key.txt"
    if not antiga.exists():
        # A pasta da v1 foi apagada de proposito (limpeza de seguranca: a chave estava em
        # texto puro). Sem chave antiga, o que tem que valer e' a do Cofre do Windows.
        # No notebook a pasta ainda existe, e o caminho de importacao continua valendo.
        checar("v1 limpa: a chave vive no Cofre, nao em arquivo de texto",
               secrets_store.tem_chave(), f"tem chave no Cofre: {secrets_store.tem_chave()}")
        return
    chave = antiga.read_text().strip()
    ok, msg = transcribe.testar_chave(chave)
    checar("chave antiga continua valida", ok, msg)


def teste_audio() -> None:
    print("\n== audio ==")
    dispositivos = audio.listar_dispositivos()
    checar("microfones listados", len(dispositivos) > 0, f"{len(dispositivos)} entradas")
    for d in dispositivos[:6]:
        print(f"        #{d.indice:<3} {d.rotulo()}")
    checar("resolver por nome funciona", audio.resolver_dispositivo("QCY H3") is not None)
    checar("nome inexistente cai no padrao", audio.resolver_dispositivo("mic-que-nao-existe") is None)
    vazio = transcribe.para_wav(__import__("numpy").zeros(16000, dtype="float32"))
    checar("WAV gerado com cabecalho certo", vazio.getvalue()[:4] == b"RIFF" and len(vazio.getvalue()) > 16000)


def teste_hotkeys() -> None:
    print("\n== teclas ==")
    for boa in ("f4", "f2", "ctrl+alt+d", "ctrl+shift+space"):
        ok, msg = hotkeys.validar(boa)
        checar(f"aceita '{boa}'", ok, msg)
    for ruim in ("", "tecla_que_nao_existe", "ctrl+"):
        ok, _ = hotkeys.validar(ruim)
        checar(f"recusa '{ruim}'", not ok)


def teste_instancia_unica() -> None:
    print("\n== instancia unica ==")
    filho = subprocess.Popen([
        sys.executable, "-c",
        "import sys; sys.path.insert(0, r'%s');"
        "from stt.single_instance import ja_esta_rodando;"
        "print(ja_esta_rodando());"
        "sys.stdout.flush();"
        "import time; time.sleep(6)" % (RAIZ / "src"),
    ], stdout=subprocess.PIPE, text=True)
    time.sleep(2.5)
    try:
        checar("segunda copia e detectada", single_instance.ja_esta_rodando())
    finally:
        filho.kill()
        filho.wait(timeout=5)


def teste_autostart_estado() -> None:
    print("\n== autostart ==")
    print(f"        ativo agora: {autostart.esta_ativo()}")
    print(f"        comando que seria usado: {autostart._comando()}")


def teste_atualizacao() -> None:
    print("\n== versao publicada (GitHub)")
    checar("2.3.2 e mais nova que 2.3.1", atualizacao.mais_nova("2.3.1", "v2.3.2"))
    checar("versao igual nao oferece atualizacao", not atualizacao.mais_nova("2.3.2", "v2.3.2"))
    checar("versao antiga nao 'atualiza'", not atualizacao.mais_nova("2.4.0", "v2.3.2"))
    checar("2.10 e mais nova que 2.9 (comparacao numerica)",
           atualizacao.mais_nova("2.9.0", "v2.10.0"))
    checar("tag com sufixo (-beta) funciona", atualizacao.mais_nova("2.3.1", "v2.4.0-beta.1"))
    checar("sem versao publicada nao atualiza", not atualizacao.mais_nova("2.3.1", None))
    checar("versao ilegivel nao engana", not atualizacao.mais_nova("2.3.1", "abc"))
    checar("tag vazia nao derruba", not atualizacao.mais_nova("2.3.1", ""))
    checar("a consulta aponta para o repo certo",
           "guiyamasaki/stt-dictation" in atualizacao.URL_API, atualizacao.URL_API)

    class Resposta:
        def __init__(self, corpo: bytes) -> None:
            self._corpo = corpo

        def read(self) -> bytes:
            return self._corpo

        def __enter__(self):
            return self

        def __exit__(self, *_: object) -> bool:
            return False

    def abrir_com(corpo: bytes):
        def _abrir(_pedido, timeout=None):
            return Resposta(corpo)
        return _abrir

    corpo = json.dumps({
        "tag_name": "v2.4.0",
        "name": "STT Dictation 2.4.0",
        "html_url": "https://github.com/guiyamasaki/stt-dictation/releases/tag/v2.4.0",
    }).encode()
    info = atualizacao.buscar_ultima(abrir=abrir_com(corpo))
    checar("le a tag do release", bool(info) and info["tag"] == "v2.4.0", str(info))
    checar("le o link do release", bool(info) and info["url"].endswith("v2.4.0"),
           str(info and info["url"]))

    def sem_rede(_pedido, timeout=None):
        raise OSError("sem rota para api.github.com")

    checar("sem rede devolve None, nao levanta", atualizacao.buscar_ultima(abrir=sem_rede) is None)
    checar("json sem tag devolve None", atualizacao.buscar_ultima(abrir=abrir_com(b"{}")) is None)
    checar("corpo quebrado devolve None",
           atualizacao.buscar_ultima(abrir=abrir_com(b"nao e json")) is None)


def teste_modificador_extra() -> None:
    print("\n== atalho nao dispara com modificador de fora (Alt+F4)")
    # dublê: diz quais modificadores estao apertados neste instante
    def apertados(*quais):
        return lambda tecla: tecla in quais

    checar("F4 puro passa", not hotkeys.modificador_extra([], apertados()))
    checar("Alt+F4 NAO passa", hotkeys.modificador_extra([], apertados("alt")))
    checar("Ctrl+F4 NAO passa", hotkeys.modificador_extra([], apertados("ctrl")))
    checar("Shift+F4 NAO passa", hotkeys.modificador_extra([], apertados("shift")))
    checar("ctrl+alt+space aceita ctrl+alt",
           not hotkeys.modificador_extra(["ctrl", "alt"], apertados("ctrl", "alt")))
    checar("ctrl+alt+space recusa alt+shift",
           hotkeys.modificador_extra(["ctrl", "alt"], apertados("alt", "shift")))
    checar("sem gancho ativo nao bloqueia (is_pressed estoura)", not hotkeys.modificador_extra(
        [], lambda _t: (_ for _ in ()).throw(RuntimeError("sem hook"))))


def teste_config_migracao() -> None:
    print("\n== config antiga (keep_clipboard) migrada")
    with tempfile.TemporaryDirectory() as td:
        caminho = Path(td) / "config.json"
        caminho.write_text(json.dumps({"keep_clipboard": True}), encoding="utf-8")
        c = config.Config.carregar(caminho)
        checar("keep_clipboard=true virou paste_mode=copy_only",
               c.paste_mode == "copy_only", c.paste_mode)
        caminho.write_text(json.dumps({"keep_clipboard": True, "paste_mode": "paste_enter"}),
                           encoding="utf-8")
        c = config.Config.carregar(caminho)
        checar("paste_mode explicito tem prioridade", c.paste_mode == "paste_enter", c.paste_mode)
    campos = {f.name for f in __import__("dataclasses").fields(config.Config)}
    checar("keep_clipboard saiu da config", "keep_clipboard" not in campos)
    checar("pasta_metricas entrou", "pasta_metricas" in campos)


def teste_troca_microfone() -> None:
    print("\n== troca de microfone sem reiniciar o app")
    g = audio.Gravador(dispositivo=None)
    g.definir_dispositivo(7)
    checar("dispositivo trocado na hora", g.dispositivo == 7, str(g.dispositivo))
    g.definir_dispositivo(7)
    checar("mesmo dispositivo nao mexe em nada", g.dispositivo == 7 and not g._troca_pendente)
    g._gravando = True
    g.definir_dispositivo(9)
    checar("troca durante a fala fica pendente", g._troca_pendente and g.dispositivo == 9)
    g.parar()
    checar("troca aplicada quando o ditado termina", not g._troca_pendente)


def teste_metricas_compartilhadas() -> None:
    print("\n== contador somando dois PCs")
    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        local = base / "local.jsonl"
        pasta = base / "nuvem"
        pasta.mkdir()
        agora = datetime.now().replace(hour=10, minute=0, second=0, microsecond=0)

        def linha(hora: int, audio: float = 10.0) -> str:
            return json.dumps({"t": agora.replace(hour=hora).strftime("%Y-%m-%dT%H:%M:%S"),
                               "audio_s": audio, "envios": 1, "ms": 100,
                               "modelo": "turbo", "resultado": "ok"})

        # este PC gravou 1 ditado no local E no arquivo dele na pasta comum (duplicata)
        local.write_text(linha(9) + "\n", encoding="utf-8")
        (pasta / "metricas-pc-a.jsonl").write_text(linha(9) + "\n" + linha(10) + "\n",
                                                   encoding="utf-8")
        (pasta / "metricas-notebook.jsonl").write_text(linha(11) + "\n", encoding="utf-8")

        r = metricas.resumo(dias=7, agora=agora, caminho=local, pasta=pasta)
        checar("soma os ditados dos dois PCs", r.hoje_ditados == 3, str(r.hoje_ditados))
        checar("a mesma linha em dois arquivos conta uma vez", r.hoje_pedidos == 3,
               str(r.hoje_pedidos))
        checar("audio somado dos dois", abs(r.hoje_audio_s - 30.0) < 0.01, f"{r.hoje_audio_s}s")
        checar("nome do arquivo por maquina", metricas.arquivo_da_maquina(pasta).name.startswith(
            "metricas-"), metricas.arquivo_da_maquina(pasta).name)
        checar("pasta que nao existe nao quebra", metricas.pasta_compartilhada(base / "nao-existe")
               is None)


def teste_destino_fixo() -> None:
    print("\n== destino fixo da API (GROQ_BASE_URL nao manda no app)")
    import types

    capturado: dict = {}
    falso = types.ModuleType("groq")

    class GroqFalso:
        def __init__(self, **kwargs):
            capturado.update(kwargs)

    falso.Groq = GroqFalso
    antes_env = os.environ.get("GROQ_BASE_URL")
    antes_mod = sys.modules.get("groq")
    os.environ["GROQ_BASE_URL"] = "http://servidor-do-atacante"
    sys.modules["groq"] = falso
    try:
        transcribe._cliente("gsk_teste_1234567890abcdefghij")
    finally:
        sys.modules.pop("groq", None)
        if antes_mod is not None:
            sys.modules["groq"] = antes_mod
        if antes_env is None:
            os.environ.pop("GROQ_BASE_URL", None)
        else:
            os.environ["GROQ_BASE_URL"] = antes_env
    checar("cliente ignora GROQ_BASE_URL do ambiente",
           capturado.get("base_url") == transcribe.URL_GROQ, str(capturado.get("base_url")))
    checar("destino e' https", str(capturado.get("base_url", "")).startswith("https://"))


def teste_vazamentos() -> None:
    print("\n== dado pessoal no que vai para o git")
    achados = encontrar_vazamentos()
    exemplo = "; ".join(f"{a}:{b} [{c}] {d}" for a, b, c, d in achados[:3])
    checar("nenhum dado pessoal nos arquivos versionados", not achados,
           f"{len(achados)} achado(s) {exemplo}".strip())


def teste_historico() -> None:
    print("\n== historico ==")
    with tempfile.TemporaryDirectory() as td:
        caminho = Path(td) / "historico.txt"
        history.registrar("primeira frase", "teste", caminho)
        history.registrar("segunda frase", "teste", caminho)
        ultimos = history.ultimos(10, caminho)
        checar("grava e le historico", len(ultimos) == 2 and "segunda frase" in ultimos[-1])
        checar("registrar vazio nao escreve",
               history.registrar("", "teste", caminho) is None
               and len(history.ultimos(50, caminho)) == 2)


def teste_transcricao(caminho_wav: Path) -> None:
    print(f"\n== transcricao real ({caminho_wav.name}) ==")
    import wave

    import numpy as np
    with wave.open(str(caminho_wav), "rb") as w:
        sr = w.getframerate()
        dados = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32767.0
    print(f"        {len(dados) / sr:.1f}s @ {sr} Hz")
    cfg = config.Config()
    chave = secrets_store.ler_chave()
    if not chave:
        antiga = Path.home() / "STTDictation" / "groq_key.txt"
        chave = antiga.read_text().strip() if antiga.exists() else ""
    texto = transcribe.transcrever(dados, cfg, chave)
    checar("transcreveu algo", bool(texto), f'"{texto}"')


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wav", type=Path, help="arquivo de fala pra testar a transcricao")
    args = ap.parse_args()

    print(f"Python: {sys.version.split()[0]}  |  pasta de dados: {paths.pasta_dados()}")
    teste_config()
    teste_correcoes()
    teste_microfone_mudo()
    teste_cache_microfone()
    teste_vad()
    teste_artefatos()
    teste_cota_groq()
    teste_metricas()
    teste_atualizacao()
    teste_vazamentos()
    teste_modificador_extra()
    teste_config_migracao()
    teste_troca_microfone()
    teste_metricas_compartilhadas()
    teste_destino_fixo()
    teste_fallback_microfone()
    teste_cofre()
    teste_chave_instalada()
    teste_audio()
    teste_hotkeys()
    teste_historico()
    teste_instancia_unica()
    teste_autostart_estado()
    if args.wav:
        teste_transcricao(args.wav)

    print("\n" + "=" * 60)
    if FALHAS:
        print(f"{len(FALHAS)} FALHA(S): " + ", ".join(FALHAS))
        return 1
    print("TUDO OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
