"""Configurazione: valori predefiniti + config.yaml + variabili d'ambiente (${NOME})."""
from __future__ import annotations

import copy
import os
import re
from pathlib import Path

import yaml

DEFAULTS = {
    "clients": ["gmail", "outlook_desktop", "outlook_web", "apple_mail", "yahoo"],
    "output_dir": "output",
    "metrics_dir": "metrics",
    "subscriber": "",                    # es. ../materiali-esercizi/contatti_esercizio.csv:C001
    "stub_images": False,                # True = sostituisce le immagini con segnaposto (test offline)
    "browser": {"channel": "chrome", "executable_path": ""},
    "llm": {
        "enabled": True,
        "base_url": "http://localhost:11434/v1",   # Ollama locale; qualsiasi endpoint compatibile OpenAI
        "model": "qwen2.5:7b",
        "api_key": "ollama",
        "vision": False,
        "timeout": 180,
        "max_steps": 14,
    },
    "marketing_cloud": {"subdomain": "", "client_id": "", "client_secret": "", "account_id": "",
                        "definition_key": ""},
    "microsoft365": {
        "tenant_id": "", "client_id": "", "client_secret": "",
        "sharepoint": {"hostname": "", "site_path": "", "folder": "Report-QA-Email"},
        "notify_mail": {"sender": "", "to": []},
    },
    "seed": {
        "recipients": [],               # [{name, email}] destinatari dell'invio di test da Marketing Cloud
        "subject_contains": "",
        "wait_seconds": 300,
        "poll_seconds": 15,
        "mailboxes": [],                # [{name, kind: graph|imap, ...}]
    },
    "metrics": {"operator_overhead_minutes": 2.0},
}

_VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


def _expand(value):
    if isinstance(value, str):
        return _VAR.sub(lambda m: os.environ.get(m.group(1), ""), value)
    if isinstance(value, list):
        return [_expand(v) for v in value]
    if isinstance(value, dict):
        return {k: _expand(v) for k, v in value.items()}
    return value


def _merge(base: dict, extra: dict) -> dict:
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        else:
            base[k] = v
    return base


def load_config(path: str | None = None) -> dict:
    cfg = copy.deepcopy(DEFAULTS)
    candidate = Path(path) if path else Path("config.yaml")
    if candidate.exists():
        _merge(cfg, yaml.safe_load(candidate.read_text(encoding="utf-8")) or {})
    elif path:
        raise FileNotFoundError(f"File di configurazione non trovato: {path}")
    return _expand(cfg)


def is_set(*values) -> bool:
    return all(isinstance(v, str) and v.strip() for v in values)
