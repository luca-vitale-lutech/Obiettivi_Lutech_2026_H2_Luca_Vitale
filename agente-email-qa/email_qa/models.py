"""Modelli dati condivisi."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict

SEVERITIES = ("alta", "media", "bassa")
SEV_RANK = {"alta": 3, "media": 2, "bassa": 1, None: 0}


@dataclass
class Finding:
    rule: str                      # identificativo regola (es. css-position, Q-ALT)
    severity: str                  # alta | media | bassa
    title: str
    detail: str
    fix: str = ""
    kind: str = "compat"           # compat | qualita | marketing-cloud | link | seed
    clients: dict = field(default_factory=dict)      # client -> supporto (y/a/n) per le regole di compatibilita'
    client_severity: dict = field(default_factory=dict)  # client -> severita' sul singolo client
    count: int = 1
    snippet: str = ""
    source: str = ""               # URL di riferimento
    id: str = ""                   # assegnato dopo l'ordinamento (F-001...)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class SeedResult:
    mailbox: str
    provider: str
    found: bool
    folder: str = ""               # inbox | spam
    subject: str = ""
    received_at: str = ""
    size_bytes: int = 0
    spf: str = ""
    dkim: str = ""
    dmarc: str = ""
    note: str = ""

    def to_dict(self) -> dict:
        return asdict(self)
