#!/usr/bin/env python3
"""Wrap the 8 seasonal GIF banners in rounded-corner SVG containers.

Keeps the original GIFs in assets/seasons/ untouched while embedding each GIF
as a base64 data URI inside assets/banners/<season>-<mode>.svg so it renders
reliably on GitHub README (via Camo/<img>) with clean rounded corners and an
optional <g id="overlay-text"> layer for future typography.
"""

from __future__ import annotations

import argparse
import base64
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "assets" / "seasons"
OUT_DIR = ROOT / "assets" / "banners"

SEASONS = ("spring", "summer", "autumn", "winter")
MODES = ("light", "dark")
WIDTH = 1200
HEIGHT = 336


def build_svg(gif_bytes: bytes, season: str, mode: str, radius: int = 14) -> str:
    b64 = base64.b64encode(gif_bytes).decode("ascii")
    border_stroke = "#000000" if mode == "light" else "#ffffff"
    border_opacity = "0.08" if mode == "light" else "0.12"
    inner_r = max(0.0, radius - 0.5)
    label = f"{season.capitalize()} lakeside pixel-art banner ({mode} mode)"

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg"\n'
        f'     xmlns:xlink="http://www.w3.org/1999/xlink"\n'
        f'     viewBox="0 0 {WIDTH} {HEIGHT}"\n'
        f'     width="{WIDTH}"\n'
        f'     height="{HEIGHT}"\n'
        f'     role="img"\n'
        f'     aria-label="{label}">\n'
        f'  <defs>\n'
        f'    <clipPath id="banner-clip">\n'
        f'      <rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" rx="{radius}" ry="{radius}" />\n'
        f'    </clipPath>\n'
        f'  </defs>\n'
        f'  <g clip-path="url(#banner-clip)">\n'
        f'    <image x="0" y="0" width="{WIDTH}" height="{HEIGHT}"\n'
        f'           preserveAspectRatio="xMidYMid slice"\n'
        f'           xlink:href="data:image/gif;base64,{b64}" />\n'
        f'    <!-- Ready for future text overlay without touching the source GIF -->\n'
        f'    <g id="overlay-text"></g>\n'
        f'  </g>\n'
        f'  <rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{HEIGHT - 1}"\n'
        f'        rx="{inner_r}" ry="{inner_r}"\n'
        f'        fill="none" stroke="{border_stroke}" stroke-opacity="{border_opacity}" stroke-width="1" />\n'
        f'</svg>\n'
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build rounded-corner SVG wrappers for seasonal GIF banners.")
    parser.add_argument("--radius", type=int, default=14, help="Corner radius in viewBox px (default: 14)")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for season in SEASONS:
        for mode in MODES:
            src = SRC_DIR / f"{season}-{mode}.gif"
            dst = OUT_DIR / f"{season}-{mode}.svg"
            if not src.is_file():
                raise FileNotFoundError(f"Missing source GIF: {src}")
            svg_text = build_svg(src.read_bytes(), season, mode, radius=args.radius)
            dst.write_text(svg_text, encoding="utf-8", newline="\n")
            size_mb = dst.stat().st_size / (1024 * 1024)
            print(f"Built {dst.relative_to(ROOT)} ({dst.stat().st_size:,} bytes | {size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
