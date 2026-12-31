# Image & Screenshot Auto-Watermarking Standard — `TongHub`

Standardizes copyright watermarking and **AI logo cleanup (`v1.2.0`)** for product photos, PCB/3D-enclosure renders, tutorials, and documentation screenshots using either the canonical **`TongHub`** "Chamfer T" identity or any **custom image-to-watermark** logo/seal.

## 1. Visual Geometry & Palette

- **Emblem ("Chamfer T")**: Exact `64×64` polygon `M 14 10 H 38 V 50 L 34 54 H 26 V 22 H 10 V 14 Z` + circular dot `(cx=48, cy=16, r=6.2)`.
- **Wordmark**: `TongHub` (pure ASCII CamelCase, zero diacritics).
- **Surface Auto-Contrast (`--theme auto`)**:
  - Measures perceived luminance $L = 0.299R + 0.587G + 0.114B$ over the exact landing bounding box (or full canvas for `tiled`).
  - `pill` / `lockup` / `both`: switches to **Light** (`#FAFAFA` capsule, `#E4E4E7` border, `#09090B` T/text, `#EA580C` dot) when $L \ge 175$; otherwise **Dark** (`#09090B` capsule, `#27272A` border, `#FFFFFF` T/text, `#F97316` dot).
  - `minimal` / `tiled`: switches to **Light** (`#09090B` T/text, `#EA580C` dot) when $L \ge 145$; otherwise **Dark** (`#FFFFFF` T/text, `#F97316` dot).

## 2. Five Official Watermark Styles

| Style | Best For | Notes |
| :--- | :--- | :--- |
| `pill` *(default)* | Product renders, desk photos, thumbnails | Translucent rounded capsule + 1 px stroke + Emblem + optional text |
| `minimal` | Clean photography & dark/light hero shots | Borderless floating Emblem/Logo with soft drop shadow |
| `lockup` | Square posts, tall margins, vertical badges | Centered vertical card mirroring `tonghub-lockup-dark.svg` / `light.svg` |
| `tiled` | Preview/draft protection, leak deterrence | Repeating `-30°` diagonal grid covering all 4 corners (default opacity `0.18`) |
| `both` | Public showcase + copy deterrence | Subtle `tiled` background + crisp corner `pill` badge |

Supported anchor positions (`--pos`): `bottom-left` *(default, avoids AI sparkle corners)*, `bottom-right`, `top-left`, `top-right`, `bottom-center`, `center`.

## 3. Step 1 — AI Logo Auto-Detection & Removal (`v1.2.0`)

Executed automatically **before** luminance measurement and Step 2 watermarking (`scripts/ai_cleaner.py`), or standalone in **Clean-Only mode** (`--clean-only`, default suffix `_clean`):

- **Gemini 4-Point Sparkle (`gemini`)**: Coarse-to-fine + `0.25 px` subpixel correlation search in the bottom-right corner using a superellipse astroid (`p=0.70, edge=1.0`) with 4-arm symmetry validation. Removed via **Reverse Alpha-Blending** plus optional edge-only 1–2 px JPEG residual halo cleanup (`--clean-residual` / `--no-clean-residual`).
- **Gemini Notebook / NotebookLM Badge (`notebook`)**: Supports both legacy `"NotebookLM"` and post-July-2026 `"Gemini Notebook"` / `"Created with Gemini Notebook"` bottom-right badges using linear plane fitting, aspect ratio `2.2..24.0`, isolation checks, and horizontal stroke transition filtering (`>= 6`). Removed via **2D gradient-preserving boundary interpolation** on smooth backgrounds (`ring_std < 22`), or `cv2.inpaint(..., INPAINT_TELEA)` (with pure-Pillow harmonic relaxation fallback when OpenCV is absent).
- **Manual Erase Boxes (`--erase-box X,Y,W,H`)**: Repeatable native-pixel rectangles in CLI (or mouse/touch drag in Web Studio) using the same gradient/inpaint engine.
- **Modes (`--clean-ai {off,auto,force}`)**: Safe `auto` leaves normal photos untouched (`len(cleaned) == 0`); `force` applies relaxed thresholds / preset corner coordinates; `off` disables automatic scanning. In `config.json`, `"auto_clean"` defaults to `"auto"` (CLI without `--config` defaults to `"off"`).
- **Targets (`--clean-targets`)**: Comma-separated list, e.g. `gemini,notebook` *(default)*, `gemini`, or `notebook`.
- *Note: Removing visible corner watermarks does not remove Google's invisible SynthID signal.*

## 4. Custom Image-to-Watermark (`v1.1.0`)

Any local image file or public `http(s)` image URL can be converted into a crisp watermark with identical algorithms in both Python CLI and Web Studio:
- **Edge-connected Flood-Fill Remove BG (`--remove-bg`)**: Flood-fills from all 4 image edges using `--bg-mode {auto,white,black}`, `--bg-tolerance` (`0..100`, default `38`), and `--bg-feather` (`0..30`, default `12`) so outer background is removed **without punching holes through interior white/black logo details**.
- **Auto-Trim (`--trim` / `--no-trim`)**: Crops excess transparent margins (enabled by default).
- **Adaptive Monochrome Stamp (`--mono`)**: Converts watermark into `#FFFFFF` on dark regions and `#09090B` on light regions, including stencil knockout when opaque pixel luminance spread `p95 - p05 > 70`.
- **Seal Mask (`--shape {none,rounded,circle}`)**: Center-crops square and applies anti-aliased rounded (`22%`) or circular seal mask with a subtle ring outline.
- **Image-only by default**: Custom watermarks render cleanly without text unless `--brand-text` or `--subtitle` is provided.

## 5. Embedded Copyright Metadata (EXIF & PNG)

Unless `--no-exif` is passed, `auto_watermark.py` normalizes phone orientation via `ImageOps.exif_transpose()`, strips tag `0x0112`, and sets owner to `--author` → `--brand-text` → `TongHub`:
- **EXIF `0x013B` (Artist)**: `<owner>`
- **EXIF `0x8298` (Copyright)**: `Copyright (c) <year> <owner>. All rights reserved.`
- **EXIF `0x010E` (ImageDescription)**: `Watermarked with TongHub (<style>)` (or `clean-only`)
- **EXIF `0x0131` (Software)**: `TongHub Auto Watermark v1.2.0`
- **PNG `tEXt` chunks (`PngInfo`)**: `Author`, `Brand`, `Copyright`, `Description`, `Software`.

*(Note: Social media platforms often strip EXIF on upload, so visible branding remains the primary attribution.)*

## 6. Python CLI Recipes (`scripts/auto_watermark.py`)

Requires Python 3.9+ and `Pillow>=10.0.0` (recommended: `numpy>=1.26.0` and `opencv-python-headless>=4.9.0` for `INPAINT_TELEA` speed & texture quality; pure-Pillow fallback works automatically if absent).

```bash
# Default TongHub pill at bottom-left + EXIF (using config.json with auto_clean="auto")
python3 scripts/auto_watermark.py photo.jpg --config config.json -o photo_tonghub.jpg

# Clean Gemini sparkle + NotebookLM badge ONLY (no new watermark, default suffix _clean)
python3 scripts/auto_watermark.py slide.png --clean-ai auto --clean-only -o ./cleaned

# Clean only Gemini sparkle, skip JPEG edge residual cleanup, stamp custom mono logo
python3 scripts/auto_watermark.py photo.jpg --clean-ai auto --clean-targets gemini --no-clean-residual --watermark logo.jpg --remove-bg --mono --style minimal -o out.jpg

# Manual erase boxes (repeatable X,Y,W,H in native pixels) + custom suffix
python3 scripts/auto_watermark.py shot.png --erase-box 20,20,140,48 --erase-box 1200,720,160,40 --clean-only --clean-suffix _erased -o ./out

# Load defaults from config.json (explicit CLI flags override config values)
python3 scripts/auto_watermark.py ./photos --config config.json -o ./out

# Watch folder automatically (waits for stable file size before cleaning & stamping)
python3 scripts/auto_watermark.py ./inbox --watch --config config.json -o ./output
```

## 7. Web Studio & Local Loopback Server

- **Offline HTML** (`resources/auto_watermark_studio.html`): 100% self-contained single HTML file (zero external network URLs). Supports Step 1 AI logo cleanup + mouse/touch Manual Erase Boxes + preview-only dashed overlays (`#22C55E` auto / `#F97316` manual, stripped from exports), Step 2 custom watermark converter, hold-to-compare, pure-JS `.ZIP` batch export, and `config.json` download.
- **Local Server (`studio_server.py`)**: Binds strictly to `127.0.0.1:8765` to add SSRF-safe no-CORS URL fetching (`/api/fetch-image`), local `./watermarks/` library persistence (`/api/watermarks`), and 1-click `config.json` sync (`/api/config`, including `auto_clean`, `clean_targets`, `clean_residual`, `clean_only`, `clean_suffix`) for `Drop_To_Watermark.bat` and `Watch_Inbox.bat`.
