@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
if exist ".venv\Scripts\python.exe" goto :base
set "PY313=%LocalAppData%\Programs\Python\Python313\python.exe"
if exist "%PY313%" goto :directo
py -3.13 -c "import tkinter,sys; assert sys.maxsize>2**32" >nul 2>&1 && goto :lanzador
if /i "%~1"=="--prueba" goto :error
where winget.exe >nul 2>&1 || goto :sinwinget
choice /C SN /M "Falta Python 3.13 x64. Instalar para tu usuario mediante WinGet"
if errorlevel 2 exit /b 1
winget install --id Python.Python.3.13 --exact --source winget --architecture x64 --scope user || goto :error
if exist "%PY313%" goto :directo
:lanzador
py -3.13 -m venv .venv || goto :error
goto :base
:directo
"%PY313%" -m venv .venv || goto :error
goto :base
:sinwinget
echo Instala Python 3.13 x64 con Tk desde https://www.python.org/downloads/windows/
echo O instala WinGet desde https://apps.microsoft.com/detail/9nblggh4nns1 y vuelve a intentarlo.
goto :error
:base
set "PATH=%CD%\.venv\Scripts;%PATH%"
python -c "import sys,tkinter; assert sys.version_info[:2]==(3,13) and sys.maxsize>2**32" || goto :error
python -m pip install --upgrade pip || goto :error
python -m pip install -r requirements.txt || goto :error
python -m pip check || goto :error
python -c "from descargas_sora import gestos; gestos()" || goto :error
where npm.cmd >nul 2>&1 || goto :sinvisor
call npm.cmd ci --ignore-scripts --no-audit --prefix visor || goto :sinvisor
goto :listo
:sinvisor
echo Selecciona Visor VRM en Descargas para completar el modo 3.
if /i "%~1"=="--prueba" exit /b 1
:listo
if /i "%~1"=="--prueba" exit /b 0
call Sora.cmd --configurar
exit /b %errorlevel%
:error
echo Instalacion incompleta. Revisa el error anterior y Python 3.13 x64 con Tk y el lanzador py.
if /i not "%~1"=="--prueba" pause
exit /b 1
