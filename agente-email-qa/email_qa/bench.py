"""Verifica di accuratezza su un insieme di email con difetti noti (golden set).

Ogni file NOME.html ha un NOME.expected.json con l'elenco ESATTO delle regole che devono scattare.
Un caso e' corretto solo se l'insieme delle regole rilevate coincide con quello atteso:
nessun difetto mancato (falso negativo) e nessun difetto inventato (falso positivo).
"""
from __future__ import annotations

import json
from pathlib import Path

from .analyzer import ALL_CLIENTS, analyze


def run_bench(directory: str | Path, clients: list | None = None) -> dict:
    directory = Path(directory)
    cases = []
    tp = fp = fn = 0
    for html_path in sorted(directory.glob("*.html")):
        exp_path = html_path.with_suffix(".expected.json")
        if not exp_path.exists():
            continue
        expected = set(json.loads(exp_path.read_text(encoding="utf-8"))["regole_attese"])
        found = {f.rule for f in analyze(html_path.read_text(encoding="utf-8"), clients or ALL_CLIENTS)}
        missing, extra = sorted(expected - found), sorted(found - expected)
        tp += len(expected & found)
        fp += len(extra)
        fn += len(missing)
        cases.append({"file": html_path.name, "ok": not missing and not extra, "attese": len(expected),
                      "mancanti": missing, "inattese": extra})
    ok = sum(1 for c in cases if c["ok"])
    return {
        "casi": len(cases), "casi_corretti": ok,
        "accuratezza_pct": 100.0 * ok / len(cases) if cases else 0.0,
        "precisione_pct": 100.0 * tp / (tp + fp) if tp + fp else 100.0,
        "richiamo_pct": 100.0 * tp / (tp + fn) if tp + fn else 100.0,
        "dettaglio": cases,
    }


def format_bench(res: dict) -> str:
    lines = ["Verifica di accuratezza (golden set)", "=" * 36]
    for c in res["dettaglio"]:
        status = "OK" if c["ok"] else "KO"
        extra = ""
        if c["mancanti"]:
            extra += f"  MANCANTI: {', '.join(c['mancanti'])}"
        if c["inattese"]:
            extra += f"  INATTESI: {', '.join(c['inattese'])}"
        lines.append(f"[{status}] {c['file']} ({c['attese']} regole attese){extra}")
    lines.append("")
    lines.append(f"Casi corretti: {res['casi_corretti']}/{res['casi']}  ·  accuratezza {res['accuratezza_pct']:.0f}%  ·  "
                 f"precisione {res['precisione_pct']:.0f}%  ·  richiamo {res['richiamo_pct']:.0f}%")
    return "\n".join(lines)
