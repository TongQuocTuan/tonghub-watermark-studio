---
name: tong-videcode-branding
description: 'Applies the user''s personal "TongHub" brand identity (Chamfer T emblem: 45°-chamfered solid T + single Signal Orange #F97316 dot, with unified ASCII-safe "TongHub" wordmark below) subtly and consistently across ESP32/embedded firmware (C11 & C++17), Web Portals/Apps, CLI/Python tools, GitHub READMEs, release installers, and 3D-printed FDM enclosures. Use whenever building, modifying, or packaging firmware, web UIs, CLI utilities, release bundles, or 3D enclosures for the user so every deliverable carries: (1) a 2-tier embedded UX (non-blocking 1.8s Boot Splash for LVGL/LovyanGFX/TFT_eSPI/U8g2 + rich Settings/About diagnostics on UI devices, never cluttering active runtime screens), (2) dual C11/C++17 brand_identity.h with .rodata binary watermark, Serial banner, BLE DIS/USB/JSON metadata, (3) synchronized SVG/HTML/FDM CAD assets, and (4) automated post-build verification via verify_branding.py while strictly preserving upstream open-source licenses.'
---
# Personal Multi-Surface Branding Standard — `TongHub`

Apply this standard consistently whenever building, modifying, designing, or
packaging **ESP32/embedded firmware**, **Web Portals & Web Apps**, **CLI/Python
tools**, **GitHub READMEs**, or **3D-printed FDM enclosures** for the user.

## Canonical Identity

- **Brand Name (Unified Display, URL, BLE, USB, OLED & ASCII)**: `TongHub` *(exact CamelCase, 7 characters, zero diacritics, zero spaces)*
- **Official Emblem ("Chamfer T")**: 45°-chamfered solid **`T`** + single **Signal Orange** circular dot completing the symmetric right arm, with **`TongHub`** centered directly underneath:
  - **Solid `T`**: `#FFFFFF` (Dark) / `#09090B` (Light) / RGB565 `0xFFFF`
  - **Signal Orange Dot**: `#F97316` (Dark) / `#EA580C` (Light) / RGB565 `0xFB82`
  - *(Ultra-legible from `16×16 px` favicon and `24×24` 1-bit OLED up to `0.4 mm` 2-body FDM 3D debossing.)*
- **Version Policy**: Keep clean semantic versions (e.g., `v3.2.0`) and clean `.bin`/`.zip` filenames without extra author suffixes unless requested.
- **Subtlety Rule**: Never clutter the active runtime/working UI screen. Branding belongs only on Boot Splash, Settings → About (Tier 2), Serial/Binary `.rodata`, Web/Docs footer, Auto-Installer, CLI `--version`, and subtle rear/bottom 3D deboss.

---

## Surface Routing Matrix (Load Only What Your Task Needs)

| Deliverable Type | Reference to Read | Assets / Resources to Copy |
| :--- | :--- | :--- |
| **ESP32 / Embedded Firmware** | [references/boot-splash-and-about.md](./references/boot-splash-and-about.md) | [resources/brand_identity.h](./resources/brand_identity.h) (C11 & C++17) + matching display header: [splash_lvgl.h](./resources/splash_lvgl.h), [splash_gfx.h](./resources/splash_gfx.h), or [splash_u8g2.h](./resources/splash_u8g2.h) + [assets/tonghub-emblem-xbm.h](./assets/tonghub-emblem-xbm.h) |
| **Web Portal / Web App** | [references/web-cli-readme-branding.md](./references/web-cli-readme-branding.md) & [references/design-tokens.md](./references/design-tokens.md) | [resources/web_brand_snippet.html](./resources/web_brand_snippet.html), [assets/tonghub-emblem.svg](./assets/tonghub-emblem.svg), [tonghub-lockup-dark.svg](./assets/tonghub-lockup-dark.svg), [tonghub-lockup-light.svg](./assets/tonghub-lockup-light.svg) |
| **CLI / Python Tool / README** | [references/web-cli-readme-branding.md](./references/web-cli-readme-branding.md) | Standard `--version`, `stderr`-only TTY banner, README footer |
| **3D-Printed FDM Enclosure** | [references/fdm-enclosure-branding.md](./references/fdm-enclosure-branding.md) | [assets/tonghub-mono-fdm.svg](./assets/tonghub-mono-fdm.svg) (closed-path solid SVG for SolidCraft `0.4 mm` deboss) |
| **Release Packaging** | `esp32-auto-installer` skill | Pass `--author "TongHub"` (default) to `package_esp32_release.py` |
| **Images / Photos / Screenshots** | [references/image-watermark-branding.md](./references/image-watermark-branding.md) | [scripts/auto_watermark.py](./scripts/auto_watermark.py) (CLI batch/watch + EXIF) & [resources/auto_watermark_studio.html](./resources/auto_watermark_studio.html) (offline Web Studio) |

---

## Standard Workflow Checklist

### 1. Embedded Firmware (2-Tier UX)
1. Copy [resources/brand_identity.h](./resources/brand_identity.h) into the project's include/config directory.
2. Call `brand_print_boot_banner(PROJECT_NAME, PROJECT_VER)` (C) or `brand::printBootBanner(...)` (C++) at startup so the immutable `.rodata` watermark (`FIRMWARE_BRAND::TongHub ...`) is never garbage-collected by the linker.
3. Set BLE Device Information Service Manufacturer (`0x2A29`) and USB Manufacturer to `BRAND_BLE_MANUFACTURER` / `BRAND_USB_MANUFACTURER` (`"TongHub"`), and expose `brand_format_info_json()` on `/api/info` if HTTP is enabled.
4. **Tier 1 (All display boards)**: Integrate the non-blocking `1800 ms` Boot Splash (`splash_lvgl.h`, `splash_gfx.h`, or `splash_u8g2.h`) running **in parallel** with Wi-Fi/BLE startup.
5. **Tier 2 (Devices with Settings/Menu UI)**: Add a dedicated **About / Thông tin hệ thống** screen (`brand_lvgl_create_about_screen()` or equivalent) showing the `TongHub` identity card, chip/memory/heap/uptime diagnostics, build date/git SHA, network info, and license attribution.

### 2. Web, CLI, README & 3D Enclosures
- **Web**: Embed [resources/web_brand_snippet.html](./resources/web_brand_snippet.html) (minimal footer + interactive Tier-2 About modal) and set the SVG favicon from [assets/tonghub-emblem.svg](./assets/tonghub-emblem.svg).
- **CLI**: Keep `stdout` 100% clean for pipes/JSON; format `--version` as `<tool> v<ver> — TongHub`.
- **FDM 3D Enclosures**: Deboss [assets/tonghub-mono-fdm.svg](./assets/tonghub-mono-fdm.svg) (`0.40–0.60 mm` deep, `>= 1.60 mm` remaining wall) on `BottomCover` or rear of `MainBody` during Phase 4 of `solidcraft-fdm-enclosure`.
- **Images / Watermarking**: Run [scripts/auto_watermark.py](./scripts/auto_watermark.py) (or open [resources/auto_watermark_studio.html](./resources/auto_watermark_studio.html) offline) to apply the Chamfer T + `TongHub` watermark with auto-contrast detection and EXIF copyright metadata.

### 3. Open-Source License Preservation
- When modifying MIT/GPL/Apache/BSD upstream projects, **preserve all original `LICENSE`, `COPYING`, `NOTICE`, and file copyright headers** alongside `Custom build by TongHub`.

### 4. Automated Post-Build Verification (Mandatory Before Shipping)
Run [scripts/verify_branding.py](./scripts/verify_branding.py) against build outputs before delivering:
```bash
python3 /home/antigravity/.gemini/skills/tong-videcode-branding/scripts/verify_branding.py \
  --bin <path/to/firmware.bin> \
  --src <path/to/project_dir> \
  --release <path/to/release_dir>
```
Confirm exit code `0` (`PASSED`) before handing the deliverable to the user.