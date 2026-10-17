# -*- mode: python ; coding: utf-8 -*-
"""Receita de build do STT Dictation (PyInstaller).

Rodar pelo script (recomendado):
    powershell -ExecutionPolicy Bypass -File build\\build.ps1

Ou direto:
    .venv\\Scripts\\python.exe -m PyInstaller --noconfirm build\\stt.spec
"""
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

RAIZ = Path(SPECPATH).parent            # raiz do projeto (SPECPATH vem do PyInstaller)
PYTHON_BASE = Path(sys.base_prefix)     # ...\anaconda3 (o Python base do venv)

# Estas DLLs o PyInstaller NAO encontra sozinho dentro do Anaconda. Sem elas o
# executavel congelado quebra com "DLL load failed while importing _ctypes"
# (e depois _tkinter e _ssl). Ver docs/00-STATUS.md.
DLLS_EXTRAS = [
    "ffi.dll", "ffi-8.dll",                     # _ctypes / libffi
    "tcl86t.dll", "tk86t.dll",                  # tkinter
    "libssl-3-x64.dll", "libcrypto-3-x64.dll",  # groq/httpx (HTTPS)
]
PASTAS_DE_ONDE_VEM = [PYTHON_BASE / "Library" / "bin", PYTHON_BASE / "DLLs"]

binarios = []
for nome in DLLS_EXTRAS:
    for pasta in PASTAS_DE_ONDE_VEM:
        if (pasta / nome).exists():
            binarios.append((str(pasta / nome), "."))
            break
    else:
        print(f"AVISO: nao encontrei {nome} — o executavel pode falhar ao iniciar")

datas = [(str(RAIZ / "assets"), "assets")]
datas += collect_data_files("sv_ttk")   # o tema precisa dos arquivos .tcl

a = Analysis(
    [str(RAIZ / "run.py")],
    pathex=[str(RAIZ / "src")],
    binaries=binarios,
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "setuptools", "pip", "wheel"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="STTDictation",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,                       # sem janela preta ao abrir
    disable_windowed_traceback=False,
    icon=str(RAIZ / "assets" / "icone.ico"),
    version=str(RAIZ / "build" / "versao_info.txt"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="STTDictation",
)
