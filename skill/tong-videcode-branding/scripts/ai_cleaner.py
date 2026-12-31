#!/usr/bin/env python3
"""
TongHub — AI Logo Auto-Detector & Cleaner (v1.2.0)

Detects and removes visible AI badges from PNG/JPG/WebP images:
  1. Google Gemini / Imagen / Nano Banana 4-point sparkle (bottom-right)
     via multi-scale superellipse matching + Reverse Alpha-Blending +
     optional edge-only JPEG residual halo cleanup.
  2. Google Gemini Notebook / NotebookLM wordmark badge (bottom-right)
     via gradient-aware isolation detection + boundary gradient interpolation
     or Telea/harmonic inpainting.
  3. Manual erase boxes specified by the user.

Works with Pillow + NumPy/OpenCV when installed, with a fast pure-Pillow fallback.
"""

from __future__ import annotations

import dataclasses
import math
from typing import Dict, List, Optional, Sequence, Tuple

from PIL import Image

try:
    import numpy as np  # type: ignore
except ImportError:
    np = None  # type: ignore

try:
    import cv2  # type: ignore
except ImportError:
    cv2 = None  # type: ignore


@dataclasses.dataclass
class CleanDetection:
    kind: str  # "gemini" | "notebook" | "manual"
    box: Tuple[int, int, int, int]  # x, y, w, h
    confidence: float
    alpha: Optional[float] = None
    radius: Optional[float] = None
    center: Optional[Tuple[float, float]] = None
    method: str = ""

    def to_dict(self) -> Dict[str, object]:
        out: Dict[str, object] = {
            "kind": self.kind,
            "box": [int(self.box[0]), int(self.box[1]), int(self.box[2]), int(self.box[3])],
            "confidence": round(float(self.confidence), 4),
            "method": self.method,
        }
        if self.alpha is not None:
            out["alpha"] = round(float(self.alpha), 4)
        if self.radius is not None:
            out["radius"] = round(float(self.radius), 2)
        if self.center is not None:
            out["center"] = [round(float(self.center[0]), 2), round(float(self.center[1]), 2)]
        return out


@dataclasses.dataclass
class CleanOptions:
    mode: str = "auto"  # "off" | "auto" | "force"
    targets: Tuple[str, ...] = ("gemini", "notebook")
    residual_cleanup: bool = True
    manual_boxes: Tuple[Tuple[int, int, int, int], ...] = ()


# ---------------------------------------------------------------------------
# Calibrated Gemini 4-point sparkle shape (corr=0.9806 on photo-1.jpg)
# ---------------------------------------------------------------------------

def gemini_star_mask(dx: float, dy: float, radius: float, p: float = 0.70, edge: float = 1.0) -> float:
    ax = abs(dx)
    ay = abs(dy)
    lim = radius + edge + 1.0
    if ax > lim or ay > lim or radius <= 0.5:
        return 0.0
    inv_r = 1.0 / radius
    nx = ax * inv_r
    ny = ay * inv_r
    s = nx ** p + ny ** p
    if s <= 1e-12:
        return 1.0
    inv_p = 1.0 / p
    val = s ** inv_p
    if val < 0.55:
        return 1.0
    if val > 1.45:
        return 0.0
    # Gradient-normalized Euclidean SDF (clamped near axes to avoid p<1 singularity at tips)
    ax_d = max(ax, 0.25)
    ay_d = max(ay, 0.25)
    eps = 1e-3
    sx = (((ax_d + eps) * inv_r) ** p + (ay_d * inv_r) ** p) ** inv_p
    sy = ((ax_d * inv_r) ** p + ((ay_d + eps) * inv_r) ** p) ** inv_p
    s0 = ((ax_d * inv_r) ** p + (ay_d * inv_r) ** p) ** inv_p
    g = math.hypot(sx - s0, sy - s0) / eps
    sd = (1.0 - val) / max(g, 1e-3)
    return max(0.0, min(1.0, 0.5 + sd / max(0.1, edge)))


def _clamp_box(box: Tuple[int, int, int, int], w: int, h: int) -> Tuple[int, int, int, int]:
    x, y, bw, bh = box
    x0 = max(0, min(w - 1, int(x)))
    y0 = max(0, min(h - 1, int(y)))
    x1 = max(x0 + 1, min(w, int(x + bw)))
    y1 = max(y0 + 1, min(h, int(y + bh)))
    return (x0, y0, x1 - x0, y1 - y0)


def _boxes_overlap(a: Tuple[int, int, int, int], b: Tuple[int, int, int, int], ratio: float = 0.20) -> bool:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    ix0 = max(ax, bx)
    iy0 = max(ay, by)
    ix1 = min(ax + aw, bx + bw)
    iy1 = min(ay + ah, by + bh)
    if ix1 <= ix0 or iy1 <= iy0:
        return False
    inter = float((ix1 - ix0) * (iy1 - iy0))
    smaller = float(max(1, min(aw * ah, bw * bh)))
    return (inter / smaller) >= ratio


def _median(vals: List[float]) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    m = len(s) // 2
    if len(s) % 2 == 1:
        return float(s[m])
    return 0.5 * (float(s[m - 1]) + float(s[m]))


def _std(vals: List[float], mean: Optional[float] = None) -> float:
    if len(vals) < 2:
        return 0.0
    m = (sum(vals) / len(vals)) if mean is None else mean
    var = sum((v - m) ** 2 for v in vals) / len(vals)
    return math.sqrt(var)


def _build_star_samples(radius: float, stride: int, p: float = 0.70, edge: float = 1.0) -> List[Tuple[int, int, float]]:
    lim = int(math.ceil(radius + edge + 2))
    raw: List[Tuple[int, int, float]] = []
    for dy in range(-lim, lim + 1, stride):
        for dx in range(-lim, lim + 1, stride):
            raw.append((dx, dy, gemini_star_mask(float(dx), float(dy), radius, p=p, edge=edge)))
    if not raw:
        return []
    mean_m = sum(v for _, _, v in raw) / len(raw)
    norm_sq = sum((v - mean_m) ** 2 for _, _, v in raw)
    if norm_sq < 1e-8:
        return []
    inv_norm = 1.0 / math.sqrt(norm_sq)
    return [(dx, dy, (v - mean_m) * inv_norm) for dx, dy, v in raw]


def _score_gemini_patch(
    lum: List[float],
    rw: int,
    rh: int,
    cx_r: float,
    cy_r: float,
    radius: float,
    stride: int = 1,
) -> Tuple[float, float, float, float, float]:
    """Return (corr, a_est, arm_contrast, l_core, l_bg) for a candidate in ROI coordinates."""
    lim = int(math.ceil(radius + 3.0))
    ix = int(round(cx_r))
    iy = int(round(cy_r))
    if ix - lim < 0 or iy - lim < 0 or ix + lim >= rw or iy + lim >= rh:
        return (-1.0, 0.0, -999.0, 0.0, 0.0)

    vals_l: List[float] = []
    vals_m: List[float] = []
    bg_ring: List[float] = []
    core_vals: List[float] = []

    edge = 1.0
    p = 0.70
    for dy in range(-lim, lim + 1, stride):
        row_off = (iy + dy) * rw + ix
        fdy = float(iy + dy) - cy_r
        for dx in range(-lim, lim + 1, stride):
            fdx = float(ix + dx) - cx_r
            m = gemini_star_mask(fdx, fdy, radius, p=p, edge=edge)
            lv = lum[row_off + dx]
            vals_l.append(lv)
            vals_m.append(m)
            if m >= 0.88:
                core_vals.append(lv)
            elif m <= 0.01:
                bg_ring.append(lv)

    n = len(vals_l)
    if n < 12 or not core_vals or not bg_ring:
        return (-1.0, 0.0, -999.0, 0.0, 0.0)

    ml = sum(vals_l) / n
    mm = sum(vals_m) / n
    num = 0.0
    den_l = 0.0
    den_m = 0.0
    for lv, mv in zip(vals_l, vals_m):
        dl = lv - ml
        dm = mv - mm
        num += dl * dm
        den_l += dl * dl
        den_m += dm * dm
    den = math.sqrt(den_l * den_m)
    corr = (num / den) if den > 1e-6 else -1.0

    l_bg = _median(bg_ring)
    l_core = _median(core_vals)
    denom_a = max(18.0, 255.0 - l_bg)
    a_vals = [(lv - l_bg) / denom_a for lv in core_vals]
    a_est = max(0.12, min(0.85, _median(a_vals)))

    # 4-arm symmetry check: arms at ±0.65R vs diagonal pockets at (±0.55R, ±0.55R)
    def patch_mean(px_f: float, py_f: float) -> float:
        px = int(round(px_f))
        py = int(round(py_f))
        acc = 0.0
        cnt = 0
        for yy in range(max(0, py - 1), min(rh, py + 2)):
            roff = yy * rw
            for xx in range(max(0, px - 1), min(rw, px + 2)):
                acc += lum[roff + xx]
                cnt += 1
        return acc / cnt if cnt else l_bg

    arm_d = 0.65 * radius
    poc_d = 0.55 * radius
    arms = [
        patch_mean(cx_r + arm_d, cy_r),
        patch_mean(cx_r - arm_d, cy_r),
        patch_mean(cx_r, cy_r + arm_d),
        patch_mean(cx_r, cy_r - arm_d),
    ]
    pockets = [
        patch_mean(cx_r + poc_d, cy_r + poc_d),
        patch_mean(cx_r - poc_d, cy_r + poc_d),
        patch_mean(cx_r + poc_d, cy_r - poc_d),
        patch_mean(cx_r - poc_d, cy_r - poc_d),
    ]
    arm_contrast = min(arms) - max(pockets)
    return (corr, a_est, arm_contrast, l_core, l_bg)


def detect_gemini_sparkle(img_rgb: Image.Image, mode: str = "auto") -> Optional[CleanDetection]:
    if mode == "off":
        return None
    w, h = img_rgb.size
    if w < 96 or h < 96:
        return None

    roi_w = min(w, max(160, int(w * 0.24)), 340)
    roi_h = min(h, max(160, int(h * 0.24)), 340)
    rx0 = w - roi_w
    ry0 = h - roi_h
    roi_rgb = img_rgb.crop((rx0, ry0, w, h))
    roi_raw = roi_rgb.tobytes()
    lum: List[float] = [
        0.299 * roi_raw[i] + 0.587 * roi_raw[i + 1] + 0.114 * roi_raw[i + 2]
        for i in range(0, len(roi_raw), 3)
    ]

    max_r = min(w, h) * 0.14
    candidate_radii = [r for r in (14.0, 16.0, 18.0, 19.0, 21.0, 24.0, 28.0, 34.0, 42.0, 48.0) if r <= max_r]
    if not candidate_radii:
        candidate_radii = [max(10.0, max_r)]

    # Stage 1: fast coarse sparse correlation scan
    coarse_hits: List[Tuple[float, float, float, float]] = []  # (corr, r, cx_r, cy_r)
    for r in candidate_radii:
        stride = max(2, int(round(r / 6.0)))
        samples = _build_star_samples(r, stride)
        if not samples:
            continue
        pos_step = max(2, int(round(r / 7.0)))
        lim = int(math.ceil(r + 3.0))
        d_min = r + 8.0
        d_max = min(min(roi_w, roi_h) - r - 2.0, 5.5 * r)
        if d_max < d_min:
            continue
        diag_tol = max(20.0, 0.85 * r)

        n_samp = len(samples)
        best_r = (-1.0, r, 0.0, 0.0)
        cx_start = max(lim, int(math.floor(roi_w - d_max)))
        cx_end = min(roi_w - lim - 1, int(math.ceil(roi_w - d_min)))
        cy_start = max(lim, int(math.floor(roi_h - d_max)))
        cy_end = min(roi_h - lim - 1, int(math.ceil(roi_h - d_min)))

        for cy_r in range(cy_start, cy_end + 1, pos_step):
            dy_bot = roi_h - cy_r
            for cx_r in range(cx_start, cx_end + 1, pos_step):
                dx_right = roi_w - cx_r
                if abs(dx_right - dy_bot) > diag_tol:
                    continue
                s_l = 0.0
                s_l2 = 0.0
                num = 0.0
                for sdx, sdy, sw in samples:
                    lv = lum[(cy_r + sdy) * roi_w + (cx_r + sdx)]
                    s_l += lv
                    s_l2 += lv * lv
                    num += lv * sw
                var_term = s_l2 - (s_l * s_l) / n_samp
                if var_term <= 25.0:
                    continue
                corr = num / math.sqrt(var_term)
                if corr > best_r[0]:
                    best_r = (corr, r, float(cx_r), float(cy_r))
        if best_r[0] > 0.35:
            coarse_hits.append(best_r)

    coarse_hits.sort(key=lambda t: t[0], reverse=True)
    # Keep up to 3 distinct coarse peaks
    seeds: List[Tuple[float, float, float, float]] = []
    for h_item in coarse_hits:
        if all(math.hypot(h_item[2] - s[2], h_item[3] - s[3]) > 8.0 or abs(h_item[1] - s[1]) > 5.0 for s in seeds):
            seeds.append(h_item)
        if len(seeds) >= 3:
            break

    # Stage 2: fine integer + radius + sub-pixel refinement
    best_final: Optional[Tuple[float, float, float, float, float, float, float, float]] = None
    # (score, corr, a_est, arm_contrast, l_core, l_bg, cx_r, cy_r, radius) -> use 9-tuple
    best_cand: Optional[Tuple[float, float, float, float, float, float, float, float, float]] = None

    for _, r0, cx0, cy0 in seeds:
        local_best: Optional[Tuple[float, float, float, float, float, float, float, float, float]] = None
        for r_off in (-1.5, -1.0, -0.5, 0.0, 0.5, 1.0, 1.5):
            r = r0 + r_off
            if r < 10.0 or r > max_r + 2.0:
                continue
            eval_stride = 2 if r >= 26.0 else 1
            for dcy in range(-3, 4):
                for dcx in range(-3, 4):
                    corr, a_est, arm_c, lc, lb = _score_gemini_patch(
                        lum, roi_w, roi_h, cx0 + dcx, cy0 + dcy, r, stride=eval_stride
                    )
                    if corr < 0.35:
                        continue
                    # Favor genuine 4-arm contrast without breaking high corr
                    rank = corr + (0.04 if arm_c >= 10.0 else -0.10)
                    if local_best is None or rank > local_best[0]:
                        local_best = (rank, corr, a_est, arm_c, lc, lb, cx0 + dcx, cy0 + dcy, r)

        if local_best is not None:
            # Sub-pixel ±0.5 refinement at stride=1
            _, _, _, _, _, _, bx, by, br = local_best
            sub_best = local_best
            for dcy in (-0.5, 0.0, 0.5):
                for dcx in (-0.5, 0.0, 0.5):
                    corr, a_est, arm_c, lc, lb = _score_gemini_patch(
                        lum, roi_w, roi_h, bx + dcx, by + dcy, br, stride=1
                    )
                    rank = corr + (0.04 if arm_c >= 10.0 else -0.10)
                    if rank > sub_best[0]:
                        sub_best = (rank, corr, a_est, arm_c, lc, lb, bx + dcx, by + dcy, br)
            _, _, _, _, _, _, sx, sy, sr = sub_best
            for dcy in (-0.25, 0.0, 0.25):
                for dcx in (-0.25, 0.0, 0.25):
                    corr, a_est, arm_c, lc, lb = _score_gemini_patch(
                        lum, roi_w, roi_h, sx + dcx, sy + dcy, sr, stride=1
                    )
                    rank = corr + (0.04 if arm_c >= 10.0 else -0.10)
                    if best_cand is None or rank > best_cand[0]:
                        best_cand = (rank, corr, a_est, arm_c, lc, lb, sx + dcx, sy + dcy, sr)

    if best_cand is not None:
        _, corr, a_est, arm_c, l_core, l_bg, cx_r, cy_r, radius = best_cand
        accepted_auto = (
            corr >= 0.72
            and arm_c >= 10.0
            and 0.14 <= a_est <= 0.82
            and l_core > l_bg + 8.0
        )
        accepted_force = mode == "force" and corr >= 0.45
        if accepted_auto or accepted_force:
            cx = rx0 + cx_r
            cy = ry0 + cy_r
            pad = int(math.ceil(radius + 2.5))
            box = _clamp_box((int(math.floor(cx - pad)), int(math.floor(cy - pad)), pad * 2 + 1, pad * 2 + 1), w, h)
            return CleanDetection(
                kind="gemini",
                box=box,
                confidence=max(0.0, min(1.0, corr)),
                alpha=a_est,
                radius=radius,
                center=(cx, cy),
                method="reverse-alpha-blend",
            )

    if mode == "force":
        # Canonical Gemini preset fallback
        if min(w, h) <= 1024:
            r, margin = 24.0, 32.0
        else:
            r, margin = 48.0, 64.0
        cx = w - margin - r
        cy = h - margin - r
        pad = int(math.ceil(r + 2.0))
        box = _clamp_box((int(round(cx - pad)), int(round(cy - pad)), pad * 2 + 1, pad * 2 + 1), w, h)
        return CleanDetection(
            kind="gemini",
            box=box,
            confidence=0.40,
            alpha=0.35,
            radius=r,
            center=(cx, cy),
            method="reverse-alpha-blend-preset",
        )

    return None


def remove_gemini_sparkle(img_rgb: Image.Image, det: CleanDetection, residual_cleanup: bool = True) -> Image.Image:
    w, h = img_rgb.size
    out = img_rgb.copy()
    px = out.load()

    cx, cy = det.center if det.center is not None else (det.box[0] + det.box[2] / 2.0, det.box[1] + det.box[3] / 2.0)
    radius = float(det.radius if det.radius is not None else max(12.0, min(det.box[2], det.box[3]) / 2.0 - 2.0))
    a_est = max(0.10, min(0.85, float(det.alpha if det.alpha is not None else 0.50)))

    lim = int(math.ceil(radius + 3.0))
    x0 = max(0, int(math.floor(cx - lim)))
    y0 = max(0, int(math.floor(cy - lim)))
    x1 = min(w - 1, int(math.ceil(cx + lim)))
    y1 = min(h - 1, int(math.ceil(cy + lim)))

    # Pass 1: exact Reverse Alpha-Blending
    pw = x1 - x0 + 1
    ph = y1 - y0 + 1
    masks = [0.0] * (pw * ph)
    for y in range(y0, y1 + 1):
        row = (y - y0) * pw
        dy = float(y) - cy
        for x in range(x0, x1 + 1):
            dx = float(x) - cx
            m = gemini_star_mask(dx, dy, radius, p=0.70, edge=1.0)
            masks[row + (x - x0)] = m
            alpha = min(0.88, a_est * m)
            if alpha > 0.008:
                r, g, b = px[x, y]
                inv = 1.0 - alpha
                nr = max(0, min(255, int(round((r - alpha * 255.0) / inv))))
                ng = max(0, min(255, int(round((g - alpha * 255.0) / inv))))
                nb = max(0, min(255, int(round((b - alpha * 255.0) / inv))))
                px[x, y] = (nr, ng, nb)

    # Pass 2: edge-only JPEG residual halo cleanup (narrow 1-2px ring around star contour)
    if residual_cleanup:
        # Mark initial boundary band (0.03 < m < 0.94)
        band = bytearray(pw * ph)
        edge_pts: List[Tuple[int, int]] = []
        for ly in range(ph):
            row = ly * pw
            for lx in range(pw):
                m = masks[row + lx]
                if 0.02 < m < 0.96:
                    band[row + lx] = 1
                    edge_pts.append((lx, ly))
        # Dilate 1px
        for lx, ly in edge_pts:
            for dy in (-1, 0, 1):
                ny = ly + dy
                if 0 <= ny < ph:
                    nrow = ny * pw
                    for dx in (-1, 0, 1):
                        nx = lx + dx
                        if 0 <= nx < pw:
                            band[nrow + nx] = 1

        snapshot = out.crop((x0, y0, x1 + 1, y1 + 1))
        sp = snapshot.load()
        for ly in range(ph):
            row = ly * pw
            for lx in range(pw):
                if not band[row + lx]:
                    continue
                # Sample clean non-band pixels (either clean interior or clean exterior) within radius 3
                acc_r, acc_g, acc_b, w_sum = 0.0, 0.0, 0.0, 0.0
                for dy in range(-4, 5):
                    ny = ly + dy
                    if not (0 <= ny < ph):
                        continue
                    nrow = ny * pw
                    for dx in range(-4, 5):
                        nx = lx + dx
                        if not (0 <= nx < pw):
                            continue
                        ni = nrow + nx
                        if band[ni]:
                            continue
                        nm = masks[ni]
                        if nm <= 0.02 or nm >= 0.96:
                            dist2 = float(dx * dx + dy * dy)
                            wt = 1.0 / (dist2 + 1.0)
                            rr, gg, bb = sp[nx, ny]
                            acc_r += rr * wt
                            acc_g += gg * wt
                            acc_b += bb * wt
                            w_sum += wt
                if w_sum > 0.0:
                    cr, cg, cb = sp[lx, ly]
                    tr = acc_r / w_sum
                    tg = acc_g / w_sum
                    tb = acc_b / w_sum
                    # Strongly suppress JPEG halo spikes in edge band without blurring interior/exterior texture
                    diff = math.sqrt((cr - tr) ** 2 + (cg - tg) ** 2 + (cb - tb) ** 2)
                    blend = 0.90 if diff > 10.0 else (0.60 if diff > 5.0 else 0.20)
                    nr = max(0, min(255, int(round(cr * (1.0 - blend) + tr * blend))))
                    ng = max(0, min(255, int(round(cg * (1.0 - blend) + tg * blend))))
                    nb = max(0, min(255, int(round(cb * (1.0 - blend) + tb * blend))))
                    px[x0 + lx, y0 + ly] = (nr, ng, nb)

    return out


# ---------------------------------------------------------------------------
# Gemini Notebook / NotebookLM Badge Detection & Gradient/Texture Inpainting
# ---------------------------------------------------------------------------

def _fit_plane_rgb(samples: List[Tuple[float, float, int, int, int]]) -> Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]:
    """Fit linear plane v(x, y) = c0 + c1*x + c2*y for each channel (R, G, B)."""
    if len(samples) < 6:
        mr = sum(s[2] for s in samples) / max(1, len(samples))
        mg = sum(s[3] for s in samples) / max(1, len(samples))
        mb = sum(s[4] for s in samples) / max(1, len(samples))
        return ((mr, 0.0, 0.0), (mg, 0.0, 0.0), (mb, 0.0, 0.0))

    # Build 3x3 normal matrix A = X^T X
    s1 = float(len(samples))
    sx = sum(s[0] for s in samples)
    sy = sum(s[1] for s in samples)
    sxx = sum(s[0] * s[0] for s in samples)
    syy = sum(s[1] * s[1] for s in samples)
    sxy = sum(s[0] * s[1] for s in samples)
    A = [[s1, sx, sy], [sx, sxx, sxy], [sy, sxy, syy]]

    def solve3(mat: List[List[float]], rhs: List[float]) -> Tuple[float, float, float]:
        M = [row[:] + [rhs[i]] for i, row in enumerate(mat)]
        for col in range(3):
            piv = max(range(col, 3), key=lambda r: abs(M[r][col]))
            if abs(M[piv][col]) < 1e-8:
                return (rhs[0] / s1, 0.0, 0.0)
            M[col], M[piv] = M[piv], M[col]
            pv = M[col][col]
            for j in range(col, 4):
                M[col][j] /= pv
            for r in range(3):
                if r != col:
                    f = M[r][col]
                    for j in range(col, 4):
                        M[r][j] -= f * M[col][j]
        return (M[0][3], M[1][3], M[2][3])

    out = []
    for ch in (2, 3, 4):
        b0 = sum(s[ch] for s in samples)
        bx = sum(s[0] * s[ch] for s in samples)
        by = sum(s[1] * s[ch] for s in samples)
        out.append(solve3(A, [b0, bx, by]))
    return (out[0], out[1], out[2])


def detect_notebook_badge(
    img_rgb: Image.Image,
    mode: str = "auto",
    exclude_box: Optional[Tuple[int, int, int, int]] = None,
) -> Optional[CleanDetection]:
    if mode == "off":
        return None
    w, h = img_rgb.size
    if w < 240 or h < 140:
        return None

    roi_w = min(w, max(180, int(w * 0.24)))
    roi_h = min(h, max(48, int(h * 0.11)))
    rx0 = w - roi_w
    ry0 = h - roi_h
    roi = img_rgb.crop((rx0, ry0, w, h))
    raw = roi.tobytes()

    def get_rgb(x: int, y: int) -> Tuple[int, int, int]:
        i = (y * roi_w + x) * 3
        return (raw[i], raw[i + 1], raw[i + 2])

    # Sample clean top & left border strips of the ROI
    top_h = min(6, max(3, roi_h // 10))
    left_w = min(8, max(3, roi_w // 28))
    samples: List[Tuple[float, float, int, int, int]] = []
    for y in range(top_h):
        for x in range(0, roi_w, 2):
            r, g, b = get_rgb(x, y)
            samples.append((float(x), float(y), r, g, b))
    for y in range(top_h, roi_h, 2):
        for x in range(left_w):
            r, g, b = get_rgb(x, y)
            samples.append((float(x), float(y), r, g, b))

    pr, pg, pb = _fit_plane_rgb(samples)

    def bg_at(x: int, y: int) -> Tuple[float, float, float]:
        br = max(0.0, min(255.0, pr[0] + pr[1] * x + pr[2] * y))
        bg = max(0.0, min(255.0, pg[0] + pg[1] * x + pg[2] * y))
        bb = max(0.0, min(255.0, pb[0] + pb[1] * x + pb[2] * y))
        return (br, bg, bb)

    residuals: List[float] = []
    for sx, sy, r, g, b in samples:
        br, bg, bb = bg_at(int(sx), int(sy))
        residuals.append(math.sqrt((r - br) ** 2 + (g - bg) ** 2 + (b - bb) ** 2))
    bg_std = _std(residuals)
    thresh = max(16.0, 2.8 * bg_std)

    # Foreground mask inside inner ROI (excluding top/left border strips & 2px outer frame)
    ix0 = max(left_w, int(roi_w * 0.08))
    iy0 = max(top_h, int(roi_h * 0.16))
    ix1 = max(ix0 + 1, roi_w - 2)
    iy1 = max(iy0 + 1, roi_h - 2)

    fg_mask = bytearray(roi_w * roi_h)
    fg_xs: List[int] = []
    fg_ys: List[int] = []
    for y in range(iy0, iy1):
        roff = y * roi_w
        for x in range(ix0, ix1):
            r, g, b = get_rgb(x, y)
            br, bg, bb = bg_at(x, y)
            dist = math.sqrt((r - br) ** 2 + (g - bg) ** 2 + (b - bb) ** 2)
            if dist > thresh:
                fg_mask[roff + x] = 1
                fg_xs.append(x)
                fg_ys.append(y)

    if len(fg_xs) >= 30:
        # Remove isolated 1-pixel noise before taking tight bbox (keep rows/cols with >= 2 foreground pixels)
        row_cnt = [0] * roi_h
        col_cnt = [0] * roi_w
        for x, y in zip(fg_xs, fg_ys):
            row_cnt[y] += 1
            col_cnt[x] += 1
        valid_ys = [y for y in range(iy0, iy1) if row_cnt[y] >= 2]
        valid_xs = [x for x in range(ix0, ix1) if col_cnt[x] >= 2]

        if valid_xs and valid_ys:
            bx0, bx1 = valid_xs[0], valid_xs[-1]
            by0, by1 = valid_ys[0], valid_ys[-1]
            bw = bx1 - bx0 + 1
            bh = by1 - by0 + 1
            aspect = bw / float(max(1, bh))
            right_margin = (roi_w - 1) - bx1
            bottom_margin = (roi_h - 1) - by1

            min_bw = max(52, int(w * 0.045))
            max_bw = int(w * 0.22)
            min_bh = max(11, int(h * 0.012))
            max_bh = max(24, int(h * 0.065))
            max_right_m = max(40, int(w * 0.045))
            max_bot_m = max(36, int(h * 0.045))

            # Isolation buffer check above and to the left of detected badge
            top_buf_tot, top_buf_fg = 0, 0
            for y in range(max(0, by0 - 5), by0):
                for x in range(bx0, bx1 + 1):
                    r, g, b = get_rgb(x, y)
                    br, bg, bb = bg_at(x, y)
                    top_buf_tot += 1
                    if math.sqrt((r - br) ** 2 + (g - bg) ** 2 + (b - bb) ** 2) > thresh:
                        top_buf_fg += 1
            left_buf_tot, left_buf_fg = 0, 0
            for y in range(by0, by1 + 1):
                for x in range(max(0, bx0 - 5), bx0):
                    r, g, b = get_rgb(x, y)
                    br, bg, bb = bg_at(x, y)
                    left_buf_tot += 1
                    if math.sqrt((r - br) ** 2 + (g - bg) ** 2 + (b - bb) ** 2) > thresh:
                        left_buf_fg += 1
            iso_top = (top_buf_fg / max(1, top_buf_tot))
            iso_left = (left_buf_fg / max(1, left_buf_tot))

            # Horizontal stroke transitions across middle rows (text/wordmark signature)
            max_trans = 0
            mid_y0 = by0 + max(0, int(bh * 0.22))
            mid_y1 = by0 + max(1, int(bh * 0.78))
            for y in range(mid_y0, min(by1 + 1, mid_y1 + 1)):
                roff = y * roi_w
                trans = 0
                prev = fg_mask[roff + bx0]
                for x in range(bx0 + 1, bx1 + 1):
                    cur = fg_mask[roff + x]
                    if cur != prev:
                        trans += 1
                        prev = cur
                if trans > max_trans:
                    max_trans = trans

            # Compute composite confidence score (0..1)
            size_ok = (min_bw <= bw <= max_bw) and (min_bh <= bh <= max_bh)
            aspect_ok = 2.2 <= aspect <= 24.0
            margin_ok = (right_margin <= max_right_m) and (bottom_margin <= max_bot_m)
            clean_margin = bg_std < 28.0
            isolated = (iso_top < 0.15) and (iso_left < 0.15)
            strokes_ok = max_trans >= 6

            score = 0.0
            if size_ok:
                score += 0.28
            elif 0.7 * min_bw <= bw <= 1.2 * max_bw and 0.7 * min_bh <= bh <= 1.2 * max_bh:
                score += 0.10
            if aspect_ok:
                score += 0.20
            if margin_ok:
                score += 0.14
            if clean_margin:
                score += 0.16
            elif bg_std < 38.0:
                score += 0.06
            if isolated:
                score += 0.12
            if strokes_ok:
                score += 0.10
            elif max_trans >= 4:
                score += 0.04

            global_box = _clamp_box((rx0 + bx0 - 4, ry0 + by0 - 4, bw + 8, bh + 8), w, h)
            overlaps_gemini = exclude_box is not None and _boxes_overlap(global_box, exclude_box, ratio=0.20)

            accepted_auto = (
                not overlaps_gemini
                and score >= 0.65
                and size_ok
                and aspect_ok
                and clean_margin
                and isolated
                and strokes_ok
            )
            accepted_force = mode == "force" and not overlaps_gemini and score >= 0.35
            if accepted_auto or accepted_force:
                return CleanDetection(
                    kind="notebook",
                    box=global_box,
                    confidence=min(1.0, score),
                    method="gradient-inpaint",
                )

    if mode == "force":
        fw = int(max(110, min(260, round(w * 0.135))))
        fh = int(max(26, min(56, round(h * 0.042))))
        fx = max(0, w - fw - max(8, int(w * 0.01)))
        fy = max(0, h - fh - max(6, int(h * 0.01)))
        global_box = _clamp_box((fx, fy, fw, fh), w, h)
        if exclude_box is None or not _boxes_overlap(global_box, exclude_box, ratio=0.20):
            return CleanDetection(
                kind="notebook",
                box=global_box,
                confidence=0.35,
                method="gradient-inpaint-preset",
            )

    return None


def _inpaint_gradient_pillow(img_rgb: Image.Image, box: Tuple[int, int, int, int]) -> Image.Image:
    w, h = img_rgb.size
    x0, y0, bw, bh = _clamp_box(box, w, h)
    x1 = x0 + bw - 1
    y1 = y0 + bh - 1
    out = img_rgb.copy()
    px = out.load()
    src = img_rgb.load()

    # Sample medians along 4 outer edges (skip edges touching image boundary if alternatives exist)
    has_top = y0 >= 2
    has_bot = y1 <= h - 3
    has_left = x0 >= 2
    has_right = x1 <= w - 3

    def sample_strip_med(xs: Iterable[int], ys: Iterable[int]) -> Tuple[float, float, float]:
        rs, gs, bs = [], [], []
        for yy in ys:
            if 0 <= yy < h:
                for xx in xs:
                    if 0 <= xx < w:
                        r, g, b = src[xx, yy]
                        rs.append(float(r))
                        gs.append(float(g))
                        bs.append(float(b))
        if not rs:
            return (128.0, 128.0, 128.0)
        return (_median(rs), _median(gs), _median(bs))

    top_cols = [sample_strip_med([x], range(max(0, y0 - 3), max(1, y0))) for x in range(x0, x1 + 1)] if has_top else []
    bot_cols = [sample_strip_med([x], range(min(h - 1, y1 + 1), min(h, y1 + 4))) for x in range(x0, x1 + 1)] if has_bot else []
    left_rows = [sample_strip_med(range(max(0, x0 - 3), max(1, x0)), [y]) for y in range(y0, y1 + 1)] if has_left else []
    right_rows = [sample_strip_med(range(min(w - 1, x1 + 1), min(w, x1 + 4)), [y]) for y in range(y0, y1 + 1)] if has_right else []

    for ly in range(bh):
        v = (ly + 0.5) / float(bh)
        for lx in range(bw):
            u = (lx + 0.5) / float(bw)
            acc_r, acc_g, acc_b, w_sum = 0.0, 0.0, 0.0, 0.0
            if has_top:
                wt = 1.0 / (v + 0.04)
                c = top_cols[lx]
                acc_r += c[0] * wt; acc_g += c[1] * wt; acc_b += c[2] * wt; w_sum += wt
            if has_bot:
                wt = 1.0 / ((1.0 - v) + 0.04)
                c = bot_cols[lx]
                acc_r += c[0] * wt; acc_g += c[1] * wt; acc_b += c[2] * wt; w_sum += wt
            if has_left:
                wt = 1.0 / (u + 0.04)
                c = left_rows[ly]
                acc_r += c[0] * wt; acc_g += c[1] * wt; acc_b += c[2] * wt; w_sum += wt
            if has_right:
                wt = 1.0 / ((1.0 - u) + 0.04)
                c = right_rows[ly]
                acc_r += c[0] * wt; acc_g += c[1] * wt; acc_b += c[2] * wt; w_sum += wt

            if w_sum > 0.0:
                fr, fg, fb = acc_r / w_sum, acc_g / w_sum, acc_b / w_sum
            else:
                fr, fg, fb = src[x0 + lx, y0 + ly]

            # 2px soft feather at perimeter
            edge_dist = min(lx, ly, bw - 1 - lx, bh - 1 - ly)
            if edge_dist == 0:
                alpha = 0.60
            elif edge_dist == 1:
                alpha = 0.85
            else:
                alpha = 1.0
            or_, og, ob = src[x0 + lx, y0 + ly]
            nr = max(0, min(255, int(round(or_ * (1.0 - alpha) + fr * alpha))))
            ng = max(0, min(255, int(round(og * (1.0 - alpha) + fg * alpha))))
            nb = max(0, min(255, int(round(ob * (1.0 - alpha) + fb * alpha))))
            px[x0 + lx, y0 + ly] = (nr, ng, nb)

    return out


def _inpaint_harmonic_pillow(img_rgb: Image.Image, box: Tuple[int, int, int, int], iterations: int = 45) -> Image.Image:
    """Fast pure-Python 4-neighbor harmonic relaxation seeded from gradient fill."""
    w, h = img_rgb.size
    x0, y0, bw, bh = _clamp_box(box, w, h)
    # Seed interior with gradient interpolation for rapid convergence
    seeded = _inpaint_gradient_pillow(img_rgb, (x0, y0, bw, bh))

    # Work on padded window (1px boundary pinned to original pixels)
    px0 = max(0, x0 - 1)
    py0 = max(0, y0 - 1)
    px1 = min(w - 1, x0 + bw)
    py1 = min(h - 1, y0 + bh)
    pw = px1 - px0 + 1
    ph = py1 - py0 + 1

    buf_r = [0.0] * (pw * ph)
    buf_g = [0.0] * (pw * ph)
    buf_b = [0.0] * (pw * ph)
    is_hole = bytearray(pw * ph)

    sp = seeded.load()
    for ly in range(ph):
        gy = py0 + ly
        row = ly * pw
        for lx in range(pw):
            gx = px0 + lx
            r, g, b = sp[gx, gy]
            buf_r[row + lx] = float(r)
            buf_g[row + lx] = float(g)
            buf_b[row + lx] = float(b)
            if x0 <= gx < x0 + bw and y0 <= gy < y0 + bh:
                is_hole[row + lx] = 1

    hole_indices = [
        (ly, lx, ly * pw + lx)
        for ly in range(ph)
        for lx in range(pw)
        if is_hole[ly * pw + lx]
    ]
    for _ in range(iterations):
        for ly, lx, idx in hole_indices:
            sr = sg = sb = 0.0
            cnt = 0
            if lx > 0:
                sr += buf_r[idx - 1]; sg += buf_g[idx - 1]; sb += buf_b[idx - 1]; cnt += 1
            if lx + 1 < pw:
                sr += buf_r[idx + 1]; sg += buf_g[idx + 1]; sb += buf_b[idx + 1]; cnt += 1
            if ly > 0:
                sr += buf_r[idx - pw]; sg += buf_g[idx - pw]; sb += buf_b[idx - pw]; cnt += 1
            if ly + 1 < ph:
                sr += buf_r[idx + pw]; sg += buf_g[idx + pw]; sb += buf_b[idx + pw]; cnt += 1
            if cnt:
                buf_r[idx] = sr / cnt
                buf_g[idx] = sg / cnt
                buf_b[idx] = sb / cnt

    out = seeded.copy()
    op = out.load()
    for ly, lx, idx in hole_indices:
        op[px0 + lx, py0 + ly] = (
            max(0, min(255, int(round(buf_r[idx])))),
            max(0, min(255, int(round(buf_g[idx])))),
            max(0, min(255, int(round(buf_b[idx])))),
        )
    return out


def _ring_std_rgb(img_rgb: Image.Image, box: Tuple[int, int, int, int]) -> float:
    w, h = img_rgb.size
    x0, y0, bw, bh = _clamp_box(box, w, h)
    px = img_rgb.load()
    lums: List[float] = []
    for y in range(max(0, y0 - 4), min(h, y0 + bh + 4)):
        in_y = y0 <= y < y0 + bh
        for x in range(max(0, x0 - 4), min(w, x0 + bw + 4)):
            if in_y and (x0 <= x < x0 + bw):
                continue
            r, g, b = px[x, y]
            lums.append(0.299 * r + 0.587 * g + 0.114 * b)
    return _std(lums)


def inpaint_box(img_rgb: Image.Image, box: Tuple[int, int, int, int], prefer_gradient: bool = True) -> Tuple[Image.Image, str]:
    w, h = img_rgb.size
    clamped = _clamp_box(box, w, h)
    ring_s = _ring_std_rgb(img_rgb, clamped)

    if prefer_gradient and ring_s < 22.0:
        return _inpaint_gradient_pillow(img_rgb, clamped), "gradient-interp"

    if cv2 is not None and np is not None:
        arr = np.array(img_rgb, dtype=np.uint8)
        bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        x0, y0, bw, bh = clamped
        # Work on padded crop for speed on large images
        pad = 32
        cx0 = max(0, x0 - pad)
        cy0 = max(0, y0 - pad)
        cx1 = min(w, x0 + bw + pad)
        cy1 = min(h, y0 + bh + pad)
        sub_bgr = bgr[cy0:cy1, cx0:cx1]
        mask = np.zeros((cy1 - cy0, cx1 - cx0), dtype=np.uint8)
        mask[(y0 - cy0):(y0 - cy0 + bh), (x0 - cx0):(x0 - cx0 + bw)] = 255
        res_bgr = cv2.inpaint(sub_bgr, mask, inpaintRadius=5, flags=cv2.INPAINT_TELEA)
        bgr[cy0:cy1, cx0:cx1] = res_bgr
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        return Image.fromarray(rgb, mode="RGB"), "cv2-telea"

    return _inpaint_harmonic_pillow(img_rgb, clamped, iterations=45), "harmonic-inpaint"


# ---------------------------------------------------------------------------
# Unified Pipeline
# ---------------------------------------------------------------------------

def clean_ai_logos(img_rgba: Image.Image, opts: CleanOptions) -> Tuple[Image.Image, List[Dict[str, object]]]:
    """Run enabled AI logo detectors/cleaners plus manual erase boxes. Preserves original alpha."""
    if opts.mode == "off" and not opts.manual_boxes:
        return img_rgba, []

    has_alpha = img_rgba.mode == "RGBA"
    alpha_ch = img_rgba.split()[3].copy() if has_alpha else None
    work_rgb = img_rgba.convert("RGB")
    detections: List[Dict[str, object]] = []

    targets = {t.strip().lower() for t in opts.targets if t.strip()}
    gemini_box: Optional[Tuple[int, int, int, int]] = None

    if opts.mode in ("auto", "force"):
        if "gemini" in targets:
            g_det = detect_gemini_sparkle(work_rgb, mode=opts.mode)
            if g_det is not None:
                work_rgb = remove_gemini_sparkle(work_rgb, g_det, residual_cleanup=opts.residual_cleanup)
                gemini_box = g_det.box
                detections.append(g_det.to_dict())

        if "notebook" in targets or "notebooklm" in targets:
            n_det = detect_notebook_badge(work_rgb, mode=opts.mode, exclude_box=gemini_box)
            if n_det is not None:
                work_rgb, meth = inpaint_box(work_rgb, n_det.box, prefer_gradient=True)
                n_det.method = meth
                detections.append(n_det.to_dict())

    for mbox in opts.manual_boxes:
        if len(mbox) != 4:
            continue
        clamped = _clamp_box(mbox, work_rgb.width, work_rgb.height)
        work_rgb, meth = inpaint_box(work_rgb, clamped, prefer_gradient=True)
        detections.append(
            CleanDetection(kind="manual", box=clamped, confidence=1.0, method=meth).to_dict()
        )

    out_rgba = work_rgb.convert("RGBA")
    if alpha_ch is not None:
        out_rgba.putalpha(alpha_ch)
    return out_rgba, detections
