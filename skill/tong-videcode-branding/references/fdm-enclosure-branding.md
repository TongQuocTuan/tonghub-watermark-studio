# 3D-Printed FDM Enclosure Branding (`0.4 mm` Nozzle) — `TongHub`

Aligned with the `solidcraft-fdm-enclosure` and `fdm-enclosure-ideation` skills so physical enclosures carry a crisp, injection-molded-grade **`TongHub`** `Chamfer T` mark with **0% supports**.

---

## 1. Placement & Aesthetic Restraint

- **Subtle Industrial Mark (Braun / Dieter Rams rule)**:
  - **Preferred**: Centered or corner-aligned on the **Bottom Cover** (between rubber feet) or **Rear Wall** of `MainBody`.
  - **Optional Front Accent**: Tiny **emblem-only** mark (`14–16 mm` wide, no text) tucked neatly into a lower corner of `Faceplate` only when the user asks for front branding.
  - **Never** oversize the mark across the main viewing bezel or interfere with vents, ports, or rubber foot pockets.

---

## 2. FDM `0.4 mm` Nozzle Geometry Rules

Use the pre-validated closed-path monochrome vector [tonghub-mono-fdm.svg](../assets/tonghub-mono-fdm.svg) (2 clean solid bodies — 45°-chamfered `T` + circular dot — zero stroke dependency).

| Parameter | Recommended Value | Rationale (`0.4 mm` nozzle, `0.2 mm` layer height) |
| :--- | :--- | :--- |
| **Mark Style** | **Deboss (Extrude Cut)** preferred | Prints completely flat face-down on Textured/Satin PEI with zero supports and hides layer seams |
| **Deboss Depth** | `0.40 mm – 0.60 mm` | Exactly 2–3 layers at `0.2 mm` layer height: crisp shadow line, bridges effortlessly face-down without sag |
| **Emboss Height** (if requested on vertical wall) | `0.40 mm – 0.60 mm` + 45° bottom chamfer | Avoids unsupported horizontal overhangs on side walls |
| **Minimum Wall Behind Cut** | `>= 1.60 mm` remaining (on a `2.0–2.4 mm` wall) | Preserves 4 full perimeters of structural shell strength behind the deboss |
| **Emblem Width (Icon Only)** | `14 mm – 28 mm` (default `24 mm`) | At `24 mm`, bar/stem width is `4.50 mm` (~10–11 perimeters), chamfer `1.50 mm`, gap `1.43 mm`, dot Ø `4.65 mm` |
| **Minimum Feature Width** | `>= 0.90 mm` (feature) / `>= 0.60 mm` (gap) | Prevents missing walls or fused dot gap in OrcaSlicer / PrusaSlicer Arachne engine |
| **Optional `TongHub` Text** | Bold sans-serif, cap-height `>= 5.0 mm`, stroke `>= 0.9 mm` | Pure ASCII (`TongHub`) eliminates fragile tiny Vietnamese diacritics (`ố`), allowing clean debossing down to smaller enclosures! |

### Multi-Color / AMS 2-Color Inlay Option
Because the **Chamfer T** emblem has only **2 completely distinct solid bodies**, on multi-material printers (Bambu AMS / MMU) you can split the `0.40 mm` recessed cavities into flush-printed color inlay bodies on the first 2 layers (`0.2 mm × 2`) face-down on Textured PEI:
- **`T` body**: Matte White (on dark Carbon/Black shell) or Matte Obsidian Black (on Bone/Chalk White shell)
- **Circular dot cavity**: **Signal Orange** (`#F97316` / `#EA580C`) PLA/PETG — ultra-clean industrial accent with minimal filament purges!

---

## 3. SolidCraft MCP Modeling Workflow

When integrating the logo during **Phase 4** of `solidcraft-fdm-enclosure`:
1. Select the flat exterior face of `BottomCover` or rear of `MainBody` (verify wall thickness is `>= 2.2 mm` so cutting `0.4–0.6 mm` leaves `>= 1.6 mm`).
2. Import [tonghub-mono-fdm.svg](../assets/tonghub-mono-fdm.svg) onto that sketch plane (or sketch the chamfered T polygon + circle directly using the `viewBox="0 0 64 64"` ratios in `design-tokens.md`).
3. Scale uniformly to `18–24 mm` width (do **not** mirror manually in CAD if sketching directly on the *outer* face — the slicer automatically mirrors properly when you flip the exported `3MF`/`STL` face-down onto the build plate!).
4. Run **Extrude Cut (Subtract)** inward by `0.40 mm` (or `0.60 mm` on matte dark filaments for deeper contrast).
5. Run interference & minimum-wall check (`>= 1.6 mm` behind recess) before Phase 6 export.

---

## 4. Recommended Slicer Settings for Sharp Deboss
- **Wall Generator**: `Arachne` (handles crisp 45° chamfers and circular dot edges cleanly).
- **First Layer Speed**: `30–40 mm/s` for razor-sharp outline edges on face-down PEI text/logo.
- **Elephant Foot Compensation**: `0.10 – 0.15 mm` so the `1.43 mm` gap between the `T` bar and the dot stays crisp and open.
- **Supports**: **None** (`0.4–0.6 mm` recessed channels bridge effortlessly).
