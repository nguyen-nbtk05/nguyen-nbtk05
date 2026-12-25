#!/usr/bin/env python3
"""Wrap the 8 seasonal banners in rounded-corner SVG containers with a
crisp 3px pixel-art speech bubble from the seagull, complete with an
RPG-style entrance animation (bubble pop-in, typewriter text reveal, 
bouncy pixel penguin finale, and gentle idle bobbing).

Keeps the original GIFs in assets/seasons/ untouched while converting each GIF
to bit-exact lossless Animated WebP (smaller size, 100% identical pixels &
frame timing) and embedding it as a base64 data URI inside
assets/banners/<season>-<mode>.svg so it renders reliably on GitHub README
(via Camo/<img>) with zero external font dependencies.
"""

from __future__ import annotations

import argparse
import base64
from concurrent.futures import ProcessPoolExecutor
import io
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "assets" / "seasons"
OUT_DIR = ROOT / "assets" / "banners"

SEASONS = ("spring", "summer", "autumn", "winter")
MODES = ("light", "dark")
WIDTH = 1200
HEIGHT = 336

# Exact native pixel-art unit of the 1200x336 banners (U = 3px)
U = 3

# Hand-crafted 8-row pixel bitmap glyphs (rows 0..6 = cap height, row 7 = descender for ',')
# Styled in the same crisp U=3px pixel-art grammar as the lakeside banner & seagull.
GLYPHS: dict[str, list[str]] = {
    "H": [
        "#...#",
        "#...#",
        "#...#",
        "#####",
        "#...#",
        "#...#",
        "#...#",
        ".....",
    ],
    "i": [
        ".#.",
        "...",
        "##.",
        ".#.",
        ".#.",
        ".#.",
        "###",
        "...",
    ],
    ",": [
        "..",
        "..",
        "..",
        "..",
        "..",
        ".#",
        ".#",
        "#.",
    ],
    " ": [
        "...",
        "...",
        "...",
        "...",
        "...",
        "...",
        "...",
        "...",
    ],
    "I": [
        "###",
        ".#.",
        ".#.",
        ".#.",
        ".#.",
        ".#.",
        "###",
        "...",
    ],
    "'": [
        ".#",
        ".#",
        "#.",
        "..",
        "..",
        "..",
        "..",
        "..",
    ],
    "m": [
        ".......",
        ".......",
        "###.##.",
        "#..#..#",
        "#..#..#",
        "#..#..#",
        "#..#..#",
        ".......",
    ],
    "N": [
        "#...#",
        "##..#",
        "##..#",
        "#.#.#",
        "#..##",
        "#..##",
        "#...#",
        ".....",
    ],
    "o": [
        ".....",
        ".....",
        ".###.",
        "#...#",
        "#...#",
        "#...#",
        ".###.",
        ".....",
    ],
    "r": [
        "....",
        "....",
        "#.##",
        "##..",
        "#...",
        "#...",
        "#...",
        "....",
    ],
    "a": [
        ".....",
        ".....",
        ".###.",
        "....#",
        ".####",
        "#...#",
        ".####",
        ".....",
    ],
}

# Hand-crafted 9x8 pixel-art penguin sprite (🐧) at U=3px (27x24 px)
# Legend: '.' transparent, 'K' plumage, 'W' white face/belly, 'E' eyes, 'O' orange beak & feet
PENGUIN_SPRITE: list[str] = [
    "..KKKKK..",
    ".KWWKWWK.",
    ".KWEWEWK.",
    ".KWWOWWK.",
    "KKWWWWWKK",
    ".KWWWWWK.",
    "..KWWWK..",
    "..OO.OO..",
]

# Theme-harmonized bubble palettes (light = warm crisp cream; dark = cozy twilight slate)
BUBBLE_PALETTES: dict[tuple[str, str], dict[str, str]] = {
    ("spring", "light"): {
        "fill": "#FFFDF7",
        "fill_opacity": "0.95",
        "highlight": "#FFFFFF",
        "shade": "#EAE3D2",
        "border": "#2A334C",
        "text": "#26304A",
        "shadow": "#1F2A44",
        "shadow_opacity": "0.18",
        "pg_k": "#232C44",
        "pg_w": "#FFFFFF",
        "pg_e": "#121828",
        "pg_o": "#F48A22",
    },
    ("summer", "light"): {
        "fill": "#FFFDF7",
        "fill_opacity": "0.95",
        "highlight": "#FFFFFF",
        "shade": "#EAE3D2",
        "border": "#2A334C",
        "text": "#26304A",
        "shadow": "#1F2A44",
        "shadow_opacity": "0.18",
        "pg_k": "#232C44",
        "pg_w": "#FFFFFF",
        "pg_e": "#121828",
        "pg_o": "#F48A22",
    },
    ("autumn", "light"): {
        "fill": "#FFFBF2",
        "fill_opacity": "0.95",
        "highlight": "#FFFFFF",
        "shade": "#EFE0CA",
        "border": "#4A2918",
        "text": "#432415",
        "shadow": "#3A1F12",
        "shadow_opacity": "0.20",
        "pg_k": "#2C2B3D",
        "pg_w": "#FFFFFF",
        "pg_e": "#171624",
        "pg_o": "#EE7F1B",
    },
    ("winter", "light"): {
        "fill": "#FCFDFF",
        "fill_opacity": "0.94",
        "highlight": "#FFFFFF",
        "shade": "#DCE4F2",
        "border": "#2E3858",
        "text": "#293352",
        "shadow": "#1F2845",
        "shadow_opacity": "0.20",
        "pg_k": "#242D48",
        "pg_w": "#FFFFFF",
        "pg_e": "#121728",
        "pg_o": "#F48A22",
    },
    ("spring", "dark"): {
        "fill": "#16203A",
        "fill_opacity": "0.90",
        "highlight": "#223056",
        "shade": "#10172B",
        "border": "#DFE6F6",
        "text": "#FFF8E4",
        "shadow": "#070B17",
        "shadow_opacity": "0.52",
        "pg_k": "#435684",
        "pg_w": "#FFFDF5",
        "pg_e": "#11182C",
        "pg_o": "#FFA43B",
    },
    ("summer", "dark"): {
        "fill": "#16203A",
        "fill_opacity": "0.90",
        "highlight": "#223056",
        "shade": "#10172B",
        "border": "#DFE6F6",
        "text": "#FFF8E4",
        "shadow": "#070B17",
        "shadow_opacity": "0.52",
        "pg_k": "#435684",
        "pg_w": "#FFFDF5",
        "pg_e": "#11182C",
        "pg_o": "#FFA43B",
    },
    ("autumn", "dark"): {
        "fill": "#192038",
        "fill_opacity": "0.90",
        "highlight": "#263052",
        "shade": "#111629",
        "border": "#EBDDC6",
        "text": "#FFF6DE",
        "shadow": "#080B16",
        "shadow_opacity": "0.55",
        "pg_k": "#485880",
        "pg_w": "#FFFBF0",
        "pg_e": "#121728",
        "pg_o": "#FF9E38",
    },
    ("winter", "dark"): {
        "fill": "#16203B",
        "fill_opacity": "0.90",
        "highlight": "#233258",
        "shade": "#0F172C",
        "border": "#E2E9FA",
        "text": "#FFF9E8",
        "shadow": "#070B18",
        "shadow_opacity": "0.55",
        "pg_k": "#445888",
        "pg_w": "#FFFFFF",
        "pg_e": "#11182C",
        "pg_o": "#FFA43B",
    },
}


def layout_pixel_text(text: str) -> tuple[list[dict[str, object]], int, int]:
    """Convert text (including pixel 🐧) into per-character pixel run groups for RPG typewriter reveal."""
    cursor_x = 0
    items: list[dict[str, object]] = []
    delay = 0.62  # Begins right as the speech bubble finishes popping open (0.20s..0.65s)

    for idx, ch in enumerate(text):
        if ch == " ":
            cursor_x += len(GLYPHS[" "][0])
            delay += 0.08  # Natural word-space pause
            continue

        is_penguin = ch == "🐧"
        sprite = PENGUIN_SPRITE if is_penguin else GLYPHS[ch]
        gw = len(sprite[0])
        rows_by_key: list[dict[str, list[int]]] = [{} for _ in range(8)]
        for r in range(8):
            for c, px in enumerate(sprite[r]):
                if is_penguin:
                    if px != ".":
                        rows_by_key[r].setdefault(f"pg_{px.lower()}", []).append(cursor_x + c)
                elif px == "#":
                    rows_by_key[r].setdefault("text", []).append(cursor_x + c)

        runs: list[tuple[int, int, int, str]] = []
        for r, col_map in enumerate(rows_by_key):
            for key, cols in col_map.items():
                cols.sort()
                start = prev = cols[0]
                for c in cols[1:]:
                    if c == prev + 1:
                        prev = c
                    else:
                        runs.append((start, r, prev - start + 1, key))
                        start = prev = c
                runs.append((start, r, prev - start + 1, key))

        if is_penguin:
            delay += 0.06  # Extra beat before the penguin punchline hops in!
        items.append(
            {
                "ch": ch,
                "is_penguin": is_penguin,
                "ux0": cursor_x,
                "uw": gw,
                "uh": 8,
                "runs": runs,
                "delay": round(delay, 3),
            }
        )

        delay += 0.18 if is_penguin else (0.13 if ch in ",.!?" else 0.065)
        cursor_x += gw
        if idx < len(text) - 1 and text[idx + 1] != " ":
            cursor_x += 1  # 1u inter-letter kerning

    return items, cursor_x, 8


def build_speech_bubble_svg(text: str, season: str, mode: str) -> tuple[str, list[str]]:
    """Build crisp U=3px pixel-art speech bubble anchored above the seagull's beak,
    returning (svg_markup, extra_css_rules) for pop-in, typewriter, and penguin bounce."""
    pal = BUBBLE_PALETTES[(season, mode)]
    items, text_w_u, text_h_u = layout_pixel_text(text)

    # Bubble geometry in U-grid units (1u = 3px):
    pad_x_u = 6
    pad_top_u = 4
    pad_bot_u = 4
    inner_w_u = text_w_u + 2 * pad_x_u  # 66 + 12 = 78u (234px) for "Hi, I'm Nora 🐧"
    inner_h_u = text_h_u + pad_top_u + pad_bot_u  # 8 + 8 = 16u (48px)
    # Total outer box including 1u border: (inner_w_u + 2) x (inner_h_u + 2) = 80u x 18u (240x54 px)
    box_w_u = inner_w_u + 2
    box_h_u = inner_h_u + 2

    # Anchor bubble cleanly in the open sky above & slightly right of the seagull:
    # Seagull head: x=128..141, orange beak: x=141..147, y=202..208.
    # Place bubble at x=132..372 (44u..124u), y=114..168 (38u..56u),
    # with stepped tail dropping from x=162..174 (54u..58u) down-left to tip at (156..162, 177),
    # projecting directly into the seagull's beak at (144, 204)!
    bx_u = 44  # x = 132px
    by_u = 38  # y = 114px
    tail_x_u = 54  # x = 162px (diagonal tail points straight to seagull's beak at ~144,204)

    ty = by_u + box_h_u - 1
    # Exact pixel anchor at the stepped tail tip (bulletproof across Chrome/Firefox/Safari without transform-origin)
    anchor_x = tail_x_u * U - 3  # 159px (center of tip 156..162)
    anchor_y = (ty + 4) * U      # 177px (bottom edge of tail tip)

    def rect_u(
        ux: int,
        uy: int,
        uw: int,
        uh: int,
        fill: str,
        opacity: str | None = None,
        indent: str = "          ",
    ) -> str:
        op = f' fill-opacity="{opacity}"' if opacity is not None else ""
        return f'{indent}<rect x="{ux * U}" y="{uy * U}" width="{uw * U}" height="{uh * U}" fill="{fill}"{op} />'

    lines: list[str] = []
    css_rules: list[str] = []

    lines.append('    <g id="overlay-text" shape-rendering="crispEdges">')
    lines.append(f'      <g transform="translate({anchor_x}, {anchor_y})">')
    lines.append('        <g class="bubble-enter">')
    lines.append(f'          <g transform="translate({-anchor_x}, {-anchor_y})">')
    lines.append('            <g class="bubble-bob">')

    ind = "              "
    # 1. Hard pixel drop-shadow offset (+1u, +1u) beneath main bubble & stepped tail
    sh = pal["shadow"]
    sh_op = pal["shadow_opacity"]
    lines.append(rect_u(bx_u + 2, by_u + 1, box_w_u - 2, box_h_u, sh, sh_op, ind))
    lines.append(rect_u(bx_u + 1, by_u + 2, box_w_u, box_h_u - 2, sh, sh_op, ind))
    # Tail shadow
    lines.append(rect_u(tail_x_u + 1, by_u + box_h_u + 1, 4, 1, sh, sh_op, ind))
    lines.append(rect_u(tail_x_u + 1, by_u + box_h_u + 2, 3, 1, sh, sh_op, ind))
    lines.append(rect_u(tail_x_u + 1, by_u + box_h_u + 3, 2, 1, sh, sh_op, ind))
    lines.append(rect_u(tail_x_u,     by_u + box_h_u + 4, 2, 1, sh, sh_op, ind))

    # 2. Bubble body fill (1-step pixel-art notched corners)
    fl = pal["fill"]
    fl_op = pal["fill_opacity"]
    lines.append(rect_u(bx_u + 1, by_u + 1, box_w_u - 2, box_h_u - 2, fl, fl_op, ind))
    # Inner subtle top highlight & bottom depth band (classic pixel RPG bubble polish!)
    lines.append(rect_u(bx_u + 2, by_u + 1, box_w_u - 4, 1, pal["highlight"], fl_op, ind))
    lines.append(rect_u(bx_u + 2, by_u + box_h_u - 2, box_w_u - 4, 1, pal["shade"], fl_op, ind))

    # 3. Bubble 1u pixel border (notched corners: skip the 4 outer corner squares)
    bd = pal["border"]
    # Top edge
    lines.append(rect_u(bx_u + 2, by_u, box_w_u - 4, 1, bd, indent=ind))
    # Bottom edge (split cleanly around tail opening at tail_x_u..tail_x_u+4)
    lines.append(rect_u(bx_u + 2, by_u + box_h_u - 1, tail_x_u - (bx_u + 2), 1, bd, indent=ind))
    lines.append(rect_u(tail_x_u + 4, by_u + box_h_u - 1, (bx_u + box_w_u - 2) - (tail_x_u + 4), 1, bd, indent=ind))
    # Left & right edges
    lines.append(rect_u(bx_u, by_u + 2, 1, box_h_u - 4, bd, indent=ind))
    lines.append(rect_u(bx_u + box_w_u - 1, by_u + 2, 1, box_h_u - 4, bd, indent=ind))
    # 4 notched inner corner pixels
    lines.append(rect_u(bx_u + 1, by_u + 1, 1, 1, bd, indent=ind))
    lines.append(rect_u(bx_u + box_w_u - 2, by_u + 1, 1, 1, bd, indent=ind))
    lines.append(rect_u(bx_u + 1, by_u + box_h_u - 2, 1, 1, bd, indent=ind))
    lines.append(rect_u(bx_u + box_w_u - 2, by_u + box_h_u - 2, 1, 1, bd, indent=ind))

    # 4. Cute stepped pixel-art tail pointing down-left toward seagull beak (~144, 204)!
    # Tail opening at y = by_u + box_h_u - 1 (x = tail_x_u .. tail_x_u + 3)
    lines.append(rect_u(tail_x_u,     ty,     4, 1, fl, fl_op, ind))
    lines.append(rect_u(tail_x_u,     ty + 1, 3, 1, fl, fl_op, ind))
    lines.append(rect_u(tail_x_u,     ty + 2, 2, 1, fl, fl_op, ind))
    lines.append(rect_u(tail_x_u - 1, ty + 3, 2, 1, fl, fl_op, ind))
    # Tail outline pixels (left steep edge + right diagonal stepped edge + tip)
    lines.append(rect_u(tail_x_u - 1, ty + 1, 1, 2, bd, indent=ind))
    lines.append(rect_u(tail_x_u - 2, ty + 3, 1, 1, bd, indent=ind))
    lines.append(rect_u(tail_x_u - 1, ty + 4, 2, 1, bd, indent=ind))
    lines.append(rect_u(tail_x_u + 3, ty + 1, 1, 1, bd, indent=ind))
    lines.append(rect_u(tail_x_u + 2, ty + 2, 1, 1, bd, indent=ind))
    lines.append(rect_u(tail_x_u + 1, ty + 3, 1, 1, bd, indent=ind))

    # 5. Crisp pixel-art text & penguin runs with RPG typewriter + penguin bounce choreography
    tx0 = bx_u + 1 + pad_x_u
    ty0 = by_u + 1 + pad_top_u
    for i, item in enumerate(items):
        cls = f"c{i}"
        delay_s = item["delay"]
        runs = item["runs"]
        if item["is_penguin"]:
            # Anchor penguin bounce at integer pixel coordinates near its feet so it hops cleanly with zero subpixel drift
            pg_cx = (tx0 + int(item["ux0"])) * U + (int(item["uw"]) * U) // 2
            pg_foot_y = (ty0 + int(item["uh"]) - 1) * U
            css_rules.append(f"    .{cls} {{ animation: pg-pop 0.48s cubic-bezier(0.22, 1, 0.36, 1) {delay_s}s both; }}")
            lines.append(f'{ind}<g transform="translate({pg_cx}, {pg_foot_y})">')
            lines.append(f'{ind}  <g class="pg {cls}">')
            lines.append(f'{ind}    <g transform="translate({-pg_cx}, {-pg_foot_y})">')
            for rx, ry, rw, color_key in runs:
                lines.append(rect_u(tx0 + rx, ty0 + ry, rw, 1, pal[color_key], indent=ind + "      "))
            lines.append(f"{ind}    </g>")
            lines.append(f"{ind}  </g>")
            lines.append(f"{ind}</g>")
        else:
            css_rules.append(f"    .{cls} {{ animation: ch-type 0.08s ease-out {delay_s}s both; }}")
            lines.append(f'{ind}<g class="ch {cls}">')
            for rx, ry, rw, color_key in runs:
                lines.append(rect_u(tx0 + rx, ty0 + ry, rw, 1, pal[color_key], indent=ind + "  "))
            lines.append(f"{ind}</g>")

    lines.append("            </g>")
    lines.append("          </g>")
    lines.append("        </g>")
    lines.append("      </g>")
    lines.append("    </g>")
    return "\n".join(lines), css_rules


def gif_to_lossless_webp(gif_path: Path, method: int = 3, quality: int = 75) -> bytes:
    """Convert an animated GIF into a bit-exact lossless Animated WebP.

    Uses VP8L lossless encoding + minimize_size inter-frame delta optimization
    so every frame and pixel matches the original GIF identically while reducing
    file size by ~25-35%.
    """
    from PIL import Image, ImageSequence

    with Image.open(gif_path) as im:
        frames: list[Image.Image] = []
        durations: list[int] = []
        loop = int(im.info.get("loop", 0))
        for frame in ImageSequence.Iterator(im):
            frames.append(frame.convert("RGBA"))
            durations.append(int(frame.info.get("duration", 30)) or 30)

    buf = io.BytesIO()
    frames[0].save(
        buf,
        format="WEBP",
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=loop,
        lossless=True,
        quality=quality,
        method=method,
        minimize_size=True,
    )
    return buf.getvalue()


def build_svg(
    image_bytes: bytes,
    season: str,
    mode: str,
    radius: int = 14,
    greeting: str = "Hi, I'm Nora 🐧",
    mime_type: str = "image/webp",
) -> str:
    b64 = base64.b64encode(image_bytes).decode("ascii")
    border_stroke = "#000000" if mode == "light" else "#ffffff"
    border_opacity = "0.08" if mode == "light" else "0.12"
    inner_r = max(0.0, radius - 0.5)
    label = f"{greeting} — {season.capitalize()} lakeside pixel-art banner ({mode} mode)"

    if greeting:
        overlay_block, char_css = build_speech_bubble_svg(greeting, season, mode)
        char_css_str = "\n".join(char_css)
        style_block = (
            "  <style>\n"
            "    @keyframes bubble-pop {\n"
            "      0%   { opacity: 0; transform: translateY(9px) scale(0.15); }\n"
            "      65%  { opacity: 1; transform: translateY(-2px) scale(1.06); }\n"
            "      85%  { opacity: 1; transform: translateY(1px) scale(0.98); }\n"
            "      100% { opacity: 1; transform: translateY(0px) scale(1); }\n"
            "    }\n"
            "    @keyframes bubble-bob {\n"
            "      0%, 100% { transform: translateY(0px); }\n"
            "      50%      { transform: translateY(-3px); }\n"
            "    }\n"
            "    @keyframes ch-type {\n"
            "      0%   { opacity: 0; transform: translateY(3px); }\n"
            "      100% { opacity: 1; transform: translateY(0px); }\n"
            "    }\n"
            "    @keyframes pg-pop {\n"
            "      0%   { opacity: 0; transform: translateY(6px) scale(0); }\n"
            "      55%  { opacity: 1; transform: translateY(-5px) scale(1.24); }\n"
            "      78%  { opacity: 1; transform: translateY(1px) scale(0.92); }\n"
            "      100% { opacity: 1; transform: translateY(0px) scale(1); }\n"
            "    }\n"
            "    .bubble-enter {\n"
            "      animation: bubble-pop 0.45s cubic-bezier(0.22, 1, 0.36, 1) 0.20s both;\n"
            "    }\n"
            "    .bubble-bob {\n"
            "      animation: bubble-bob 3.6s ease-in-out 0.70s infinite;\n"
            "    }\n"
            f"{char_css_str}\n"
            "    @media (prefers-reduced-motion: reduce) {\n"
            "      .bubble-enter, .bubble-bob, .ch, .pg {\n"
            "        animation: none !important;\n"
            "        opacity: 1 !important;\n"
            "        transform: none !important;\n"
            "      }\n"
            "    }\n"
            "  </style>\n"
        )
    else:
        overlay_block = '    <g id="overlay-text"></g>'
        style_block = ""

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg"\n'
        f'     xmlns:xlink="http://www.w3.org/1999/xlink"\n'
        f'     viewBox="0 0 {WIDTH} {HEIGHT}"\n'
        f'     width="{WIDTH}"\n'
        f'     height="{HEIGHT}"\n'
        f'     role="img"\n'
        f'     aria-label="{label}">\n'
        f"{style_block}"
        f"  <defs>\n"
        f'    <clipPath id="banner-clip">\n'
        f'      <rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" rx="{radius}" ry="{radius}" />\n'
        f"    </clipPath>\n"
        f"  </defs>\n"
        f'  <g clip-path="url(#banner-clip)">\n'
        f'    <image x="0" y="0" width="{WIDTH}" height="{HEIGHT}"\n'
        f'           preserveAspectRatio="xMidYMid slice"\n'
        f'           xlink:href="data:{mime_type};base64,{b64}" />\n'
        f"{overlay_block}\n"
        f"  </g>\n"
        f'  <rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{HEIGHT - 1}"\n'
        f'        rx="{inner_r}" ry="{inner_r}"\n'
        f'        fill="none" stroke="{border_stroke}" stroke-opacity="{border_opacity}" stroke-width="1" />\n'
        f"</svg>\n"
    )


def _build_one(task: tuple[str, str, int, str, str, int]) -> tuple[str, int, int]:
    season, mode, radius, greeting, fmt, method = task
    src = SRC_DIR / f"{season}-{mode}.gif"
    dst = OUT_DIR / f"{season}-{mode}.svg"
    if not src.is_file():
        raise FileNotFoundError(f"Missing source GIF: {src}")
    old_size = dst.stat().st_size if dst.is_file() else 0
    if fmt == "webp":
        img_bytes = gif_to_lossless_webp(src, method=method)
        mime_type = "image/webp"
    else:
        img_bytes = src.read_bytes()
        mime_type = "image/gif"
    svg_text = build_svg(img_bytes, season, mode, radius=radius, greeting=greeting, mime_type=mime_type)
    dst.write_text(svg_text, encoding="utf-8", newline="\n")
    return str(dst.relative_to(ROOT)), old_size, dst.stat().st_size


def main() -> None:
    parser = argparse.ArgumentParser(description="Build rounded-corner SVG wrappers with pixel-art greeting bubble.")
    parser.add_argument("--radius", type=int, default=14, help="Corner radius in viewBox px (default: 14)")
    parser.add_argument("--text", type=str, default="Hi, I'm Nora 🐧", help="Pixel-art speech bubble text (empty to disable)")
    parser.add_argument("--format", choices=("webp", "gif"), default="webp", help="Embedded animated image format (default: webp)")
    parser.add_argument("--method", type=int, default=3, help="WebP lossless compression effort 0..6 (default: 3)")
    parser.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 1), help="Parallel worker processes (default: up to 4)")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tasks = [(season, mode, args.radius, args.text, args.format, args.method) for season in SEASONS for mode in MODES]

    total_old = 0
    total_new = 0
    if args.workers > 1 and len(tasks) > 1:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            results = list(pool.map(_build_one, tasks))
    else:
        results = [_build_one(t) for t in tasks]

    for rel, old_sz, new_sz in results:
        total_old += old_sz
        total_new += new_sz
        diff = f" ({(1 - new_sz / old_sz) * 100:+.1f}%)" if old_sz else ""
        print(f"Built {rel} ({new_sz:,} bytes | {new_sz / (1024 * 1024):.2f} MB){diff}", flush=True)

    if total_old:
        print(
            f"Total: {total_old / (1024 * 1024):.2f} MB -> {total_new / (1024 * 1024):.2f} MB "
            f"({(1 - total_new / total_old) * 100:+.1f}%)",
            flush=True,
        )


if __name__ == "__main__":
    main()
