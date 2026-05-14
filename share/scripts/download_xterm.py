"""Download xterm.js assets to ``kiner/ui/web/assets/`` for offline loading.

Run once to eliminate the CDN dependency::

    python scripts/download_xterm.py

Sources are jsdelivr (the AI side reaches it; once downloaded the files
are served from the local filesystem via ``file://``).
"""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

ASSETS_DIR = Path(__file__).resolve().parent.parent / "kiner" / "ui" / "web" / "assets"

# xterm 5.5.0 + addon-fit 0.8.0 from jsdelivr
FILES = {
    "xterm.min.css": (
        "https://cdn.jsdelivr.net/npm/@xterm/xterm@5.5.0/css/xterm.css"
    ),
    "xterm.min.js": (
        "https://cdn.jsdelivr.net/npm/@xterm/xterm@5.5.0/lib/xterm.js"
    ),
    "xterm-addon-fit.min.js": (
        "https://cdn.jsdelivr.net/npm/@xterm/addon-fit@0.11.0/lib/addon-fit.js"
    ),
}


def download(url: str, dest: Path) -> None:
    print(f"  -> {url}")
    try:
        with urllib.request.urlopen(url, timeout=60) as resp:
            dest.write_bytes(resp.read())
        size_kb = dest.stat().st_size / 1024
        print(f"    OK {dest.name}  ({size_kb:.1f} KB)")
    except Exception as exc:
        print(f"    FAIL {dest.name}: {exc}")
        sys.exit(1)


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Assets dir: {ASSETS_DIR}\n")

    for name, url in FILES.items():
        download(url, ASSETS_DIR / name)

    print("\nDone - xterm.js assets are ready for offline use.")


if __name__ == "__main__":
    main()
