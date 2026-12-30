# TongHub Watermark Studio

Bộ công cụ đóng dấu bản quyền ảnh tự động theo chuẩn nhận diện **TongHub** (**Chamfer T** + chấm tròn **Signal Orange `#F97316`**), **v1.1.0** hỗ trợ thêm **chọn & chuyển ảnh bất kỳ (file, URL, Clipboard) thành watermark**!

- **Web Studio 100% offline** ([`tonghub_watermark_studio.html`](./tonghub_watermark_studio.html)) — kéo thả nhiều ảnh, `Ctrl+V` dán ảnh, nạp watermark từ file/URL/Clipboard, 4 preset chuyển đổi (**Gốc**, **Tách nền BFS**, **Đơn sắc**, **Con dấu tròn**), thư viện chọn nhanh 1-click, xuất ảnh lẻ hoặc `.ZIP` thuần JS.
- **Local Loopback Server** ([`studio_server.py`](./studio_server.py)) — chạy nội bộ `127.0.0.1:8765` qua `Open_Studio.bat` để tải **mọi URL trên mạng không bị chặn CORS** (chống SSRF), lưu thư viện watermark thẳng vào `watermarks\` và ghi trực tiếp vào `config.json` cho Drop & Watch.
- **Python CLI Engine** ([`tonghub_watermark.py`](./tonghub_watermark.py)) — xử lý đơn lẻ, batch đệ quy, `--watch`, đọc `--config config.json`, hỗ trợ `--watermark <file_hoac_url>` và nhúng metadata bản quyền EXIF / PNG.
- **Bộ launcher Windows hoàn chỉnh** — cài thẳng vào `D:\Tools\Watermark Studio`, tạo `.venv` riêng, 2 shortcut Desktop gắn icon `assets\tonghub.ico`.
- **Tài nguyên thương hiệu & bản sao lưu skill** — `assets/` (SVG + ICO) và `skill/tong-videcode-branding/` (bản v3.0.0 mới nhất kèm v1.1.0 watermark engine).

---

## Demo trước & sau

| Ảnh gốc (`samples/photo-1.jpg`) | Sau khi đóng dấu (`samples/photo-1_tonghub.jpg`) |
| :---: | :---: |
| ![Ảnh gốc](./samples/photo-1.jpg) | ![Ảnh đã đóng dấu TongHub](./samples/photo-1_tonghub.jpg) |

*Mặc định: `style=pill`, `pos=bottom-left`, `theme=auto` (`L=46.2 → Dark`), nhúng EXIF `Artist=TongHub`.*

---

## Cài đặt / Cập nhật 1 dòng trên Windows (`D:\Tools\Watermark Studio`)

Mở **PowerShell** và chạy lệnh sau (cài mới **hoặc** tự động `git pull` cập nhật lên `v1.1.0`):

```powershell
irm https://raw.githubusercontent.com/TongQuocTuan/tonghub-watermark-studio/main/Install_Watermark_Studio.ps1 | iex
```

Hoặc cập nhật trực tiếp nếu đã cài sẵn:
```powershell
git -C "D:\Tools\Watermark Studio" pull --ff-only
```

Script cài đặt tự động:
1. Kiểm tra `git` và `Python 3` (thiếu sẽ gợi ý hoặc cài nhanh qua `winget`).
2. Clone (hoặc `git pull`) vào `D:\Tools\Watermark Studio`; nếu có thư mục cũ chưa phải git sẽ hỏi xác nhận trước khi backup sang `D:\Tools\Watermark Studio_backup_<timestamp>`.
3. Chạy `Setup_Windows.ps1`: tạo `.venv`, cài `Pillow`, tạo sẵn `inbox\`, `output\`, `watermarks\`, và tạo **2 shortcut trên Desktop** gắn icon Chamfer T:
   - **TongHub Watermark Studio** (chạy `Open_Studio.bat` — tự bật Local Server nếu có `.venv`, fallback mở HTML offline nếu chưa có Python)
   - **TongHub Drop Watermark** (kéo-thả ảnh/thư mục trực tiếp lên shortcut để đóng dấu)

---

## Tính năng mới `v1.1.0` — Chuyển ảnh bất kỳ thành Watermark

1. **4 cách nạp watermark:** chọn file từ máy, kéo thả vào khung **Watermark Preview**, bấm **Dán Clipboard** (hoặc click vào khung Watermark rồi nhấn `Ctrl+V`), hoặc **dán URL trực tiếp từ mạng** (không bị chặn CORS khi mở qua `Open_Studio.bat`).
2. **4 preset chuyển đổi 1-click & thanh chỉnh chi tiết:**
   - **Gốc:** giữ nguyên PNG/SVG/JPG gốc.
   - **Tách nền (`--remove-bg`):** thuật toán BFS flood-fill từ 4 viền ảnh (tự nhận màu viền / trắng / đen), **chỉ xoá nền ngoài mà không đục thủng chi tiết trắng bên trong logo**, kèm chỉnh Ngưỡng & Làm mềm viền.
   - **Dấu đơn sắc (`--mono`):** tự biến logo thành dấu `#FFFFFF` trên vùng tối, `#09090B` trên vùng sáng.
   - **Con dấu tròn (`--shape circle` / `rounded`):** tự cắt vuông tâm, bo viền mảnh tinh tế.
   - **Cắt viền thừa (`--trim`):** tự xén vùng trong suốt thừa sau khi tách nền.
3. **Thư viện 1-click & Đồng bộ Drop/Watch:** bấm **Lưu TV** để lưu watermark vào `watermarks\` (hoặc `localStorage` khi offline); bấm **Lưu cho Drop & Watch (`config.json`)** để `Drop_To_Watermark.bat` và `Watch_Inbox.bat` dùng luôn bộ watermark đó.
4. **EXIF thông minh:** nếu có nhập Tiêu đề riêng (`--brand-text`) hoặc `--author` thì ghi tên đó vào `Artist` & `Copyright`; nếu dùng ảnh thuần không nhập tên thì mặc định vẫn ghi `TongHub`.

---

## Dùng nhanh Python CLI

```bash
# Mặc định từ config.json (cờ CLI truyền thêm sẽ ghi đè config.json)
python tonghub_watermark.py ./anh_goc --config config.json -o ./output

# Logo tùy chỉnh: tách nền viền + cắt viền + đơn sắc thích ứng Sáng/Tối
python tonghub_watermark.py photo.jpg --watermark logo.jpg --remove-bg --mono --style minimal -o out.jpg

# Con dấu tròn + kèm tiêu đề & tác giả EXIF riêng
python tonghub_watermark.py photo.jpg --watermark avatar.png --shape circle --style pill --brand-text "MyStudio" --author "MyStudio" -o seal.jpg

# Dán trực tiếp URL ảnh trên mạng làm watermark (SSRF-safe, có cache)
python tonghub_watermark.py ./anh_goc --watermark "https://example.com/logo.png" --remove-bg -o ./output

# Lưới lặp chéo -30° chống cắt ghép bằng logo riêng
python tonghub_watermark.py photo.jpg --watermark logo.png --remove-bg --mono --style tiled -o tiled.jpg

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
