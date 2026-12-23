"""Caricamento della base di conoscenza di compatibilita' (Can I email)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

KB_PATH = Path(__file__).parent / "knowledge" / "compat.json"


@lru_cache(maxsize=1)
def load_kb(path: str | None = None) -> dict:
    return json.loads(Path(path or KB_PATH).read_text(encoding="utf-8"))


def support(kb: dict, slug: str, client: str) -> str:
    """Ritorna 'y', 'a' (parziale), 'n' oppure 'u' (sconosciuto)."""
    feat = kb["features"].get(slug)
    if not feat:
        return "u"
    return feat["support"].get(client, {}).get("v", "u")


def note(kb: dict, slug: str, client: str) -> str:
    feat = kb["features"].get(slug)
    return feat["support"].get(client, {}).get("note", "") if feat else ""
