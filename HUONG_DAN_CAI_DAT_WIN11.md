# Hướng dẫn cài đặt & sử dụng TongHub Watermark Studio trên Windows 11 (`v1.3.0`)

Bản hướng dẫn giao diện đẹp (offline, có nút Copy 1-click) cũng đi kèm sẵn trong mỗi gói tải: [`HUONG_DAN_WINDOWS11.html`](./HUONG_DAN_WINDOWS11.html).

---

## 1. Chọn gói tải phù hợp

Tải tại [GitHub Releases](https://github.com/TongQuocTuan/tonghub-watermark-studio/releases):

| Gói phát hành | Cần Python? | Cần Admin? | Phù hợp khi |
| :--- | :---: | :---: | :--- |
| **`Setup-Win64.exe`** | Không | Không | Cài chuẩn Windows 11 (Start Menu, 2 shortcut Desktop, hiện trong *Settings → Apps → Installed apps*). |
| **`Portable-Win64.zip`** | Không | Không | Giải nén vào ổ `D:\` hoặc USB rồi bấm đúp `Open_Studio.bat` chạy ngay. |
| **`Toolkit-Win11.zip`** | Có (tự cài `.venv`) | Không | Nhẹ (~150 KB), thân thiện SmartScreen, bấm đúp `CaiDat_Windows11.bat` để tự thiết lập. |

---

## 2. Cài đặt trên Windows 11 (Không cần quyền Admin)

### Cách A — 1 dòng PowerShell (dễ cập nhật nhất qua Git)
```powershell
irm https://raw.githubusercontent.com/TongQuocTuan/tonghub-watermark-studio/main/Install_Watermark_Studio.ps1 | iex
```
Tự động cài vào `D:\Tools\Watermark Studio` (tự lùi về `%LOCALAPPDATA%\TongHub\Watermark Studio` nếu máy không có ổ `D:`), thiết lập `.venv` (`Pillow`, `numpy`, `opencv-python-headless`), tạo 2 shortcut Desktop + 6 mục Start Menu và mở `HUONG_DAN_WINDOWS11.html`.

### Cách B — Gói `Toolkit-Win11.zip` (1-click)
1. Chuột phải file `.ZIP` → **Extract All...** (giải nén đầy đủ ra thư mục).
2. Bấm đúp **`CaiDat_Windows11.bat`**.
3. Chọn `[1]` (mặc định, khuyên dùng) để cài gọn vào `D:\Tools\Watermark Studio` tránh lỡ xoá trong `Downloads\`, hoặc `[2]` cài tại chỗ.

### Cách C — Gói `Setup-Win64.exe` hoặc `Portable-Win64.zip` (Không cần Python)
- **`Setup-Win64.exe`**: bấm đúp → Next → chọn đích (mặc định `D:\Tools\Watermark Studio`) → Install → Finish.
- **`Portable-Win64.zip`**: giải nén → bấm đúp `Open_Studio.bat` chạy ngay (hoặc bấm `CaiDat_Windows11.bat` nếu muốn thêm shortcut Desktop & Start Menu).

---

## 3. Vượt cảnh báo Windows SmartScreen & Kiểm tra SHA-256

Do phần mềm mã nguồn mở cá nhân chưa ký chứng chỉ EV trả phí:
1. Ở màn hình xanh *“Windows protected your PC”*, bấm **More info** → **Run anyway**.
2. Với file `.ZIP`, có thể chuột phải → **Properties** → tích **Unblock** → **OK** trước khi giải nén.
3. Kiểm tra tính toàn vẹn với `SHA256SUMS.txt` trên GitHub Releases:
```powershell
Get-FileHash ".\TongHub-Watermark-Studio-v1.3.0-Setup-Win64.exe" -Algorithm SHA256
```

---

## 4. Ba luồng sử dụng chính

1. **Web Studio (`TongHub Watermark Studio`)**:
   - Tự bật Local Server `127.0.0.1:8765` (tải mọi URL logo không chặn CORS, lưu thư viện vào `watermarks\`, đồng bộ thẳng `config.json`).
   - **Bước 1 — Tự xoá logo AI**: mặc định `Tự động` (xoá ngôi sao **Gemini** 4 cánh & badge **Gemini Notebook / NotebookLM**, an toàn không xoá nhầm ảnh thường). Có thể **+ Khoanh xoá thủ công** hoặc tích **Chỉ xoá logo** (hậu tố tự chuyển sang `_clean`).
   - **Bước 2 — Đóng dấu bản quyền**: mặc định Chamfer T `TongHub`, hoặc nạp ảnh bất kỳ (file / URL / Clipboard `Ctrl+V`) kèm 4 preset (**Gốc**, **Tách nền BFS**, **Đơn sắc**, **Con dấu tròn**).
   - *Lưu ý*: việc xoá logo nhìn thấy ở góc ảnh không loại bỏ thuỷ vân ẩn SynthID của Google.
2. **Kéo-thả (`TongHub Drop Watermark`)**: kéo 1 ảnh, nhiều ảnh hoặc cả thư mục thả vào shortcut Desktop → xuất sang `output\` và tự mở Explorer.
3. **Tự động (`TongHub Watch Inbox`)**: mở từ Start Menu (hoặc `Watch_Inbox.bat`) → ảnh mới chép vào `inbox\` sẽ tự được xử lý sang `output\`, giữ nguyên ảnh gốc.

---

## 5. Lệnh CLI / PowerShell nhanh

*(Nếu dùng bản `.EXE`, thay `.\.venv\Scripts\python.exe tonghub_watermark.py` bằng `.\TongHubWatermarkStudio.exe --cli`.)*

```powershell
# Tự xoá logo AI theo config.json + đóng dấu TongHub
.\.venv\Scripts\python.exe tonghub_watermark.py .\anh_goc --config config.json -o .\output

# Chỉ xoá logo Gemini / Gemini Notebook (không đóng dấu mới, xuất *_clean.*)
.\.venv\Scripts\python.exe tonghub_watermark.py slide.png --clean-ai auto --clean-only -o .\output

# Khoanh xoá thủ công nhiều vùng (X,Y,W,H theo pixel gốc)
.\.venv\Scripts\python.exe tonghub_watermark.py shot.png --erase-box 20,20,140,48 --erase-box 1200,720,160,40 --clean-only -o .\output

# Bản .EXE độc lập
.\TongHubWatermarkStudio.exe --cli .\samples\photo-1.jpg --config config.json -o .\output --overwrite
```

---

## 6. Cập nhật & Gỡ cài đặt (Bảo vệ dữ liệu cá nhân)

- **Cập nhật**: bấm **Cap nhat TongHub Watermark Studio** trong Start Menu (hoặc `CapNhat_Windows11.bat`). Bản Git tự `git pull --ff-only`; bản `.EXE`/`.ZIP` tự kiểm tra bản mới trên GitHub Releases.
- **Gỡ cài đặt**: bấm **Go cai dat TongHub Watermark Studio** trong Start Menu (hoặc *Settings → Apps → Installed apps*). Mặc định **GIỮ LẠI** toàn bộ `output\`, `inbox\`, `watermarks\` và `config.json` — chỉ xoá trắng khi bạn chủ động gõ `XOA` (hoặc chọn *Yes* ở hộp thoại Inno Setup).

---

## 7. Xử lý sự cố thường gặp

- **PowerShell chặn `.ps1` (ExecutionPolicy)**: luôn bấm đúp **`CaiDat_Windows11.bat`** (tự gắn `-ExecutionPolicy Bypass` cho riêng tiến trình cài).
- **Gõ `python` mở Microsoft Store**: dùng bản `Setup-Win64.exe` / `Portable-Win64.zip` không cần Python, hoặc tắt alias tại *Settings → Apps → Advanced app settings → App execution aliases*.
- **Dán URL báo chặn CORS**: mở qua `Open_Studio.bat` / shortcut Desktop thay vì mở trực tiếp file HTML rời.
- **Cổng `8765` bận**: server tự động chuyển sang cổng trống ngẫu nhiên trên `127.0.0.1`.
- **Windows Defender cảnh báo nhầm file `.EXE`**: dùng `Toolkit-Win11.zip` (mã nguồn Python minh bạch) hoặc kiểm tra `SHA256SUMS.txt`.
