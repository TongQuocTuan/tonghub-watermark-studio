# Design Tokens & Visual Identity — `TongHub`

## 1. Logo System ("Chamfer T")

The **`TongHub`** mark consists of a bold, 45°-chamfered solid **`T`** paired with a single **Signal Orange** circular dot completing the symmetric right arm, sitting directly above the crisp **`TongHub`** wordmark:

| Element | Geometry (`viewBox="0 0 64 64"`) | Dark Surface Color | Light Surface Color | RGB565 (TFT) |
| :--- | :--- | :--- | :--- | :--- |
| **Chamfer T** | `M 14 10 H 38 V 50 L 34 54 H 26 V 22 H 10 V 14 Z` | `#FFFFFF` | `#09090B` | `0xFFFF` |
| **Signal Dot** | `circle (cx=48, cy=16, r=6.2)` | `#F97316` (Signal Orange) | `#EA580C` (Deep Orange) | `0xFB82` |
| **Wordmark** | `TongHub` (exact CamelCase, below emblem) | `#FFFFFF` | `#09090B` | `0xFFFF` |

> **Why Chamfer T + Unified `TongHub`?**
> - **Unified ASCII & Display**: Zero diacritics and zero spaces — identical across URLs, GitHub repos, BLE DIS, USB descriptors, tiny OLED fonts, and printed enclosures.
> - **16×16 px Legibility**: Solid mass + 1 distinct orange dot stays razor-sharp at favicon scale, with zero resemblance to generic Android Share icons or traffic-light triads.
> - **2-Body FDM Simplicity**: Only 2 clean solid shapes (45°-chamfered T + circular dot), ideal for `0.4 mm` deboss or 2-color AMS flush inlay.

### Official Asset Files
- [tonghub-emblem.svg](../assets/tonghub-emblem.svg) — Icon only (`currentColor` T, `#F97316` dot, `64×64` viewBox).
- [tonghub-lockup-dark.svg](../assets/tonghub-lockup-dark.svg) — Full vertical lockup (emblem + `TongHub` below) on `#09090B`.
- [tonghub-lockup-light.svg](../assets/tonghub-lockup-light.svg) — Full vertical lockup on `#FAFAFA`.
- [tonghub-mono-fdm.svg](../assets/tonghub-mono-fdm.svg) — Closed-path monochrome vector (`24 mm × 24 mm`) for CAD/SolidCraft FDM debossing.
- [tonghub-emblem-xbm.h](../assets/tonghub-emblem-xbm.h) — 1-bit XBM arrays (`24×24` & `32×32`) for U8g2 OLEDs.

---

## 2. Neutral Surface Palette (Braun / Nothing / Teenage Engineering Inspired)

| Token | Dark Mode | Light Mode | Usage |
| :--- | :--- | :--- | :--- |
| `--ts-bg` | `#000000` (OLED) / `#09090B` (Web) | `#FAFAFA` | Page / screen background |
| `--ts-surface` | `#0E0E11` / `#18181B` | `#FFFFFF` | About cards, modals, panels |
| `--ts-border` | `#27272A` | `#E4E4E7` | Subtle 1 px dividers & card strokes |
| `--ts-fg` | `#FFFFFF` | `#09090B` | Primary titles & wordmark |
| `--ts-muted` | `#A1A1AA` | `#52525B` | Version tags, build metadata, footers |
| `--ts-accent` | `#F97316` | `#EA580C` | Single signature accent dot / progress head / active border |

---

## 3. Typography

- **Wordmark & UI Headings**: `'Be Vietnam Pro'`, `'Inter'`, `'Segoe UI'`, `system-ui, sans-serif` — weight `600`, tight tracking (`-0.02em`). Because `TongHub` is pure ASCII CamelCase, it renders cleanly everywhere with zero fallback-glyph mismatches.
- **Versions, Chips, Logs & Telemetry**: `'JetBrains Mono'`, `'Space Mono'`, `ui-monospace, monospace` — `font-variant-numeric: tabular-nums`.

---

## 4. Clearspace & Minimum Sizes

- **Clearspace**: Maintain at least `25%` of the emblem width around the mark on all sides.
- **Minimum Sizes**:
  - Web / SVG Favicon: `16×16 px` (emblem only, omit text)
  - OLED 1-bit Display: `24×24 px` (`128×32`) or `32×32 px` (`128×64`)
  - Color TFT Boot Splash: `36×36 px` to `64×64 px`
  - 3D-Printed FDM 0.4 mm Deboss: `14 mm × 14 mm` minimum (emblem only), `22 mm`+ width if pairing with debossed `TongHub` text.
