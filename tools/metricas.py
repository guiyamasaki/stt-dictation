"""Mostra o resumo do contador de uso — o mesmo numero da aba Estatisticas.

    python tools/metricas.py
    python tools/metricas.py --dias 30
    python tools/metricas.py --json        # para jogar numa planilha
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from stt import metricas  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Resumo do uso do STT Dictation")
    ap.add_argument("--dias", type=int, default=7, help="janela do resumo (padrao: 7)")
    ap.add_argument("--json", action="store_true", help="saida em JSON (para planilha)")
    args = ap.parse_args()

    r = metricas.resumo(dias=args.dias)
    if args.json:
        dados = asdict(r)
        dados.pop("arquivo", None)
        dados["agora"] = r.agora.strftime("%Y-%m-%dT%H:%M:%S")
        dados.update({
            "cota_pct": r.cota_pct,
            "audio_pct": r.audio_pct,
            "hora_pct": r.hora_pct,
            "horario_estimado": r.horario_estimado,
        })
        print(json.dumps(dados, ensure_ascii=False, indent=2))
        return 0

    print(metricas.texto(r))
    print(f"\narquivo: {metricas.arquivo()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
