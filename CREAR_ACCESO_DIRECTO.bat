@echo off
chcp 65001 >nul
title Crear Acceso Directo - Escribania Lopez
cd /d "%~dp0"

echo Creando acceso directo "Escribania Lopez" en el Escritorio...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws = New-Object -ComObject WScript.Shell; $desk = [Environment]::GetFolderPath('Desktop'); $lnk = $ws.CreateShortcut((Join-Path $desk 'Escribania Lopez.lnk')); $lnk.TargetPath = 'wscript.exe'; $lnk.Arguments = '\"' + (Join-Path (Get-Location) 'ESCRIBANIA_LOPEZ.vbs') + '\"'; $lnk.WorkingDirectory = (Get-Location).Path; $ico = Join-Path (Get-Location) 'assets\escribania.ico'; if (Test-Path $ico) { $lnk.IconLocation = $ico }; $lnk.Description = 'Sistema de Gestion Notarial - Escribania Lopez'; $lnk.Save(); Write-Output 'Listo: Acceso directo creado en el Escritorio!'"
echo.
pause
