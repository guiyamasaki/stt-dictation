# Cria o atalho do STT Dictation na Area de Trabalho (v2) e remove o atalho antigo (v1).
# O "iniciar com o Windows" NAO usa atalho: e a chave Run do usuario (menu da bandeja).
# Rodar: powershell -ExecutionPolicy Bypass -File tools\criar_atalhos.ps1
$ErrorActionPreference = "Stop"

$raiz = Split-Path -Parent $PSScriptRoot
$pyw  = Join-Path $raiz ".venv\Scripts\pythonw.exe"
$run  = Join-Path $raiz "run.py"
$ico  = Join-Path $raiz "assets\icone.ico"

if (-not (Test-Path $pyw)) { Write-Error "pythonw do venv nao encontrado: $pyw"; exit 1 }

$ws = New-Object -ComObject WScript.Shell
$desktop = $ws.SpecialFolders("Desktop")

$caminho = Join-Path $desktop "STT Dictation.lnk"
$lnk = $ws.CreateShortcut($caminho)
$lnk.TargetPath       = $pyw
$lnk.Arguments        = '"' + $run + '"'
$lnk.WorkingDirectory = $raiz
$lnk.WindowStyle      = 7
$lnk.Description      = "STT Dictation - F4 = falar, Ctrl+Shift+Q = sair"
if (Test-Path $ico) { $lnk.IconLocation = "$ico,0" }
$lnk.Save()
Write-Output "atalho criado: $caminho"

# remove o atalho de inicializacao da v1 (o "iniciar com o Windows" agora e a chave Run)
# ATENCAO: nao mexer no atalho da Area de Trabalho aqui — e o mesmo caminho que acabamos de criar.
$ws2 = New-Object -ComObject WScript.Shell
$inicializacao = $ws2.SpecialFolders("Startup")
$velho_inicio = Join-Path $inicializacao "STT Dictation.lnk"
if (Test-Path $velho_inicio) {
    Remove-Item $velho_inicio -Force
    Write-Output "atalho de inicializacao da v1 removido: $velho_inicio"
}
Write-Output "OK"
