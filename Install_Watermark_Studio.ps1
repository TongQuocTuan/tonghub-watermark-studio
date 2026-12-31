#Requires -Version 5.1
<#
.SYNOPSIS
    Cài đặt / cập nhật TongHub Watermark Studio từ GitHub vào D:\Tools\Watermark Studio (hỗ trợ chạy trực tiếp qua irm | iex).
#>
param(
    [string]$InstallDir = "",
    [string]$RepoUrl = "https://github.com/TongQuocTuan/tonghub-watermark-studio.git"
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

if ([string]::IsNullOrWhiteSpace($InstallDir)) {
    if (Test-Path "D:\") {
        $InstallDir = "D:\Tools\Watermark Studio"
    } else {
        $InstallDir = Join-Path $env:LOCALAPPDATA "TongHub\Watermark Studio"
    }
}

Write-Host ""
Write-Host "=== Cài đặt TongHub Watermark Studio v1.3.0 ===" -ForegroundColor DarkYellow
Write-Host "Nguồn : $RepoUrl" -ForegroundColor Gray
Write-Host "Đích  : $InstallDir" -ForegroundColor Gray

# 1. Kiểm tra ổ đĩa đích
$driveRoot = [System.IO.Path]::GetPathRoot($InstallDir)
if ([string]::IsNullOrWhiteSpace($driveRoot) -or -not (Test-Path $driveRoot)) {
    Write-Host "[LỖI] Không tìm thấy ổ đĩa '$driveRoot'. Bạn có thể chạy lại với tham số -InstallDir <đường_dẫn_khác>." -ForegroundColor Red
    exit 1
}

# 2. Kiểm tra git
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Host "[CẢNH BÁO] Chưa tìm thấy Git trên máy." -ForegroundColor Yellow
    Write-Host "Lệnh cài nhanh: winget install -e --id Git.Git" -ForegroundColor Cyan
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        $ans = Read-Host "Bạn có muốn tự động cài Git bằng winget ngay bây giờ? [Y/n]"
        if ($ans -eq "" -or $ans -match "^[Yy]") {
            winget install -e --id Git.Git --accept-source-agreements --accept-package-agreements
            $env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path", "User")
        }
    }
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Write-Host "[LỖI] Chưa có Git trong PATH. Vui lòng cài Git (hoặc tải file .ZIP từ GitHub Releases) rồi thử lại." -ForegroundColor Red
        exit 1
    }
}

# 3. Clone hoặc cập nhật repo
$gitDir = Join-Path $InstallDir ".git"
if (Test-Path $gitDir) {
    Write-Host "[OK] Phát hiện git repo sẵn có — đang cập nhật (git pull --ff-only)..." -ForegroundColor Cyan
    git -C $InstallDir pull --ff-only
    if ($LASTEXITCODE -ne 0) {
        throw "git pull thất bại (mã lỗi $LASTEXITCODE). Vui lòng kiểm tra thay đổi local trong '$InstallDir'."
    }
} elseif (Test-Path $InstallDir) {
    $existing = Get-ChildItem -Force -Path $InstallDir -ErrorAction SilentlyContinue
    if ($existing -and $existing.Count -gt 0) {
        $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
        $backupDir = "${InstallDir}_backup_${stamp}"
        Write-Host "[CẢNH BÁO] Thư mục '$InstallDir' đã tồn tại và chứa file (không phải git repo)." -ForegroundColor Yellow
        $confirm = Read-Host "Bạn có đồng ý sao lưu sang '$backupDir' rồi cài mới từ GitHub? [y/N]"
        if ($confirm -notmatch "^[Yy]") {
            Write-Host "Đã hủy để bảo vệ dữ liệu hiện có. Không có thay đổi nào được thực hiện." -ForegroundColor Yellow
            exit 0
        }
        Move-Item -Path $InstallDir -Destination $backupDir
        Write-Host "[OK] Đã sao lưu thư mục cũ sang: $backupDir" -ForegroundColor Green
    } else {
        Remove-Item -Force -Path $InstallDir
    }
    $parent = Split-Path -Parent $InstallDir
    if (-not (Test-Path $parent)) { New-Item -ItemType Directory -Force -Path $parent | Out-Null }
    Write-Host "Đang clone repository vào '$InstallDir'..." -ForegroundColor Cyan
    git clone $RepoUrl $InstallDir
    if ($LASTEXITCODE -ne 0) {
        throw "git clone thất bại (mã lỗi $LASTEXITCODE)."
    }
} else {
    $parent = Split-Path -Parent $InstallDir
    if (-not (Test-Path $parent)) { New-Item -ItemType Directory -Force -Path $parent | Out-Null }
    Write-Host "Đang clone repository vào '$InstallDir'..." -ForegroundColor Cyan
    git clone $RepoUrl $InstallDir
    if ($LASTEXITCODE -ne 0) {
        throw "git clone thất bại (mã lỗi $LASTEXITCODE)."
    }
}

# 4. Chạy Setup_Windows.ps1 ở chế độ tại chỗ (-InPlace)
$setupScript = Join-Path $InstallDir "Setup_Windows.ps1"
if (-not (Test-Path $setupScript)) {
    throw "Không tìm thấy Setup_Windows.ps1 trong '$InstallDir'."
}
& $setupScript -InPlace
