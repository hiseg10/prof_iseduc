@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Rode primeiro run_bootloader.bat para criar o .venv.
    pause
    exit /b 1
)
.venv\Scripts\python.exe -m streamlit run app\cadastros.py --server.port 8521
pause
