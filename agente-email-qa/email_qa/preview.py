"""Prepara l'HTML grezzo di Marketing Cloud per l'anteprima locale.

L'AMPscript NON viene eseguito: i blocchi %%[ ... ]%% sono rimossi e le espressioni
%%=...=%% sostituite con un segnaposto. Le stringhe di personalizzazione (%%FirstName%%,
%%view_email_url%% ...) sono valorizzate con i dati del contatto di prova.
Per vedere il messaggio realmente personalizzato si usa l'invio di test (modulo seed).
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

from .ampscript import BLOCK_RE, INLINE_RE

DEFAULTS = {
    "view_email_url": "#", "unsub_center_url": "#", "profile_center_url": "#",
    "subscription_center_url": "#", "unsub_url": "#", "Member_Busname": "Aurora Outdoor S.r.l.",
    "Member_Addr": "Via Esempio 1", "Member_City": "Milano", "Member_State": "MI",
    "Member_PostalCode": "20100", "Member_Country": "Italia",
}

STRING_RE = re.compile(r"%%([A-Za-z_][\w. -]*?)%%")


def split_subscriber_spec(spec: str) -> tuple:
    """'percorso.csv[:ContactKey]' -> (percorso, chiave). Gestisce anche C:\\dati\\x.csv[:C001]."""
    drive = re.match(r"^[A-Za-z]:[\\/]", spec)
    head, tail = (spec[:2], spec[2:]) if drive else ("", spec)
    if ":" in tail:
        body, _, key = tail.rpartition(":")
        return head + body, key
    return spec, ""


def load_subscriber(spec: str | None) -> dict:
    """spec = 'percorso.csv' (prima riga) oppure 'percorso.csv:C001' (ContactKey)."""
    if not spec:
        return {}
    path, key = split_subscriber_spec(spec)
    with open(Path(path), encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            if not key or row.get("ContactKey") == key:
                return {k.strip(): (v or "").strip() for k, v in row.items() if k}
    return {}


def prepare_preview(html: str, subscriber: dict | None = None) -> str:
    values = {k.lower(): v for k, v in DEFAULTS.items()}
    if subscriber:
        values.update({k.lower(): v for k, v in subscriber.items()})
        if subscriber.get("EmailAddress"):
            values["emailaddr"] = subscriber["EmailAddress"]
        if subscriber.get("ContactKey"):
            values["_subscriberkey"] = subscriber["ContactKey"]
    html = BLOCK_RE.sub("", html)
    html = INLINE_RE.sub("[valore]", html)

    def repl(match):
        name = match.group(1).strip()
        return values.get(name.lower(), f"[{name}]")

    return STRING_RE.sub(repl, html)
