# TongHub Watermark Studio

Bộ công cụ đóng dấu bản quyền ảnh tự động theo chuẩn nhận diện **TongHub** (**Chamfer T** + chấm tròn **Signal Orange `#F97316`**), gồm:

- **Web Studio 100% offline** ([`tonghub_watermark_studio.html`](./tonghub_watermark_studio.html)) — kéo thả nhiều ảnh, `Ctrl+V` dán ảnh, xem trước tự động tương phản Sáng/Tối, xuất ảnh lẻ hoặc `.ZIP` thuần JS ngay trên trình duyệt.
- **Python CLI Engine** ([`tonghub_watermark.py`](./tonghub_watermark.py)) — xử lý đơn lẻ, batch đệ quy, tự động canh thư mục (`--watch`), đọc cấu hình mặc định từ [`config.json`](./config.json) và nhúng metadata bản quyền EXIF / PNG.
- **Bộ launcher Windows hoàn chỉnh** — cài nhanh vào `D:\Tools\Watermark Studio`, tạo `.venv` riêng, 2 shortcut Desktop gắn icon `assets\tonghub.ico`.
- **Tài nguyên thương hiệu & bản sao lưu skill** — `assets/` (SVG + ICO) và `skill/tong-videcode-branding/` (bản v3.0.0 mới nhất).

---

## Demo trước & sau

| Ảnh gốc (`samples/photo-1.jpg`) | Sau khi đóng dấu (`samples/photo-1_tonghub.jpg`) |
| :---: | :---: |
| ![Ảnh gốc](./samples/photo-1.jpg) | ![Ảnh đã đóng dấu TongHub](./samples/photo-1_tonghub.jpg) |

*Mặc định: `style=pill`, `pos=bottom-left`, `theme=auto` (`L=46.2 → Dark`), nhúng EXIF `Artist=TongHub`.*

---

## Cài đặt 1 dòng trên Windows (`D:\Tools\Watermark Studio`)

Mở **PowerShell** và chạy lệnh sau:

```powershell
irm https://raw.githubusercontent.com/TongQuocTuan/tonghub-watermark-studio/main/Install_Watermark_Studio.ps1 | iex
```

Script sẽ tự động:
1. Kiểm tra `git` và `Python 3` (nếu thiếu sẽ gợi ý hoặc cài nhanh qua `winget`).
2. Clone dự án vào `D:\Tools\Watermark Studio` (nếu đã là git repo sẽ `git pull --ff-only`; nếu có file cũ chưa phải git sẽ hỏi xác nhận trước khi backup sang `D:\Tools\Watermark Studio_backup_<timestamp>`).
3. Chạy `Setup_Windows.ps1`: tạo `.venv`, cài `Pillow`, tạo thư mục `inbox\` & `output\`, và tạo **2 shortcut trên Desktop** gắn icon Chamfer T:
   - **TongHub Watermark Studio** (mở Web Studio offline)
   - **TongHub Drop Watermark** (kéo-thả ảnh/thư mục trực tiếp lên shortcut để đóng dấu)

### Cài thủ công (tuỳ chọn)

```powershell
git clone https://github.com/TongQuocTuan/tonghub-watermark-studio.git "D:\Tools\Watermark Studio"
cd "D:\Tools\Watermark Studio"
powershell -ExecutionPolicy Bypass -File .\Setup_Windows.ps1
```

---

## Cách sử dụng trên Windows

| Tiện ích | Cách dùng |
| :--- | :--- |
| **`Open_Studio.bat`** | Double-click (hoặc shortcut **TongHub Watermark Studio**) để mở Web Studio offline. |
| **`Drop_To_Watermark.bat`** | Kéo-thả 1 ảnh, nhiều ảnh hoặc cả thư mục lên file (hoặc shortcut **TongHub Drop Watermark**). Kết quả xuất vào `output\` theo `config.json` và tự mở Windows Explorer. |
| **`Watch_Inbox.bat`** | Chạy để tự động canh thư mục `inbox\` → đóng dấu ra `output\`. Giữ nguyên ảnh gốc trong `inbox\` và không xử lý lặp. Nhấn `Ctrl+C` để dừng. |
| **`config.json`** | Sửa nhanh `style`, `pos`, `theme`, `scale`, `opacity`, `margin`, `subtitle`, `format`, `quality`, `suffix`, `embed_exif`, `interval`. |

---

## Dùng nhanh Python CLI

```bash
# Đọc preset từ config.json (cờ CLI truyền thêm sẽ ghi đè config.json)
python tonghub_watermark.py ./anh_goc --config config.json -o ./output

# Ghi đè style và bỏ EXIF cho một đợt ảnh riêng
python tonghub_watermark.py photo.jpg --config config.json --style minimal --no-exif -o photo_min.jpg

# Batch đệ quy, giữ tên gốc trong thư mục đích
python tonghub_watermark.py ./anh_goc -r -o ./output --keep-name

# Tự động canh thư mục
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
