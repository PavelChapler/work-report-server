@echo off
rem ASCII-only on purpose: cmd.exe parses .bat in the OEM codepage,
rem so Cyrillic here would corrupt parsing. App logs stay UTF-8 below.
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "PY=%~dp0.venv\Scripts\python.exe"

rem --- 1. Virtual environment ---
if not exist "%PY%" (
    echo [setup] Creating virtual environment...
    py -3 -m venv .venv 2>nul || python -m venv .venv
    if not exist "%PY%" (
        echo.
        echo [ERROR] Could not create .venv. Is Python 3.11+ installed?
        echo Check:  py -3 --version
        echo.
        pause
        exit /b 1
    )
    echo [setup] Installing dependencies...
    "%PY%" -m pip install --upgrade pip
    "%PY%" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo [ERROR] Failed to install dependencies ^(no internet?^).
        echo.
        pause
        exit /b 1
    )
)

rem --- 2. Config ---
if not exist ".env" (
    echo [warn] .env not found - copying from .env.example
    copy ".env.example" ".env" >nul
    echo [warn] Edit .env: set SMTP_LOGIN / SMTP_PASSWORD / APP_PASSWORD,
    echo        then run run.bat again.
    echo.
    pause
    exit /b 0
)

rem --- 3. Start ---
echo.
echo ============================================================
echo  Server starting. Do NOT close this window.
echo  This PC:   http://localhost:8765
echo  Phone:     http://^<this-PC-IP^>:8765
echo  Find IP:   ipconfig  (IPv4 line)  or  tailscale ip -4
echo  Stop:      Ctrl+C  or close the window
echo ============================================================
echo.

"%PY%" -m uvicorn app.main:app --host 0.0.0.0 --port 8765

rem --- Reached only if the server exited or failed ---
echo.
echo [stopped] Server stopped (exit code %errorlevel%).
echo If this is an error, read the text above. Window stays open.
pause
endlocal
