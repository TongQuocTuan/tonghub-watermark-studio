#!/usr/bin/env python3
"""
TongHub — Auto Watermark CLI Engine (v1.1.0)

Applies either the official TongHub "Chamfer T" brand watermark OR any custom
image (local file or http/https URL) converted into a crisp watermark with:
  - Edge-connected flood-fill background removal (tolerance + feather)
  - Auto-trim transparent borders
  - Adaptive monochrome stamp (white on dark / dark on light)
  - Circle / rounded seal masking
  - Single, batch (recursive), --config preset, and --watch folder modes
  - EXIF / PNG copyright metadata with custom author support

Zero third-party dependencies beyond Pillow.
"""

from __future__ import annotations

import argparse
import collections
import dataclasses
import datetime
import hashlib
import io
import ipaddress
import json
import math
import os
import platform
import re
import socket
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageStat, PngImagePlugin
except ImportError as exc:
    sys.stderr.write(
        "Error: Pillow is required. Install with: pip install Pillow\n"
    )
    raise SystemExit(2) from exc

TOOL_NAME = "tonghub-watermark"
VERSION = "1.3.0"
BRAND = "TongHub"
USER_AGENT = f"TongHub-Watermark-Studio/{VERSION}"

_APP_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)
_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if not getattr(sys, "frozen", False) and _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
import ai_cleaner  # noqa: E402

# Official Chamfer T geometry on 64x64 viewBox (tonghub-emblem.svg)
CHAMFER_T_POLY: List[Tuple[float, float]] = [
    (14.0, 10.0),
    (38.0, 10.0),
    (38.0, 50.0),
    (34.0, 54.0),
    (26.0, 54.0),
    (26.0, 22.0),
    (10.0, 22.0),
    (10.0, 14.0),
]
DOT_CX = 48.0
DOT_CY = 16.0
DOT_R = 6.2

SUPPORTED_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
TEMP_EXTS = {".tmp", ".part", ".crdownload", ".download", ".swp"}

# Canonical palettes (design-tokens.md)
PALETTES = {
    "dark": {
        "bg": (9, 9, 11),          # #09090B
        "border": (39, 39, 42),    # #27272A
        "fg": (255, 255, 255),     # #FFFFFF
        "muted": (161, 161, 170),  # #A1A1AA
        "accent": (249, 115, 22),  # #F97316
        "shadow": (0, 0, 0),
        "ring": (255, 255, 255, 72),
    },
    "light": {
        "bg": (250, 250, 250),     # #FAFAFA
        "border": (228, 228, 231), # #E4E4E7
        "fg": (9, 9, 11),          # #09090B
        "muted": (82, 82, 91),     # #52525B
        "accent": (234, 88, 12),   # #EA580C
        "shadow": (0, 0, 0),
        "ring": (9, 9, 11, 56),
    },
}

_FORMAT_TO_MIME = {
    "PNG": ("image/png", ".png"),
    "JPEG": ("image/jpeg", ".jpg"),
    "WEBP": ("image/webp", ".webp"),
    "BMP": ("image/bmp", ".bmp"),
    "TIFF": ("image/tiff", ".tif"),
    "GIF": ("image/gif", ".gif"),
}

_FONT_CACHE: Dict[Tuple[bool, Optional[str], int], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}
_WM_RAW_CACHE: Dict[Tuple[str, int, int], Image.Image] = {}
_WM_PROC_CACHE: Dict[Tuple, Image.Image] = {}


@dataclasses.dataclass
class WatermarkConfig:
    style: str = "pill"
    pos: str = "bottom-left"
    theme: str = "auto"
    scale: float = 1.0
    opacity: Optional[float] = None
    margin_pct: float = 2.8
    subtitle: Optional[str] = None
    year: int = dataclasses.field(default_factory=lambda: datetime.datetime.now().year)
    out_format: str = "same"
    quality: int = 95
    suffix: str = "_tonghub"
    keep_name: bool = False
    overwrite: bool = False
    embed_exif: bool = True
    font_bold: Optional[str] = None
    font_regular: Optional[str] = None
    # v1.1.0 custom image-to-watermark options
    watermark: Optional[str] = None
    remove_bg: bool = False
    bg_mode: str = "auto"
    bg_tolerance: float = 38.0
    bg_feather: float = 12.0
    trim: bool = True
    mono: bool = False
    shape: str = "none"
    brand_text: Optional[str] = None
    author: Optional[str] = None
    config_dir: Optional[Path] = None
    # v1.2.0 AI logo auto-cleanup options
    auto_clean: str = "off"  # "off" | "auto" | "force"
    clean_targets: Tuple[str, ...] = ("gemini", "notebook")
    clean_residual: bool = True
    clean_only: bool = False
    clean_suffix: str = "_clean"
    erase_boxes: Tuple[Tuple[int, int, int, int], ...] = ()


def print_cli_banner() -> None:
    if not sys.stderr.isatty():
        return
    sys.stderr.write(f"[T•] {TOOL_NAME} v{VERSION} · {BRAND}\n")


def _candidate_fonts(bold: bool) -> List[str]:
    if bold:
        linux = [
            "/usr/share/fonts/truetype/bevietnampro/BeVietnamPro-SemiBold.ttf",
            "/usr/share/fonts/truetype/inter/Inter-Bold.ttf",
            "/usr/share/fonts/truetype/inter/Inter-SemiBold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
            "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf",
        ]
        mac = [
            "/System/Library/Fonts/SFNS.ttf",
            "/Library/Fonts/Inter-Bold.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
        ]
        win = [
            r"C:\Windows\Fonts\seguisb.ttf",
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
        ]
    else:
        linux = [
            "/usr/share/fonts/truetype/bevietnampro/BeVietnamPro-Regular.ttf",
            "/usr/share/fonts/truetype/inter/Inter-Regular.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
            "/usr/share/fonts/truetype/ubuntu/Ubuntu-R.ttf",
        ]
        mac = [
            "/System/Library/Fonts/SFNS.ttf",
            "/Library/Fonts/Inter-Regular.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
        ]
        win = [
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
        ]

    sys_name = platform.system().lower()
    if sys_name == "darwin":
        return mac + linux + win
    if sys_name == "windows":
        return win + linux + mac
    return linux + mac + win


def find_font(bold: bool, size: int, override: Optional[str] = None) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    size = max(8, int(round(size)))
    key = (bold, override, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]

    candidates: List[str] = []
    if override:
        candidates.append(override)
    candidates.extend(_candidate_fonts(bold))

    for path in candidates:
        if path and os.path.isfile(path):
            try:
                font = ImageFont.truetype(path, size=size)
                _FONT_CACHE[key] = font
                return font
            except OSError:
                continue

    try:
        font = ImageFont.load_default(size=size)
    except TypeError:
        font = ImageFont.load_default()
    _FONT_CACHE[key] = font
    return font


# ---------------------------------------------------------------------------
# SSRF-safe Remote Image Fetcher (shared by CLI and studio_server.py)
# ---------------------------------------------------------------------------

def _validate_public_url(url: str) -> urllib.parse.SplitResult:
    parsed = urllib.parse.urlsplit(url.strip())
    if parsed.scheme.lower() not in ("http", "https"):
        raise ValueError("Chỉ hỗ trợ URL http:// hoặc https://")
    host = parsed.hostname
    if not host:
        raise ValueError("URL không có tên miền hợp lệ.")

    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError(f"Không thể phân giải tên miền '{host}': {exc}") from exc

    if not infos:
        raise ValueError(f"Không tìm thấy địa chỉ IP cho '{host}'.")

    for info in infos:
        ip_str = info[4][0]
        ip = ipaddress.ip_address(ip_str)
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            raise ValueError(f"Từ chối truy cập địa chỉ nội bộ/không công khai ({ip_str}) để bảo mật.")
    return parsed


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    max_redirections = 5

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        resolved = urllib.parse.urljoin(req.full_url, newurl)
        _validate_public_url(resolved)
        return super().redirect_request(req, fp, code, msg, headers, resolved)


def _suggest_filename_from_url(url: str, ext: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    base = Path(urllib.parse.unquote(parsed.path)).stem
    base = re.sub(r"[^A-Za-z0-9._-]+", "-", base).strip("-._")
    if not base:
        base = "web-watermark"
    return f"{base[:48]}{ext}"


def fetch_remote_image_bytes(
    url: str,
    max_bytes: int = 15 * 1024 * 1024,
    timeout: float = 15.0,
) -> Tuple[bytes, str, str]:
    """Download and verify a remote http(s) image safely with SSRF protection."""
    _validate_public_url(url)
    opener = urllib.request.build_opener(_SafeRedirectHandler())
    req = urllib.request.Request(
        url.strip(),
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "image/*,*/*;q=0.8",
        },
    )
    try:
        with opener.open(req, timeout=timeout) as resp:
            # Double-check final URL after any redirects
            _validate_public_url(resp.geturl())
            chunks: List[bytes] = []
            total = 0
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise ValueError(f"Ảnh vượt quá giới hạn {max_bytes // (1024 * 1024)} MB.")
                chunks.append(chunk)
            data = b"".join(chunks)
    except urllib.error.HTTPError as exc:
        raise ValueError(f"Máy chủ ảnh trả về lỗi HTTP {exc.code}.") from exc
    except urllib.error.URLError as exc:
        raise ValueError(f"Không thể tải ảnh từ URL: {exc.reason}") from exc

    if not data:
        raise ValueError("URL không trả về dữ liệu.")

    try:
        with Image.open(io.BytesIO(data)) as im:
            fmt = (im.format or "").upper()
            im.verify()
    except Exception as exc:
        raise ValueError("Dữ liệu tải về không phải file ảnh hợp lệ (PNG/JPG/WebP/BMP/GIF).") from exc

    mime, ext = _FORMAT_TO_MIME.get(fmt, ("image/png", ".png"))
    suggested = _suggest_filename_from_url(url, ext)
    return data, mime, suggested


def resolve_watermark_source(source: str, base_dir: Optional[Path] = None) -> Image.Image:
    """Resolve a local path or http(s) URL into an EXIF-transposed RGBA Image."""
    src = source.strip()
    if src.lower().startswith(("http://", "https://")):
        digest = hashlib.sha256(src.encode("utf-8")).hexdigest()[:16]
        cache_root = (base_dir or _APP_DIR) / "watermarks" / "_cache"
        try:
            cache_root.mkdir(parents=True, exist_ok=True)
        except OSError:
            cache_root = Path(tempfile.gettempdir()) / "tonghub_wm_cache"
            cache_root.mkdir(parents=True, exist_ok=True)

        existing = list(cache_root.glob(f"{digest}.*"))
        if existing and existing[0].is_file():
            with Image.open(existing[0]) as im:
                return ImageOps.exif_transpose(im).convert("RGBA")

        data, _, suggested = fetch_remote_image_bytes(src)
        ext = Path(suggested).suffix.lower() or ".png"
        cache_path = cache_root / f"{digest}{ext}"
        try:
            cache_path.write_bytes(data)
        except OSError:
            pass
        with Image.open(io.BytesIO(data)) as im:
            return ImageOps.exif_transpose(im).convert("RGBA")

    p = Path(src).expanduser()
    candidates = [p]
    if not p.is_absolute():
        if base_dir is not None:
            candidates.append(base_dir / p)
        candidates.append(_APP_DIR / p)

    resolved: Optional[Path] = None
    for cand in candidates:
        if cand.is_file():
            resolved = cand.resolve()
            break
    if resolved is None:
        raise FileNotFoundError(f"Không tìm thấy ảnh watermark: {source}")

    st = resolved.stat()
    cache_key = (str(resolved), st.st_mtime_ns, st.st_size)
    if cache_key in _WM_RAW_CACHE:
        return _WM_RAW_CACHE[cache_key].copy()

    with Image.open(resolved) as im:
        rgba = ImageOps.exif_transpose(im).convert("RGBA")
    _WM_RAW_CACHE[cache_key] = rgba
    return rgba.copy()


# ---------------------------------------------------------------------------
# Custom Image-to-Watermark Processor (Matches JS Canvas Engine)
# ---------------------------------------------------------------------------

def _sample_corner_bg(rgba: Image.Image) -> Tuple[float, float, float]:
    w, h = rgba.size
    px = rgba.load()
    sample_r: List[int] = []
    sample_g: List[int] = []
    sample_b: List[int] = []
    corners = [(0, 0), (max(0, w - 3), 0), (0, max(0, h - 3)), (max(0, w - 3), max(0, h - 3))]
    for cx, cy in corners:
        for y in range(cy, min(h, cy + 3)):
            for x in range(cx, min(w, cx + 3)):
                r, g, b, a = px[x, y]
                if a >= 20:
                    sample_r.append(r)
                    sample_g.append(g)
                    sample_b.append(b)
    if not sample_r:
        return (255.0, 255.0, 255.0)
    sample_r.sort()
    sample_g.sort()
    sample_b.sort()
    mid = len(sample_r) // 2
    return (float(sample_r[mid]), float(sample_g[mid]), float(sample_b[mid]))


def _remove_bg_flood_fill(rgba: Image.Image, bg_mode: str, tolerance: float, feather: float) -> Image.Image:
    w, h = rgba.size
    out = rgba.copy()
    px = out.load()

    # Check if perimeter is already mostly transparent in auto mode
    perim_coords: List[Tuple[int, int]] = []
    for x in range(w):
        perim_coords.append((x, 0))
        if h > 1:
            perim_coords.append((x, h - 1))
    for y in range(1, h - 1):
        perim_coords.append((0, y))
        if w > 1:
            perim_coords.append((w - 1, y))

    if bg_mode == "auto" and perim_coords:
        trans_count = sum(1 for x, y in perim_coords if px[x, y][3] < 20)
        if trans_count / float(len(perim_coords)) > 0.25:
            return out

    if bg_mode == "white":
        tr, tg, tb = 255.0, 255.0, 255.0
    elif bg_mode == "black":
        tr, tg, tb = 0.0, 0.0, 0.0
    else:
        tr, tg, tb = _sample_corner_bg(out)

    tol_dist = max(0.0, min(100.0, float(tolerance))) * 2.55
    feather_dist = max(0.0, min(30.0, float(feather))) * 2.55
    tol_sq = tol_dist * tol_dist

    bg_mask = bytearray(w * h)
    q: collections.deque[Tuple[int, int]] = collections.deque()

    def is_bg_pixel(r: int, g: int, b: int, a: int) -> bool:
        if a < 16:
            return True
        dr = r - tr
        dg = g - tg
        db = b - tb
        return (dr * dr + dg * dg + db * db) <= tol_sq

    for x, y in perim_coords:
        idx = y * w + x
        if not bg_mask[idx]:
            r, g, b, a = px[x, y]
            if is_bg_pixel(r, g, b, a):
                bg_mask[idx] = 1
                q.append((x, y))

    while q:
        cx, cy = q.popleft()
        if cx > 0:
            ni = cy * w + (cx - 1)
            if not bg_mask[ni] and is_bg_pixel(*px[cx - 1, cy]):
                bg_mask[ni] = 1
                q.append((cx - 1, cy))
        if cx + 1 < w:
            ni = cy * w + (cx + 1)
            if not bg_mask[ni] and is_bg_pixel(*px[cx + 1, cy]):
                bg_mask[ni] = 1
                q.append((cx + 1, cy))
        if cy > 0:
            ni = (cy - 1) * w + cx
            if not bg_mask[ni] and is_bg_pixel(*px[cx, cy - 1]):
                bg_mask[ni] = 1
                q.append((cx, cy - 1))
        if cy + 1 < h:
            ni = (cy + 1) * w + cx
            if not bg_mask[ni] and is_bg_pixel(*px[cx, cy + 1]):
                bg_mask[ni] = 1
                q.append((cx, cy + 1))

    # Clear background mask alpha
    for y in range(h):
        row = y * w
        for x in range(w):
            if bg_mask[row + x]:
                r, g, b, _ = px[x, y]
                px[x, y] = (r, g, b, 0)

    # Feather up to 2-pixel boundary band adjacent to bg_mask
    if feather_dist > 0.5:
        band: set[Tuple[int, int]] = set()
        curr_edge: List[Tuple[int, int]] = []
        for y in range(h):
            row = y * w
            for x in range(w):
                if bg_mask[row + x]:
                    continue
                adj = False
                for dy in (-1, 0, 1):
                    ny = y + dy
                    if 0 <= ny < h:
                        nrow = ny * w
                        for dx in (-1, 0, 1):
                            if dx == 0 and dy == 0:
                                continue
                            nx = x + dx
                            if 0 <= nx < w and bg_mask[nrow + nx]:
                                adj = True
                                break
                    if adj:
                        break
                if adj:
                    band.add((x, y))
                    curr_edge.append((x, y))
        # Second ring
        for x, y in curr_edge:
            for dy in (-1, 0, 1):
                ny = y + dy
                if 0 <= ny < h:
                    nrow = ny * w
                    for dx in (-1, 0, 1):
                        nx = x + dx
                        if 0 <= nx < w and not bg_mask[nrow + nx]:
                            band.add((nx, ny))

        for x, y in band:
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            dist = math.sqrt((r - tr) ** 2 + (g - tg) ** 2 + (b - tb) ** 2)
            if dist < tol_dist + feather_dist:
                factor = max(0.0, min(1.0, (dist - tol_dist) / feather_dist))
                px[x, y] = (r, g, b, int(round(a * factor)))

    return out


def _trim_transparent(rgba: Image.Image, alpha_threshold: int = 12) -> Image.Image:
    alpha = rgba.split()[3]
    mask = alpha.point(lambda a: 255 if a > alpha_threshold else 0)
    bbox = mask.getbbox()
    if bbox:
        return rgba.crop(bbox)
    return rgba


def _apply_shape_mask(rgba: Image.Image, shape: str, theme: str) -> Image.Image:
    if shape not in ("circle", "rounded"):
        return rgba
    w, h = rgba.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    sq = rgba.crop((left, top, left + side, top + side))

    S = 2
    hi = side * S
    mask_hi = Image.new("L", (hi, hi), 0)
    md = ImageDraw.Draw(mask_hi)
    pad = max(1, S)
    if shape == "circle":
        md.ellipse([pad, pad, hi - 1 - pad, hi - 1 - pad], fill=255)
    else:
        rad = int(round(hi * 0.22))
        md.rounded_rectangle([pad, pad, hi - 1 - pad, hi - 1 - pad], radius=rad, fill=255)
    mask = mask_hi.resize((side, side), Image.Resampling.LANCZOS)

    orig_a = sq.split()[3]
    combined_a = Image.eval(orig_a, lambda a: a)
    ap = combined_a.load()
    mp = mask.load()
    for y in range(side):
        for x in range(side):
            if mp[x, y] < ap[x, y]:
                ap[x, y] = mp[x, y]
    sq.putalpha(combined_a)

    # Subtle 1.5px ring outline
    ring_col = PALETTES[theme]["ring"]
    ring_hi = Image.new("RGBA", (hi, hi), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring_hi)
    rw = max(2, int(round(1.5 * S * max(1.0, side / 128.0))))
    inset = rw // 2 + S
    if shape == "circle":
        rd.ellipse([inset, inset, hi - 1 - inset, hi - 1 - inset], outline=ring_col, width=rw)
    else:
        rad = max(2, int(round(hi * 0.22)) - inset)
        rd.rounded_rectangle([inset, inset, hi - 1 - inset, hi - 1 - inset], radius=rad, outline=ring_col, width=rw)
    ring = ring_hi.resize((side, side), Image.Resampling.LANCZOS)
    return Image.alpha_composite(sq, ring)


def _apply_mono_stamp(rgba: Image.Image, theme: str) -> Image.Image:
    w, h = rgba.size
    out = rgba.copy()
    px = out.load()
    fg = PALETTES[theme]["fg"]

    # Sample opaque pixels to decide whether to keep silhouette or knock out internal contrast
    opaque_lums: List[float] = []
    step = max(1, (w * h) // 4000)
    idx = 0
    min_a = 255
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < min_a:
                min_a = a
            if a >= 40:
                if idx % step == 0:
                    opaque_lums.append(0.299 * r + 0.587 * g + 0.114 * b)
                idx += 1

    if min_a > 240:
        cr, cg, cb = _sample_corner_bg(out)
        corner_lum = 0.299 * cr + 0.587 * cg + 0.114 * cb
        for y in range(h):
            for x in range(w):
                r, g, b, _ = px[x, y]
                lum = 0.299 * r + 0.587 * g + 0.114 * b
                contrast = min(255, int(round(abs(lum - corner_lum) * 1.45)))
                px[x, y] = (fg[0], fg[1], fg[2], contrast)
        return out

    # Check luminance contrast spread among opaque pixels (e.g. white 'A' inside dark navy badge)
    if len(opaque_lums) >= 16:
        opaque_lums.sort()
        n = len(opaque_lums)
        p05 = opaque_lums[max(0, int(n * 0.05))]
        med = opaque_lums[n // 2]
        p95 = opaque_lums[min(n - 1, int(n * 0.95))]
        if (p95 - p05) > 70.0:
            if med >= 128.0:
                # Light plate with dark glyph/ink inside -> keep dark glyph
                denom = max(32.0, med - p05)
                for y in range(h):
                    for x in range(w):
                        r, g, b, a = px[x, y]
                        if a == 0:
                            px[x, y] = (fg[0], fg[1], fg[2], 0)
                            continue
                        lum = 0.299 * r + 0.587 * g + 0.114 * b
                        strength = max(0.0, min(1.0, (med - lum) / denom))
                        px[x, y] = (fg[0], fg[1], fg[2], int(round(a * strength)))
            else:
                # Dark badge with light glyph inside -> stencil cutout preserving glyph
                denom = max(32.0, p95 - med)
                for y in range(h):
                    for x in range(w):
                        r, g, b, a = px[x, y]
                        if a == 0:
                            px[x, y] = (fg[0], fg[1], fg[2], 0)
                            continue
                        lum = 0.299 * r + 0.587 * g + 0.114 * b
                        strength = max(0.0, min(1.0, (p95 - lum) / denom))
                        px[x, y] = (fg[0], fg[1], fg[2], int(round(a * strength)))
            return out

    # Single-tone logo with existing transparency -> preserve alpha silhouette cleanly
    for y in range(h):
        for x in range(w):
            _, _, _, a = px[x, y]
            px[x, y] = (fg[0], fg[1], fg[2], a)
    return out


def process_custom_watermark(img_rgba: Image.Image, theme: str, cfg: WatermarkConfig) -> Image.Image:
    """Process any source image into a clean, sized RGBA watermark layer."""
    key = (
        id(img_rgba),
        img_rgba.size,
        theme,
        cfg.remove_bg,
        cfg.bg_mode,
        round(cfg.bg_tolerance, 1),
        round(cfg.bg_feather, 1),
        cfg.trim,
        cfg.mono,
        cfg.shape,
    )
    if key in _WM_PROC_CACHE:
        return _WM_PROC_CACHE[key].copy()

    work = img_rgba.convert("RGBA")
    max_dim = 640
    if max(work.size) > max_dim:
        work.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

    if cfg.remove_bg:
        work = _remove_bg_flood_fill(work, cfg.bg_mode, cfg.bg_tolerance, cfg.bg_feather)

    if cfg.trim:
        work = _trim_transparent(work)

    if cfg.shape in ("circle", "rounded"):
        work = _apply_shape_mask(work, cfg.shape, theme)

    if cfg.mono:
        work = _apply_mono_stamp(work, theme)

    _WM_PROC_CACHE[key] = work
    return work.copy()


def _fit_size(src_w: int, src_h: int, max_w: float, max_h: float) -> Tuple[int, int]:
    if src_w <= 0 or src_h <= 0:
        return (1, 1)
    ratio = min(max_w / float(src_w), max_h / float(src_h))
    return (max(1, int(round(src_w * ratio))), max(1, int(round(src_h * ratio))))


def _scale_alpha(img_rgba: Image.Image, factor: float) -> Image.Image:
    f = max(0.0, min(1.0, factor))
    if f >= 0.999:
        return img_rgba
    out = img_rgba.copy()
    a = out.split()[3].point(lambda v: int(round(v * f)))
    out.putalpha(a)
    return out


# ---------------------------------------------------------------------------
# Emblem & Badge Drawing
# ---------------------------------------------------------------------------

def draw_chamfer_t(
    draw: ImageDraw.ImageDraw,
    ox: float,
    oy: float,
    size: float,
    t_color: Tuple[int, int, int, int],
    dot_color: Tuple[int, int, int, int],
) -> None:
    """Draw the canonical TongHub Chamfer T emblem scaled from its 64x64 viewBox."""
    k = size / 64.0
    poly = [(ox + x * k, oy + y * k) for x, y in CHAMFER_T_POLY]
    draw.polygon(poly, fill=t_color)
    cx = ox + DOT_CX * k
    cy = oy + DOT_CY * k
    r = DOT_R * k
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=dot_color)


def _clamp_box(box: Tuple[int, int, int, int], w: int, h: int) -> Tuple[int, int, int, int]:
    x0 = max(0, min(w - 1, int(box[0])))
    y0 = max(0, min(h - 1, int(box[1])))
    x1 = max(x0 + 1, min(w, int(box[2])))
    y1 = max(y0 + 1, min(h, int(box[3])))
    return (x0, y0, x1, y1)


def region_luminance(img_rgb: Image.Image, box: Tuple[int, int, int, int]) -> float:
    """Compute perceived luminance (0..255) over a clamped bounding box."""
    w, h = img_rgb.size
    crop = img_rgb.crop(_clamp_box(box, w, h))
    r, g, b = ImageStat.Stat(crop).mean[:3]
    return 0.299 * r + 0.587 * g + 0.114 * b


def detect_region_theme(img_rgb: Image.Image, box: Tuple[int, int, int, int], style: str) -> Tuple[str, float]:
    """Return ('light'|'dark', luminance) using contrast thresholds tailored to style."""
    lum = region_luminance(img_rgb, box)
    threshold = 175.0 if style in ("pill", "lockup", "both") else 145.0
    return ("light" if lum >= threshold else "dark", lum)


def _rgba(rgb: Tuple[int, int, int], alpha_float: float) -> Tuple[int, int, int, int]:
    a = max(0, min(255, int(round(alpha_float))))
    return (rgb[0], rgb[1], rgb[2], a)


def _measure_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont) -> Tuple[int, int, int, int]:
    bbox = draw.textbbox((0, 0), text, font=font)
    return (bbox[0], bbox[1], bbox[2], bbox[3])


def _effective_opacity(style: str, opacity: Optional[float]) -> float:
    if opacity is not None:
        return max(0.05, min(1.0, float(opacity)))
    return 0.18 if style == "tiled" else 0.90


def _resolve_labels(cfg: WatermarkConfig) -> Tuple[str, str]:
    """Return (title, subtitle) strings according to default vs custom watermark mode."""
    if cfg.watermark:
        title = (cfg.brand_text or "").strip()
        subtitle = (cfg.subtitle or "").strip()
        return (title, subtitle)
    title = (cfg.brand_text or "").strip() or BRAND
    subtitle = (cfg.subtitle if cfg.subtitle is not None else f"© {cfg.year} · All rights reserved").strip()
    return (title, subtitle)


def _render_single_badge(
    w: int,
    h: int,
    style: str,
    theme: str,
    scale: float,
    opacity: float,
    title: str,
    subtitle: str,
    font_bold_path: Optional[str],
    font_reg_path: Optional[str],
    custom_emblem: Optional[Image.Image] = None,
) -> Image.Image:
    """Render pill, minimal, or lockup badge as an RGBA layer using 4x supersampling."""
    pal = PALETTES[theme]
    S = 4
    u = max(0.35, min(w, h) / 576.0) * max(0.25, scale)
    tmp_draw = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    has_title = bool(title.strip())
    has_sub = bool(subtitle.strip())
    is_image_only = custom_emblem is not None and not has_title and not has_sub

    def build_for_u(curr_u: float) -> Image.Image:
        # Image-only custom watermark mode
        if is_image_only and custom_emblem is not None:
            if style == "lockup":
                em_w, em_h = _fit_size(custom_emblem.width, custom_emblem.height, 96 * curr_u * S, 96 * curr_u * S)
                pad_x = int(round(14 * curr_u * S))
                pad_y = int(round(14 * curr_u * S))
                radius = int(round(14 * curr_u * S))
            elif style == "pill":
                em_w, em_h = _fit_size(custom_emblem.width, custom_emblem.height, 136 * curr_u * S, 44 * curr_u * S)
                pad_x = int(round(14 * curr_u * S))
                pad_y = int(round(9 * curr_u * S))
                radius = -1  # capsule
            else:  # minimal
                em_w, em_h = _fit_size(custom_emblem.width, custom_emblem.height, 148 * curr_u * S, 62 * curr_u * S)
                pad_x = int(round(4 * curr_u * S))
                pad_y = int(round(4 * curr_u * S))
                radius = 0

            cw = em_w + pad_x * 2
            ch = em_h + pad_y * 2
            layer = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            if style in ("pill", "lockup"):
                bg_alpha = (204 if theme == "light" else 178) * opacity
                border_alpha = 215 * opacity
                border_w = max(1, int(round(1.0 * curr_u * S)))
                r = (ch // 2) if radius < 0 else radius
                d.rounded_rectangle(
                    [0, 0, cw - 1, ch - 1],
                    radius=r,
                    fill=_rgba(pal["bg"], bg_alpha),
                    outline=_rgba(pal["border"], border_alpha),
                    width=border_w,
                )

            stamp = _scale_alpha(custom_emblem.resize((em_w, em_h), Image.Resampling.LANCZOS), opacity)
            layer.alpha_composite(stamp, ((cw - em_w) // 2, (ch - em_h) // 2))
            return layer.resize((max(1, cw // S), max(1, ch // S)), Image.Resampling.LANCZOS)

        if style == "lockup":
            em_h_target = int(round(46 * curr_u * S))
            if custom_emblem is not None:
                em_w, em_h = _fit_size(custom_emblem.width, custom_emblem.height, em_h_target * 2.2, em_h_target)
            else:
                em_w, em_h = em_h_target, em_h_target

            f_brand = find_font(True, int(round(16 * curr_u * S)), font_bold_path)
            f_sub = find_font(False, int(round(8.5 * curr_u * S)), font_reg_path)
            if has_title:
                b_box = _measure_text(tmp_draw, title, f_brand)
                bw, bh = b_box[2] - b_box[0], b_box[3] - b_box[1]
            else:
                b_box = (0, 0, 0, 0)
                bw, bh = 0, 0
            if has_sub:
                s_box = _measure_text(tmp_draw, subtitle, f_sub)
                sw, sh = s_box[2] - s_box[0], s_box[3] - s_box[1]
            else:
                s_box = (0, 0, 0, 0)
                sw, sh = 0, 0

            pad_x = int(round(18 * curr_u * S))
            pad_y = int(round(12 * curr_u * S))
            gap_em = int(round(6 * curr_u * S)) if (has_title or has_sub) else 0
            gap_sub = int(round(4 * curr_u * S)) if (has_title and has_sub) else 0

            content_w = max(em_w, bw, sw)
            cw = content_w + pad_x * 2
            ch = pad_y * 2 + em_h + gap_em + bh + gap_sub + sh
            radius = int(round(14 * curr_u * S))

            layer = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            bg_alpha = (204 if theme == "light" else 178) * opacity
            border_alpha = 210 * opacity
            border_w = max(1, int(round(1.0 * curr_u * S)))
            d.rounded_rectangle(
                [0, 0, cw - 1, ch - 1],
                radius=radius,
                fill=_rgba(pal["bg"], bg_alpha),
                outline=_rgba(pal["border"], border_alpha),
                width=border_w,
            )

            fg_alpha = 255 * opacity
            muted_alpha = 215 * opacity
            em_x = int(round((cw - em_w) / 2.0))
            em_y = pad_y
            if custom_emblem is not None:
                stamp = _scale_alpha(custom_emblem.resize((em_w, em_h), Image.Resampling.LANCZOS), opacity)
                layer.alpha_composite(stamp, (em_x, em_y))
            else:
                draw_chamfer_t(
                    d,
                    em_x,
                    em_y,
                    em_h,
                    _rgba(pal["fg"], fg_alpha),
                    _rgba(pal["accent"], fg_alpha),
                )

            cur_y = em_y + em_h + gap_em
            if has_title:
                bx = (cw - bw) / 2.0 - b_box[0]
                d.text((bx, cur_y - b_box[1]), title, font=f_brand, fill=_rgba(pal["fg"], fg_alpha))
                cur_y += bh + gap_sub
            if has_sub:
                sx = (cw - sw) / 2.0 - s_box[0]
                d.text((sx, cur_y - s_box[1]), subtitle, font=f_sub, fill=_rgba(pal["muted"], muted_alpha))

            return layer.resize((max(1, cw // S), max(1, ch // S)), Image.Resampling.LANCZOS)

        # pill or minimal (horizontal layout)
        if has_sub and has_title:
            em_h_target = int(round(32 * curr_u * S))
            f_brand = find_font(True, int(round(15.5 * curr_u * S)), font_bold_path)
            f_sub = find_font(False, int(round(8.8 * curr_u * S)), font_reg_path)
        else:
            em_h_target = int(round(28 * curr_u * S))
            f_brand = find_font(True, int(round(16 * curr_u * S)), font_bold_path)
            f_sub = find_font(False, int(round(10.0 * curr_u * S)), font_reg_path)

        if custom_emblem is not None:
            em_w, em_h = _fit_size(custom_emblem.width, custom_emblem.height, em_h_target * 2.4, em_h_target)
        else:
            em_w, em_h = em_h_target, em_h_target

        if has_title:
            b_box = _measure_text(tmp_draw, title, f_brand)
            bw, bh = b_box[2] - b_box[0], b_box[3] - b_box[1]
        else:
            b_box = (0, 0, 0, 0)
            bw, bh = 0, 0
        if has_sub:
            s_box = _measure_text(tmp_draw, subtitle, f_sub)
            sw, sh = s_box[2] - s_box[0], s_box[3] - s_box[1]
        else:
            s_box = (0, 0, 0, 0)
            sw, sh = 0, 0

        text_gap = int(round(3.5 * curr_u * S)) if (has_title and has_sub) else 0
        text_block_h = bh + text_gap + sh
        text_block_w = max(bw, sw)

        if style == "pill":
            pad_l = int(round(10 * curr_u * S))
            pad_r = int(round(16 * curr_u * S))
            pad_y = int(round(8 * curr_u * S))
            gap = int(round(8 * curr_u * S))
        else:  # minimal
            pad_l = int(round(6 * curr_u * S))
            pad_r = int(round(8 * curr_u * S))
            pad_y = int(round(6 * curr_u * S))
            gap = int(round(7 * curr_u * S))

        inner_h = max(em_h, text_block_h)
        cw = pad_l + em_w + gap + text_block_w + pad_r
        ch = inner_h + pad_y * 2

        layer = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)

        if style == "pill":
            bg_alpha = (204 if theme == "light" else 178) * opacity
            border_alpha = 215 * opacity
            border_w = max(1, int(round(1.0 * curr_u * S)))
            d.rounded_rectangle(
                [0, 0, cw - 1, ch - 1],
                radius=ch // 2,
                fill=_rgba(pal["bg"], bg_alpha),
                outline=_rgba(pal["border"], border_alpha),
                width=border_w,
            )

        fg_alpha = 255 * opacity
        muted_alpha = (225 if style == "pill" else 235) * opacity

        em_y = int(round((ch - em_h) / 2.0))
        if custom_emblem is not None:
            stamp = _scale_alpha(custom_emblem.resize((em_w, em_h), Image.Resampling.LANCZOS), opacity)
            layer.alpha_composite(stamp, (pad_l, em_y))
        else:
            draw_chamfer_t(
                d,
                pad_l,
                em_y,
                em_h,
                _rgba(pal["fg"], fg_alpha),
                _rgba(pal["accent"], fg_alpha),
            )

        tx_base = pad_l + em_w + gap
        ty_cur = (ch - text_block_h) / 2.0
        if has_title:
            d.text(
                (tx_base - b_box[0], ty_cur - b_box[1]),
                title,
                font=f_brand,
                fill=_rgba(pal["fg"], fg_alpha),
            )
            ty_cur += bh + text_gap
        if has_sub:
            d.text(
                (tx_base - s_box[0], ty_cur - s_box[1]),
                subtitle,
                font=f_sub,
                fill=_rgba(pal["muted"] if style == "pill" else pal["fg"], muted_alpha),
            )

        return layer.resize((max(1, cw // S), max(1, ch // S)), Image.Resampling.LANCZOS)

    badge = build_for_u(u)
    max_w = int(w * 0.65)
    if badge.width > max_w and max_w >= 40:
        ratio = max_w / float(badge.width)
        badge = build_for_u(u * ratio)
    return badge


def _render_tiled_layer(
    w: int,
    h: int,
    theme: str,
    scale: float,
    opacity: float,
    font_bold_path: Optional[str],
    title: str = BRAND,
    custom_emblem: Optional[Image.Image] = None,
) -> Image.Image:
    """Render a diagonal -30 deg repeating emblem (+ optional title) grid covering the full frame."""
    pal = PALETTES[theme]
    short_edge = min(w, h)
    u = max(0.35, short_edge / 576.0) * max(0.3, scale)

    diag = int(math.ceil(math.hypot(w, h) * 1.4))
    canvas = Image.new("RGBA", (diag, diag), (0, 0, 0, 0))

    S = 2
    eff_op = max(0.03, min(1.0, opacity))
    alpha_val = 255 * eff_op
    has_title = bool(title.strip())

    if custom_emblem is not None and not has_title:
        em_w, em_h = _fit_size(custom_emblem.width, custom_emblem.height, 84 * u * S, 36 * u * S)
        stamp_w = em_w + int(round(12 * u * S))
        stamp_h = em_h + int(round(12 * u * S))
        stamp_hi = Image.new("RGBA", (stamp_w, stamp_h), (0, 0, 0, 0))
        em_scaled = _scale_alpha(custom_emblem.resize((em_w, em_h), Image.Resampling.LANCZOS), eff_op)
        stamp_hi.alpha_composite(em_scaled, ((stamp_w - em_w) // 2, (stamp_h - em_h) // 2))
    else:
        em_h_target = int(round(26 * u * S))
        if custom_emblem is not None:
            em_w, em_h = _fit_size(custom_emblem.width, custom_emblem.height, em_h_target * 2.4, em_h_target)
        else:
            em_w, em_h = em_h_target, em_h_target
        f_brand = find_font(True, int(round(14 * u * S)), font_bold_path)
        tmp_d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
        b_box = _measure_text(tmp_d, title or BRAND, f_brand)
        bw, bh = b_box[2] - b_box[0], b_box[3] - b_box[1]
        gap = int(round(6 * u * S))
        stamp_w = em_w + gap + bw + int(round(8 * u * S))
        stamp_h = max(em_h, bh) + int(round(8 * u * S))

        stamp_hi = Image.new("RGBA", (stamp_w, stamp_h), (0, 0, 0, 0))
        sd = ImageDraw.Draw(stamp_hi)
        if custom_emblem is not None:
            em_scaled = _scale_alpha(custom_emblem.resize((em_w, em_h), Image.Resampling.LANCZOS), eff_op)
            stamp_hi.alpha_composite(em_scaled, (0, (stamp_h - em_h) // 2))
        else:
            draw_chamfer_t(
                sd,
                0,
                (stamp_h - em_h) / 2.0,
                em_h,
                _rgba(pal["fg"], alpha_val),
                _rgba(pal["accent"], alpha_val),
            )
        sd.text(
            (em_w + gap - b_box[0], (stamp_h - bh) / 2.0 - b_box[1]),
            title or BRAND,
            font=f_brand,
            fill=_rgba(pal["fg"], alpha_val),
        )

    stamp = stamp_hi.resize((max(1, stamp_w // S), max(1, stamp_h // S)), Image.Resampling.LANCZOS)

    step_x = int(stamp.width * 1.75)
    step_y = int(stamp.height * 3.1)
    step_x = max(step_x, int(110 * u))
    step_y = max(step_y, int(92 * u))

    row = 0
    y = 0
    while y < diag + step_y:
        offset_x = (step_x // 2) if (row % 2 == 1) else 0
        x = -step_x + offset_x
        while x < diag + step_x:
            canvas.alpha_composite(stamp, (x, y))
            x += step_x
        y += step_y
        row += 1

    # Rotate +30 deg CCW -> text slopes upward at -30 deg visual tilt
    rotated = canvas.rotate(30, resample=Image.Resampling.BICUBIC, expand=False)
    left = (diag - w) // 2
    top = (diag - h) // 2
    return rotated.crop((left, top, left + w, top + h))


def compute_position(
    img_w: int,
    img_h: int,
    layer_w: int,
    layer_h: int,
    pos: str,
    margin_px: int,
) -> Tuple[int, int]:
    if pos == "bottom-left":
        return (margin_px, max(0, img_h - layer_h - margin_px))
    if pos == "bottom-right":
        return (max(0, img_w - layer_w - margin_px), max(0, img_h - layer_h - margin_px))
    if pos == "top-left":
        return (margin_px, margin_px)
    if pos == "top-right":
        return (max(0, img_w - layer_w - margin_px), margin_px)
    if pos == "bottom-center":
        return (max(0, (img_w - layer_w) // 2), max(0, img_h - layer_h - margin_px))
    if pos == "center":
        return (max(0, (img_w - layer_w) // 2), max(0, (img_h - layer_h) // 2))
    return (margin_px, max(0, img_h - layer_h - margin_px))


def _composite_with_shadow(base_rgba: Image.Image, badge: Image.Image, pos: Tuple[int, int], theme: str, style: str, u: float) -> Image.Image:
    shadow = Image.new("RGBA", base_rgba.size, (0, 0, 0, 0))
    if style == "minimal":
        shadow_alpha = 155 if theme == "dark" else 90
        blur_r = max(1.5, 4.5 * u)
        dy = max(1, int(round(2 * u)))
    else:
        shadow_alpha = 110 if theme == "dark" else 65
        blur_r = max(1.5, 5.0 * u)
        dy = max(1, int(round(2.5 * u)))

    shadow_rgb = (0, 0, 0) if theme == "dark" else (24, 24, 27)
    alpha_mask = badge.split()[3].point(lambda a: int(a * shadow_alpha / 255))
    sx, sy = pos[0], pos[1] + dy
    tmp = Image.new("RGBA", badge.size, (*shadow_rgb, 255))
    shadow.paste(tmp, (sx, sy), alpha_mask)
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=blur_r))

    out = Image.alpha_composite(base_rgba, shadow)
    out.alpha_composite(badge, pos)
    return out


def render_badge_layer(
    w: int,
    h: int,
    style: str,
    theme: str,
    scale: float,
    opacity: float,
    subtitle: str,
    font_bold_path: Optional[str] = None,
    font_reg_path: Optional[str] = None,
    title: str = BRAND,
    custom_emblem: Optional[Image.Image] = None,
) -> Image.Image:
    """Public helper returning either a full-canvas tiled layer or a cropped badge layer."""
    if style == "tiled":
        return _render_tiled_layer(w, h, theme, scale, opacity, font_bold_path, title=title, custom_emblem=custom_emblem)
    badge_style = "pill" if style == "both" else style
    return _render_single_badge(
        w, h, badge_style, theme, scale, opacity, title, subtitle, font_bold_path, font_reg_path, custom_emblem=custom_emblem
    )


def _resolve_output_path(
    src_path: Path,
    output_arg: Optional[Path],
    single_mode: bool,
    cfg: WatermarkConfig,
    input_root: Optional[Path] = None,
) -> Path:
    fmt_ext_map = {"jpg": ".jpg", "png": ".png", "webp": ".webp"}
    target_ext = fmt_ext_map.get(cfg.out_format, src_path.suffix.lower())
    if target_ext not in (".jpg", ".jpeg", ".png", ".webp"):
        target_ext = ".jpg" if cfg.out_format == "same" else fmt_ext_map[cfg.out_format]

    if output_arg is not None and single_mode:
        if output_arg.is_dir() or str(output_arg).endswith(os.sep):
            stem = src_path.stem if cfg.keep_name else f"{src_path.stem}{cfg.suffix}"
            return output_arg / f"{stem}{target_ext}"
        return output_arg

    if output_arg is not None:
        rel_parent = Path()
        if input_root is not None:
            try:
                rel_parent = src_path.parent.relative_to(input_root)
            except ValueError:
                rel_parent = Path()
        stem = src_path.stem if cfg.keep_name else f"{src_path.stem}{cfg.suffix}"
        return output_arg / rel_parent / f"{stem}{target_ext}"

    return src_path.parent / f"{src_path.stem}{cfg.suffix}{target_ext}"


def apply_watermark(src_path: Path, dst_path: Path, cfg: WatermarkConfig) -> Dict[str, object]:
    """Step 1: auto-clean Gemini/NotebookLM/manual boxes. Step 2: apply watermark unless clean_only."""
    title, subtitle = _resolve_labels(cfg)
    eff_opacity = _effective_opacity(cfg.style, cfg.opacity)
    raw_custom_wm: Optional[Image.Image] = None
    if not cfg.clean_only and cfg.watermark:
        raw_custom_wm = resolve_watermark_source(cfg.watermark, base_dir=cfg.config_dir)

    with Image.open(src_path) as raw_img:
        orig_exif = raw_img.getexif()
        img = ImageOps.exif_transpose(raw_img)
        has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
        base_rgba = img.convert("RGBA")

    w, h = base_rgba.size
    short_edge = min(w, h)
    margin_px = max(4, int(round(short_edge * (cfg.margin_pct / 100.0))))
    u = max(0.35, short_edge / 576.0) * cfg.scale

    # Step 1: AI logo auto-cleanup & manual erase boxes
    cleaned_detections: List[Dict[str, object]] = []
    if cfg.auto_clean != "off" or cfg.erase_boxes:
        clean_opts = ai_cleaner.CleanOptions(
            mode=cfg.auto_clean,
            targets=cfg.clean_targets,
            residual_cleanup=cfg.clean_residual,
            manual_boxes=cfg.erase_boxes,
        )
        base_rgba, cleaned_detections = ai_cleaner.clean_ai_logos(base_rgba, clean_opts)

    img_rgb = base_rgba.convert("RGB")
    detected_lum: Optional[float] = None
    resolved_theme = cfg.theme

    if cfg.clean_only:
        out_rgba = base_rgba
        reported_style = "clean-only"
        reported_pos = "none"
    elif cfg.style == "tiled":
        if resolved_theme == "auto":
            resolved_theme, detected_lum = detect_region_theme(img_rgb, (0, 0, w, h), "tiled")
        else:
            detected_lum = region_luminance(img_rgb, (0, 0, w, h))
        emblem = process_custom_watermark(raw_custom_wm, resolved_theme, cfg) if raw_custom_wm is not None else None
        tiled = render_badge_layer(
            w, h, "tiled", resolved_theme, cfg.scale, eff_opacity, "",
            cfg.font_bold, cfg.font_regular, title=title, custom_emblem=emblem,
        )
        out_rgba = Image.alpha_composite(base_rgba, tiled)
        reported_style = cfg.style
        reported_pos = "tiled"
    else:
        badge_style = "pill" if cfg.style == "both" else cfg.style
        probe_theme = "dark" if resolved_theme == "auto" else resolved_theme
        probe_emblem = process_custom_watermark(raw_custom_wm, probe_theme, cfg) if raw_custom_wm is not None else None

        # Probe badge size first so auto-theme inspects the exact landing rectangle
        badge = render_badge_layer(
            w, h, badge_style, probe_theme, cfg.scale, eff_opacity, subtitle,
            cfg.font_bold, cfg.font_regular, title=title, custom_emblem=probe_emblem,
        )
        pos = compute_position(w, h, badge.width, badge.height, cfg.pos, margin_px)
        box = (pos[0], pos[1], pos[0] + badge.width, pos[1] + badge.height)

        if resolved_theme == "auto":
            resolved_theme, detected_lum = detect_region_theme(img_rgb, box, cfg.style)
            if resolved_theme != probe_theme:
                final_emblem = process_custom_watermark(raw_custom_wm, resolved_theme, cfg) if raw_custom_wm is not None else None
                badge = render_badge_layer(
                    w, h, badge_style, resolved_theme, cfg.scale, eff_opacity, subtitle,
                    cfg.font_bold, cfg.font_regular, title=title, custom_emblem=final_emblem,
                )
        else:
            detected_lum = region_luminance(img_rgb, box)

        out_rgba = base_rgba
        if cfg.style == "both":
            tiled_theme, _ = detect_region_theme(img_rgb, (0, 0, w, h), "tiled") if cfg.theme == "auto" else (resolved_theme, 0.0)
            tiled_emblem = process_custom_watermark(raw_custom_wm, tiled_theme, cfg) if raw_custom_wm is not None else None
            tiled_opacity = min(eff_opacity * 0.22, 0.20)
            tiled = render_badge_layer(
                w, h, "tiled", tiled_theme, cfg.scale, tiled_opacity, "",
                cfg.font_bold, cfg.font_regular, title=title, custom_emblem=tiled_emblem,
            )
            out_rgba = Image.alpha_composite(out_rgba, tiled)

        out_rgba = _composite_with_shadow(out_rgba, badge, pos, resolved_theme, badge_style, u)
        reported_style = cfg.style
        reported_pos = cfg.pos

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    ext = dst_path.suffix.lower()

    effective_author = (cfg.author or "").strip() or (cfg.brand_text or "").strip() or BRAND
    copyright_text = f"Copyright (c) {cfg.year} {effective_author}. All rights reserved."
    desc_text = f"Cleaned with {BRAND} ({reported_style})" if cfg.clean_only else f"Watermarked with {BRAND} ({reported_style})"
    software_text = f"{BRAND} Auto Watermark v{VERSION}"

    exif = orig_exif
    if cfg.embed_exif:
        if 0x0112 in exif:
            del exif[0x0112]  # already transposed
        exif[0x013B] = effective_author
        exif[0x8298] = copyright_text
        exif[0x010E] = desc_text
        exif[0x0131] = software_text

    if ext in (".jpg", ".jpeg"):
        if has_alpha:
            bg = Image.new("RGB", out_rgba.size, (255, 255, 255))
            bg.paste(out_rgba, mask=out_rgba.split()[3])
            out_img = bg
        else:
            out_img = out_rgba.convert("RGB")
        save_kwargs: Dict[str, object] = {
            "quality": max(1, min(100, int(cfg.quality))),
            "subsampling": 0,
            "optimize": True,
        }
        if cfg.embed_exif:
            save_kwargs["exif"] = exif.tobytes()
        out_img.save(dst_path, format="JPEG", **save_kwargs)
    elif ext == ".png":
        out_img = out_rgba if has_alpha else out_rgba.convert("RGB")
        pnginfo = PngImagePlugin.PngInfo()
        if cfg.embed_exif:
            pnginfo.add_text("Author", effective_author)
            pnginfo.add_text("Brand", effective_author)
            pnginfo.add_text("Copyright", copyright_text)
            pnginfo.add_text("Description", desc_text)
            pnginfo.add_text("Software", software_text)
        save_kwargs = {"pnginfo": pnginfo, "optimize": True}
        if cfg.embed_exif:
            save_kwargs["exif"] = exif.tobytes()
        out_img.save(dst_path, format="PNG", **save_kwargs)
    elif ext == ".webp":
        out_img = out_rgba if has_alpha else out_rgba.convert("RGB")
        save_kwargs = {"quality": max(1, min(100, int(cfg.quality)))}
        if cfg.embed_exif:
            save_kwargs["exif"] = exif.tobytes()
        out_img.save(dst_path, format="WEBP", **save_kwargs)
    else:
        out_rgba.convert("RGB").save(dst_path)

    return {
        "source": str(src_path),
        "output": str(dst_path),
        "width": w,
        "height": h,
        "style": reported_style,
        "pos": reported_pos,
        "theme": resolved_theme,
        "luminance": round(detected_lum, 1) if detected_lum is not None else None,
        "opacity": round(eff_opacity, 2),
        "exif": cfg.embed_exif,
        "author": effective_author,
        "watermark_source": "none" if cfg.clean_only else (cfg.watermark or "tonghub-default"),
        "clean_only": cfg.clean_only,
        "cleaned": cleaned_detections,
        "bytes": dst_path.stat().st_size,
    }


def _is_inside(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def collect_images(
    inputs: Sequence[Path],
    recursive: bool,
    output_dir: Optional[Path],
    suffix: str,
) -> List[Tuple[Path, Optional[Path]]]:
    """Return list of (image_path, input_root_dir_or_None), excluding outputs/temp/already-watermarked."""
    found: List[Tuple[Path, Optional[Path]]] = []
    seen: set[Path] = set()

    for raw in inputs:
        p = raw.expanduser()
        if p.is_file():
            rp = p.resolve()
            if rp in seen:
                continue
            if p.name.startswith(".") or p.suffix.lower() in TEMP_EXTS:
                continue
            if p.suffix.lower() in SUPPORTED_EXTS:
                found.append((p, None))
                seen.add(rp)
        elif p.is_dir():
            root = p.resolve()
            iterator: Iterable[Path] = p.rglob("*") if recursive else p.glob("*")
            for item in sorted(iterator):
                if not item.is_file():
                    continue
                if item.name.startswith(".") or item.suffix.lower() in TEMP_EXTS:
                    continue
                if item.suffix.lower() not in SUPPORTED_EXTS:
                    continue
                if suffix and item.stem.endswith(suffix):
                    continue
                if output_dir is not None and output_dir.resolve() != root and _is_inside(item, output_dir):
                    continue
                rp = item.resolve()
                if rp not in seen:
                    found.append((item, root))
                    seen.add(rp)
    return found


def watch_directory(
    watch_dir: Path,
    output_dir: Optional[Path],
    cfg: WatermarkConfig,
    recursive: bool,
    interval: float,
    quiet: bool,
    as_json: bool,
) -> int:
    """Continuously poll watch_dir and watermark newly added/updated stable images."""
    if not watch_dir.is_dir():
        sys.stderr.write(f"Error: watch path is not a directory: {watch_dir}\n")
        return 2

    out_dir = output_dir if output_dir is not None else watch_dir / "watermarked"
    out_dir.mkdir(parents=True, exist_ok=True)
    processed_state: Dict[str, Tuple[int, int]] = {}
    pending_sizes: Dict[str, Tuple[int, int]] = {}

    if not quiet and not as_json:
        sys.stderr.write(
            f"[T•] Watching {watch_dir} -> {out_dir} (interval={interval:.1f}s, Ctrl+C to stop)\n"
        )
        sys.stderr.flush()

    try:
        while True:
            items = collect_images([watch_dir], recursive, out_dir, cfg.suffix)
            current_keys: set[str] = set()
            for src, root in items:
                try:
                    st = src.stat()
                except OSError:
                    continue
                key = str(src.resolve())
                current_keys.add(key)
                sig = (st.st_mtime_ns, st.st_size)

                if processed_state.get(key) == sig:
                    continue

                prev_sig = pending_sizes.get(key)
                if prev_sig != sig or st.st_size == 0:
                    pending_sizes[key] = sig
                    continue

                dst = _resolve_output_path(src, out_dir, False, cfg, root)
                if dst.exists() and not cfg.overwrite:
                    processed_state[key] = sig
                    continue

                try:
                    res = apply_watermark(src, dst, cfg)
                    processed_state[key] = sig
                    pending_sizes.pop(key, None)
                    if as_json:
                        sys.stdout.write(json.dumps(res, ensure_ascii=False) + "\n")
                        sys.stdout.flush()
                    elif not quiet:
                        sys.stderr.write(f"[OK] {src.name} -> {dst} ({res['theme']}, L={res['luminance']})\n")
                        sys.stderr.flush()
                except Exception as exc:
                    sys.stderr.write(f"[ERR] {src}: {exc}\n")
                    sys.stderr.flush()

            for k in list(pending_sizes.keys()):
                if k not in current_keys:
                    pending_sizes.pop(k, None)

            time.sleep(max(0.2, interval))
    except KeyboardInterrupt:
        if not quiet and not as_json:
            sys.stderr.write(f"\n[T•] Watch stopped cleanly ({len(processed_state)} processed).\n")
        return 0


def _parse_targets(raw: object) -> Tuple[str, ...]:
    if raw is None:
        return ("gemini", "notebook")
    if isinstance(raw, (list, tuple)):
        items = [str(x).strip().lower() for x in raw if str(x).strip()]
    else:
        items = [x.strip().lower() for x in str(raw).split(",") if x.strip()]
    return tuple(items) if items else ("gemini", "notebook")


def _parse_erase_box(spec: str) -> Tuple[int, int, int, int]:
    parts = [p.strip() for p in spec.split(",")]
    if len(parts) != 4:
        raise ValueError(f"Invalid --erase-box '{spec}': expected X,Y,W,H")
    x, y, bw, bh = (int(round(float(p))) for p in parts)
    if bw <= 0 or bh <= 0:
        raise ValueError(f"Invalid --erase-box '{spec}': W and H must be > 0")
    return (x, y, bw, bh)


def load_config_defaults(config_path: Path) -> Dict[str, object]:
    """Load JSON config file and map keys to argparse destination names."""
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Config file must contain a JSON object: {config_path}")

    direct_keys = {
        "style",
        "pos",
        "theme",
        "scale",
        "opacity",
        "margin",
        "subtitle",
        "year",
        "quality",
        "suffix",
        "keep_name",
        "overwrite",
        "recursive",
        "interval",
        "font_bold",
        "font_regular",
        "watermark",
        "remove_bg",
        "bg_mode",
        "bg_tolerance",
        "bg_feather",
        "trim",
        "mono",
        "shape",
        "brand_text",
        "author",
        "auto_clean",
        "clean_residual",
        "clean_only",
        "clean_suffix",
    }
    aliases = {
        "format": "out_format",
        "watermark_remove_bg": "remove_bg",
        "watermark_bg_mode": "bg_mode",
        "watermark_bg_tolerance": "bg_tolerance",
        "watermark_bg_feather": "bg_feather",
        "watermark_trim": "trim",
        "watermark_mono": "mono",
        "watermark_shape": "shape",
    }
    mapped: Dict[str, object] = {}
    for key, val in raw.items():
        if key.startswith("_"):
            continue
        if key in direct_keys:
            mapped[key] = val
        elif key in aliases:
            mapped[aliases[key]] = val
        elif key == "embed_exif":
            mapped["no_exif"] = not bool(val)
        elif key == "clean_targets":
            mapped["clean_targets"] = ",".join(_parse_targets(val))

    # Empty string watermark treated as default TongHub
    if not mapped.get("watermark"):
        mapped["watermark"] = None
    # When custom watermark has show_label=False explicitly, suppress brand_text & subtitle
    if mapped.get("watermark") and raw.get("show_label") is False:
        mapped["brand_text"] = ""
        mapped["subtitle"] = ""
    return mapped


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description=f"{BRAND} Auto Watermark CLI — Auto-clean Gemini/Notebook badges + Chamfer T or custom watermark.",
    )
    ap.add_argument("inputs", nargs="+", type=Path, help="Input image file(s) or directory(ies)")
    ap.add_argument("-o", "--output", type=Path, default=None, help="Output file (single input) or directory (batch/watch)")
    ap.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Path to JSON config file for defaults (explicit CLI flags override config values)",
    )
    ap.add_argument(
        "--style",
        choices=("pill", "minimal", "lockup", "tiled", "both"),
        default="pill",
        help="Watermark style (default: pill)",
    )
    ap.add_argument(
        "--pos",
        choices=("bottom-left", "bottom-right", "top-left", "top-right", "bottom-center", "center"),
        default="bottom-left",
        help="Watermark anchor position (default: bottom-left)",
    )
    ap.add_argument(
        "--theme",
        choices=("auto", "dark", "light"),
        default="auto",
        help="Surface palette (default: auto luminance detection)",
    )
    ap.add_argument("--scale", type=float, default=1.0, help="Relative watermark scale multiplier (default: 1.0)")
    ap.add_argument(
        "--opacity",
        type=float,
        default=None,
        help="Watermark opacity 0.05..1.0 (default: 0.90 for corner, 0.18 for tiled)",
    )
    ap.add_argument("--margin", type=float, default=2.8, help="Margin as percent of short image edge (default: 2.8)")
    ap.add_argument(
        "--subtitle",
        type=str,
        default=None,
        help='Optional subtitle under brand text (default for TongHub: "© <year> · All rights reserved"; custom default: "")',
    )
    ap.add_argument("--year", type=int, default=datetime.datetime.now().year, help="Copyright year")
    ap.add_argument(
        "--format",
        dest="out_format",
        choices=("same", "jpg", "png", "webp"),
        default="same",
        help="Output image format (default: same)",
    )
    ap.add_argument("--quality", type=int, default=95, help="JPEG/WebP quality 1..100 (default: 95)")
    ap.add_argument("--suffix", type=str, default="_tonghub", help="Filename suffix (default: _tonghub; _clean when --clean-only)")
    ap.add_argument("--keep-name", action="store_true", help="Omit suffix when writing to a separate output directory")
    ap.add_argument("-r", "--recursive", action="store_true", help="Recurse into subdirectories")
    ap.add_argument("--overwrite", action="store_true", help="Overwrite existing output files")
    ap.add_argument("--no-exif", action="store_true", help="Skip embedding EXIF/PNG copyright metadata")
    ap.add_argument("--watch", action="store_true", help="Watch input directory continuously for new images")
    ap.add_argument("--interval", type=float, default=2.0, help="Watch poll interval in seconds (default: 2.0)")
    ap.add_argument("--font-bold", type=str, default=None, help="Override path to bold TTF/OTF font")
    ap.add_argument("--font-regular", type=str, default=None, help="Override path to regular TTF/OTF font")

    # v1.1.0 custom image-to-watermark arguments
    wm = ap.add_argument_group("custom watermark options")
    wm.add_argument("--watermark", type=str, default=None, help="Local image path or http(s) URL to use as watermark")
    wm.add_argument("--remove-bg", action="store_true", default=False, help="Remove edge-connected solid background")
    wm.add_argument("--bg-mode", choices=("auto", "white", "black"), default="auto", help="Background color detection mode")
    wm.add_argument("--bg-tolerance", type=float, default=38.0, help="Background color distance tolerance 0..100 (default: 38)")
    wm.add_argument("--bg-feather", type=float, default=12.0, help="Background edge feathering 0..30 (default: 12)")
    wm.add_argument(
        "--trim",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Auto-trim transparent padding around custom watermark (default: enabled)",
    )
    wm.add_argument("--mono", action="store_true", default=False, help="Convert custom watermark to adaptive monochrome stamp")
    wm.add_argument(
        "--shape",
        choices=("none", "rounded", "circle"),
        default="none",
        help="Optional seal mask shape for custom watermark (default: none)",
    )
    wm.add_argument("--brand-text", type=str, default=None, help="Optional title text paired with custom watermark")
    wm.add_argument("--author", type=str, default=None, help="Override EXIF/PNG Artist & Copyright owner name")

    # v1.2.0 AI logo auto-cleanup arguments
    cl = ap.add_argument_group("AI logo cleanup options (Gemini / Gemini Notebook)")
    cl.add_argument(
        "--clean-ai",
        dest="auto_clean",
        choices=("off", "auto", "force"),
        default="off",
        help="Detect and remove Gemini / Gemini Notebook badges before stamping (default: off; config.json uses auto)",
    )
    cl.add_argument(
        "--clean-targets",
        type=str,
        default="gemini,notebook",
        help="Comma-separated AI badge targets: gemini,notebook (default: gemini,notebook)",
    )
    cl.add_argument(
        "--clean-only",
        action="store_true",
        default=False,
        help="Only remove detected AI/manual badges without stamping a new watermark",
    )
    cl.add_argument(
        "--clean-suffix",
        type=str,
        default="_clean",
        help="Default output filename suffix when --clean-only is active (default: _clean)",
    )
    cl.add_argument(
        "--clean-residual",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Clean faint 1-2px JPEG ringing residual around removed Gemini sparkle (default: enabled)",
    )
    cl.add_argument(
        "--erase-box",
        action="append",
        default=[],
        metavar="X,Y,W,H",
        help="Manual erase rectangle in pixels (repeatable)",
    )

    ap.add_argument("--json", dest="as_json", action="store_true", help="Emit JSON summary on stdout")
    ap.add_argument("-q", "--quiet", action="store_true", help="Suppress non-error stderr logs")
    ap.add_argument("--version", action="version", version=f"{TOOL_NAME} v{VERSION} — {BRAND}")
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    suffix_explicit = any(a == "--suffix" or a.startswith("--suffix=") for a in raw_argv)

    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--config", type=Path, default=None)
    pre_args, _ = pre.parse_known_args(raw_argv)

    ap = build_parser()
    config_dir: Optional[Path] = None
    if pre_args.config is not None:
        cfg_path = pre_args.config.expanduser().resolve()
        config_dir = cfg_path.parent
        try:
            mapped = load_config_defaults(cfg_path)
        except Exception as exc:
            sys.stderr.write(f"Error loading --config {cfg_path}: {exc}\n")
            return 2
        ap.set_defaults(**mapped)

    args = ap.parse_args(raw_argv)

    if not args.quiet and not args.as_json:
        print_cli_banner()

    erase_boxes: List[Tuple[int, int, int, int]] = []
    for spec in args.erase_box or []:
        try:
            erase_boxes.append(_parse_erase_box(spec))
        except ValueError as exc:
            sys.stderr.write(f"Error: {exc}\n")
            return 2

    effective_suffix = args.suffix
    if args.clean_only and not suffix_explicit:
        effective_suffix = args.clean_suffix

    cfg = WatermarkConfig(
        style=args.style,
        pos=args.pos,
        theme=args.theme,
        scale=args.scale,
        opacity=args.opacity,
        margin_pct=args.margin,
        subtitle=args.subtitle,
        year=args.year,
        out_format=args.out_format,
        quality=args.quality,
        suffix=effective_suffix,
        keep_name=args.keep_name,
        overwrite=args.overwrite,
        embed_exif=not args.no_exif,
        font_bold=args.font_bold,
        font_regular=args.font_regular,
        watermark=args.watermark or None,
        remove_bg=bool(args.remove_bg),
        bg_mode=args.bg_mode,
        bg_tolerance=float(args.bg_tolerance),
        bg_feather=float(args.bg_feather),
        trim=bool(args.trim),
        mono=bool(args.mono),
        shape=args.shape,
        brand_text=args.brand_text,
        author=args.author,
        config_dir=config_dir,
        auto_clean=args.auto_clean,
        clean_targets=_parse_targets(args.clean_targets),
        clean_residual=bool(args.clean_residual),
        clean_only=bool(args.clean_only),
        clean_suffix=args.clean_suffix,
        erase_boxes=tuple(erase_boxes),
    )

    if args.watch:
        if len(args.inputs) != 1:
            sys.stderr.write("Error: --watch requires exactly one input directory.\n")
            return 2
        return watch_directory(
            args.inputs[0].expanduser(),
            args.output.expanduser() if args.output else None,
            cfg,
            args.recursive,
            args.interval,
            args.quiet,
            args.as_json,
        )

    out_arg = args.output.expanduser() if args.output else None
    single_file_input = len(args.inputs) == 1 and args.inputs[0].expanduser().is_file()
    output_dir = out_arg if (out_arg is not None and not single_file_input) else None

    items = collect_images(args.inputs, args.recursive, output_dir, cfg.suffix)
    if not items:
        payload = {
            "brand": BRAND,
            "version": VERSION,
            "processed": 0,
            "skipped": 0,
            "errors": 0,
            "results": [],
        }
        if args.as_json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            sys.stderr.write("No supported image files found.\n")
        return 1

    single_mode = len(items) == 1 and single_file_input
    results: List[Dict[str, object]] = []
    skipped: List[str] = []
    errors: List[Dict[str, str]] = []

    for src, root in items:
        dst = _resolve_output_path(src, out_arg, single_mode, cfg, root)
        if dst.exists() and not cfg.overwrite:
            skipped.append(str(dst))
            if not args.quiet and not args.as_json:
                sys.stderr.write(f"[SKIP] {dst} already exists (use --overwrite)\n")
            continue
        try:
            res = apply_watermark(src, dst, cfg)
            results.append(res)
            if not args.quiet and not args.as_json:
                clean_tag = ""
                if res.get("cleaned"):
                    kinds = ",".join(str(d.get("kind")) for d in res["cleaned"])
                    clean_tag = f", cleaned={kinds}"
                sys.stderr.write(
                    f"[OK] {src.name} -> {dst} ({res['width']}x{res['height']}, {res['style']}{clean_tag})\n"
                )
        except Exception as exc:
            errors.append({"source": str(src), "error": str(exc)})
            sys.stderr.write(f"[ERR] {src}: {exc}\n")

    if args.as_json:
        payload = {
            "brand": BRAND,
            "version": VERSION,
            "processed": len(results),
            "skipped": len(skipped),
            "errors": len(errors),
            "results": results,
            "skipped_files": skipped,
            "error_details": errors,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    elif not args.quiet:
        sys.stderr.write(
            f"Done: {len(results)} processed, {len(skipped)} skipped, {len(errors)} errors.\n"
        )

    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
