# Image & Screenshot Auto-Watermarking Standard — `TongHub`

Standardizes copyright watermarking for product photos, PCB/3D-enclosure renders, tutorials, and documentation screenshots using the canonical **`TongHub`** "Chamfer T" identity.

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
| `pill` *(default)* | Product renders, desk photos, thumbnails | Translucent rounded capsule + 1 px stroke + Chamfer T + `TongHub` + optional subtitle |
| `minimal` | Clean photography & dark/light hero shots | Borderless Chamfer T + `TongHub` with soft drop shadow |
| `lockup` | Square posts, tall margins, vertical badges | Centered vertical card mirroring `tonghub-lockup-dark.svg` / `light.svg` |
| `tiled` | Preview/draft protection, leak deterrence | Repeating `-30°` diagonal grid covering all 4 corners (default opacity `0.18`) |
| `both` | Public showcase + copy deterrence | Subtle `tiled` background + crisp corner `pill` badge |

Supported anchor positions (`--pos`): `bottom-left` *(default, avoids AI sparkle corners)*, `bottom-right`, `top-left`, `top-right`, `bottom-center`, `center`.

## 3. Embedded Copyright Metadata (EXIF & PNG)

Unless `--no-exif` is passed, `auto_watermark.py` normalizes phone orientation via `ImageOps.exif_transpose()`, strips tag `0x0112`, and writes:
- **EXIF `0x013B` (Artist)**: `TongHub`
- **EXIF `0x8298` (Copyright)**: `Copyright (c) <year> TongHub. All rights reserved.`
- **EXIF `0x010E` (ImageDescription)**: `Branded by TongHub (<style>)`
- **EXIF `0x0131` (Software)**: `TongHub Auto Watermark v1.0.0`
- **PNG `tEXt` chunks (`PngInfo`)**: `Author`, `Brand`, `Copyright`, `Description`, `Software`.

*(Note: Social media platforms often strip EXIF on upload, so visible branding remains the primary attribution.)*

## 4. Python CLI Recipes (`scripts/auto_watermark.py`)

Requires Python 3.9+ and `Pillow` (`pip install Pillow`).

```bash
# Single image (auto-contrast pill at bottom-left + EXIF)
python3 scripts/auto_watermark.py photo.jpg -o photo_tonghub.jpg

# Batch entire folder recursively, preserving filenames inside output folder
python3 scripts/auto_watermark.py ./photos -r -o ./out --keep-name --style minimal

# Watch folder automatically (waits for stable file size before stamping)
python3 scripts/auto_watermark.py ./inbox --watch -o ./watermarked --interval 2.0

# Load defaults from config.json (explicit CLI flags override config values)
python3 scripts/auto_watermark.py ./photos --config config.json -o ./out

# Machine-readable JSON output (stdout stays pure JSON)
python3 scripts/auto_watermark.py ./photos -o ./out --overwrite --json
```

Useful flags: `--config <config.json>`, `--style {pill,minimal,lockup,tiled,both}`, `--pos {bottom-left,bottom-right,top-left,top-right,bottom-center,center}`, `--theme {auto,dark,light}`, `--scale`, `--opacity`, `--margin`, `--subtitle ""` (hide subtitle), `--format {same,jpg,png,webp}`, `--quality`, `--no-exif`, `--version`.

## 5. Offline Web Studio (`resources/auto_watermark_studio.html`)

- 100% self-contained single HTML file (zero external CDNs/requests).
- Open directly in any modern browser to drag & drop multiple images, paste from clipboard (`Ctrl+V`), adjust style/position/theme/scale/opacity/margin with live luminance readout, hold-to-compare original image, and export single images or a batch `.ZIP` archive (pure-JS Store ZIP + CRC-32).
