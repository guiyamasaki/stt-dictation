"""Inicia o STT Dictation. E o mesmo ponto de entrada do atalho e do autostart."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from stt.app import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
