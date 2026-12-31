#Requires -Version 5.1
<#
.SYNOPSIS
    Thiết lập TongHub Watermark Studio v1.3.0 trên Windows 11 (hỗ trợ cả bản .EXE độc lập và .venv Python, không cần quyền Admin).
#>
param(
    [switch]$InPlace,
    [string]$InstallDir = "",
    [switch]$NoOpenGuide
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$AppDir = $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($AppDir)) {
    $AppDir = (Get-Location).Path
}
$AppDir = $AppDir.TrimEnd('\')

$DefaultDir = if (-not [string]::IsNullOrWhiteSpace($InstallDir)) {
    $InstallDir.TrimEnd('\')
} elseif (Test-Path "D:\") {
    "D:\Tools\Watermark Studio"
} else {
    Join-Path $env:LOCALAPPDATA "TongHub\Watermark Studio"
}

Write-Host ""
Write-Host "=== TongHub Watermark Studio v1.3.0 — Cài đặt Windows 11 ===" -ForegroundColor DarkYellow
Write-Host "Thư mục hiện tại: $AppDir" -ForegroundColor Gray

# Đề xuất copy gọn vào D:\Tools\Watermark Studio (hoặc %LOCALAPPDATA%) nếu chạy từ thư mục giải nén tạm (vd Downloads\)
$isGitRepo = Test-Path (Join-Path $AppDir ".git")
$sameDir = $AppDir.Equals($DefaultDir, [System.StringComparison]::OrdinalIgnoreCase)

if (-not $InPlace -and -not $isGitRepo -and -not $sameDir) {
    Write-Host ""
    Write-Host "Chọn vị trí cài đặt:" -ForegroundColor Cyan
    Write-Host "  [1] Cài gọn vào: $DefaultDir  (Khuyên dùng — tránh lỡ xoá trong Downloads)" -ForegroundColor Green
    Write-Host "  [2] Cài trực tiếp tại thư mục hiện tại: $AppDir" -ForegroundColor Gray
    $choice = Read-Host "Nhập lựa chọn [1/2, mặc định 1]"
    if ([string]::IsNullOrWhiteSpace($choice) -or $choice.Trim() -eq "1") {
        Write-Host ""
        Write-Host "Đang sao chép file chương trình sang: $DefaultDir ..." -ForegroundColor Cyan
        New-Item -ItemType Directory -Force -Path $DefaultDir | Out-Null

        $skipNames = @(".venv", "__pycache__", ".git", "dist", "build")
        $preserveDataNames = @("config.json", "inbox", "output", "watermarks")

        Get-ChildItem -Force -Path $AppDir | ForEach-Object {
            if ($skipNames -contains $_.Name) { return }
            $destPath = Join-Path $DefaultDir $_.Name

            if ($preserveDataNames -contains $_.Name) {
                if ($_.PSIsContainer) {
                    if (-not (Test-Path $destPath)) {
                        Copy-Item -Recurse -Force -Path $_.FullName -Destination $destPath
                    }
                } else {
                    if (-not (Test-Path $destPath)) {
                        Copy-Item -Force -Path $_.FullName -Destination $destPath
                    } else {
                        Write-Host "  [GIỮ LẠI] Đã có dữ liệu cũ: $($_.Name)" -ForegroundColor DarkGray
                    }
                }
                return
            }

            if ($_.PSIsContainer) {
                if (Test-Path $destPath) {
                    Remove-Item -Recurse -Force -Path $destPath
                }
                Copy-Item -Recurse -Force -Path $_.FullName -Destination $destPath
            } else {
                Copy-Item -Force -Path $_.FullName -Destination $destPath
            }
        }

        $targetSetup = Join-Path $DefaultDir "Setup_Windows.ps1"
        $fwdArgs = @("-InPlace")
        if ($NoOpenGuide) { $fwdArgs += "-NoOpenGuide" }
        & $targetSetup @fwdArgs
        exit $LASTEXITCODE
    }
}

# Bước 1: Kiểm tra runtime (.EXE độc lập hoặc Python .venv)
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

$exeBin = Join-Path $AppDir "TongHubWatermarkStudio.exe"
if (Test-Path $exeBin) {
    Write-Host "[OK] Bản .EXE độc lập — không cần Python." -ForegroundColor Green
} else {
    $py = Find-Python3
    if (-not $py) {
        Write-Host "[CẢNH BÁO] Chưa tìm thấy Python 3 (hoặc đang trỏ vào Microsoft Store stub)." -ForegroundColor Yellow
        Write-Host "Lệnh cài nhanh: winget install -e --id Python.Python.3.12" -ForegroundColor Cyan
        $winget = Get-Command winget -ErrorAction SilentlyContinue
        if ($winget) {
            $ans = Read-Host "Bạn có muốn tự động cài Python 3.12 bằng winget ngay bây giờ? [Y/n]"
            if ($ans -eq "" -or $ans -match "^[Yy]") {
                winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
                $env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path", "User")
                $py = Find-Python3
                if (-not $py) {
                    Write-Host "[THÔNG BÁO] Đã chạy winget cài Python 3.12. Vui lòng đóng cửa sổ này, mở lại và chạy lại CaiDat_Windows11.bat." -ForegroundColor Yellow
                    exit 0
                }
            } else {
                Write-Host "Đã hủy cài đặt Python. Vui lòng cài Python 3 rồi chạy lại CaiDat_Windows11.bat." -ForegroundColor Yellow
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
    & $venvPy -c "
for m in ('numpy', 'cv2'):
    try:
        mod = __import__(m)
        print('[OK]', m, getattr(mod, '__version__', 'installed'))
    except Exception as e:
        print('[WARN]', m, 'unavailable:', e)
"
}

# Bước 2: Tạo sẵn thư mục dữ liệu
New-Item -ItemType Directory -Force -Path (Join-Path $AppDir "inbox") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $AppDir "output") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $AppDir "watermarks") | Out-Null

# Bước 3: Tạo 2 shortcut Desktop + nhóm 6 shortcut trong Start Menu (không cần Admin)
$icoPath = Join-Path $AppDir "assets\tonghub.ico"
$wsh = New-Object -ComObject WScript.Shell

function New-ShortcutFile {
    param([string]$LinkPath, [string]$Target, [string]$Description, [int]$WindowStyle = 1)
    $sc = $wsh.CreateShortcut($LinkPath)
    $sc.TargetPath = $Target
    $sc.WorkingDirectory = $AppDir
    if (Test-Path $icoPath) {
        $sc.IconLocation = "$icoPath,0"
    }
    $sc.WindowStyle = $WindowStyle
    $sc.Description = $Description
    $sc.Save()
}

$desktop = [Environment]::GetFolderPath("Desktop")
New-ShortcutFile -LinkPath (Join-Path $desktop "TongHub Watermark Studio.lnk") `
    -Target (Join-Path $AppDir "Open_Studio.bat") `
    -Description "Mở TongHub Watermark Studio (Local Server + Offline)" -WindowStyle 7
New-ShortcutFile -LinkPath (Join-Path $desktop "TongHub Drop Watermark.lnk") `
    -Target (Join-Path $AppDir "Drop_To_Watermark.bat") `
    -Description "Kéo-thả ảnh hoặc thư mục vào đây để tự xoá logo AI & đóng dấu TongHub" -WindowStyle 1

$startMenuDir = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\TongHub Watermark Studio"
New-Item -ItemType Directory -Force -Path $startMenuDir | Out-Null

New-ShortcutFile -LinkPath (Join-Path $startMenuDir "TongHub Watermark Studio.lnk") `
    -Target (Join-Path $AppDir "Open_Studio.bat") `
    -Description "Mở TongHub Watermark Studio" -WindowStyle 7
New-ShortcutFile -LinkPath (Join-Path $startMenuDir "TongHub Drop Watermark.lnk") `
    -Target (Join-Path $AppDir "Drop_To_Watermark.bat") `
    -Description "Kéo-thả ảnh/thư mục để đóng dấu & xoá logo AI" -WindowStyle 1
New-ShortcutFile -LinkPath (Join-Path $startMenuDir "TongHub Watch Inbox.lnk") `
    -Target (Join-Path $AppDir "Watch_Inbox.bat") `
    -Description "Tự động theo dõi thư mục inbox\ -> output\" -WindowStyle 1
New-ShortcutFile -LinkPath (Join-Path $startMenuDir "Huong dan Windows 11.lnk") `
    -Target (Join-Path $AppDir "HUONG_DAN_WINDOWS11.html") `
    -Description "Hướng dẫn cài đặt & sử dụng trên Windows 11" -WindowStyle 1
New-ShortcutFile -LinkPath (Join-Path $startMenuDir "Cap nhat TongHub Watermark Studio.lnk") `
    -Target (Join-Path $AppDir "CapNhat_Windows11.bat") `
    -Description "Kiểm tra & cập nhật phiên bản mới" -WindowStyle 1
New-ShortcutFile -LinkPath (Join-Path $startMenuDir "Go cai dat TongHub Watermark Studio.lnk") `
    -Target (Join-Path $AppDir "GoCaiDat_Windows11.bat") `
    -Description "Gỡ cài đặt TongHub Watermark Studio (giữ lại ảnh & cấu hình)" -WindowStyle 1

Write-Host ""
Write-Host "[HOÀN TẤT] Đã thiết lập TongHub Watermark Studio v1.3.0 tại: $AppDir" -ForegroundColor Green
Write-Host "  • Desktop (2 shortcut) : TongHub Watermark Studio & TongHub Drop Watermark" -ForegroundColor Gray
Write-Host "  • Start Menu (6 mục)   : Programs\TongHub Watermark Studio" -ForegroundColor Gray
Write-Host "  • Dữ liệu người dùng   : inbox\ | output\ | watermarks\ | config.json" -ForegroundColor Gray
Write-Host ""

$guideHtml = Join-Path $AppDir "HUONG_DAN_WINDOWS11.html"
if (-not $NoOpenGuide -and (Test-Path $guideHtml)) {
    Write-Host "Đang mở hướng dẫn sử dụng Windows 11..." -ForegroundColor Cyan
    Start-Process $guideHtml
}
