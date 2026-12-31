@echo off
rem Prepara o ambiente na primeira vez e inicia o sistema. Repassa as opcoes recebidas.
setlocal
cd /d "%~dp0"
if not defined PYTHON set "PYTHON=python"
"%PYTHON%" -c "import sys; sys.exit(sys.version_info < (3, 12))"
if errorlevel 1 (
    echo E preciso Python 3.12 ou mais novo no PATH.
    exit /b 1
)
fc /b requirements.txt .venv\instalado.txt >nul 2>&1
if errorlevel 1 (
    "%PYTHON%" -m venv .venv || exit /b 1
    .venv\Scripts\python -m pip install --disable-pip-version-check -q -r requirements.txt || exit /b 1
    copy /y requirements.txt .venv\instalado.txt >nul
)
.venv\Scripts\python -m lottery_analyzer %*
