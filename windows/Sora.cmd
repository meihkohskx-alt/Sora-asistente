@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
  echo Ejecuta primero Instalar-Sora.cmd
  pause
  exit /b 1
)
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
set "PATH=%CD%\.venv\Scripts;%PATH%"
".venv\Scripts\python.exe" sora.py %*
if errorlevel 1 pause
