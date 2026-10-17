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
# nao usar $Instalado como variavel aqui: PowerShell nao diferencia maiusculas e
# isso bateria com o parametro -Instalado (que e um switch, nao aceita texto).
$exeInstalado = Join-Path $env:LOCALAPPDATA "Programs\STTDictation\STTDictation.exe"

# a copia do projeto roda como pythonw.exe com a pasta do projeto na linha de comando
$doProjeto = Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
             Where-Object { $_.CommandLine -like "*$raiz*" }
foreach ($p in $doProjeto) {
    Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
    Write-Output "encerrado (projeto) PID $($p.ProcessId)"
}

# o app instalado e um executavel proprio
$doInstalado = Get-Process STTDictation -ErrorAction SilentlyContinue
foreach ($p in $doInstalado) {
    Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
    Write-Output "encerrado (instalado) PID $($p.Id)"
}

if (-not $doProjeto -and -not $doInstalado) { Write-Output "nenhuma copia rodando" }

Start-Sleep -Seconds 2

if ($Instalado) {
    if (-not (Test-Path $exeInstalado)) {
        Write-Error "app instalado nao encontrado: $exeInstalado"
        exit 1
    }
    Start-Process -FilePath $exeInstalado -WorkingDirectory (Split-Path $exeInstalado)
    $qual = "instalado"
} else {
    if (-not (Test-Path $pyw)) {
        Write-Error "pythonw nao encontrado: $pyw"
        exit 1
    }
    $argumentos = if ($AbrirConfig) { "run.py --config" } else { "run.py" }
    Start-Process -FilePath $pyw -ArgumentList $argumentos -WorkingDirectory $raiz
    $qual = "projeto ($argumentos)"
}

Start-Sleep -Seconds 4
Write-Output "subiu: $qual"
