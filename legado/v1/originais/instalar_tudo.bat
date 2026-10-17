@echo off
cd /d "%~dp0"
echo ============================================
echo   STT Dictation - Instalador Unico
echo ============================================
echo.

python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERRO] Python nao encontrado.
    echo Execute pelo PowerShell ou instale Python.
    pause & exit /b 1
)
echo [1/3] Python OK

echo [2/3] Instalando dependencias...
python -m pip install --upgrade pip -q
python -m pip install groq sounddevice numpy keyboard pyperclip pystray pillow -q
if %errorlevel% neq 0 (echo [ERRO] Execute como Admin. & pause & exit /b 1)
echo       OK

findstr /C:"gsk_" groq_key.txt >nul 2>&1
if %errorlevel% neq 0 (
    echo [AVISO] Coloque sua chave Groq em groq_key.txt
    echo Crie em https://console.groq.com/keys
    start notepad groq_key.txt
    pause
)

echo [3/3] Criando atalhos...
cscript //nologo "%~dp0criar_atalhos.vbs" >nul
echo       OK

REM Iniciar
for /f "delims=" %%i in ('python -c "import sys; print(sys.executable.replace('python.exe','pythonw.exe'))"') do set PYW=%%i
start /b "" "%PYW%" stt_bandeja.py

echo.
echo ============================================
echo   Pronto! STT rodando na bandeja.
echo.
echo   Atalho "STT Dictation" na Area de Trabalho
echo   F2 = falar  |  Ctrl+Shift+Q = sair
echo ============================================
echo.
pause
