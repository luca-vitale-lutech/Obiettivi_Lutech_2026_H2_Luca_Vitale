"""Genera knowledge/compat.json dai dati pubblici di Can I email (MIT).

Uso:  python -m email_qa kb-update

La base di conoscenza e' versionata nel repository: questo comando serve solo ad
aggiornarla quando i client di posta cambiano comportamento.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

import requests
import yaml

RAW = "https://raw.githubusercontent.com/hteumeuleu/caniemail/main/_features/{slug}.md"
SITE = "https://www.caniemail.com/features/{slug}/"
OUT = Path(__file__).parent / "knowledge" / "compat.json"

# client del progetto -> lista di (famiglia, piattaforma) di Can I email.
# Con piu' piattaforme si prende il caso peggiore (y < a < n).
CLIENTS = {
    "gmail": {"label": "Gmail (web + app)", "map": [("gmail", "desktop-webmail"), ("gmail", "ios"), ("gmail", "android")]},
    "outlook_desktop": {"label": "Outlook desktop (Windows, motore Word)", "map": [("outlook", "windows")]},
    "outlook_web": {"label": "Outlook.com / web", "map": [("outlook", "outlook-com")]},
    "apple_mail": {"label": "Apple Mail (macOS + iOS)", "map": [("apple-mail", "macos"), ("apple-mail", "ios")]},
    "yahoo": {"label": "Yahoo Mail (web + app)", "map": [("yahoo", "desktop-webmail"), ("yahoo", "ios"), ("yahoo", "android")]},
}

FEATURES = """
css-max-width css-min-width css-max-height css-min-height css-width css-height css-border-radius css-box-shadow
css-text-shadow css-position css-float css-gap css-object-fit css-aspect-ratio css-opacity css-transform
css-transition css-animation css-filter css-backdrop-filter css-background-image css-background-size
css-background-position css-background-repeat css-z-index css-overflow css-word-break css-letter-spacing
css-line-height css-vertical-align css-white-space css-box-sizing css-clip-path css-mix-blend-mode
css-grid-template css-flex-direction css-flex-wrap css-justify-content css-align-items css-display-flex
css-display-grid css-display-none css-margin css-padding css-border css-text-transform css-text-decoration
css-variables css-unit-calc css-unit-rem css-unit-vw css-unit-vh css-function-clamp css-function-min
css-function-max css-rgba css-linear-gradient css-radial-gradient css-important css-at-media css-at-font-face
css-at-import css-at-keyframes css-at-supports css-at-media-prefers-color-scheme css-pseudo-class-hover
css-pseudo-class-nth-child css-pseudo-class-first-child css-selector-attribute css-selector-class
css-selector-id css-selector-universal css-selector-descendant css-selector-child css-selector-adjacent-sibling
css-inset css-left-right-top-bottom css-border-image css-modern-color css-nesting css-pseudo-element-before
css-pseudo-element-after css-pseudo-class-not css-pseudo-class-has
html-style html-svg html-video html-audio html-picture html-form html-input-text html-input-checkbox
html-input-radio html-button-submit html-select html-textarea html-dialog html-object html-link html-base
html-background html-srcset html-loading-attribute html-role html-image-maps html-target html-lang
html-anchor-links html-mailto-links html-aria-label html-popover html-meter html-progress html-marquee
html-hidden html-semantics html-meta-color-scheme
image-webp image-svg image-avif image-apng image-base64 image-gif image-png image-jpg
""".split()


def _level(token: str) -> str:
    token = str(token).strip().lower()
    if token.startswith("y"):
        return "y"
    if token.startswith("n"):
        return "n"
    if token.startswith("a"):
        return "a"
    return "u"


def _note(token: str, notes: dict) -> str:
    m = re.search(r"#(\d+)", str(token))
    return str(notes.get(m.group(1), "")).strip() if m and notes else ""


def _latest(platform_stats: dict, notes: dict):
    """Ultimo risultato disponibile (le chiavi sono in ordine cronologico)."""
    token = list(platform_stats.values())[-1]
    return _level(token), _note(token, notes)


def parse_feature(text: str) -> dict:
    match = re.match(r"\s*---\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", text, re.S)
    if not match:
        raise ValueError("front matter non trovato")
    return yaml.safe_load(match.group(1).replace("\t", "    "))


def build_support(meta: dict) -> dict:
    stats = meta.get("stats") or {}
    notes = meta.get("notes_by_num") or {}
    rank = {"y": 0, "u": 0, "a": 1, "n": 2}
    out = {}
    for cid, spec in CLIENTS.items():
        worst, worst_note = "u", ""
        seen = False
        for family, platform in spec["map"]:
            plat = (stats.get(family) or {}).get(platform)
            if not plat:
                continue
            level, note = _latest(plat, notes)
            if not seen or rank[level] > rank[worst]:
                worst, worst_note, seen = level, note, True
        out[cid] = {"v": worst if seen else "u", "note": worst_note}
    return out


def build(session: requests.Session | None = None) -> dict:
    session = session or requests.Session()
    features = {}
    for slug in FEATURES:
        resp = session.get(RAW.format(slug=slug), timeout=30)
        if resp.status_code != 200:
            print(f"  ! {slug}: HTTP {resp.status_code} (saltata)")
            continue
        meta = parse_feature(resp.text)
        features[slug] = {
            "title": meta.get("title", slug),
            "category": meta.get("category", ""),
            "url": SITE.format(slug=slug),
            "last_test": str(meta.get("last_test_date", "")),
            "support": build_support(meta),
        }
    return {
        "source": "Can I email - https://www.caniemail.com (licenza MIT, repo hteumeuleu/caniemail)",
        "generated": dt.date.today().isoformat(),
        "clients": {k: v["label"] for k, v in CLIENTS.items()},
        "features": features,
    }


def main() -> int:
    kb = build()
    OUT.write_text(json.dumps(kb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Scritto {OUT} ({len(kb['features'])} funzionalita')")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
