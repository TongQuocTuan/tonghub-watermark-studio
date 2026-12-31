@echo off
setlocal
chcp 65001 >nul
title TongHub Watermark Studio — Cap nhat Windows 11
set "APP_DIR=%~dp0"
if "%APP_DIR:~-1%"=="\" set "APP_DIR=%APP_DIR:~0,-1%"

if not exist "%APP_DIR%\Update_Windows.ps1" (
    echo [LOI] Khong tim thay Update_Windows.ps1 trong "%APP_DIR%".
    pause
    exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%APP_DIR%\Update_Windows.ps1" %*
set "RC=%ERRORLEVEL%"
echo.
pause
exit /b %RC%
