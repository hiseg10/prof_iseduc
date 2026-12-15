@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Criando ambiente virtual .venv...
    py -3.11 -m venv .venv
    if errorlevel 1 (
        echo Falha ao criar o .venv. Verifique se o Python 3.11 esta instalado.
        pause
        exit /b 1
    )
    .venv\Scripts\python.exe -m pip install --upgrade pip
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe -m playwright install chromium
)
.venv\Scripts\python.exe -m streamlit run app\bootloader.py --server.port 8520
pause
