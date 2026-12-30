@echo off
chcp 65001 >nul
setlocal
set "PYTHONUTF8=1"
title TongHub Watermark Studio
set "APP_DIR=%~dp0"
if "%APP_DIR:~-1%"=="\" set "APP_DIR=%APP_DIR:~0,-1%"

set "VENV_PY=%APP_DIR%\.venv\Scripts\python.exe"
set "SERVER_PY=%APP_DIR%\studio_server.py"

if exist "%VENV_PY%" if exist "%SERVER_PY%" (
    echo [T*] Dang khoi dong TongHub Watermark Studio Local Server...
    echo      Ho tro tai moi URL khong bi CORS + thu vien watermarks\ + luu config.json
    echo      Nhan Ctrl+C trong cua so nay de tat server khi khong dung nua.
    echo.
    "%VENV_PY%" "%SERVER_PY%" --open
    if errorlevel 1 (
        echo.
        echo [CANH BAO] Khong khoi dong duoc Local Server — dang mo che do HTML offline...
        start "" "%APP_DIR%\tonghub_watermark_studio.html"
    )
    exit /b 0
)

start "" "%APP_DIR%\tonghub_watermark_studio.html"
