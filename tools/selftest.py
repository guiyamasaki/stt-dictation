"""Auto-teste do nucleo do STT Dictation.

Roda sem microfone e sem clicar em nada:
    python tools/selftest.py
    python tools/selftest.py --wav amostra.wav    # testa tambem a transcricao
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from stt import (  # noqa: E402
    audio,
    autostart,
    config,
    config_doc,
    history,
    hotkeys,
    paths,
    secrets_store,
    single_instance,
    transcribe,
    vad,
)

FALHAS: list[str] = []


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
    antiga = Path(r"C:\Users\gui_y\STTDictation\groq_key.txt")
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
        antiga = Path(r"C:\Users\gui_y\STTDictation\groq_key.txt")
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
