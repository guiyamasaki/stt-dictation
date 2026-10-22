"""Gera build/versao_info.txt (Propriedades do .exe) a partir de stt.__version__.

Antes esse arquivo era escrito a mao e ficou parado em 2.0.0.0: o app era 2.2.2 e o
Windows mostrava 2.0.0.0 em Propriedades -> Detalhes. Agora a versao sai de um lugar so.
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from stt import __version__  # noqa: E402

DESTINO = RAIZ / "build" / "versao_info.txt"


def _tupla(versao: str) -> tuple[int, int, int, int]:
    partes: list[int] = []
    for pedaco in versao.split("."):
        digitos = "".join(c for c in pedaco if c.isdigit())
        partes.append(int(digitos) if digitos else 0)
    while len(partes) < 4:
        partes.append(0)
    return tuple(partes[:4])  # type: ignore[return-value]


CONTEUDO = f"""# Propriedades do executavel (botao direito -> Propriedades -> Detalhes).
# Formato exigido pelo PyInstaller (version_file).
# GERADO por tools/gerar_versao_info.py — nao edite a mao.
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={_tupla(__version__)},
    prodvers={_tupla(__version__)},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
    ),
  kids=[
    StringFileInfo(
      [
      StringTable(
        '040904B0',
        [StringStruct('CompanyName', 'Guilherme Yamasaki'),
        StringStruct('FileDescription', 'STT Dictation - ditado por voz'),
        StringStruct('FileVersion', '{__version__}'),
        StringStruct('InternalName', 'STTDictation'),
        StringStruct('LegalCopyright', 'Uso pessoal'),
        StringStruct('OriginalFilename', 'STTDictation.exe'),
        StringStruct('ProductName', 'STT Dictation'),
        StringStruct('ProductVersion', '{__version__}')])
      ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""

if __name__ == "__main__":
    DESTINO.write_text(CONTEUDO, encoding="utf-8")
    print(f"gerado: {DESTINO}")
    print(f"versao: {__version__} -> {_tupla(__version__)}")
