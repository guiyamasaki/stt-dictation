# Cria/recria os atalhos do STT Dictation (Area de Trabalho + Inicializacao).
# Rodar: powershell -ExecutionPolicy Bypass -File criar_atalhos.ps1
$ErrorActionPreference = "Stop"

$dest = $PSScriptRoot
$pyw  = Join-Path $dest "venv\Scripts\pythonw.exe"
$app  = Join-Path $dest "stt_bandeja.py"
$ico  = Join-Path $dest "icone.ico"

if (-not (Test-Path $pyw)) { Write-Error "pythonw do venv nao encontrado: $pyw"; exit 1 }

$ws = New-Object -ComObject WScript.Shell

foreach ($pasta in @("Desktop", "Startup")) {
    $dir = $ws.SpecialFolders($pasta)
    $caminho = Join-Path $dir "STT Dictation.lnk"
    $lnk = $ws.CreateShortcut($caminho)
    $lnk.TargetPath       = $pyw
    $lnk.Arguments        = '"' + $app + '"'
    $lnk.WorkingDirectory = $dest
    $lnk.WindowStyle      = 7          # minimizado (sem janela preta)
    $lnk.Description      = "STT Dictation - F4 = falar, Ctrl+Shift+Q = sair"
    if (Test-Path $ico) { $lnk.IconLocation = "$ico,0" }
    $lnk.Save()
    Write-Output "$pasta -> $caminho"
}
Write-Output "OK"
