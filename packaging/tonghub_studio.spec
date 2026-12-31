# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller --onedir spec for TongHub Watermark Studio (Windows 11 x64)."""

import os

ROOT_DIR = os.path.abspath(os.path.join(SPECPATH, ".."))
LAUNCHER = os.path.join(ROOT_DIR, "tonghub_launcher.py")
ICON_PATH = os.path.join(ROOT_DIR, "assets", "tonghub.ico")

a = Analysis(
    [LAUNCHER],
    pathex=[ROOT_DIR],
    binaries=[],
    datas=[],
    hiddenimports=[
        "ai_cleaner",
        "tonghub_watermark",
        "studio_server",
        "PIL",
        "PIL.Image",
        "PIL.ImageDraw",
        "PIL.ImageFilter",
        "PIL.ImageFont",
        "PIL.ImageOps",
        "PIL.ImageStat",
        "PIL.PngImagePlugin",
        "numpy",
        "cv2",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "scipy", "pandas", "pytest"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="TongHubWatermarkStudio",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    icon=ICON_PATH if os.path.exists(ICON_PATH) else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="TongHubWatermarkStudio",
)
