# Compila o executavel, TESTA o executavel e monta o pacote portatil.
#   powershell -ExecutionPolicy Bypass -File build\build.ps1
#   powershell -ExecutionPolicy Bypass -File build\build.ps1 -PularTeste
param([switch]$PularTeste)

$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
$py   = Join-Path $raiz ".venv\Scripts\python.exe"

if (-not (Test-Path $py)) { throw "ambiente virtual nao encontrado: $py" }

$versao = (& $py -c "import sys; sys.path.insert(0,'src'); from stt import __version__; print(__version__)").Trim()
Write-Output "=========================================="
Write-Output " STT Dictation - build $versao"
Write-Output "=========================================="

Write-Output "[1/4] limpando compilacoes anteriores"
Remove-Item -Recurse -Force "$raiz\build\_pyinstaller", "$raiz\dist" -ErrorAction SilentlyContinue

Write-Output "  atualizando a versao das propriedades do .exe"
& $py "$raiz\tools\gerar_versao_info.py" | Select-Object -Last 1

# a receita do instalador tambem sai de __version__: sem isso, um bump gerava .exe novo
# com instalador de versao antiga (o nome do Setup e o AppVersion ficavam para tras)
Write-Output "  atualizando a receita do instalador"
& $py "$raiz\tools\gerar_instalador.py" | Select-Object -Last 1

Write-Output "[2/4] compilando (leva de 1 a 2 minutos)"
& $py -m PyInstaller --noconfirm --clean `
    --workpath "$raiz\build\_pyinstaller" `
    --distpath "$raiz\dist" `
    "$raiz\build\stt.spec" | Select-Object -Last 2

$exe = "$raiz\dist\STTDictation\STTDictation.exe"
if (-not (Test-Path $exe)) { throw "o executavel nao foi gerado" }

if (-not $PularTeste) {
    Write-Output "[3/4] testando o executavel (--diagnostico: nao registra teclas)"
    $diag = Join-Path $env:APPDATA "STTDictation\diagnostico.txt"
    Remove-Item $diag -ErrorAction SilentlyContinue
    Start-Process -FilePath $exe -ArgumentList "--diagnostico" -Wait -WindowStyle Hidden
    Start-Sleep -Seconds 1
    if (-not (Test-Path $diag)) { throw "o executavel nao gerou o relatorio de diagnostico" }
    $relatorio = Get-Content $diag -Raw
    Write-Output $relatorio
    if ($relatorio -match "FALHA") { throw "o autodiagnostico do executavel FALHOU (veja o relatorio acima)" }
    Write-Output "  -> executavel OK"
} else {
    Write-Output "[3/4] teste do executavel pulado (-PularTeste)"
}

Write-Output "[4/4] montando o pacote portatil (com o marcador portatil.txt)"
$palco = "$raiz\build\_portatil"
Remove-Item -Recurse -Force $palco -ErrorAction SilentlyContinue
Copy-Item -Recurse "$raiz\dist\STTDictation" $palco
Set-Content -Path "$palco\portatil.txt" -Encoding UTF8 -Value @"
Modo portatil do STT Dictation.
Com este arquivo aqui, o app guarda configuracao, chave e historico na pasta
'dados' ao lado do executavel, em vez de usar o %APPDATA%.
Apague este arquivo para voltar a usar o %APPDATA%.
"@
$zip = "$raiz\dist\STT-Dictation-portatil-$versao.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path "$palco\*" -DestinationPath $zip -CompressionLevel Optimal
Remove-Item -Recurse -Force $palco

Write-Output ""
Write-Output "=========================================="
Write-Output " pronto:"
$tamanhoPasta = "{0:N0} MB" -f ((Get-ChildItem "$raiz\dist\STTDictation" -Recurse | Measure-Object Length -Sum).Sum / 1MB)
$tamanhoZip   = "{0:N0} MB" -f ((Get-Item $zip).Length / 1MB)
Write-Output "   pasta:   dist\STTDictation  ($tamanhoPasta)"
Write-Output "   portatil: dist\STT-Dictation-portatil-$versao.zip  ($tamanhoZip)"
Write-Output ""
Write-Output "   SHA256 do zip: $((Get-FileHash $zip -Algorithm SHA256).Hash)"
Write-Output "   SHA256 do exe: $((Get-FileHash $exe -Algorithm SHA256).Hash)"
Write-Output "=========================================="
