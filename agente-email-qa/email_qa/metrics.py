"""Misura dei tempi: registro delle esecuzioni e confronto con la baseline manuale."""
from __future__ import annotations

import csv
import statistics
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

RUN_FIELDS = ["timestamp", "email", "modalita", "invio_reale", "secondi_totali", "secondi_analisi",
              "secondi_rendering", "secondi_link", "secondi_seed", "secondi_ai", "secondi_report",
              "alta", "media", "bassa"]
BASELINE_FIELDS = ["data", "operatore", "email", "minuti", "note"]


class PhaseTimer:
    def __init__(self):
        self.phases: dict = {}
        self._start = time.perf_counter()

    @contextmanager
    def phase(self, name: str):
        t0 = time.perf_counter()
        try:
            yield
        finally:
            self.phases[name] = self.phases.get(name, 0.0) + time.perf_counter() - t0

    @property
    def total(self) -> float:
        return time.perf_counter() - self._start


def log_run(metrics_dir, email: str, mode: str, seed: bool, timer: PhaseTimer, counts: dict) -> Path:
    path = Path(metrics_dir) / "runs.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    row = {
        "timestamp": datetime.now().isoformat(timespec="seconds"), "email": email, "modalita": mode,
        "invio_reale": "SI" if seed else "NO", "secondi_totali": f"{timer.total:.1f}",
        "secondi_analisi": f"{timer.phases.get('analisi', 0):.1f}",
        "secondi_rendering": f"{timer.phases.get('rendering', 0):.1f}",
        "secondi_link": f"{timer.phases.get('link', 0):.1f}",
        "secondi_seed": f"{timer.phases.get('seed', 0):.1f}",
        "secondi_ai": f"{timer.phases.get('ai', 0):.1f}",
        "secondi_report": f"{timer.phases.get('report', 0):.1f}",
        "alta": counts.get("alta", 0), "media": counts.get("media", 0), "bassa": counts.get("bassa", 0),
    }
    with path.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=RUN_FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)
    return path


def _read(path: Path) -> list:
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def compare(metrics_dir, overhead_minutes: float = 2.0, baseline_override: float | None = None) -> dict:
    """Confronta tempo operatore manuale (baseline) e automatico.

    Tempo automatico = secondi di lavoro della macchina (senza l'attesa dell'invio reale, che e' non
    presidiata) + un overhead fisso per lanciare il comando e leggere il report.
    """
    mdir = Path(metrics_dir)
    runs = _read(mdir / "runs.csv")
    base_rows = _read(mdir / "baseline_manuale.csv")
    base = [float(r["minuti"].replace(",", ".")) for r in base_rows if (r.get("minuti") or "").strip()]
    if baseline_override is not None:
        base = [baseline_override]
    active = [(float(r["secondi_totali"]) - float(r["secondi_seed"])) / 60 + overhead_minutes for r in runs]
    elapsed = [float(r["secondi_totali"]) / 60 + overhead_minutes for r in runs]
    out = {"n_runs": len(runs), "n_baseline": len(base), "overhead_minutes": overhead_minutes}
    if active:
        out["automatico_attivo_min"] = statistics.mean(active)
        out["automatico_trascorso_min"] = statistics.mean(elapsed)
    if base:
        out["manuale_min"] = statistics.mean(base)
    if base and active:
        out["riduzione_attiva_pct"] = (1 - out["automatico_attivo_min"] / out["manuale_min"]) * 100
        out["riduzione_trascorsa_pct"] = (1 - out["automatico_trascorso_min"] / out["manuale_min"]) * 100
        out["obiettivo_30"] = out["riduzione_attiva_pct"] >= 30
        out["obiettivo_50"] = out["riduzione_attiva_pct"] >= 50
    return out


def format_comparison(res: dict) -> str:
    lines = ["Confronto tempi di lavorazione", "=" * 34,
             f"Esecuzioni automatiche registrate: {res['n_runs']}",
             f"Misure manuali (baseline) registrate: {res['n_baseline']}",
             f"Overhead operatore per esecuzione: {res['overhead_minutes']:.1f} min (avvio + lettura report)"]
    if "manuale_min" in res:
        lines.append(f"Tempo medio manuale: {res['manuale_min']:.1f} min")
    else:
        lines.append("Tempo medio manuale: n.d. -> compila metrics/baseline_manuale.csv (vedi docs)")
    if "automatico_attivo_min" in res:
        lines.append(f"Tempo medio automatico (operatore): {res['automatico_attivo_min']:.1f} min")
        lines.append(f"Tempo medio automatico (trascorso, con attesa invio): {res['automatico_trascorso_min']:.1f} min")
    else:
        lines.append("Tempo medio automatico: n.d. -> esegui almeno un 'check'")
    if "riduzione_attiva_pct" in res:
        lines.append(f"Riduzione tempo operatore: {res['riduzione_attiva_pct']:.0f}%  "
                     f"(livello 4 >= 30%: {'RAGGIUNTO' if res['obiettivo_30'] else 'non raggiunto'}; "
                     f"livello 5 >= 50%: {'RAGGIUNTO' if res['obiettivo_50'] else 'non raggiunto'})")
        lines.append(f"Riduzione tempo trascorso: {res['riduzione_trascorsa_pct']:.0f}%")
    return "\n".join(lines)
