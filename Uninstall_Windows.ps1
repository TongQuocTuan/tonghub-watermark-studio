#Requires -Version 5.1
<#
.SYNOPSIS
    Gỡ cài đặt TongHub Watermark Studio trên Windows 11.
    Mặc định GIỮ LẠI dữ liệu cá nhân (output\, inbox\, watermarks\, config.json) trừ khi người dùng gõ XOA.
#>
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$AppDir = $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($AppDir)) {
    $AppDir = (Get-Location).Path
}
$AppDir = $AppDir.TrimEnd('\')

Write-Host ""
Write-Host "=== Gỡ cài đặt TongHub Watermark Studio ===" -ForegroundColor DarkYellow
Write-Host "Thư mục cài đặt: $AppDir" -ForegroundColor Gray

# Nếu là bản cài Inno Setup (có unins000.exe), chuyển cho trình gỡ chuẩn Windows 11
$innoUnins = Join-Path $AppDir "unins000.exe"
if (Test-Path $innoUnins) {
    Write-Host "Phát hiện bản cài đặt chuẩn Windows (Inno Setup) — đang mở trình gỡ cài đặt..." -ForegroundColor Cyan
    Start-Process -FilePath $innoUnins
    exit 0
}

$confirm = Read-Host "Bạn có chắc muốn gỡ cài đặt TongHub Watermark Studio (giữ lại ảnh & config.json)? [y/N]"
if ($confirm -notmatch "^[Yy]") {
    Write-Host "Đã hủy gỡ cài đặt." -ForegroundColor Yellow
    exit 0
}

# 1. Xoá shortcut Desktop & thư mục Start Menu
$desktop = [Environment]::GetFolderPath("Desktop")
@(
    (Join-Path $desktop "TongHub Watermark Studio.lnk"),
    (Join-Path $desktop "TongHub Drop Watermark.lnk")
) | ForEach-Object {
    if (Test-Path $_) {
        Remove-Item -Force -Path $_
        Write-Host "[ĐÃ XOÁ] Shortcut: $_" -ForegroundColor Gray
    }
}

$startMenuDir = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\TongHub Watermark Studio"
if (Test-Path $startMenuDir) {
    Remove-Item -Recurse -Force -Path $startMenuDir
    Write-Host "[ĐÃ XOÁ] Nhóm Start Menu: $startMenuDir" -ForegroundColor Gray
}

# 2. Xoá runtime (.venv / .EXE / _internal) và file chương trình — GIỮ LẠI dữ liệu cá nhân
$removeList = @(
    ".venv",
    "_internal",
    "__pycache__",
    "TongHubWatermarkStudio.exe",
    "ai_cleaner.py",
    "tonghub_watermark.py",
    "studio_server.py",
    "tonghub_launcher.py",
    "tonghub_watermark_studio.html",
    "HUONG_DAN_WINDOWS11.html",
    "HUONG_DAN_CAI_DAT_WIN11.md",
    "README.md",
    "LICENSE",
    "requirements.txt",
    "assets",
    "samples",
    "Open_Studio.bat",
    "Drop_To_Watermark.bat",
    "Watch_Inbox.bat",
    "CaiDat_Windows11.bat",
    "CapNhat_Windows11.bat",
    "Setup_Windows.ps1",
    "Install_Watermark_Studio.ps1",
    "Update_Windows.ps1"
)

foreach ($item in $removeList) {
    $target = Join-Path $AppDir $item
    if (Test-Path $target) {
        try {
            Remove-Item -Recurse -Force -Path $target
            Write-Host "[ĐÃ XOÁ] $item" -ForegroundColor Gray
        } catch {
            Write-Host "[CẢNH BÁO] Không xoá được '$item': $($_.Exception.Message)" -ForegroundColor Yellow
        }
    }
}

Write-Host ""
Write-Host "[OK] Đã gỡ sạch chương trình & shortcut." -ForegroundColor Green
Write-Host "     Dữ liệu cá nhân ĐÃ ĐƯỢC GIỮ LẠI tại: $AppDir" -ForegroundColor Cyan
Write-Host "     (output\, inbox\, watermarks\, config.json)" -ForegroundColor Gray
Write-Host ""

$wipe = Read-Host "Gõ XOA để xoá luôn dữ liệu cá nhân (output, inbox, watermarks, config.json), hoặc nhấn Enter để GIỮ LẠI"
if ($wipe -ceq "XOA") {
    @("output", "inbox", "watermarks", "config.json") | ForEach-Object {
        $p = Join-Path $AppDir $_
        if (Test-Path $p) {
            Remove-Item -Recurse -Force -Path $p
            Write-Host "[ĐÃ XOÁ DỮ LIỆU] $_" -ForegroundColor Yellow
        }
    }
    Write-Host "[OK] Đã xoá trắng toàn bộ dữ liệu cá nhân." -ForegroundColor Green
    Write-Host "Bạn có thể xoá nốt thư mục '$AppDir' thủ công sau khi đóng cửa sổ này." -ForegroundColor Gray
} else {
    Write-Host "[GIỮ LẠI] Toàn bộ ảnh và cấu hình cá nhân vẫn an toàn trong '$AppDir'." -ForegroundColor Green
}
