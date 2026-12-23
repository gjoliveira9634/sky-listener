@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo Execute instalar.cmd primeiro.
  pause
  exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" "listener.py"
