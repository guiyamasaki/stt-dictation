"""Gera o guia `config-explicado.md` a partir da documentacao dos campos da Config.

Assim o guia nunca fica desatualizado: ele e gerado do mesmo lugar onde os
parametros sao definidos.
"""
from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from . import config as cfg_mod
from . import paths

log = logging.getLogger(__name__)


def _mostrar(valor) -> str:
    if isinstance(valor, bool):
        return "true" if valor else "false"
    if valor == "":
        return "(vazio)"
    return str(valor)


def gerar_markdown(cfg: cfg_mod.Config) -> str:
    linhas = [
        "# Configurações do STT Dictation",
        "",
        f"_Gerado automaticamente em {datetime.now():%d/%m/%Y às %H:%M} — não precisa editar este arquivo._",
        "",
        "Para mudar qualquer coisa: edite o **config.json**, salve, e use **Recarregar configuração**",
        "no menu do ícone da bandeja. (Na próxima fase isso vira uma janela com botões.)",
        "",
        f"- Arquivo de configuração: `{paths.arquivo_config()}`",
        f"- Pasta de dados: `{paths.pasta_dados()}`",
        f"- Log: `{paths.arquivo_log()}`",
        "",
        "## Parâmetros",
        "",
        "| Parâmetro | Valor atual | Padrão | O que faz | Valores aceitos |",
        "|---|---|---|---|---|",
    ]
    for item in cfg_mod.documentacao():
        atual = _mostrar(getattr(cfg, item["nome"]))
        padrao = _mostrar(item["padrao"])
        doc = " ".join(item["doc"].split())
        linhas.append(
            f"| `{item['nome']}` | `{atual}` | `{padrao}` | {doc} | {item['valores'] or '—'} |"
        )
    linhas += [
        "",
        "## Receitas rápidas",
        "",
        "| Quero… | Mude isto |",
        "|---|---|",
        "| Não escutar bipe nenhum | `beep_volume` = `0` |",
        "| Bipe mais discreto ainda | `beep_volume` = `0.02` |",
        "| Bipe mais grave e curto | `beep_freq_hz` = `400`, `beep_ms` = `80` |",
        "| Falar com outra tecla | `hotkey` = `f2` (ou `ctrl+alt+d`) |",
        "| Que ele aperte Enter sozinho | `paste_mode` = `paste_enter` |",
        "| Só copiar, nunca colar | `paste_mode` = `copy_only` |",
        "| Ensinar nomes próprios e jargões | `context_prompt` = `Kingdom Come Deliverance, Roblox` |",
        "| Usar outro microfone | `input_device` = `QCY H3` (trecho do nome) |",
        "| Guardar histórico dos ditados | `save_history` = `true` |",
        "| Abrir junto com o Windows | `start_with_windows` = `true` |",
        "",
        "> Dica: depois de editar, se digitar algo inválido o app avisa no log e usa o padrão — ele não quebra.",
        "",
    ]
    return "\n".join(linhas)


def escrever(cfg: cfg_mod.Config, caminho: Path | None = None) -> Path:
    caminho = caminho or paths.arquivo_explicado()
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(gerar_markdown(cfg), encoding="utf-8")
    log.info("guia das configuracoes atualizado em %s", caminho)
    return caminho
