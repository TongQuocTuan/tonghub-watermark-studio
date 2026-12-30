#!/usr/bin/env python3
"""
TongHub — Auto Watermark CLI Engine (v1.0.0)

Applies the official TongHub "Chamfer T" brand watermark to single images,
batches/directories (optionally recursive), or continuously watched folders.
Embeds EXIF/PNG copyright metadata and respects machine-readable stdout rules.

Zero third-party dependencies beyond Pillow.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime
import json
import math
import os
import platform
import sys
import time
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
VERSION = "1.0.0"
BRAND = "TongHub"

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
    },
    "light": {
        "bg": (250, 250, 250),     # #FAFAFA
        "border": (228, 228, 231), # #E4E4E7
        "fg": (9, 9, 11),          # #09090B
        "muted": (82, 82, 91),     # #52525B
        "accent": (234, 88, 12),   # #EA580C
        "shadow": (0, 0, 0),
    },
}

_FONT_CACHE: Dict[Tuple[bool, Optional[str], int], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}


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


def _render_single_badge(
    w: int,
    h: int,
    style: str,
    theme: str,
    scale: float,
    opacity: float,
    subtitle: str,
    font_bold_path: Optional[str],
    font_reg_path: Optional[str],
) -> Image.Image:
    """Render pill, minimal, or lockup badge as an RGBA layer using 4x supersampling."""
    pal = PALETTES[theme]
    S = 4
    u = max(0.35, min(w, h) / 576.0) * max(0.25, scale)
    tmp_draw = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    has_sub = bool(subtitle.strip())

    def build_for_u(curr_u: float) -> Image.Image:
        if style == "lockup":
            em = int(round(46 * curr_u * S))
            f_brand = find_font(True, int(round(16 * curr_u * S)), font_bold_path)
            f_sub = find_font(False, int(round(8.5 * curr_u * S)), font_reg_path)
            b_box = _measure_text(tmp_draw, BRAND, f_brand)
            bw, bh = b_box[2] - b_box[0], b_box[3] - b_box[1]
            if has_sub:
                s_box = _measure_text(tmp_draw, subtitle, f_sub)
                sw, sh = s_box[2] - s_box[0], s_box[3] - s_box[1]
            else:
                s_box = (0, 0, 0, 0)
                sw, sh = 0, 0

            pad_x = int(round(18 * curr_u * S))
            pad_y = int(round(12 * curr_u * S))
            gap_em = int(round(6 * curr_u * S))
            gap_sub = int(round(4 * curr_u * S)) if has_sub else 0

            content_w = max(em, bw, sw)
            cw = content_w + pad_x * 2
            ch = pad_y * 2 + em + gap_em + bh + (gap_sub + sh if has_sub else 0)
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
            em_x = (cw - em) / 2.0
            em_y = pad_y
            draw_chamfer_t(
                d,
                em_x,
                em_y,
                em,
                _rgba(pal["fg"], fg_alpha),
                _rgba(pal["accent"], fg_alpha),
            )

            bx = (cw - bw) / 2.0 - b_box[0]
            by = em_y + em + gap_em - b_box[1]
            d.text((bx, by), BRAND, font=f_brand, fill=_rgba(pal["fg"], fg_alpha))

            if has_sub:
                sx = (cw - sw) / 2.0 - s_box[0]
                sy = em_y + em + gap_em + bh + gap_sub - s_box[1]
                d.text((sx, sy), subtitle, font=f_sub, fill=_rgba(pal["muted"], muted_alpha))

            return layer.resize((max(1, cw // S), max(1, ch // S)), Image.Resampling.LANCZOS)

        # pill or minimal (horizontal layout)
        if has_sub:
            em = int(round(32 * curr_u * S))
            f_brand = find_font(True, int(round(15.5 * curr_u * S)), font_bold_path)
            f_sub = find_font(False, int(round(8.8 * curr_u * S)), font_reg_path)
        else:
            em = int(round(28 * curr_u * S))
            f_brand = find_font(True, int(round(16 * curr_u * S)), font_bold_path)
            f_sub = find_font(False, int(round(8.8 * curr_u * S)), font_reg_path)

        b_box = _measure_text(tmp_draw, BRAND, f_brand)
        bw, bh = b_box[2] - b_box[0], b_box[3] - b_box[1]
        if has_sub:
            s_box = _measure_text(tmp_draw, subtitle, f_sub)
            sw, sh = s_box[2] - s_box[0], s_box[3] - s_box[1]
        else:
            s_box = (0, 0, 0, 0)
            sw, sh = 0, 0

        text_gap = int(round(3.5 * curr_u * S)) if has_sub else 0
        text_block_h = bh + text_gap + (sh if has_sub else 0)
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

        inner_h = max(em, text_block_h)
        cw = pad_l + em + gap + text_block_w + pad_r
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

        em_y = (ch - em) / 2.0
        draw_chamfer_t(
            d,
            pad_l,
            em_y,
            em,
            _rgba(pal["fg"], fg_alpha),
            _rgba(pal["accent"], fg_alpha),
        )

        tx_base = pad_l + em + gap
        ty_start = (ch - text_block_h) / 2.0
        d.text(
            (tx_base - b_box[0], ty_start - b_box[1]),
            BRAND,
            font=f_brand,
            fill=_rgba(pal["fg"], fg_alpha),
        )
        if has_sub:
            d.text(
                (tx_base - s_box[0], ty_start + bh + text_gap - s_box[1]),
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
) -> Image.Image:
    """Render a diagonal -30 deg repeating Chamfer T + TongHub grid covering the full frame."""
    pal = PALETTES[theme]
    short_edge = min(w, h)
    u = max(0.35, short_edge / 576.0) * max(0.3, scale)

    diag = int(math.ceil(math.hypot(w, h) * 1.4))
    canvas = Image.new("RGBA", (diag, diag), (0, 0, 0, 0))

    # Build a single supersampled tile stamp
    S = 2
    em = int(round(26 * u * S))
    f_brand = find_font(True, int(round(14 * u * S)), font_bold_path)
    tmp_d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    b_box = _measure_text(tmp_d, BRAND, f_brand)
    bw, bh = b_box[2] - b_box[0], b_box[3] - b_box[1]
    gap = int(round(6 * u * S))
    stamp_w = em + gap + bw + int(round(8 * u * S))
    stamp_h = max(em, bh) + int(round(8 * u * S))

    stamp_hi = Image.new("RGBA", (stamp_w, stamp_h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stamp_hi)
    alpha_val = 255 * max(0.03, min(1.0, opacity))
    draw_chamfer_t(
        sd,
        0,
        (stamp_h - em) / 2.0,
        em,
        _rgba(pal["fg"], alpha_val),
        _rgba(pal["accent"], alpha_val),
    )
    sd.text(
        (em + gap - b_box[0], (stamp_h - bh) / 2.0 - b_box[1]),
        BRAND,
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
    # Paste clipped cleanly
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
) -> Image.Image:
    """Public helper returning either a full-canvas tiled layer or a cropped badge layer."""
    if style == "tiled":
        return _render_tiled_layer(w, h, theme, scale, opacity, font_bold_path)
    badge_style = "pill" if style == "both" else style
    return _render_single_badge(w, h, badge_style, theme, scale, opacity, subtitle, font_bold_path, font_reg_path)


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
    """Apply the TongHub watermark and metadata to src_path, writing to dst_path."""
    subtitle = cfg.subtitle if cfg.subtitle is not None else f"© {cfg.year} · All rights reserved"
    eff_opacity = _effective_opacity(cfg.style, cfg.opacity)

    with Image.open(src_path) as raw_img:
        orig_exif = raw_img.getexif()
        img = ImageOps.exif_transpose(raw_img)
        has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
        base_rgba = img.convert("RGBA")

    w, h = base_rgba.size
    short_edge = min(w, h)
    margin_px = max(4, int(round(short_edge * (cfg.margin_pct / 100.0))))
    u = max(0.35, short_edge / 576.0) * cfg.scale
    img_rgb = base_rgba.convert("RGB")

    detected_lum: Optional[float] = None
    resolved_theme = cfg.theme

    if cfg.style == "tiled":
        if resolved_theme == "auto":
            resolved_theme, detected_lum = detect_region_theme(img_rgb, (0, 0, w, h), "tiled")
        else:
            detected_lum = region_luminance(img_rgb, (0, 0, w, h))
        tiled = render_badge_layer(w, h, "tiled", resolved_theme, cfg.scale, eff_opacity, "", cfg.font_bold, cfg.font_regular)
        out_rgba = Image.alpha_composite(base_rgba, tiled)
    else:
        badge_style = "pill" if cfg.style == "both" else cfg.style
        probe_theme = "dark" if resolved_theme == "auto" else resolved_theme

        # Probe badge size first so auto-theme inspects the exact landing rectangle
        badge = render_badge_layer(
            w, h, badge_style, probe_theme, cfg.scale, eff_opacity, subtitle, cfg.font_bold, cfg.font_regular
        )
        pos = compute_position(w, h, badge.width, badge.height, cfg.pos, margin_px)
        box = (pos[0], pos[1], pos[0] + badge.width, pos[1] + badge.height)

        if resolved_theme == "auto":
            resolved_theme, detected_lum = detect_region_theme(img_rgb, box, cfg.style)
            if resolved_theme != probe_theme:
                badge = render_badge_layer(
                    w, h, badge_style, resolved_theme, cfg.scale, eff_opacity, subtitle, cfg.font_bold, cfg.font_regular
                )
        else:
            detected_lum = region_luminance(img_rgb, box)

        out_rgba = base_rgba
        if cfg.style == "both":
            tiled_theme, _ = detect_region_theme(img_rgb, (0, 0, w, h), "tiled") if cfg.theme == "auto" else (resolved_theme, 0.0)
            tiled_opacity = min(eff_opacity * 0.22, 0.20)
            tiled = render_badge_layer(w, h, "tiled", tiled_theme, cfg.scale, tiled_opacity, "", cfg.font_bold, cfg.font_regular)
            out_rgba = Image.alpha_composite(out_rgba, tiled)

        out_rgba = _composite_with_shadow(out_rgba, badge, pos, resolved_theme, badge_style, u)

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    ext = dst_path.suffix.lower()

    copyright_text = f"Copyright (c) {cfg.year} {BRAND}. All rights reserved."
    desc_text = f"Branded by {BRAND} ({cfg.style})"
    software_text = f"{BRAND} Auto Watermark v{VERSION}"

    exif = orig_exif
    if cfg.embed_exif:
        if 0x0112 in exif:
            del exif[0x0112]  # already transposed
        exif[0x013B] = BRAND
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
            pnginfo.add_text("Author", BRAND)
            pnginfo.add_text("Brand", BRAND)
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
        "style": cfg.style,
        "pos": cfg.pos if cfg.style != "tiled" else "tiled",
        "theme": resolved_theme,
        "luminance": round(detected_lum, 1) if detected_lum is not None else None,
        "opacity": round(eff_opacity, 2),
        "exif": cfg.embed_exif,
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

                # Require file size stability across two consecutive polls (skip partial copies)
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

            # Drop vanished pending entries
            for k in list(pending_sizes.keys()):
                if k not in current_keys:
                    pending_sizes.pop(k, None)

            time.sleep(max(0.2, interval))
    except KeyboardInterrupt:
        if not quiet and not as_json:
            sys.stderr.write(f"\n[T•] Watch stopped cleanly ({len(processed_state)} processed).\n")
        return 0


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
    }
    mapped: Dict[str, object] = {}
    for key, val in raw.items():
        if key.startswith("_"):
            continue
        if key in direct_keys:
            mapped[key] = val
        elif key == "format":
            mapped["out_format"] = val
        elif key == "embed_exif":
            mapped["no_exif"] = not bool(val)
    return mapped


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description=f"{BRAND} Auto Watermark CLI — Chamfer T brand stamping with auto-contrast & EXIF metadata.",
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
        help='Optional subtitle under TongHub (default: "© <year> · All rights reserved"; pass "" to hide)',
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
    ap.add_argument("--suffix", type=str, default="_tonghub", help="Filename suffix (default: _tonghub)")
    ap.add_argument("--keep-name", action="store_true", help="Omit suffix when writing to a separate output directory")
    ap.add_argument("-r", "--recursive", action="store_true", help="Recurse into subdirectories")
    ap.add_argument("--overwrite", action="store_true", help="Overwrite existing output files")
    ap.add_argument("--no-exif", action="store_true", help="Skip embedding EXIF/PNG copyright metadata")
    ap.add_argument("--watch", action="store_true", help="Watch input directory continuously for new images")
    ap.add_argument("--interval", type=float, default=2.0, help="Watch poll interval in seconds (default: 2.0)")
    ap.add_argument("--font-bold", type=str, default=None, help="Override path to bold TTF/OTF font")
    ap.add_argument("--font-regular", type=str, default=None, help="Override path to regular TTF/OTF font")
    ap.add_argument("--json", dest="as_json", action="store_true", help="Emit JSON summary on stdout")
    ap.add_argument("-q", "--quiet", action="store_true", help="Suppress non-error stderr logs")
    ap.add_argument("--version", action="version", version=f"{TOOL_NAME} v{VERSION} — {BRAND}")
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--config", type=Path, default=None)
    pre_args, _ = pre.parse_known_args(argv)

    ap = build_parser()
    if pre_args.config is not None:
        cfg_path = pre_args.config.expanduser()
        try:
            mapped = load_config_defaults(cfg_path)
        except Exception as exc:
            sys.stderr.write(f"Error loading --config {cfg_path}: {exc}\n")
            return 2
        ap.set_defaults(**mapped)

    args = ap.parse_args(argv)

    if not args.quiet and not args.as_json:
        print_cli_banner()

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
        suffix=args.suffix,
        keep_name=args.keep_name,
        overwrite=args.overwrite,
        embed_exif=not args.no_exif,
        font_bold=args.font_bold,
        font_regular=args.font_regular,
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
                sys.stderr.write(
                    f"[OK] {src.name} -> {dst} ({res['width']}x{res['height']}, {res['theme']}, L={res['luminance']})\n"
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
