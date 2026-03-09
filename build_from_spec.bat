@echo off
setlocal ENABLEEXTENSIONS
pushd %~dp0

where py >nul 2>nul
if %errorlevel%==0 (
    set "PY=py -3"
) else (
    set "PY=python"
)

%PY% -m venv .venv

if not exist .venv\Scripts\python.exe (
    echo ERROR: No se pudo crear el venv. Instala Python 3.
    goto :end
)

call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install pyinstaller
python -m PyInstaller --name "PingMonitor" --onefile --windowed --icon icon.ico main.py ^
--hidden-import ping_utils --hidden-import models --hidden-import monitor --hidden-import alerts ^
--hidden-import logger_setup --hidden-import config --hidden-import ui_tk --noconfirm --clean

if exist dist\PingMonitor.exe (
    echo.
    echo *** EXE generado: dist\PingMonitor.exe ***
) else (
    echo.
    echo ERROR: No se pudo generar el EXE.
)

:end
popd
endlocal

