#!/usr/bin/env python3
"""
TongHub — Automated Multi-Surface Branding Verifier

Verifies compiled firmware binaries (.bin/.elf), source trees, ESP32 auto-installer
release directories, and Web Portal / HTML artifacts before shipping.

Exit codes:
  0  All requested checks passed
  1  One or more required checks failed
  2  Invalid CLI usage or missing input path
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List

BRAND_DISPLAY = "TongHub"
BRAND_ASCII = "TongHub"
BINARY_MARKER_BYTES = b"FIRMWARE_BRAND::TongHub"


@dataclass
class CheckResult:
    surface: str
    target: str
    status: str  # "PASS" | "WARN" | "FAIL"
    detail: str


def check_binary(bin_path: Path) -> List[CheckResult]:
    results: List[CheckResult] = []
    if not bin_path.is_file():
        return [CheckResult("binary", str(bin_path), "FAIL", "Binary file not found")]

    data = bin_path.read_bytes()
    m = re.search(rb"FIRMWARE_BRAND::[^\x00\r\n]{4,120}", data)
    if m and b"TongHub" in m.group(0):
        matched = m.group(0).decode("utf-8", errors="replace")
        results.append(CheckResult("binary", str(bin_path), "PASS", f"Found .rodata watermark: {matched}"))
    elif b"TongHub" in data:
        results.append(
            CheckResult(
                "binary",
                str(bin_path),
                "WARN",
                "Found 'TongHub' string in binary, but missing canonical 'FIRMWARE_BRAND::TongHub' header signature",
            )
        )
    else:
        results.append(
            CheckResult(
                "binary",
                str(bin_path),
                "FAIL",
                "No 'TongHub' .rodata watermark found (check brand_identity.h usage & linker GC)",
            )
        )
    return results


def check_source(src_dir: Path) -> List[CheckResult]:
    results: List[CheckResult] = []
    if not src_dir.is_dir():
        return [CheckResult("source", str(src_dir), "FAIL", "Source directory not found")]

    header_hits = list(src_dir.rglob("brand_identity.h"))
    if header_hits:
        results.append(
            CheckResult("source", str(header_hits[0]), "PASS", "Found bundled brand_identity.h")
        )
    else:
        results.append(
            CheckResult("source", str(src_dir), "FAIL", "Missing brand_identity.h in source tree")
        )

    code_exts = {".c", ".cc", ".cpp", ".cxx", ".ino", ".h", ".hpp"}
    banner_ref = False
    for p in src_dir.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in code_exts or p.name == "brand_identity.h":
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if any(tok in txt for tok in ("brand_print_boot_banner", "printBootBanner", "brand_format_info_json", "brand_binary_signature")):
            banner_ref = True
            break

    if banner_ref:
        results.append(CheckResult("source", str(src_dir), "PASS", "Source references brand banner/signature symbol"))
    else:
        results.append(
            CheckResult(
                "source",
                str(src_dir),
                "FAIL",
                "No reference to brand_print_boot_banner / brand_format_info_json found (linker may GC .rodata)",
            )
        )

    # Check open-source license preservation
    license_files = [
        p for p in src_dir.iterdir()
        if p.is_file() and p.name.upper().startswith(("LICENSE", "COPYING", "NOTICE"))
    ]
    if license_files:
        results.append(
            CheckResult("license", license_files[0].name, "PASS", f"Preserved license file ({license_files[0].name})")
        )
    else:
        results.append(
            CheckResult(
                "license",
                str(src_dir),
                "WARN",
                "No LICENSE/COPYING file at project root (verify if derived from an upstream OSS repo)",
            )
        )
    return results


def check_html_file(html_path: Path, surface: str = "web") -> List[CheckResult]:
    results: List[CheckResult] = []
    if not html_path.is_file():
        return [CheckResult(surface, str(html_path), "FAIL", "HTML file not found")]

    text = html_path.read_text(encoding="utf-8", errors="ignore")
    if BRAND_DISPLAY in text:
        results.append(CheckResult(surface, html_path.name, "PASS", f"Contains '{BRAND_DISPLAY}' attribution"))
    else:
        results.append(CheckResult(surface, html_path.name, "FAIL", f"Missing '{BRAND_DISPLAY}' attribution in HTML"))

    # Check for unembedded relative local <img> paths (common offline HTML bug)
    broken_imgs = []
    for m in re.finditer(r'<img\b[^>]*\bsrc=["\']([^"\']+)["\']', text, flags=re.IGNORECASE):
        src = m.group(1).strip()
        if src.startswith(("data:", "http://", "https://", "//")):
            continue
        if not (html_path.parent / src).exists():
            broken_imgs.append(src)
    if broken_imgs:
        results.append(
            CheckResult(
                surface,
                html_path.name,
                "FAIL",
                f"Broken relative image path(s) in HTML: {', '.join(broken_imgs[:5])}",
            )
        )
    return results


def check_release(release_dir: Path) -> List[CheckResult]:
    results: List[CheckResult] = []
    if not release_dir.is_dir():
        return [CheckResult("release", str(release_dir), "FAIL", "Release directory not found")]

    manifest_path = release_dir / "manifest.json"
    if not manifest_path.is_file():
        results.append(CheckResult("release", str(manifest_path), "FAIL", "Missing manifest.json"))
    else:
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            author = str(manifest.get("author", "")).strip()
            if author == BRAND_DISPLAY:
                results.append(CheckResult("release", "manifest.json", "PASS", f"author = '{author}'"))
            else:
                results.append(
                    CheckResult(
                        "release",
                        "manifest.json",
                        "FAIL",
                        f"manifest.json author is '{author or '<empty>'}', expected '{BRAND_DISPLAY}'",
                    )
                )
        except Exception as exc:
            results.append(CheckResult("release", "manifest.json", "FAIL", f"Invalid JSON: {exc}"))

    guide_path = release_dir / "HUONG_DAN_SU_DUNG.html"
    if guide_path.is_file():
        results.extend(check_html_file(guide_path, surface="release-guide"))
    else:
        results.append(CheckResult("release-guide", str(guide_path), "WARN", "HUONG_DAN_SU_DUNG.html not present"))

    return results


def check_web(web_path: Path) -> List[CheckResult]:
    if web_path.is_file():
        return check_html_file(web_path, surface="web")
    if web_path.is_dir():
        html_files = sorted(web_path.rglob("*.html"))
        if not html_files:
            return [CheckResult("web", str(web_path), "FAIL", "No .html files found in directory")]
        out: List[CheckResult] = []
        for hf in html_files:
            out.extend(check_html_file(hf, surface="web"))
        return out
    return [CheckResult("web", str(web_path), "FAIL", "Web path not found")]


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Verify TongHub branding across firmware binaries, sources, releases, and Web HTML."
    )
    ap.add_argument("--bin", dest="binary", type=Path, help="Compiled .bin or .elf firmware path")
    ap.add_argument("--src", dest="source", type=Path, help="Firmware source project directory")
    ap.add_argument("--release", dest="release", type=Path, help="ESP32 auto-installer release directory")
    ap.add_argument("--web", dest="web", type=Path, help="Web Portal/App HTML file or directory")
    ap.add_argument("--strict", action="store_true", help="Treat WARN as FAIL")
    ap.add_argument("--json", dest="as_json", action="store_true", help="Emit machine-readable JSON on stdout")
    ap.add_argument("--version", action="version", version=f"verify_branding v3.0.0 — {BRAND_DISPLAY}")
    args = ap.parse_args()

    if not any([args.binary, args.source, args.release, args.web]):
        ap.error("Specify at least one of --bin, --src, --release, or --web")

    results: List[CheckResult] = []
    if args.binary:
        results.extend(check_binary(args.binary))
    if args.source:
        results.extend(check_source(args.source))
    if args.release:
        results.extend(check_release(args.release))
    if args.web:
        results.extend(check_web(args.web))

    failed = any(r.status == "FAIL" or (args.strict and r.status == "WARN") for r in results)

    if args.as_json:
        payload = {
            "brand": BRAND_DISPLAY,
            "ok": not failed,
            "checks": [asdict(r) for r in results],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print(f"[{r.status:4s}] ({r.surface}) {r.target}: {r.detail}")
        summary = "PASSED" if not failed else "FAILED"
        print(f"\nTongHub Branding Verification: {summary} ({len(results)} checks)")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
