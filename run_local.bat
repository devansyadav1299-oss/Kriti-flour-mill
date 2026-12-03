@echo off
setlocal
cd /d "%~dp0"

set "PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    echo Local Python environment not found at "%PYTHON%".
    echo.
    echo Prepare the environment while online:
    echo   py -3 -m venv .venv
    echo   .venv\Scripts\python.exe -m pip install -r requirement.txt
    echo.
    echo Once installed, this launcher runs offline.
    pause
    exit /b 1
)

echo Starting WheatOps locally at http://127.0.0.1:8501
echo Keep this terminal window open while using the app.
echo.
"%PYTHON%" -m streamlit run "%~dp0App.py" --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
if errorlevel 1 (
    echo.
    echo WheatOps stopped with an error. Read the message above.
    pause
)
endlocal
