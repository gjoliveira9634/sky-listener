@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe calibrar.py
if errorlevel 1 pause
