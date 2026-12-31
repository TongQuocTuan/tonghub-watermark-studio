@echo off
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
title TongHub Watermark — Watch Inbox
set "APP_DIR=%~dp0"
if "%APP_DIR:~-1%"=="\" set "APP_DIR=%APP_DIR:~0,-1%"

if not exist "%APP_DIR%\inbox" mkdir "%APP_DIR%\inbox"
if not exist "%APP_DIR%\output" mkdir "%APP_DIR%\output"

set "EXE_BIN=%APP_DIR%\TongHubWatermarkStudio.exe"
if exist "%EXE_BIN%" (
    echo [T*] Dang theo doi thu muc: "%APP_DIR%\inbox" (.EXE)
    echo      Ket qua xuat ra tai  : "%APP_DIR%\output"
    echo      Cau hinh             : "%APP_DIR%\config.json"
    echo      Anh goc duoc giu nguyen trong inbox\. Nhan Ctrl+C de dung.
    echo.
    "%EXE_BIN%" --watch
    set "RC=%ERRORLEVEL%"
    goto :check
)

set "VENV_PY=%APP_DIR%\.venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
    echo [LOI] Chua tim thay TongHubWatermarkStudio.exe hoac moi truong Python tai: "%VENV_PY%"
    echo Vui long bam dup CaiDat_Windows11.bat truoc!
    echo.
    pause
    exit /b 1
)

echo [T*] Dang theo doi thu muc: "%APP_DIR%\inbox"
echo      Ket qua xuat ra tai  : "%APP_DIR%\output"
echo      Cau hinh             : "%APP_DIR%\config.json"
echo      Anh goc duoc giu nguyen trong inbox\. Nhan Ctrl+C de dung.
echo.

"%VENV_PY%" "%APP_DIR%\tonghub_watermark.py" "%APP_DIR%\inbox" --watch --config "%APP_DIR%\config.json" -o "%APP_DIR%\output" -r
set "RC=%ERRORLEVEL%"

:check
if not "%RC%"=="0" (
    echo.
    echo [LOI] Watch Inbox dung voi ma loi %RC%.
    pause
    exit /b %RC%
)
