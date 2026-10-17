# Reinicia o app durante o desenvolvimento.
#   powershell -ExecutionPolicy Bypass -File tools\reiniciar.ps1
#   powershell -ExecutionPolicy Bypass -File tools\reiniciar.ps1 -AbrirConfig
#   powershell -ExecutionPolicy Bypass -File tools\reiniciar.ps1 -Instalado
#
# Encerra SEMPRE as duas copias possiveis (a do projeto e a instalada), porque a
# trava de instancia unica impede uma de subir enquanto a outra estiver rodando.
param([switch]$AbrirConfig, [switch]$Instalado)

$raiz = Split-Path -Parent $PSScriptRoot
$pyw  = Join-Path $raiz ".venv\Scripts\pythonw.exe"
$instalado = Join-Path $env:LOCALAPPDATA "Programs\STTDictation\STTDictation.exe"

$alvos = Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
         Where-Object { $_.CommandLine -like "*$raiz*" }
foreach ($p in $alvos) {
    taskkill /F /PID $p.ProcessId | Out-Null
    Write-Output "encerrado (projeto) PID $($p.ProcessId)"
}

$rodando = Get-Process STTDictation -ErrorAction SilentlyContinue
if ($rodando) {
    $rodando | Stop-Process -Force
    Write-Output "encerrado (instalado) PID $($rodando.Id -join ', ')"
}

if (-not $alvos -and -not $rodando) { Write-Output "nenhuma copia rodando" }

Start-Sleep -Seconds 2

if ($Instalado) {
    if (-not (Test-Path $instalado)) { Write-Error "app instalado nao encontrado: $instalado"; exit 1 }
    Start-Process -FilePath $instalado -WorkingDirectory (Split-Path $instalado)
    $argumentos = "instalado"
} else {
    if (-not (Test-Path $pyw)) { Write-Error "pythonw nao encontrado: $pyw"; exit 1 }
    $argumentos = if ($AbrirConfig) { "run.py --config" } else { "run.py" }
    Start-Process -FilePath $pyw -ArgumentList $argumentos -WorkingDirectory $raiz
}

Start-Sleep -Seconds 4
Write-Output "subiu: $argumentos"
