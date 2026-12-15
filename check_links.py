#!/usr/bin/env python3
"""Verify every internal link in the generated site resolves to a real file."""

import re
import sys
from pathlib import Path

SITE_DIR = Path("_site")
BASE_URL = "/infektionsschutzkompendium"


def target_for(href):
    rel = href[len(BASE_URL):].lstrip("/")
    if rel == "":
        return SITE_DIR / "index.html"
    if rel.endswith("/"):
        return SITE_DIR / rel / "index.html"
    return SITE_DIR / rel


def main():
    missing = []
    checked = 0

    for html_file in SITE_DIR.rglob("*.html"):
        text = html_file.read_text(encoding="utf-8")
        for href in re.findall(r'(?:href|src)="([^"]+)"', text):
            if not href.startswith(BASE_URL):
                continue
            checked += 1
            if not target_for(href).exists():
                missing.append((html_file, href))

    print(f"Checked {checked} internal links across {SITE_DIR}/")

    if missing:
        for html_file, href in missing:
            print(f"BROKEN LINK: {html_file} -> {href}")
        sys.exit(1)

    print("All internal links resolve")


if __name__ == "__main__":
    main()
