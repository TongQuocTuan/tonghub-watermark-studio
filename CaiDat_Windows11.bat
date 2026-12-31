@echo off
setlocal
chcp 65001 >nul
title TongHub Watermark Studio — Cai dat Windows 11
set "APP_DIR=%~dp0"
if "%APP_DIR:~-1%"=="\" set "APP_DIR=%APP_DIR:~0,-1%"

if not exist "%APP_DIR%\Setup_Windows.ps1" (
    echo [LOI] Khong tim thay Setup_Windows.ps1 trong "%APP_DIR%".
    echo Hay giai nen day du file .ZIP truoc khi bam dup CaiDat_Windows11.bat!
    pause
    exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%APP_DIR%\Setup_Windows.ps1" %*
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" (
    echo [LOI] Cai dat ket thuc voi ma loi %RC%.
)
pause
exit /b %RC%
