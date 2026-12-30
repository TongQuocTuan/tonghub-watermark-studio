# Image & Screenshot Auto-Watermarking Standard — `TongHub`

Standardizes copyright watermarking for product photos, PCB/3D-enclosure renders, tutorials, and documentation screenshots using either the canonical **`TongHub`** "Chamfer T" identity or any **custom image-to-watermark** logo/seal (`v1.1.0`).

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

## 3. Custom Image-to-Watermark (`v1.1.0`)

Any local image file or public `http(s)` image URL can be converted into a crisp watermark with identical algorithms in both Python CLI and Web Studio:
- **Edge-connected Flood-Fill Remove BG (`--remove-bg`)**: Flood-fills from all 4 image edges using `--bg-mode {auto,white,black}`, `--bg-tolerance` (`0..100`, default `38`), and `--bg-feather` (`0..30`, default `12`) so outer background is removed **without punching holes through interior white/black logo details**.
- **Auto-Trim (`--trim` / `--no-trim`)**: Crops excess transparent margins (enabled by default).
- **Adaptive Monochrome Stamp (`--mono`)**: Converts watermark into `#FFFFFF` on dark regions and `#09090B` on light regions.
- **Seal Mask (`--shape {none,rounded,circle}`)**: Center-crops square and applies anti-aliased rounded (`22%`) or circular seal mask with a subtle ring outline.
- **Image-only by default**: Custom watermarks render cleanly without text unless `--brand-text` or `--subtitle` is provided.

## 4. Embedded Copyright Metadata (EXIF & PNG)

Unless `--no-exif` is passed, `auto_watermark.py` normalizes phone orientation via `ImageOps.exif_transpose()`, strips tag `0x0112`, and sets owner to `--author` → `--brand-text` → `TongHub`:
- **EXIF `0x013B` (Artist)**: `<owner>`
- **EXIF `0x8298` (Copyright)**: `Copyright (c) <year> <owner>. All rights reserved.`
- **EXIF `0x010E` (ImageDescription)**: `Watermarked with TongHub (<style>)`
- **EXIF `0x0131` (Software)**: `TongHub Auto Watermark v1.1.0`
- **PNG `tEXt` chunks (`PngInfo`)**: `Author`, `Brand`, `Copyright`, `Description`, `Software`.

*(Note: Social media platforms often strip EXIF on upload, so visible branding remains the primary attribution.)*

## 5. Python CLI Recipes (`scripts/auto_watermark.py`)

Requires Python 3.9+ and `Pillow` (`pip install Pillow`).

```bash
# Default TongHub pill at bottom-left + EXIF
python3 scripts/auto_watermark.py photo.jpg -o photo_tonghub.jpg

# Custom web/local logo: flood-fill remove BG + auto-trim + adaptive mono stamp
python3 scripts/auto_watermark.py photo.jpg --watermark logo.jpg --remove-bg --mono --style minimal -o out.jpg

# Circular avatar seal + custom brand text & EXIF owner
python3 scripts/auto_watermark.py photo.jpg --watermark avatar.png --shape circle --style pill --brand-text "MyStudio" --author "MyStudio" -o seal.jpg

# Remote URL watermark (SSRF-safe, cached locally)
python3 scripts/auto_watermark.py ./photos --watermark "https://example.com/logo.png" --remove-bg -o ./out

# Load defaults from config.json (explicit CLI flags override config values)
python3 scripts/auto_watermark.py ./photos --config config.json -o ./out

# Watch folder automatically (waits for stable file size before stamping)
python3 scripts/auto_watermark.py ./inbox --watch --config config.json -o ./output
```

## 6. Web Studio & Local Loopback Server

- **Offline HTML** (`resources/auto_watermark_studio.html`): 100% self-contained single HTML file (zero external network URLs). Supports file picker, drag & drop, clipboard `Ctrl+V`, CORS URL fetch, 1-click `localStorage` library, live converter presets, hold-to-compare, pure-JS `.ZIP` batch export, and `config.json` download.
- **Local Server (`studio_server.py`)**: Binds strictly to `127.0.0.1:8765` to add SSRF-safe no-CORS URL fetching (`/api/fetch-image`), local `./watermarks/` library persistence (`/api/watermarks`), and 1-click `config.json` sync (`/api/config`) for `Drop_To_Watermark.bat` and `Watch_Inbox.bat`.
