@echo off
setlocal

set "PIANO_PYTHON_ARGS="
set "PIANO_PYTHON=%~dp0.venv\Scripts\python.exe"
if exist "%PIANO_PYTHON%" goto launch

py -3 --version >nul 2>&1
if not errorlevel 1 (
    set "PIANO_PYTHON=py"
    set "PIANO_PYTHON_ARGS=-3"
    goto launch
)

python --version >nul 2>&1
if not errorlevel 1 (
    set "PIANO_PYTHON=python"
    goto launch
)

echo PianoEffect could not find a working Python 3 installation.
goto failed

:launch
"%PIANO_PYTHON%" %PIANO_PYTHON_ARGS% "%~dp0scripts\launch.py" %*
if not errorlevel 1 exit /b 0

:failed
pause
exit /b 1
