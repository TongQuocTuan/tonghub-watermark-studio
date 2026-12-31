#!/usr/bin/env python3
"""
TongHub Watermark Studio — Unified Launcher (v1.3.0)

Single entry point used by both PyInstaller (TongHubWatermarkStudio.exe) and
direct Python invocation, sharing one _internal/ runtime for Studio Server,
Drag-and-Drop, Watch Inbox, CLI, and Offline Windows 11 Guide.
"""

from __future__ import annotations

import os
import sys
import webbrowser
from pathlib import Path
from typing import List, Optional

VERSION = "1.3.0"
APP_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)

if not getattr(sys, "frozen", False) and str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

# Explicit imports so PyInstaller bundles all runtime modules cleanly
from PIL import Image  # noqa: E402,F401
import ai_cleaner  # noqa: E402,F401
import tonghub_watermark  # noqa: E402
import studio_server  # noqa: E402

try:  # Optional acceleration libs bundled when present
    import numpy  # noqa: E402,F401
    import cv2  # noqa: E402,F401
except ImportError:
    pass


def _print_help() -> None:
    msg = (
        f"TongHub Watermark Studio v{VERSION} — TongHub\n\n"
        "Cach dung:\n"
        "  TongHubWatermarkStudio.exe                 Mo Web Studio (tu bat Local Server)\n"
        "  TongHubWatermarkStudio.exe --studio [...]  Chay Local Server voi tham so tuy chon\n"
        "  TongHubWatermarkStudio.exe --drop [--no-explore] <file_hoac_thu_muc...>\n"
        "                                             Dong dau & tu xoa logo AI theo config.json\n"
        "  TongHubWatermarkStudio.exe --watch         Canh thu muc inbox\\ -> output\\\n"
        "  TongHubWatermarkStudio.exe --cli <args...> Chuyen tiep truc tiep toi tonghub_watermark.py\n"
        "  TongHubWatermarkStudio.exe --guide         Mo HUONG_DAN_WINDOWS11.html\n"
        "  TongHubWatermarkStudio.exe --version       In phien ban\n"
        "  TongHubWatermarkStudio.exe --help          In huong dan nay\n"
    )
    print(msg)


def _open_guide() -> int:
    guide_path = APP_DIR / "HUONG_DAN_WINDOWS11.html"
    if not guide_path.is_file():
        sys.stderr.write(f"[LOI] Khong tim thay file huong dan: {guide_path}\n")
        return 1
    webbrowser.open(guide_path.resolve().as_uri())
    return 0


def _run_drop(args: List[str]) -> int:
    no_explore = False
    targets: List[str] = []
    for a in args:
        if a == "--no-explore":
            no_explore = True
        else:
            targets.append(a)
    if not targets:
        print("\n[TongHub Watermark Studio]")
        print("Hay keo-tha 1 anh, nhieu anh, hoac thu muc vao shortcut Drop de xu ly tu dong.")
        print(f"Cau hinh : {APP_DIR / 'config.json'}")
        print(f"Xuat anh : {APP_DIR / 'output'}\n")
        return 0

    out_dir = APP_DIR / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = APP_DIR / "config.json"

    cli_args: List[str] = []
    if cfg_path.is_file():
        cli_args.extend(["--config", str(cfg_path)])
    cli_args.extend(["-o", str(out_dir), "-r", "--overwrite", *targets])

    rc = tonghub_watermark.main(cli_args)
    if rc == 0 and os.name == "nt" and not no_explore:
        try:
            os.startfile(str(out_dir))  # type: ignore[attr-defined]
        except OSError:
            pass
    return rc


def _run_watch() -> int:
    inbox_dir = APP_DIR / "inbox"
    out_dir = APP_DIR / "output"
    inbox_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = APP_DIR / "config.json"

    cli_args: List[str] = [str(inbox_dir), "--watch"]
    if cfg_path.is_file():
        cli_args.extend(["--config", str(cfg_path)])
    cli_args.extend(["-o", str(out_dir), "-r"])
    return tonghub_watermark.main(cli_args)


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    if not args:
        return studio_server.main(["--open"])

    first = args[0]
    rest = args[1:]

    if first == "--version":
        print(f"tonghub-watermark-studio v{VERSION} — TongHub")
        return 0

    if first in ("--help", "-h"):
        _print_help()
        return 0

    if first == "--guide":
        return _open_guide()

    if first == "--studio":
        fwd = list(rest)
        if "--open" not in fwd and "--no-open" not in fwd:
            fwd.append("--open")
        return studio_server.main(fwd)

    if first == "--drop":
        return _run_drop(rest)

    if first == "--watch":
        return _run_watch()

    if first == "--cli":
        return tonghub_watermark.main(rest)

    if not first.startswith("-"):
        # Dragging files/folders directly onto TongHubWatermarkStudio.exe
        return _run_drop(args)

    sys.stderr.write(f"[LOI] Tham so khong hop le: {first}\n")
    _print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
