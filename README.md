# TongHub Watermark Studio

Bộ công cụ đóng dấu bản quyền ảnh & **tự dò xoá logo Gemini / Gemini Notebook (NotebookLM)** theo chuẩn nhận diện **TongHub** (**Chamfer T** + chấm tròn **Signal Orange `#F97316`**). Phiên bản **`v1.3.0`** đóng gói hoàn chỉnh cho **Windows 11** (bản `.EXE` không cần Python, `Portable .ZIP`, `Toolkit .ZIP` 1-click, Start Menu, Updater/Uninstaller giữ dữ liệu và hướng dẫn offline đẹp mắt).

---

## Tải & Cài đặt nhanh trên Windows 11 (`v1.3.0`)

Xem hướng dẫn chi tiết từng bước tại [**`HUONG_DAN_CAI_DAT_WIN11.md`**](./HUONG_DAN_CAI_DAT_WIN11.md) hoặc mở [**`HUONG_DAN_WINDOWS11.html`**](./HUONG_DAN_WINDOWS11.html) (offline, có nút Copy 1-click).

| Gói tải (trên [GitHub Releases](https://github.com/TongQuocTuan/tonghub-watermark-studio/releases)) | Cần Python? | Đặc điểm chính |
| :--- | :---: | :--- |
| **`TongHub-Watermark-Studio-v1.3.0-Setup-Win64.exe`** | Không | Trình cài đặt Wizard không cần Admin, Start Menu + 2 shortcut Desktop + hiện trong *Installed apps*. |
| **`TongHub-Watermark-Studio-v1.3.0-Portable-Win64.zip`** | Không | Giải nén vào `D:\` hoặc USB và bấm đúp `Open_Studio.bat` dùng ngay. |
| **`TongHub-Watermark-Studio-v1.3.0-Toolkit-Win11.zip`** | Có (tự cài `.venv`) | Nhẹ (~150 KB), thân thiện SmartScreen, bấm đúp `CaiDat_Windows11.bat`. |

Hoặc cài **1 dòng PowerShell** (tự clone/cập nhật Git vào `D:\Tools\Watermark Studio`, tự lùi về `%LOCALAPPDATA%\TongHub\Watermark Studio` nếu không có ổ `D:`):

```powershell
irm https://raw.githubusercontent.com/TongQuocTuan/tonghub-watermark-studio/main/Install_Watermark_Studio.ps1 | iex
```

---

## Thành phần chính

- **Web Studio 100% offline** ([`tonghub_watermark_studio.html`](./tonghub_watermark_studio.html)) — tự xoá ngôi sao Gemini & badge Gemini Notebook/NotebookLM, khoanh xoá thủ công, chế độ Chỉ xoá (`_clean`), nạp watermark từ file/URL/Clipboard (4 preset: **Gốc**, **Tách nền BFS**, **Đơn sắc**, **Con dấu tròn**), xuất ảnh lẻ hoặc `.ZIP` thuần JS.
- **Trình khởi chạy hợp nhất** ([`tonghub_launcher.py`](./tonghub_launcher.py)) — điểm vào chung cho cả bản đóng gói `TongHubWatermarkStudio.exe` lẫn Python (`.venv`).
- **Local Loopback Server** ([`studio_server.py`](./studio_server.py)) — chạy nội bộ `127.0.0.1:8765`, proxy URL không chặn CORS (chống SSRF), phục vụ `/guide`, lưu `watermarks\` và đồng bộ `config.json`.
- **Python CLI Engine** ([`tonghub_watermark.py`](./tonghub_watermark.py) + [`ai_cleaner.py`](./ai_cleaner.py)) — xử lý đơn lẻ, batch đệ quy, `--watch`, `--clean-ai`, `--clean-only`, `--erase-box`, `--watermark`, nhúng metadata EXIF / PNG.
- **Bộ script Windows 11 không cần Admin** — `CaiDat_Windows11.bat` (cài + 2 shortcut Desktop + 6 mục Start Menu + tự mở hướng dẫn), `CapNhat_Windows11.bat` (cập nhật Git / kiểm tra Release mới), `GoCaiDat_Windows11.bat` (mặc định giữ lại `output\`, `inbox\`, `watermarks\`, `config.json`).
- **Đóng gói tự động** — `packaging/build_toolkit_zip.py`, `packaging/tonghub_studio.spec` (PyInstaller `--onedir`), `packaging/TongHub_Watermark_Studio.iss` (Inno Setup 6), và workflow GitHub Actions Windows.

---

## Demo trước & sau

| Ảnh gốc (`samples/photo-1.jpg`) | Sau khi xoá sao Gemini & đóng dấu (`samples/photo-1_tonghub.jpg`) |
| :---: | :---: |
| ![Ảnh gốc](./samples/photo-1.jpg) | ![Ảnh đã đóng dấu TongHub](./samples/photo-1_tonghub.jpg) |

*Tự động dò & xoá ngôi sao Gemini góc dưới phải (Reverse Alpha-Blending + Euclidean SDF, `α ≈ 0.502`, `corr ≈ 0.979`) trước khi đóng dấu `TongHub` ở góc dưới trái (`style=pill`, `theme=auto`, EXIF `Artist=TongHub`). Lưu ý: không xoá dấu thuỷ vân ẩn SynthID của Google.*

---

## Dùng nhanh Python CLI

```bash
# Tự xoá logo AI (theo config.json) rồi đóng dấu TongHub
python tonghub_watermark.py ./anh_goc --config config.json -o ./output

# CHỈ xoá logo Gemini / Gemini Notebook (không đóng dấu mới, xuất *_clean.*)
python tonghub_watermark.py slide.png --clean-ai auto --clean-only -o ./cleaned

# Khoanh xoá thủ công nhiều vùng (X,Y,W,H theo pixel gốc)
python tonghub_watermark.py shot.png --erase-box 20,20,140,48 --erase-box 1200,720,160,40 --clean-only -o ./output

# Logo tùy chỉnh từ máy hoặc URL + tách nền viền + đơn sắc thích ứng Sáng/Tối
python tonghub_watermark.py photo.jpg --watermark logo.jpg --remove-bg --mono --style minimal -o out.jpg

# Bản .EXE độc lập (khi dùng gói Setup / Portable)
.\TongHubWatermarkStudio.exe --cli .\samples\photo-1.jpg --config config.json -o .\output --overwrite
```

Xem đầy đủ tuỳ chọn: `python tonghub_watermark.py --help` · Phiên bản: `python tonghub_watermark.py --version`.

---

## Giấy phép

Phát hành theo giấy phép [MIT](./LICENSE) — `Copyright (c) 2026 TongHub`.

---
<p align="center">
  <sub>Built &amp; shared by <strong>TongHub</strong> · Clean semantic releases</sub>
</p>
