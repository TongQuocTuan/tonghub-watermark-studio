#!/usr/bin/env python3
"""
TongHub Watermark Studio — Local Loopback Server (v1.1.0)

Serves tonghub_watermark_studio.html strictly on 127.0.0.1 to provide:
  - No-CORS SSRF-safe remote image proxy (/api/fetch-image?url=...)
  - Local watermark library backed by ./watermarks/ (/api/watermarks)
  - Direct Drop & Watch preset sync to ./config.json (/api/config)

Zero third-party dependencies beyond Pillow (already required by tonghub_watermark.py).
"""

from __future__ import annotations

import argparse
import base64
import http.server
import io
import json
import mimetypes
import os
import re
import socketserver
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

APP_ID = "tonghub-watermark-studio"
VERSION = "1.3.0"
APP_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)
HTML_PATH = APP_DIR / "tonghub_watermark_studio.html"
GUIDE_PATH = APP_DIR / "HUONG_DAN_WINDOWS11.html"
WM_DIR = APP_DIR / "watermarks"
CONFIG_PATH = APP_DIR / "config.json"
MAX_UPLOAD_BYTES = 15 * 1024 * 1024

if not getattr(sys, "frozen", False) and str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))
try:
    from PIL import Image
    import tonghub_watermark as wm_engine
except ImportError as exc:
    sys.stderr.write(f"Error importing dependencies ({exc}). Run Setup_Windows.ps1 or pip install Pillow.\n")
    raise SystemExit(2) from exc

ALLOWED_CONFIG_KEYS = {
    "style",
    "pos",
    "theme",
    "scale",
    "opacity",
    "margin",
    "subtitle",
    "show_label",
    "year",
    "format",
    "quality",
    "suffix",
    "embed_exif",
    "overwrite",
    "interval",
    "watermark",
    "watermark_remove_bg",
    "watermark_bg_mode",
    "watermark_bg_tolerance",
    "watermark_bg_feather",
    "watermark_trim",
    "watermark_mono",
    "watermark_shape",
    "brand_text",
    "author",
    "auto_clean",
    "clean_targets",
    "clean_residual",
    "clean_only",
    "clean_suffix",
}
ALLOWED_WM_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}


def _safe_filename(raw_name: str, fallback: str = "watermark") -> str:
    stem = Path(raw_name or fallback).stem
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", stem).strip("-._")
    if not stem:
        stem = fallback
    return stem[:48]


def _unique_wm_path(base_stem: str) -> Path:
    WM_DIR.mkdir(parents=True, exist_ok=True)
    candidate = WM_DIR / f"{base_stem}.png"
    if not candidate.exists():
        return candidate
    idx = 2
    while (WM_DIR / f"{base_stem}-{idx}.png").exists():
        idx += 1
    return WM_DIR / f"{base_stem}-{idx}.png"


def _resolve_wm_file(name: str) -> Optional[Path]:
    clean = urllib.parse.unquote(name).strip()
    if not clean or Path(clean).name != clean or clean.startswith(".") or clean.startswith("_"):
        return None
    target = (WM_DIR / clean).resolve()
    try:
        target.relative_to(WM_DIR.resolve())
    except ValueError:
        return None
    return target


def _list_watermarks() -> List[Dict[str, object]]:
    WM_DIR.mkdir(parents=True, exist_ok=True)
    items: List[Dict[str, object]] = []
    for p in sorted(WM_DIR.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
        if not p.is_file():
            continue
        if p.name.startswith(".") or p.name.startswith("_"):
            continue
        if p.suffix.lower() not in ALLOWED_WM_EXTS:
            continue
        st = p.stat()
        items.append({
            "name": p.name,
            "path": f"watermarks/{p.name}",
            "url": f"/watermarks/{urllib.parse.quote(p.name)}",
            "bytes": st.st_size,
            "mtime": int(st.st_mtime),
        })
    return items


def _read_config() -> Dict[str, object]:
    if not CONFIG_PATH.is_file():
        return {}
    data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _write_config(incoming: Dict[str, object]) -> Dict[str, object]:
    if not isinstance(incoming, dict):
        raise ValueError("Config payload must be a JSON object.")
    current = _read_config()
    for k, v in incoming.items():
        if k in ALLOWED_CONFIG_KEYS:
            current[k] = v
    tmp = CONFIG_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(current, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, CONFIG_PATH)
    return current


def _decode_data_url(data_url: str) -> bytes:
    if "," not in data_url:
        raise ValueError("Invalid data_url format.")
    header, b64 = data_url.split(",", 1)
    if ";base64" not in header.lower():
        raise ValueError("data_url must be base64-encoded.")
    raw = base64.b64decode(b64, validate=True)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError("Image exceeds 15 MB limit.")
    return raw


class ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class StudioHandler(http.server.BaseHTTPRequestHandler):
    server_version = f"TongHubStudio/{VERSION}"

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        if os.environ.get("TONGHUB_SERVER_LOG") == "1":
            super().log_message(format, *args)

    def _send_json(self, code: int, payload: Dict[str, object]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(self, code: int, data: bytes, content_type: str, extra_headers: Optional[Dict[str, str]] = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _read_json_body(self) -> Dict[str, object]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > (MAX_UPLOAD_BYTES * 2):
            raise ValueError("Invalid request body length.")
        raw = self.rfile.read(length)
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object.")
        return data

    def do_GET(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        route = parsed.path

        if route in ("/", "/index.html", "/tonghub_watermark_studio.html"):
            if not HTML_PATH.is_file():
                self._send_json(404, {"error": "tonghub_watermark_studio.html not found"})
                return
            self._send_bytes(200, HTML_PATH.read_bytes(), "text/html; charset=utf-8")
            return

        if route in ("/guide", "/HUONG_DAN_WINDOWS11.html"):
            if not GUIDE_PATH.is_file():
                self._send_json(404, {"error": "HUONG_DAN_WINDOWS11.html not found"})
                return
            self._send_bytes(200, GUIDE_PATH.read_bytes(), "text/html; charset=utf-8")
            return

        if route == "/api/health":
            self._send_json(200, {
                "ok": True,
                "app": APP_ID,
                "version": VERSION,
                "mode": "local-server",
            })
            return

        if route == "/api/fetch-image":
            qs = urllib.parse.parse_qs(parsed.query)
            target_url = (qs.get("url") or [""])[0].strip()
            if not target_url:
                self._send_json(400, {"error": "Thiếu tham số ?url="})
                return
            try:
                data, mime, suggested = wm_engine.fetch_remote_image_bytes(target_url)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
                return
            except Exception as exc:
                self._send_json(502, {"error": f"Lỗi tải ảnh: {exc}"})
                return
            self._send_bytes(200, data, mime, {"X-Suggested-Name": suggested})
            return

        if route == "/api/watermarks":
            self._send_json(200, {"ok": True, "items": _list_watermarks()})
            return

        if route.startswith("/watermarks/"):
            fname = route[len("/watermarks/"):]
            fpath = _resolve_wm_file(fname)
            if fpath is None or not fpath.is_file():
                self._send_json(404, {"error": "Watermark not found"})
                return
            mime = mimetypes.guess_type(fpath.name)[0] or "application/octet-stream"
            self._send_bytes(200, fpath.read_bytes(), mime)
            return

        if route == "/api/config":
            try:
                self._send_json(200, {"ok": True, "config": _read_config()})
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
            return

        self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        route = parsed.path

        if route == "/api/watermarks":
            try:
                body = self._read_json_body()
                raw_name = str(body.get("name") or "watermark")
                data_url = str(body.get("data_url") or "")
                raw_bytes = _decode_data_url(data_url)
                with Image.open(io.BytesIO(raw_bytes)) as im:
                    rgba = im.convert("RGBA")
                    out_buf = io.BytesIO()
                    rgba.save(out_buf, format="PNG", optimize=True)
                    png_bytes = out_buf.getvalue()
                stem = _safe_filename(raw_name, fallback="watermark")
                target = _unique_wm_path(stem)
                target.write_bytes(png_bytes)
                self._send_json(201, {
                    "ok": True,
                    "name": target.name,
                    "path": f"watermarks/{target.name}",
                    "url": f"/watermarks/{urllib.parse.quote(target.name)}",
                    "bytes": len(png_bytes),
                })
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
            return

        if route == "/api/config":
            try:
                body = self._read_json_body()
                cfg_payload = body.get("config", body) if isinstance(body.get("config"), dict) else body
                saved = _write_config(cfg_payload)
                self._send_json(200, {"ok": True, "config": saved})
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
            return

        if route == "/api/shutdown":
            self._send_json(200, {"ok": True, "shutting_down": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return

        self._send_json(404, {"error": "Not found"})

    def do_DELETE(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        route = parsed.path
        if route.startswith("/api/watermarks/"):
            fname = route[len("/api/watermarks/"):]
            fpath = _resolve_wm_file(fname)
            if fpath is None or not fpath.is_file():
                self._send_json(404, {"error": "Watermark not found"})
                return
            try:
                fpath.unlink()
                self._send_json(200, {"ok": True, "deleted": fpath.name})
            except OSError as exc:
                self._send_json(500, {"error": str(exc)})
            return
        self._send_json(404, {"error": "Not found"})


def _probe_existing(port: int) -> bool:
    if port <= 0:
        return False
    url = f"http://127.0.0.1:{port}/api/health"
    try:
        with urllib.request.urlopen(url, timeout=0.6) as resp:
            if resp.status != 200:
                return False
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("app") == APP_ID
    except Exception:
        return False


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="TongHub Watermark Studio Local Loopback Server")
    ap.add_argument("--port", type=int, default=8765, help="Loopback port on 127.0.0.1 (default: 8765; 0=ephemeral)")
    ap.add_argument("--open", dest="open_browser", action="store_true", help="Open default browser automatically")
    ap.add_argument("--no-open", dest="open_browser", action="store_false", help="Do not open browser")
    ap.set_defaults(open_browser=False)
    ap.add_argument("--version", action="version", version=f"tonghub-studio-server v{VERSION} — TongHub")
    args = ap.parse_args(argv)

    WM_DIR.mkdir(parents=True, exist_ok=True)

    # Reuse already-running studio server when launched via --open
    if args.open_browser and args.port > 0 and _probe_existing(args.port):
        url = f"http://127.0.0.1:{args.port}/"
        webbrowser.open(url)
        sys.stderr.write(f"[T•] Reusing running TongHub Studio Server at {url}\n")
        return 0

    bind_port = args.port
    try:
        httpd = ThreadingHTTPServer(("127.0.0.1", bind_port), StudioHandler)
    except OSError:
        if args.port == 0:
            raise
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), StudioHandler)

    actual_port = httpd.server_address[1]
    url = f"http://127.0.0.1:{actual_port}/"
    sys.stderr.write(f"[T•] TongHub Watermark Studio Server v{VERSION} listening at {url} (Ctrl+C to stop)\n")
    sys.stderr.flush()

    if args.open_browser:
        threading.Timer(0.25, lambda: webbrowser.open(url)).start()

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
