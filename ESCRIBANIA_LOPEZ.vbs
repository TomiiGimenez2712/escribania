Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
carpeta = fso.GetParentFolderName(WScript.ScriptFullName)
pythonw = carpeta & "\.venv\Scripts\pythonw.exe"
script = carpeta & "\backend\escritorio.py"

If Not fso.FileExists(pythonw) Then
    MsgBox "No se encontro el entorno Python (.venv). Ejecute la instalacion segun el README.md.", vbExclamation, "Escribania Lopez"
    WScript.Quit 1
End If

WshShell.CurrentDirectory = carpeta
WshShell.Run """" & pythonw & """ """ & script & """", 0, False
