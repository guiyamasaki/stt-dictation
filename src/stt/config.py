"""Configuracao do usuario: lida/gravada em %APPDATA%\\STTDictation\\config.json.

Cada campo carrega a sua propria documentacao (metadata) — e dessa documentacao
que sai o guia `config-explicado.md` e, na fase 2, as dicas da interface grafica.
Fonte unica da verdade: mudar o campo aqui muda o guia automaticamente.
"""
from __future__ import annotations

import contextlib
import json
import logging
import os
import tempfile
from dataclasses import asdict, dataclass, field, fields, replace
from pathlib import Path

from . import paths

log = logging.getLogger(__name__)

MODOS_COLAGEM = ("paste", "paste_enter", "copy_only")
MODELOS = ("whisper-large-v3-turbo", "whisper-large-v3")


def _campo(padrao, doc: str, valores: str = ""):
    return field(default=padrao, metadata={"doc": doc, "valores": valores})


@dataclass
class Config:
    """Todas as opcoes do app. Os valores aqui sao o padrao de fabrica."""

    hotkey: str = _campo(
        "f4",
        "Tecla que você segura para falar. Vale qualquer tecla ou combinação.",
        "ex: f4 · f2 · ctrl+alt+d · ctrl+shift+space",
    )
    paste_mode: str = _campo(
        "paste",
        "O que fazer com o texto depois de transcrever. `paste` = cola e não aperta nada; "
        "`paste_enter` = cola e aperta Enter; `copy_only` = só copia, não cola.",
        "paste · paste_enter · copy_only",
    )
    model: str = _campo(
        "whisper-large-v3-turbo",
        "Modelo da Groq. `turbo` é bem mais rápido e barato; `large-v3` erra menos em áudio difícil.",
        "whisper-large-v3-turbo · whisper-large-v3",
    )
    language: str = _campo(
        "pt",
        "Idioma da fala. Deixar vazio ('') faz o Whisper detectar sozinho.",
        "pt · en · es · (vazio para automático)",
    )
    context_prompt: str = _campo(
        "",
        "Nomes próprios e jargões que você usa, para o Whisper acertar. "
        "Ex de uso: 'Kingdom Come Deliverance, Roblox, Groq, RTSS'.",
        "texto livre",
    )
    correcoes: str = _campo(
        "",
        "Regras de correção aplicadas depois de transcrever, uma por linha, no formato "
        "`errado = certo`. Serve para nomes que o Whisper insiste em errar (ex: Dira = Jira). "
        "Casa a palavra inteira, sem diferenciar maiúsculas, e aceita expressões de duas "
        "palavras (ex: de Giaji = DigiAge).",
        "ex: Dira = Jira",
    )
    input_device: str = _campo(
        "",
        "Trecho do nome do microfone. Vazio = usa o padrão do Windows.",
        "ex: QCY H3 · (vazio para o padrão)",
    )
    beep: bool = _campo(True, "Toca um bipe quando o microfone começa a captar de verdade.", "true · false")
    beep_volume: float = _campo(
        0.05,
        "Volume do bipe. 0 deixa mudo. 0.05 é bem discreto; 0.2 já se ouve por cima de jogo.",
        "0.0 a 1.0",
    )
    beep_freq_hz: int = _campo(
        500, "Tom do bipe. Mais grave (400-600) soa mais suave; mais agudo chama mais atenção.",
        "200 a 3000",
    )
    beep_ms: int = _campo(120, "Duração do bipe em milissegundos.", "20 a 500")
    pre_roll_ms: int = _campo(
        700,
        "Áudio guardado no buffer ANTES da tecla ser apertada. Só tem efeito se `warm_seconds` for maior que 0, "
        "porque depende do microfone já estar aberto.",
        "0 a 3000",
    )
    warm_seconds: int = _campo(
        0,
        "Quanto tempo o microfone fica aberto DEPOIS de você soltar a tecla. 0 = fecha na hora "
        "(recomendado em headset Bluetooth, que cai para o áudio ruim enquanto o mic está aberto). "
        "Valores altos deixam o próximo ditado instantâneo, mas mantêm o áudio ruim durante esse tempo.",
        "0 a 600",
    )
    min_duration_s: float = _campo(0.4, "Gravações mais curtas que isso são descartadas sem chamar a API.", "0.05 a 10")
    silence_threshold: float = _campo(
        0.008,
        "Se o pico do áudio ficar abaixo disso, é considerado silêncio e nem é enviado — "
        "evita o Whisper inventar frases do nada.",
        "0.0 a 0.2",
    )
    vad: bool = _campo(
        True,
        "Corta o silêncio do começo e do fim da gravação antes de enviar. Ligado, evita o "
        "Whisper inventar frase no silêncio (\"Legenda Adriana Zanotto\", \"Obrigado.\") em "
        "ditado longo, e ainda deixa o áudio menor para enviar.",
        "true · false",
    )
    vad_folga_ms: int = _campo(
        200,
        "Quanto de áudio fica antes e depois da fala quando o silêncio é cortado. Serve para "
        "não comer o ataque da primeira palavra nem a última sílaba.",
        "50 a 1000",
    )
    vad_piso_min: float = _campo(
        0.0008,
        "Nível mínimo (RMS) para considerar que existe fala. Silêncio de sala com microfone bom "
        "mede ~0.0002 e o chiado de headset Bluetooth fica parecido — abaixo disto é ruído, não voz.",
        "0.0002 a 0.01",
    )
    filtrar_artefatos: bool = _campo(
        True,
        "Remove do texto as frases que são crédito de legenda inventado pelo Whisper "
        "(ex: \"Legenda Adriana Zanotto\"). A rede de segurança do VAD.",
        "true · false",
    )
    artefatos: str = _campo(
        "",
        "Padrões extras (expressões regulares, uma por linha) para descartar frases inventadas "
        "no silêncio. Linhas com # são ignoradas.",
        "ex: ^transcri[çc][ãa]o de",
    )
    max_duration_s: int = _campo(120, "Corte de segurança: gravações maiores que isso são interrompidas.", "5 a 600")
    save_history: bool = _campo(
        False,
        "Guarda o texto de cada ditado em historico.txt (na pasta de dados). Desligado por padrão por privacidade.",
        "true · false",
    )
    salvar_metricas: bool = _campo(
        True,
        "Conta o uso em metricas.jsonl (na pasta de dados): data, segundos de áudio, número de "
        "pedidos e tempo de resposta de cada ditado. **Não guarda o que você falou** — é o que "
        "mostra na aba Estatísticas o quanto da cota da Groq (100 ditados e 2 h de áudio por dia) "
        "já foi usado.",
        "true · false",
    )
    theme: str = _campo(
        "auto",
        "Aparência do app. No automático ele segue o tema do Windows — se o sistema está escuro, "
        "o app fica escuro.",
        "auto · light · dark",
    )
    start_with_windows: bool = _campo(
        False,
        "Inicia junto com o Windows. O app sincroniza esta opção com a chave Run do usuário a cada boot.",
        "true · false",
    )
    pasta_metricas: str = _campo(
        "",
        "Pasta comum entre PCs para somar o contador de uso (ex.: uma pasta do OneDrive). Vazia = conta só "
        "este PC. Cada PC grava o próprio arquivo dentro dela, então nada é sobrescrito.",
        "caminho de pasta · vazio",
    )

    # ── validacao / normalizacao ─────────────────────────────────────────
    def normalizar(self) -> Config:
        c = replace(self)
        if c.paste_mode not in MODOS_COLAGEM:
            log.warning("paste_mode invalido (%s), usando 'paste'", c.paste_mode)
            c.paste_mode = "paste"
        if c.model not in MODELOS:
            log.warning("modelo desconhecido (%s), usando turbo", c.model)
            c.model = MODELOS[0]
        if not c.hotkey.strip():
            c.hotkey = "f4"
        c.hotkey = c.hotkey.strip().lower()
        c.pre_roll_ms = max(0, min(3000, int(c.pre_roll_ms)))
        c.warm_seconds = max(0, min(600, int(c.warm_seconds)))
        c.beep_volume = max(0.0, min(1.0, float(c.beep_volume)))
        c.beep_freq_hz = max(200, min(3000, int(c.beep_freq_hz)))
        c.beep_ms = max(20, min(500, int(c.beep_ms)))
        c.min_duration_s = max(0.05, float(c.min_duration_s))
        c.silence_threshold = max(0.0, min(0.2, float(c.silence_threshold)))
        c.vad_folga_ms = max(50, min(1000, int(c.vad_folga_ms)))
        c.vad_piso_min = max(0.0002, min(0.01, float(c.vad_piso_min)))
        c.max_duration_s = max(5, int(c.max_duration_s))
        if c.theme not in ("auto", "light", "dark"):
            log.warning("tema invalido (%s), usando automatico", c.theme)
            c.theme = "auto"
        return c

    # ── disco ────────────────────────────────────────────────────────────
    @classmethod
    def carregar(cls, caminho: Path | None = None) -> Config:
        caminho = caminho or paths.arquivo_config()
        if not caminho.exists():
            log.info("config nao existe ainda, usando padroes (%s)", caminho)
            return cls().normalizar()
        try:
            dados = json.loads(caminho.read_text(encoding="utf-8"))
        except Exception:
            log.exception("config ilegivel (%s), usando padroes", caminho)
            return cls().normalizar()
        conhecidos = {f.name for f in fields(cls)}
        filtrado = {k: v for k, v in dados.items() if k in conhecidos}
        # migracao: `keep_clipboard` existiu ate a 2.4.x e virou paste_mode="copy_only" (2.5.0)
        if dados.get("keep_clipboard") is True and "paste_mode" not in dados:
            filtrado["paste_mode"] = "copy_only"
            log.info("config antiga: keep_clipboard migrado para paste_mode=copy_only")
        ignorados = set(dados) - conhecidos - {"keep_clipboard"}
        if ignorados:
            log.info("chaves ignoradas na config: %s", sorted(ignorados))
        try:
            return cls(**filtrado).normalizar()
        except Exception:
            log.exception("config com valores invalidos (%s), usando padroes", caminho)
            return cls().normalizar()

    def salvar(self, caminho: Path | None = None) -> Path:
        caminho = caminho or paths.arquivo_config()
        caminho.parent.mkdir(parents=True, exist_ok=True)
        dados = json.dumps(asdict(self), indent=2, ensure_ascii=False) + "\n"
        # gravacao atomica: nunca deixa um config pela metade se algo falhar
        fd, tmp = tempfile.mkstemp(dir=str(caminho.parent), prefix=".config-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(dados)
            os.replace(tmp, caminho)
        except Exception:
            with contextlib.suppress(OSError):
                os.unlink(tmp)
            raise
        log.info("config salva em %s", caminho)
        return caminho

    def com(self, **mudancas) -> Config:
        """Copia com mudancas aplicadas e normalizadas (usado pela interface)."""
        return replace(self, **mudancas).normalizar()


def documentacao() -> list[dict]:
    """Nome, tipo, padrao, explicacao e valores aceitos de cada parametro."""
    saida = []
    for f in fields(Config):
        saida.append({
            "nome": f.name,
            "tipo": str(f.type),
            "padrao": f.default,
            "doc": f.metadata.get("doc", ""),
            "valores": f.metadata.get("valores", ""),
        })
    return saida
