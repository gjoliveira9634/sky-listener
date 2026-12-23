@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  where uv >nul 2>nul
  if errorlevel 1 (
    py -3.12 -m venv .venv || goto erro
  ) else (
    uv venv --python 3.12 .venv || goto erro
  )
)
where uv >nul 2>nul
if errorlevel 1 (
  .venv\Scripts\python.exe -m pip install -r requirements.txt || goto erro
) else (
  uv pip install --python .venv\Scripts\python.exe -r requirements.txt || goto erro
)
.venv\Scripts\python.exe modelo.py || goto erro
echo Pronto. Abra iniciar.cmd para usar o Sky Listener.
exit /b 0
:erro
echo A instalacao falhou. Confira o Python 3.12, a internet e as mensagens acima.
pause
exit /b 1
