# Multi-Surface Branding — Web, CLI / Python & GitHub README (`TongHub`)

## 1. Web Portals (ESP32 Captive/Local UI) & Standalone Web Apps

1. **Subtlety First**: Keep navigation bars and primary workspaces clean. Place **`TongHub`** branding in:
   - Browser **Favicon** (inline data-URI SVG of [tonghub-emblem.svg](../assets/tonghub-emblem.svg) — crisp down to `16×16 px`).
   - **Footer bar**: Inline emblem (`22×22 px`) + `Custom build by TongHub · <ProjectName>` + clean semantic version pill `v<Version>`.
   - **Tier-2 About Modal** (click on version pill): Displays full diagnostics from `/api/info` (chip, build date, git SHA, free heap, uptime, license).
2. **Drop-In Snippet**: Copy the footer + About modal from [web_brand_snippet.html](../resources/web_brand_snippet.html) (zero external CSS/JS dependencies, auto-adapts to Light & Dark themes via CSS custom properties, Signal Orange `#F97316` / `#EA580C` hover accent).
3. **Config / API JSON Schema**:
   Include `"brand": "TongHub"` and `"author": "TongHub"` in `/api/info` or `manifest.json`:
   ```json
   {
     "brand": "TongHub",
     "brand_ascii": "TongHub",
     "author": "TongHub",
     "project": "SmartHUD",
     "version": "3.2.0"
   }
   ```

---

## 2. CLI & Python Tools

1. **Machine-Output Safety Rule (Critical)**:
   - **NEVER** print decorative banners to `stdout` when output might be piped or parsed (`--json`, `--csv`, `not sys.stdout.isatty()`).
   - Print optional startup banners **only to `stderr`** when `sys.stderr.isatty()` is true (or omit entirely for silent Unix-style utilities).
2. **Standard `--version` Format**:
   ```text
   my-tool v1.4.0 — TongHub
   ```
3. **Package Metadata (`pyproject.toml` / `package.json`)**:
   ```toml
   authors = [{ name = "TongHub" }]
   ```
   ```json
   {
     "author": "TongHub"
   }
   ```
4. **Minimal Interactive `stderr` Banner (Python)**:
   ```python
   import sys

   def print_cli_banner(tool_name: str, version: str) -> None:
       if not sys.stderr.isatty():
           return
       sys.stderr.write(f"[T•] {tool_name} v{version} · TongHub\n")
   ```

---

## 3. GitHub README & Release Documentation

1. **Minimal Footer Attribution** (place at the bottom of `README.md`, never cluttering the hero intro):
   ```markdown
   ---
   <p align="center">
     <sub>Built & shared by <strong>TongHub</strong> · Clean semantic releases</sub>
   </p>
   ```
2. **Release Filenames**: Keep release `.bin` / `.zip` filenames strictly clean semantic versions (e.g., `SmartHUD-v3.2.0.zip`) without cluttering filenames unless requested.
3. **ESP32 Auto-Installer Integration**:
   When packaging with `esp32-auto-installer`, `--author` defaults to `"TongHub"`, propagating consistently into `manifest.json`, `CaiDat_TuDong.bat`, `CaiDat_macOS.command`, `cai_dat_linux.sh`, `installer/web_flasher/index.html`, and `HUONG_DAN_SU_DUNG.html`.

---

## 4. Open-Source License Respect (Mandatory)

Whenever building upon or modifying an upstream open-source project (MIT, Apache-2.0, GPL-2.0/3.0, BSD):
1. **Preserve** all existing `LICENSE`, `COPYING`, `NOTICE`, and source-file copyright headers untouched.
2. Phrase attribution accurately as **`Custom build by TongHub`** (or **`Modified & shared by TongHub`**) alongside upstream author credit — never claim sole authorship of upstream code.
3. For GPL/LGPL projects, ensure source/diff disclosure obligations are preserved in the release notes or About screen.
