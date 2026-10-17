# Reinicia o app durante o desenvolvimento.
#   powershell -ExecutionPolicy Bypass -File tools\reiniciar.ps1
#   powershell -ExecutionPolicy Bypass -File tools\reiniciar.ps1 -AbrirConfig
param([switch]$AbrirConfig)

$raiz = Split-Path -Parent $PSScriptRoot
$pyw  = Join-Path $raiz ".venv\Scripts\pythonw.exe"
$argumentos = if ($AbrirConfig) { "run.py --config" } else { "run.py" }

if (-not (Test-Path $pyw)) { Write-Error "pythonw nao encontrado: $pyw"; exit 1 }

$alvos = Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
         Where-Object { $_.CommandLine -like "*$raiz*" }

foreach ($p in $alvos) {
    taskkill /F /PID $p.ProcessId | Out-Null
    Write-Output "parado PID $($p.ProcessId)"
}
if (-not $alvos) { Write-Output "nenhuma copia rodando" }

Start-Sleep -Seconds 2
Start-Process -FilePath $pyw -ArgumentList $argumentos -WorkingDirectory $raiz
Start-Sleep -Seconds 4
Write-Output "subiu: $argumentos"
