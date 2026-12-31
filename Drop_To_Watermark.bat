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
    echo Hay keo-tha 1 anh, nhieu anh, hoac ca thu muc vao file/shortcut nay de tu xoa logo AI + dong dau!
    echo Cau hinh mac dinh: "%APP_DIR%\config.json"
    echo Thu muc xuat anh : "%APP_DIR%\output"
    echo.
    pause
    exit /b 0
)

if not exist "%APP_DIR%\output" mkdir "%APP_DIR%\output"

set "EXE_BIN=%APP_DIR%\TongHubWatermarkStudio.exe"
if exist "%EXE_BIN%" (
    echo [T*] Dang xu ly anh bang TongHub Watermark Studio (.EXE)...
    "%EXE_BIN%" --cli --config "%APP_DIR%\config.json" -o "%APP_DIR%\output" -r --overwrite %*
    set "RC=%ERRORLEVEL%"
    goto :done
)

set "VENV_PY=%APP_DIR%\.venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
    echo [LOI] Chua tim thay TongHubWatermarkStudio.exe hoac moi truong Python tai: "%VENV_PY%"
    echo Vui long bam dup CaiDat_Windows11.bat truoc!
    echo.
    pause
    exit /b 1
)

echo [T*] Dang xu ly anh (Auto-Clean AI + Dong dau TongHub)...
"%VENV_PY%" "%APP_DIR%\tonghub_watermark.py" --config "%APP_DIR%\config.json" -o "%APP_DIR%\output" -r --overwrite %*
set "RC=%ERRORLEVEL%"

:done
if "%RC%"=="0" (
    echo.
    echo [OK] Hoan tat! Dang mo thu muc output...
    explorer "%APP_DIR%\output"
    timeout /t 4 >nul
    exit /b 0
) else (
    echo.
    echo [LOI] Qua trinh xu ly ket thuc voi ma loi %RC%.
    pause
    exit /b %RC%
)
