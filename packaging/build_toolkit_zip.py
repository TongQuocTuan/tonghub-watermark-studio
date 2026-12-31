#!/usr/bin/env python3
"""
Build TongHub-Watermark-Studio-v<VER>-Toolkit-Win11.zip and dist/SHA256SUMS.txt.

Includes all runtime Python modules, Windows 11 .bat/.ps1 installers, offline HTML
Studio & Guide, assets, samples, config.json, requirements.txt, and empty data dirs.
Excludes .git/, .venv/, __pycache__/, dist/, build/, skill/, packaging/, .github/.
"""

from __future__ import annotations

import hashlib
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = ROOT / "dist"

ROOT_FILES = [
    "ai_cleaner.py",
    "tonghub_watermark.py",
    "studio_server.py",
    "tonghub_launcher.py",
    "tonghub_watermark_studio.html",
    "HUONG_DAN_WINDOWS11.html",
    "HUONG_DAN_CAI_DAT_WIN11.md",
    "README.md",
    "LICENSE",
    "config.json",
    "requirements.txt",
    "Open_Studio.bat",
    "Drop_To_Watermark.bat",
    "Watch_Inbox.bat",
    "CaiDat_Windows11.bat",
    "CapNhat_Windows11.bat",
    "GoCaiDat_Windows11.bat",
    "Setup_Windows.ps1",
    "Install_Watermark_Studio.ps1",
    "Update_Windows.ps1",
    "Uninstall_Windows.ps1",
]
ASSET_DIRS = ["assets", "samples"]
EMPTY_DATA_DIRS = ["inbox", "output", "watermarks"]


def detect_version() -> str:
    py_file = ROOT / "tonghub_watermark.py"
    m = re.search(r'^VERSION\s*=\s*"([^"]+)"', py_file.read_text(encoding="utf-8"), re.M)
    if not m:
        raise RuntimeError("Could not detect VERSION in tonghub_watermark.py")
    return m.group(1)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build_toolkit_zip(version: str | None = None) -> Path:
    ver = (version or detect_version()).lstrip("v")
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    top = f"TongHub-Watermark-Studio-v{ver}"
    zip_path = DIST_DIR / f"{top}-Toolkit-Win11.zip"

    missing = [name for name in ROOT_FILES if not (ROOT / name).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing required toolkit files: {missing}")

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for name in ROOT_FILES:
            src = ROOT / name
            zf.write(src, arcname=f"{top}/{name}")

        for dname in ASSET_DIRS:
            dpath = ROOT / dname
            if not dpath.is_dir():
                continue
            for f in sorted(dpath.rglob("*")):
                if f.is_file() and "__pycache__" not in f.parts and not f.name.endswith(".pyc"):
                    rel = f.relative_to(ROOT).as_posix()
                    zf.write(f, arcname=f"{top}/{rel}")

        for dname in EMPTY_DATA_DIRS:
            zf.writestr(f"{top}/{dname}/.gitkeep", b"")

    # Verify archive integrity immediately
    with zipfile.ZipFile(zip_path, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise RuntimeError(f"ZIP integrity check failed at: {bad}")

    # Write SHA256SUMS.txt covering all release files in dist/
    sums_lines = []
    for f in sorted(DIST_DIR.iterdir()):
        if f.is_file() and f.name != "SHA256SUMS.txt" and f.suffix.lower() in (".zip", ".exe"):
            sums_lines.append(f"{sha256_file(f)}  {f.name}")
    sums_path = DIST_DIR / "SHA256SUMS.txt"
    sums_path.write_text("\n".join(sums_lines) + "\n", encoding="utf-8")

    print(f"[OK] Built {zip_path.name} ({zip_path.stat().st_size:,} bytes)")
    print(f"[OK] Updated {sums_path.name} ({len(sums_lines)} entries)")
    return zip_path


if __name__ == "__main__":
    arg_ver = sys.argv[1] if len(sys.argv) > 1 else None
    build_toolkit_zip(arg_ver)
