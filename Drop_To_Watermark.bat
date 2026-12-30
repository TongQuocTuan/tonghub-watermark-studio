@echo off
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
title TongHub Drop Watermark
set "APP_DIR=%~dp0"
if "%APP_DIR:~-1%"=="\" set "APP_DIR=%APP_DIR:~0,-1%"

if "%~1"=="" (
    echo.
    echo [TongHub Watermark Studio]
    echo Hay keo-tha 1 anh, nhieu anh, hoac ca thu muc vao file/shortcut nay de dong dau tu dong!
    echo Cau hinh mac dinh: "%APP_DIR%\config.json"
    echo Thu muc xuat anh : "%APP_DIR%\output"
    echo.
    pause
    exit /b 0
)

set "VENV_PY=%APP_DIR%\.venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
    echo [LOI] Chua tim thay moi truong Python tai: "%VENV_PY%"
    echo Vui long chay Setup_Windows.ps1 truoc!
    echo.
    pause
    exit /b 1
)

if not exist "%APP_DIR%\output" mkdir "%APP_DIR%\output"

echo [T*] Dang dong dau ban quyen TongHub...
"%VENV_PY%" "%APP_DIR%\tonghub_watermark.py" --config "%APP_DIR%\config.json" -o "%APP_DIR%\output" -r --overwrite %*
set "RC=%ERRORLEVEL%"

if "%RC%"=="0" (
    echo.
    echo [OK] Hoan tat! Dang mo thu muc output...
    explorer "%APP_DIR%\output"
    timeout /t 4 >nul
    exit /b 0
) else (
    echo.
    echo [LOI] Qua trinh dong dau ket thuc voi ma loi %RC%.
    pause
    exit /b %RC%
)
