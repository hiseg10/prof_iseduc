@echo off
setlocal
cd /d "%~dp0"

echo ============================================
echo   prof_iseduc - Build Windows
echo ============================================
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\build_windows.ps1" %*
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" (
  echo Build falhou com codigo %RC%.
) else (
  echo Build concluido. Artefatos gerados em dist\.
  echo   - dist\prof_iseduc\prof_iseduc.exe
  echo   - dist\prof_iseduc_windows.zip
  echo   - dist\prof_iseduc_setup.exe ^(quando Inno Setup estiver instalado^)
)
if not "%NOPAUSE%"=="1" pause
exit /b %RC%
