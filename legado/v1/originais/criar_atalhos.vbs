' STT Dictation - Criar Atalhos
' Nao precisa mexer, o instalar_tudo.bat chama isso.

Set WS = CreateObject("WScript.Shell")
Set FSO = CreateObject("Scripting.FileSystemObject")

WD = FSO.GetParentFolderName(WScript.ScriptFullName)

' Tenta achar pythonw em varios lugares
PYW = ""
possiveis = Array( _
    WD & "\venv\Scripts\pythonw.exe", _
    "C:\Program Files\Python313\pythonw.exe", _
    "C:\Program Files\Python312\pythonw.exe", _
    "C:\Program Files\Python311\pythonw.exe", _
    "C:\Program Files\Python310\pythonw.exe", _
    "C:\Users\" & CreateObject("WScript.Network").UserName & "\anaconda3\pythonw.exe", _
    "C:\Users\" & CreateObject("WScript.Network").UserName & "\AppData\Local\Programs\Python\Python313\pythonw.exe", _
    "C:\Users\" & CreateObject("WScript.Network").UserName & "\AppData\Local\Programs\Python\Python312\pythonw.exe", _
    "pythonw.exe" _
)
For Each p In possiveis
    If FSO.FileExists(p) Then
        PYW = p
        Exit For
    End If
Next

' Se nao achou, tenta pelo PATH
If PYW = "" Then
    On Error Resume Next
    PYW = WS.Exec("%comspec% /c where pythonw").StdOut.ReadAll()
    PYW = Trim(PYW)
    If InStr(PYW, vbCrLf) > 0 Then PYW = Left(PYW, InStr(PYW, vbCrLf) - 1)
    On Error Goto 0
End If

If PYW = "" Then
    WScript.Echo "ERRO: pythonw nao encontrado"
    WScript.Quit 1
End If

Desktop = WS.SpecialFolders("Desktop")
Startup = WS.SpecialFolders("Startup")

' Atalho Desktop
Set SC1 = WS.CreateShortcut(Desktop & "\STT Dictation.lnk")
SC1.TargetPath = PYW
SC1.Arguments = "stt_bandeja.py"
SC1.WorkingDirectory = WD
SC1.WindowStyle = 7
SC1.Save()

' Atalho Inicializacao
Set SC2 = WS.CreateShortcut(Startup & "\STT Dictation.lnk")
SC2.TargetPath = PYW
SC2.Arguments = "stt_bandeja.py"
SC2.WorkingDirectory = WD
SC2.WindowStyle = 7
SC2.Save()

WScript.Echo "OK: " & PYW
