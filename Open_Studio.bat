@echo off
chcp 65001 >nul
setlocal
set "PYTHONUTF8=1"
title TongHub Watermark Studio
set "APP_DIR=%~dp0"
if "%APP_DIR:~-1%"=="\" set "APP_DIR=%APP_DIR:~0,-1%"

set "EXE_BIN=%APP_DIR%\TongHubWatermarkStudio.exe"
set "VENV_PY=%APP_DIR%\.venv\Scripts\python.exe"
set "SERVER_PY=%APP_DIR%\studio_server.py"

if exist "%EXE_BIN%" (
    echo [T*] Dang khoi dong TongHub Watermark Studio (.EXE doc lap)...
    echo      Ho tro tai moi URL khong bi CORS + thu vien watermarks\ + luu config.json
    echo      Nhan Ctrl+C trong cua so nay de tat server khi khong dung nua.
    echo.
    "%EXE_BIN%" --studio --open
    if errorlevel 1 (
        echo.
        echo [CANH BAO] Khong khoi dong duoc Local Server — dang mo che do HTML offline...
        start "" "%APP_DIR%\tonghub_watermark_studio.html"
    )
    exit /b 0
)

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

echo [THONG BAO] Chua cai .EXE hoac moi truong Python (.venv) — dang mo giao dien HTML offline...
echo             De dung day du tinh nang (no-CORS URL, luu config.json), hay chay CaiDat_Windows11.bat.
start "" "%APP_DIR%\tonghub_watermark_studio.html"
