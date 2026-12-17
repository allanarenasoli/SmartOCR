@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Crie o ambiente .venv seguindo o README.md antes de iniciar.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" "SmartOCR_v4_3.py"
if errorlevel 1 pause
