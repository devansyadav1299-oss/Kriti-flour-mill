@echo off
setlocal
cd /d "%~dp0"

set "PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    where py >nul 2>nul
    if errorlevel 1 (
        echo Python 3.13 x64 is required. Install it before going offline.
        pause
        exit /b 1
    )
    py -3.13 -m venv "%~dp0.venv"
    if errorlevel 1 (
        echo Could not create the virtual environment. Confirm Python 3.13 x64 is installed.
        pause
        exit /b 1
    )
)

"%PYTHON%" -m pip install --no-index --find-links "%~dp0offline_wheels" -r "%~dp0requirement.txt"
if errorlevel 1 (
    echo Offline package installation failed. Confirm offline_wheels and requirement.txt are present.
    pause
    exit /b 1
)

"%PYTHON%" -m pip check
if errorlevel 1 (
    echo Dependency validation failed.
    pause
    exit /b 1
)

call "%~dp0run_local.bat"
endlocal
