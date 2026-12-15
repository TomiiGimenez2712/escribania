@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\pythonw.exe" (
    echo [ERROR] No se encontro el entorno virtual .venv.
    echo Ejecute primero la instalacion segun el README.md
    pause
    exit /b 1
)

start "" ".venv\Scripts\pythonw.exe" "backend\escritorio.py"
