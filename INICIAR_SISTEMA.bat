@echo off
chcp 65001 >nul
title Sistema de Gestion - Escribania Lopez
cd /d "%~dp0"

echo ========================================================
echo    SISTEMA DE GESTION NOTARIAL - ESCRIBANIA LOPEZ
echo ========================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] No se encontro el entorno virtual .venv.
    echo Ejecute primero la instalacion segun el README.md
    pause
    exit /b 1
)

echo Iniciando el sistema local...
echo No cierre esta ventana mientras este usando el sistema.
echo.

start "" cmd /c "timeout /t 2 /nobreak >nul & start http://127.0.0.1:8000"
".venv\Scripts\python.exe" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
pause
