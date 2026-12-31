#Requires -Version 5.1
<#
.SYNOPSIS
    Thiết lập môi trường Python (.venv + Pillow), thư mục inbox/output và 2 shortcut Desktop cho TongHub Watermark Studio.
#>
$ErrorActionPreference = "Stop"
$AppDir = $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($AppDir)) {
    $AppDir = (Get-Location).Path
}

Write-Host ""
Write-Host "=== TongHub Watermark Studio — Thiết lập Windows ===" -ForegroundColor DarkYellow
Write-Host "Thư mục cài đặt: $AppDir" -ForegroundColor Gray

function Find-Python3 {
    $candidates = @(
        @{ Cmd = "py"; Args = @("-3") },
        @{ Cmd = "python"; Args = @() },
        @{ Cmd = "python3"; Args = @() }
    )
    foreach ($c in $candidates) {
        $cmdInfo = Get-Command $c.Cmd -ErrorAction SilentlyContinue
        if (-not $cmdInfo) { continue }
        try {
            $verOut = & $c.Cmd @($c.Args + @("--version")) 2>&1 | Out-String
            if ($LASTEXITCODE -eq 0 -and $verOut -match "Python 3\.") {
                return @{ Cmd = $c.Cmd; Args = $c.Args; Version = $verOut.Trim() }
            }
        } catch {
            continue
        }
    }
    return $null
}

$py = Find-Python3
if (-not $py) {
    Write-Host "[CẢNH BÁO] Chưa tìm thấy Python 3 (hoặc đang trỏ vào Microsoft Store stub)." -ForegroundColor Yellow
    Write-Host "Lệnh cài nhanh: winget install -e --id Python.Python.3.12" -ForegroundColor Cyan
    $winget = Get-Command winget -ErrorAction SilentlyContinue
    if ($winget) {
        $ans = Read-Host "Bạn có muốn tự động cài Python 3.12 bằng winget ngay bây giờ? [Y/n]"
        if ($ans -eq "" -or $ans -match "^[Yy]") {
            winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
            # Làm mới PATH cho phiên hiện tại
            $env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path", "User")
            $py = Find-Python3
            if (-not $py) {
                Write-Host "[THÔNG BÁO] Đã chạy winget cài Python 3.12. Vui lòng đóng PowerShell, mở lại và chạy lại Setup_Windows.ps1." -ForegroundColor Yellow
                exit 0
            }
        } else {
            Write-Host "Đã hủy cài đặt Python. Vui lòng cài Python 3 rồi chạy lại Setup_Windows.ps1." -ForegroundColor Yellow
            exit 1
        }
    } else {
        Write-Host "Không tìm thấy winget. Vui lòng tải Python 3 tại https://www.python.org/downloads/ (nhớ tick 'Add Python to PATH')." -ForegroundColor Yellow
        exit 1
    }
}

Write-Host "[OK] Đã tìm thấy: $($py.Version) ($($py.Cmd))" -ForegroundColor Green

$venvDir = Join-Path $AppDir ".venv"
$venvPy = Join-Path $venvDir "Scripts\python.exe"
if (-not (Test-Path $venvPy)) {
    Write-Host "Đang tạo môi trường ảo Python (.venv)..." -ForegroundColor Cyan
    & $py.Cmd @($py.Args + @("-m", "venv", $venvDir))
    if ($LASTEXITCODE -ne 0) {
        throw "Không thể tạo .venv (mã lỗi $LASTEXITCODE)."
    }
}

Write-Host "Đang cài đặt thư viện từ requirements.txt (Pillow, numpy, opencv-python-headless)..." -ForegroundColor Cyan
& $venvPy -m pip install --upgrade pip --quiet
& $venvPy -m pip install -r (Join-Path $AppDir "requirements.txt")
if ($LASTEXITCODE -ne 0) {
    throw "Cài đặt thư viện từ requirements.txt (Pillow, numpy, opencv-python-headless) thất bại (mã lỗi $LASTEXITCODE)."
}

& $venvPy -c "import PIL; print('[OK] Pillow', PIL.__version__)"
if ($LASTEXITCODE -ne 0) {
    throw "Kiểm tra import PIL thất bại."
}

# Tạo sẵn inbox & output
New-Item -ItemType Directory -Force -Path (Join-Path $AppDir "inbox") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $AppDir "output") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $AppDir "watermarks") | Out-Null

# Tạo đúng 2 shortcut trên Desktop (gắn icon assets\tonghub.ico)
$desktop = [Environment]::GetFolderPath("Desktop")
$icoPath = Join-Path $AppDir "assets\tonghub.ico"
$wsh = New-Object -ComObject WScript.Shell

$sc1 = $wsh.CreateShortcut((Join-Path $desktop "TongHub Watermark Studio.lnk"))
$sc1.TargetPath = Join-Path $AppDir "Open_Studio.bat"
$sc1.WorkingDirectory = $AppDir
$sc1.IconLocation = "$icoPath,0"
$sc1.WindowStyle = 7
$sc1.Description = "Mở TongHub Auto Watermark Studio (Offline)"
$sc1.Save()

$sc2 = $wsh.CreateShortcut((Join-Path $desktop "TongHub Drop Watermark.lnk"))
$sc2.TargetPath = Join-Path $AppDir "Drop_To_Watermark.bat"
$sc2.WorkingDirectory = $AppDir
$sc2.IconLocation = "$icoPath,0"
$sc2.WindowStyle = 1
$sc2.Description = "Kéo-thả ảnh hoặc thư mục vào đây để đóng dấu TongHub"
$sc2.Save()

Write-Host ""
Write-Host "[HOÀN TẤT] Đã thiết lập TongHub Watermark Studio tại: $AppDir" -ForegroundColor Green
Write-Host "  • Shortcut Desktop 1: TongHub Watermark Studio (mở Web Studio offline)" -ForegroundColor Gray
Write-Host "  • Shortcut Desktop 2: TongHub Drop Watermark (kéo-thả ảnh để đóng dấu)" -ForegroundColor Gray
Write-Host "  • Watch tự động     : Chạy Watch_Inbox.bat (inbox\ -> output\)" -ForegroundColor Gray
Write-Host ""
