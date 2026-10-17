"""Gera build/instalador.iss (receita do Inno Setup) com codificacao UTF-8 COM BOM.

O Inno Setup aceita UTF-8, mas sem o BOM ele pode misturar a codificacao e quebrar
acentos. Gerar por aqui garante o BOM e uma fonte unica de verdade para a versao.
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from stt import __version__  # noqa: E402

ISS = RAIZ / "build" / "instalador.iss"

CONTEUDO = f'''\
; ============================================================
;  Instalador do STT Dictation  (Inno Setup 6)
;  GERADO por tools/gerar_instalador.py — nao edite a mao.
;  Compilar:  "ISCC.exe" build\\instalador.iss
; ============================================================

#define MeuNome "STT Dictation"
#define MinhaVersao "{__version__}"
#define MeuExe "STTDictation.exe"

[Setup]
AppId={{{{8F2C1E24-6A7B-4C9D-9F31-5B7E0A2D4C88}}
AppName={{#MeuNome}}
AppVersion={{#MinhaVersao}}
AppVerName={{#MeuNome}} {{#MinhaVersao}}
AppPublisher=Guilherme Yamasaki
AppComments=Ditado por voz: segure a tecla, fale e solte.
DefaultDirName={{localappdata}}\\Programs\\STTDictation
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\\dist
OutputBaseFilename=STT-Dictation-Setup-{{#MinhaVersao}}
SetupIconFile=..\\assets\\icone.ico
UninstallDisplayIcon={{app}}\\{{#MeuExe}}
UninstallDisplayName={{#MeuNome}}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
AppMutex=Local\\STTDictation_instancia_unica
VersionInfoVersion={__version__}.0
VersionInfoProductName={{#MeuNome}}
VersionInfoDescription=Instalador do {{#MeuNome}}
VersionInfoCompany=Guilherme Yamasaki
VersionInfoCopyright=Uso pessoal

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Area de Trabalho"; GroupDescription: "Atalhos:"

[Files]
Source: "..\\dist\\STTDictation\\*"; DestDir: "{{app}}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{{userprograms}}\\STT Dictation\\{{#MeuNome}}"; Filename: "{{app}}\\{{#MeuExe}}"
Name: "{{userprograms}}\\STT Dictation\\Configuracoes do {{#MeuNome}}"; Filename: "{{app}}\\{{#MeuExe}}"; Parameters: "--config"
Name: "{{userprograms}}\\STT Dictation\\Desinstalar o {{#MeuNome}}"; Filename: "{{uninstallexe}}"
Name: "{{autodesktop}}\\{{#MeuNome}}"; Filename: "{{app}}\\{{#MeuExe}}"; Tasks: desktopicon
Name: "{{autodesktop}}\\Configuracoes do {{#MeuNome}}"; Filename: "{{app}}\\{{#MeuExe}}"; Parameters: "--config"; Tasks: desktopicon

[Run]
Filename: "{{app}}\\{{#MeuExe}}"; Description: "Abrir o {{#MeuNome}} agora"; Flags: nowait postinstall skipifsilent

[Code]
var
  PastaV1: String;
  TemChaveEmTextoPuro: Boolean;

{{ VER_DETECCAO }}

function InitializeSetup(): Boolean;
begin
  Result := True;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  mensagem: String;
begin
  if CurStep = ssPostInstall then
  begin
    PastaV1 := ProcurarVersaoAntiga();
    if PastaV1 <> '' then
    begin
      mensagem := 'Encontrei uma instalacao antiga (a versao 1) nesta pasta:' + #13#10 + #13#10 +
                  PastaV1 + #13#10 + #13#10;
      if TemChaveEmTextoPuro then
        mensagem := mensagem +
          'ATENCAO: dentro dela existe um arquivo groq_key.txt com a sua chave da API EM TEXTO PURO.' + #13#10 +
          'O app novo ja importa essa chave para o Cofre do Windows no primeiro uso.' + #13#10 +
          'Depois de confirmar que esta tudo funcionando, apague a pasta antiga. De preferencia,' + #13#10 +
          'gere tambem uma chave nova no console da Groq e invalide a antiga.' + #13#10 + #13#10;
      mensagem := mensagem +
        'NADA foi apagado: esta instalacao apenas avisa. Os atalhos antigos podem continuar' + #13#10 +
        'apontando para a versao antiga - se voce vir dois icones na bandeja, encerre o antigo.';
      MsgBox(mensagem, mbInformation, MB_OK);
    end;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
  begin
    RegDeleteValue(HKCU, 'Software\\Microsoft\\Windows\\CurrentVersion\\Run', 'STTDictation');
    if MsgBox('Quer apagar tambem as configuracoes, a chave guardada e o historico?',
              mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{{userappdata}}\\STTDictation'), True, True, True);
  end;
end;
'''

DETECCAO = '''\
function LerPastaDoAtalho(const caminho: String): String;
var
  ws: Variant;
  atalho: Variant;
begin
  Result := '';
  if not FileExists(caminho) then
    exit;
  try
    ws := CreateOleObject('WScript.Shell');
    atalho := ws.CreateShortcut(caminho);
    Result := atalho.WorkingDirectory;
  except
    Result := '';
  end;
end;

function ProcurarVersaoAntiga(): String;
var
  candidatos: array[0..1] of String;
  pasta: String;
  i: Integer;
begin
  Result := '';
  TemChaveEmTextoPuro := False;
  candidatos[0] := ExpandConstant('{userdesktop}') + '\\STT Dictation.lnk';
  candidatos[1] := ExpandConstant('{userstartup}') + '\\STT Dictation.lnk';

  for i := 0 to 1 do
  begin
    pasta := LerPastaDoAtalho(candidatos[i]);
    if pasta = '' then
      continue;
    { so conta como v1 se realmente tiver o script da versao antiga na pasta }
    if FileExists(pasta + '\\stt_bandeja.py') then
    begin
      TemChaveEmTextoPuro := FileExists(pasta + '\\groq_key.txt');
      Result := pasta;
      exit;
    end;
  end;
end;
'''

texto = CONTEUDO.replace("{ VER_DETECCAO }", DETECCAO)
ISS.write_text(texto, encoding="utf-8-sig")
print("gerado:", ISS)
print("versao:", __version__)
