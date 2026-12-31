#Requires -Version 5.1
<#
.SYNOPSIS
    Cập nhật TongHub Watermark Studio trên Windows 11 (git pull nếu là git clone, hoặc kiểm tra GitHub Releases nếu là bản ZIP/EXE).
#>
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$AppDir = $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($AppDir)) {
    $AppDir = (Get-Location).Path
}
$AppDir = $AppDir.TrimEnd('\')

$RepoApi = "https://api.github.com/repos/TongQuocTuan/tonghub-watermark-studio/releases/latest"
$ReleasesUrl = "https://github.com/TongQuocTuan/tonghub-watermark-studio/releases"

function Get-LocalVersion {
    $verFile = Join-Path $AppDir "VERSION"
    if (Test-Path $verFile) {
        $v = (Get-Content $verFile -Raw).Trim()
        if ($v) { return $v.TrimStart('v') }
    }
    $pyFile = Join-Path $AppDir "tonghub_watermark.py"
    if (Test-Path $pyFile) {
        $match = Select-String -Path $pyFile -Pattern '^VERSION\s*=\s*"([^"]+)"' | Select-Object -First 1
        if ($match) { return $match.Matches[0].Groups[1].Value.TrimStart('v') }
    }
    return "1.3.0"
}

$localVer = Get-LocalVersion
Write-Host ""
Write-Host "=== Cập nhật TongHub Watermark Studio ===" -ForegroundColor DarkYellow
Write-Host "Thư mục   : $AppDir" -ForegroundColor Gray
Write-Host "Phiên bản : v$localVer" -ForegroundColor Gray

if (Test-Path (Join-Path $AppDir ".git")) {
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Write-Host "[LỖI] Không tìm thấy git trong PATH." -ForegroundColor Red
        exit 1
    }
    Write-Host "Đang kéo bản mới nhất từ GitHub (git pull --ff-only)..." -ForegroundColor Cyan
    git -C $AppDir pull --ff-only
    if ($LASTEXITCODE -ne 0) {
        throw "git pull thất bại (mã lỗi $LASTEXITCODE). Hãy kiểm tra thay đổi local trong '$AppDir'."
    }
    $setupScript = Join-Path $AppDir "Setup_Windows.ps1"
    if (Test-Path $setupScript) {
        & $setupScript -InPlace -NoOpenGuide
    }
    $newVer = Get-LocalVersion
    Write-Host "[OK] Đã cập nhật thành công lên v$newVer!" -ForegroundColor Green
    exit 0
}

# Bản Portable .ZIP / Setup .EXE — kiểm tra GitHub Releases API
Write-Host "Đang kiểm tra phiên bản mới trên GitHub Releases..." -ForegroundColor Cyan
try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $headers = @{ "User-Agent" = "TongHub-Watermark-Studio/$localVer" }
    $rel = Invoke-RestMethod -Uri $RepoApi -Headers $headers -TimeoutSec 15
    $latestTag = [string]$rel.tag_name
    $latestVer = $latestTag.TrimStart('v')
    $pageUrl = if ($rel.html_url) { [string]$rel.html_url } else { $ReleasesUrl }

    $cmp = 0
    try {
        $vLocal = [System.Version]$localVer
        $vLatest = [System.Version]$latestVer
        $cmp = $vLatest.CompareTo($vLocal)
    } catch {
        $cmp = if ($latestVer -ne $localVer) { 1 } else { 0 }
    }

    if ($cmp -le 0) {
        Write-Host "[OK] Bạn đang dùng phiên bản mới nhất (v$localVer)." -ForegroundColor Green
    } else {
        Write-Host "[MỚI] Đã có phiên bản mới: $latestTag (hiện tại: v$localVer)" -ForegroundColor Yellow
        Write-Host "Trang tải: $pageUrl" -ForegroundColor Cyan
        $ans = Read-Host "Mở trang tải GitHub Releases ngay bây giờ? [Y/n]"
        if ($ans -eq "" -or $ans -match "^[Yy]") {
            Start-Process $pageUrl
        }
    }
} catch {
    Write-Host "[CẢNH BÁO] Không thể kiểm tra GitHub API ($($_.Exception.Message))." -ForegroundColor Yellow
    Write-Host "Bạn có thể tự mở trang tải: $ReleasesUrl" -ForegroundColor Cyan
    $ans = Read-Host "Mở trình duyệt tới trang Releases? [y/N]"
    if ($ans -match "^[Yy]") {
        Start-Process $ReleasesUrl
    }
}
