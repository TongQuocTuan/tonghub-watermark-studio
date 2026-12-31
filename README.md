# TongHub Watermark Studio

Bộ công cụ đóng dấu bản quyền ảnh tự động theo chuẩn nhận diện **TongHub** (**Chamfer T** + chấm tròn **Signal Orange `#F97316`**). Phiên bản **`v1.2.0`** bổ sung **Bước 1 tự dò tìm & xoá logo Gemini / Gemini Notebook (NotebookLM)** cùng **Khoanh xoá thủ công** và chế độ **Chỉ xoá logo (`_clean`)** trước khi đóng dấu mới!

- **Web Studio 100% offline** ([`tonghub_watermark_studio.html`](./tonghub_watermark_studio.html)) — kéo thả nhiều ảnh, `Ctrl+V` dán ảnh, tự xoá ngôi sao Gemini & badge Gemini Notebook/NotebookLM, kéo chuột vẽ khung xoá thủ công, nạp watermark từ file/URL/Clipboard (4 preset: **Gốc**, **Tách nền BFS**, **Đơn sắc**, **Con dấu tròn**), xuất ảnh lẻ hoặc `.ZIP` thuần JS.
- **Local Loopback Server** ([`studio_server.py`](./studio_server.py)) — chạy nội bộ `127.0.0.1:8765` qua `Open_Studio.bat` để tải **mọi URL trên mạng không bị chặn CORS** (chống SSRF), lưu thư viện watermark thẳng vào `watermarks\` và đồng bộ trực tiếp `config.json` (gồm cả cấu hình Auto-Clean AI).
- **Python CLI Engine** ([`tonghub_watermark.py`](./tonghub_watermark.py) + [`ai_cleaner.py`](./ai_cleaner.py)) — xử lý đơn lẻ, batch đệ quy, `--watch`, đọc `--config config.json`, hỗ trợ `--clean-ai`, `--clean-only`, `--erase-box`, `--watermark <file_hoac_url>` và nhúng metadata bản quyền EXIF / PNG.
- **Bộ launcher Windows hoàn chỉnh** — cài thẳng vào `D:\Tools\Watermark Studio`, tạo `.venv` riêng (`Pillow`, `numpy`, `opencv-python-headless`), 2 shortcut Desktop gắn icon `assets\tonghub.ico`.
- **Tài nguyên thương hiệu & bản sao lưu skill** — `assets/` (SVG + ICO) và `skill/tong-videcode-branding/` (bản v3.0.0 mới nhất kèm `v1.2.0` watermark + AI cleaner engine).

---

## Demo trước & sau

| Ảnh gốc (`samples/photo-1.jpg`) | Sau khi đóng dấu (`samples/photo-1_tonghub.jpg`) |
| :---: | :---: |
| ![Ảnh gốc](./samples/photo-1.jpg) | ![Ảnh đã đóng dấu TongHub](./samples/photo-1_tonghub.jpg) |

*Trên `v1.2.0`, chạy `tonghub_watermark.py samples/photo-1.jpg --config config.json` tự động dò & xoá sạch ngôi sao Gemini góc dưới phải (Reverse Alpha-Blending, `α ≈ 0.51`, `corr ≈ 0.98`) kèm khử viền JPEG trước khi đóng dấu `TongHub` ở góc dưới trái (`style=pill`, `theme=auto`, EXIF `Artist=TongHub`).*

---

## Cài đặt / Cập nhật trên Windows (`D:\Tools\Watermark Studio`)

Mở **PowerShell** và chạy lệnh sau (cài mới **hoặc** tự động `git pull` cập nhật lên `v1.2.0` và cài bổ sung `numpy` + `opencv-python-headless` vào `.venv`):

```powershell
irm https://raw.githubusercontent.com/TongQuocTuan/tonghub-watermark-studio/main/Install_Watermark_Studio.ps1 | iex
```

Hoặc cập nhật thủ công nếu đã cài sẵn:
```powershell
git -C "D:\Tools\Watermark Studio" pull --ff-only
& "D:\Tools\Watermark Studio\Setup_Windows.ps1"
```

Script cài đặt tự động:
1. Kiểm tra `git` và `Python 3` (thiếu sẽ gợi ý hoặc cài nhanh qua `winget`).
2. Clone (hoặc `git pull`) vào `D:\Tools\Watermark Studio`.
3. Chạy `Setup_Windows.ps1`: tạo/cập nhật `.venv` với `Pillow`, `numpy`, `opencv-python-headless`, tạo sẵn `inbox\`, `output\`, `watermarks\`, và tạo **2 shortcut trên Desktop** gắn icon Chamfer T:
   - **TongHub Watermark Studio** (chạy `Open_Studio.bat` — tự bật Local Server nếu có `.venv`, fallback mở HTML offline nếu chưa có Python)
   - **TongHub Drop Watermark** (kéo-thả ảnh/thư mục trực tiếp lên shortcut để tự xoá logo AI + đóng dấu)

---

## Tính năng mới `v1.2.0` — Tự dò & Xoá Logo Gemini / Gemini Notebook

1. **Bước 1 tự động trước khi đóng dấu (hoặc chạy riêng):**
   - **Ngôi sao Gemini 4 cánh** (góc dưới phải): tìm kiếm đa tỉ lệ + tinh chỉnh subpixel `0.5 px`, khôi phục nền bằng **Reverse Alpha-Blending** kết hợp khử quầng JPEG mảnh sát viền.
   - **Badge Gemini Notebook & NotebookLM** (hỗ trợ cả bản cũ `"NotebookLM"` và bản mới `"Gemini Notebook"` sau 07/2026): khớp mặt phẳng gradient biên, lọc hình học & nét chữ, xoá bằng **nội suy gradient biên** (slide mịn) hoặc **`cv2.inpaint` (`INPAINT_TELEA`)** (nền có texture; có fallback harmonic thuần Pillow nếu thiếu OpenCV).
   - **An toàn mặc định (`auto_clean: "auto"`):** ảnh thường không có logo AI được giữ nguyên, không bị xoá nhầm; có thêm chế độ **Ép xoá (`force`)** và **Tắt (`off`)**.
2. **Khoanh xoá thủ công (Manual Erase Box):** kéo chuột / chạm trực tiếp trên khung xem trước Web Studio (hoặc truyền lặp `--erase-box X,Y,W,H` trên CLI). Khung nét đứt xanh/cam chỉ hiện ở chế độ xem trước, **không bao giờ dính vào ảnh xuất**.
3. **Chế độ Chỉ xoá logo (`--clean-only`):** bỏ qua Bước 2 đóng dấu mới, tự chuyển hậu tố xuất sang `_clean` (có thể đổi qua `--clean-suffix`).
4. *Lưu ý: Việc xoá logo nhìn thấy ở góc ảnh không loại bỏ dấu thuỷ vân ẩn SynthID của Google.*

## Tính năng `v1.1.0` — Chuyển ảnh bất kỳ thành Watermark

- **4 cách nạp watermark:** chọn file từ máy, kéo thả vào khung **Watermark Preview**, dán Clipboard (`Ctrl+V`), hoặc **dán URL trực tiếp từ mạng** (không bị chặn CORS khi mở qua `Open_Studio.bat`).
- **4 preset chuyển đổi 1-click:** **Gốc**, **Tách nền BFS flood-fill** (chỉ xoá nền viền, không đục thủng chi tiết bên trong), **Đơn sắc Sáng/Tối** (tự cắt stencil cho badge tương phản), **Con dấu tròn / bo góc**, kèm **Cắt viền thừa**.
- **Thư viện 1-click & Đồng bộ Drop/Watch:** lưu logo vào `watermarks\` (hoặc `localStorage` offline) và đồng bộ thẳng `config.json`.

---

## Dùng nhanh Python CLI

```bash
# Tự xoá logo AI (theo config.json) rồi đóng dấu TongHub
python tonghub_watermark.py ./anh_goc --config config.json -o ./output

# CHỈ xoá logo Gemini / Gemini Notebook (không đóng dấu mới, xuất *_clean.*)
python tonghub_watermark.py slide.png --clean-ai auto --clean-only -o ./cleaned

# Chọn riêng mục tiêu + tắt khử viền JPEG + đóng dấu logo tùy chỉnh đơn sắc
python tonghub_watermark.py photo.jpg --clean-ai auto --clean-targets gemini --no-clean-residual --watermark logo.jpg --remove-bg --mono --style minimal -o out.jpg

# Khoanh xoá thủ công nhiều vùng (X,Y,W,H theo pixel gốc)
python tonghub_watermark.py shot.png --erase-box 20,20,140,48 --erase-box 1200,720,160,40 --clean-only -o ./output

# Con dấu tròn + tiêu đề & tác giả EXIF riêng
python tonghub_watermark.py photo.jpg --watermark avatar.png --shape circle --style pill --brand-text "MyStudio" --author "MyStudio" -o seal.jpg

# Tự động canh thư mục inbox\ -> output\
python tonghub_watermark.py ./inbox --watch --config config.json -o ./output
```

Xem đầy đủ tuỳ chọn: `python tonghub_watermark.py --help` · Phiên bản: `python tonghub_watermark.py --version`.

---

## Giấy phép

Phát hành theo giấy phép [MIT](./LICENSE) — `Copyright (c) 2026 TongHub`.

---
<p align="center">
  <sub>Built &amp; shared by <strong>TongHub</strong> · Clean semantic releases</sub>
</p>
