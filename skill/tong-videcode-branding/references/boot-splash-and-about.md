# Embedded Device UX — 2-Tier Branding Standard (`TongHub`)

## Architectural Principle

Never clutter the active driving, monitoring, or working screen with logos or watermarks. Apply a **2-tier branding architecture** matched to the device's hardware capability:

| Tier | Target Hardware | Branding Surfaces |
| :--- | :--- | :--- |
| **Tier 1 — Minimal** | Headless ESP32 nodes, sensors, tiny OLEDs (`128×32`, `128×64`), single-screen gauges without settings menus | 1.8 s non-blocking Boot Splash (if display exists), Serial Boot Banner, `.rodata` binary watermark, BLE DIS (`0x2A29`), USB Manufacturer string |
| **Tier 2 — Rich UI / Settings** | Touchscreen TFT/AMOLED devices (`240×240`+), rotary-encoder UIs with Settings menus, ESP32 devices hosting an embedded Web Portal | Everything in Tier 1 **plus** a dedicated **About / Thông tin hệ thống** screen inside Settings (and `/api/info` + About modal in Web Portal) |

---

## Tier 1: Boot Splash Specification (`1800 ms` Non-Blocking)

1. **Zero Boot-Latency Rule**: Always run the `1800 ms` splash **in parallel** with Wi-Fi, BLE, sensor warm-up, or NVS initialization.
   - **LVGL**: Use `brand_lvgl_show_splash()` (`lv_timer_t` dismisses automatically).
   - **LovyanGFX / TFT_eSPI**: Poll `splash.update(millis() - t0)` inside your async init loop instead of `delay(1800)`.
   - **U8g2**: Call `brand_u8g2_draw_splash_frame(u8g2, proj, ver, pct, use_utf8)` at key init milestones (`15%`, `45%`, `75%`, `100%`).
2. **Emblem Geometry (`Chamfer T`)**:
   - Solid 45°-chamfered **`T`**: `#FFFFFF` / RGB565 `0xFFFF` (`#000000` background)
   - Top-right accent dot: **Signal Orange** (`#F97316` / RGB565 `0xFB82`)
   - Wordmark directly underneath: **`TongHub`** (exact CamelCase, pure ASCII)
3. **Responsive Display Matrix**:

| Display Class | Resolution Examples | Emblem Size | Corner Accents | Font Policy |
| :--- | :--- | :--- | :--- | :--- |
| **Tiny OLED (1-bit)** | `128×32` | `24×24` XBM (left-aligned) | None | Pure ASCII `TongHub` renders cleanly even on ultra-small fonts (`u8g2_font_6x12_tr`, zero tofu `□`) |
| **Standard OLED (1-bit)** | `128×64` | `32×32` XBM (left-aligned) | 12-dot strip bottom | Same as above |
| **Small / Round TFT** | `128×128`, `240×240` round | `44–56 px` centered | 4 cardinal dots (`is_round = true`, inset `>= 6%`, content width `<= 76%`, right dot in `#F97316`) | Geometric sans-serif (`TongHub`) |
| **Landscape / Portrait TFT** | `240×320`, `320×240`, `480×320`+ | `56–64 px` centered | 4 subtle 3-dot corner brackets + 18-dot bottom strip (head dot `#F97316`) | Geometric sans-serif (`Be Vietnam Pro` / `Inter` / `kTextLarge`) |

---

## Tier 2: Settings → About / Thông tin hệ thống

For devices with a Settings menu or multi-screen navigation, add a clean **About / Thông tin** entry using `brand_about_info_t` (see [brand_identity.h](../resources/brand_identity.h) and `brand_lvgl_create_about_screen()` in [splash_lvgl.h](../resources/splash_lvgl.h)).

### Required Sections (in order)
1. **Identity Header Card** (`#0E0E11` surface, `#27272A` 1 px border):
   - Left: `Chamfer T` emblem (`40×40 px`)
   - Right: **`TongHub`** + `<ProjectName> · v<Version>`
2. **System Diagnostics Card**:
   - `Build`: `<BRAND_BUILD_DATE> (<BRAND_GIT_SHA>)`
   - `Chip`: e.g., `ESP32-S3` / `ESP32-C3`
   - `Memory`: Flash & PSRAM summary (if applicable)
   - `Free Heap` & `Uptime`: Live diagnostic telemetry for troubleshooting
   - `Network`: Active IP address, Wi-Fi SSID, or BLE device name
3. **Attribution & License Row**:
   - Displays `License` (e.g., `MIT · Upstream: <OriginalProject>`) whenever modifying open-source firmware.
4. **Optional Support QR / URL**:
   - Omit by default to keep UI minimal; include only when the user explicitly provides a documentation or repo URL.

---

## Non-Visual Firmware Surfaces (Always Applied on Both Tiers)

- **Serial Boot Banner**: Call `brand_print_boot_banner(PROJECT_NAME, PROJECT_VER)` right after `Serial.begin()` / `app_main()` UART init.
- **Immutable `.rodata` Watermark**: Automatically kept by `brand_print_boot_banner()` or `brand_format_info_json()`; verify with `strings <firmware.bin> | grep -i "TongHub"`.
- **BLE Device Information Service (`0x180A`)**: Set Manufacturer Name String (`0x2A29`) to `BRAND_BLE_MANUFACTURER` (`"TongHub"`).
- **USB-CDC / TinyUSB Descriptor**: Set Manufacturer String to `BRAND_USB_MANUFACTURER` (`"TongHub"`).
- **HTTP `/api/info` Endpoint**: Return JSON built with `brand_format_info_json()`.
