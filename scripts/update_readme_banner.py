#!/usr/bin/env python3
"""Update the active seasonal SVG banner in README.md on a weekly 4-season rotation.

Rotates cleanly in order: spring -> summer -> autumn -> winter every Monday
00:00 (UTC+7), using a fixed Monday anchor so year transitions never skip a season.
"""

from __future__ import annotations

import argparse
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"

SEASONS = ("spring", "summer", "autumn", "winter")
# Fixed Monday anchor mapped to index 3 ("winter") so week of 2026-12-21 starts on winter,
# then rotates cleanly every Monday: spring -> summer -> autumn -> winter -> ...
ANCHOR_MONDAY = date(2026, 12, 21)
ANCHOR_INDEX = 3  # winter
VN_TZ = timezone(timedelta(hours=7))

START_MARKER = "<!-- SEASON_BANNER_START -->"
END_MARKER = "<!-- SEASON_BANNER_END -->"


def compute_weekly_season(today: date | None = None) -> str:
    if today is None:
        today = datetime.now(VN_TZ).date()
    weeks_elapsed = (today - ANCHOR_MONDAY).days // 7
    return SEASONS[(ANCHOR_INDEX + weeks_elapsed) % len(SEASONS)]


def render_banner_block(season: str) -> str:
    dark_src = f"./assets/banners/{season}-dark.svg"
    light_src = f"./assets/banners/{season}-light.svg"
    alt_text = f"{season.capitalize()} seasonal banner"
    return (
        f"{START_MARKER}\n"
        f'<p align="center">\n'
        f"  <picture>\n"
        f'    <source media="(prefers-color-scheme: dark)" srcset="{dark_src}" />\n'
        f'    <source media="(prefers-color-scheme: light)" srcset="{light_src}" />\n'
        f'    <img alt="{alt_text}" src="{light_src}" width="100%" />\n'
        f"  </picture>\n"
        f"</p>\n"
        f"{END_MARKER}"
    )


def update_readme(season: str) -> bool:
    if season not in SEASONS:
        raise ValueError(f"Invalid season '{season}'. Expected one of {SEASONS}.")

    for mode in ("light", "dark"):
        banner_file = ROOT / "assets" / "banners" / f"{season}-{mode}.svg"
        if not banner_file.is_file():
            raise FileNotFoundError(f"Missing banner SVG: {banner_file}")

    original = README.read_text(encoding="utf-8")
    # Preserve existing newline style (CRLF vs LF)
    newline = "\r\n" if "\r\n" in original else "\n"
    block = render_banner_block(season).replace("\n", newline)

    pattern = re.compile(
        rf"{re.escape(START_MARKER)}.*?{re.escape(END_MARKER)}",
        re.DOTALL,
    )
    if not pattern.search(original):
        raise RuntimeError(f"Markers {START_MARKER} ... {END_MARKER} not found in {README}")

    updated = pattern.sub(block, original, count=1)
    if updated == original:
        print(f"README.md already set to '{season}' — no changes needed.")
        return False

    README.write_text(updated, encoding="utf-8", newline="")
    print(f"Updated README.md seasonal banner to '{season}'.")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Rotate the seasonal banner in README.md.")
    parser.add_argument(
        "--season",
        default="auto",
        choices=("auto", *SEASONS),
        help="Force a specific season or 'auto' for weekly rotation (default: auto).",
    )
    parser.add_argument(
        "--date",
        default=None,
        help="Optional ISO date (YYYY-MM-DD) for testing weekly schedule calculation.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the computed season without modifying README.md.",
    )
    args = parser.parse_args()

    if args.season == "auto":
        ref_date = date.fromisoformat(args.date) if args.date else None
        season = compute_weekly_season(ref_date)
    else:
        season = args.season

    if args.dry_run:
        print(f"[dry-run] active season = {season}")
        return

    update_readme(season)
    # Emit active season for GitHub Actions step output if GITHUB_OUTPUT is set
    import os

    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as f:
            f.write(f"season={season}\n")


if __name__ == "__main__":
    main()
