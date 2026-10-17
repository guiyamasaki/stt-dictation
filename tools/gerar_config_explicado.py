"""Regera o guia das configuracoes sem precisar abrir o app.

    python tools/gerar_config_explicado.py
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from stt import config, config_doc  # noqa: E402

cfg = config.Config.carregar()
caminho = config_doc.escrever(cfg)
print("guia gerado:", caminho)
print(f"{len(config.documentacao())} parametros documentados")
