"""Sessione di controllo: stato condiviso tra la modalita' deterministica e l'agente AI."""
from __future__ import annotations

import copy
import difflib
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from bs4 import BeautifulSoup

from . import links as linkmod
from .analyzer import analyze, client_verdicts, summarize
from .config import is_set
from .graph import Graph
from .kb import load_kb
from .mc import MarketingCloud
from .metrics import PhaseTimer, log_run
from .models import SEV_RANK, Finding, SeedResult
from .preview import load_subscriber, prepare_preview
from .render import render_all
from .seed import seed_findings, wait_for_delivery

SCORE = {"alta": 100, "media": 10, "bassa": 1}


def slugify(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text).strip("_")[:60] or "email"


def score(findings: list) -> int:
    return sum(SCORE[f.severity] for f in findings)


def serious_score(findings: list) -> int:
    return sum(SCORE[f.severity] for f in findings if f.severity != "bassa")


def _signature(html: str) -> dict:
    """Misura di quanto contenuto ha l'email: serve a rifiutare correzioni che cancellano codice."""
    soup = BeautifulSoup(html, "html.parser")
    style = sum(len(s.get_text()) for s in soup.find_all("style"))
    for t in soup(["style", "script", "head", "title"]):
        t.decompose()
    text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))
    return {"links": len(soup.find_all("a")), "images": len(soup.find_all("img")), "text": len(text), "style": style}


class QASession:
    def __init__(self, cfg: dict, name: str, html: str, source: str = "", outdir: str | Path | None = None):
        self.cfg, self.name, self.source = cfg, name, source
        self.html = self.original_html = html
        self.kb = load_kb()
        self.clients = list(cfg["clients"])
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        self.outdir = Path(outdir) if outdir else Path(cfg["output_dir"]) / f"{slugify(name)}_{stamp}"
        self.outdir.mkdir(parents=True, exist_ok=True)
        self.timer = PhaseTimer()
        self.findings: list = []
        self.findings_core: list = []
        self.extra: list = []          # finding da link e invio reale
        self.screens: list = []
        self.screens_fixed: list = []
        self.initial_findings: list = []   # fotografia prima delle correzioni (vuota se nessuna correzione)
        self.link_results: list = []
        self.seed_results: list = []
        self.notes: list = []
        self.fix_log: list = []
        self.fixed_html = ""
        self.ai: dict = {}
        self.mode = "deterministico"
        self.seeded = False
        self.analyzed = False
        self.rendered = False
        self.report_paths: dict = {}

    # -- analisi -------------------------------------------------------------------------
    def _renumber(self):
        self.findings = sorted(self.findings_core + self.extra, key=lambda f: (-SEV_RANK[f.severity], f.kind, f.rule))

    def analyze(self) -> list:
        with self.timer.phase("analisi"):
            self.findings_core = analyze(self.html, self.clients, self.kb)
            self._renumber()
        self.analyzed = True
        return self.findings

    # -- rendering -----------------------------------------------------------------------
    def render(self, fixed: bool = False) -> list:
        html = self.fixed_html if fixed else self.original_html
        with self.timer.phase("rendering"):
            subscriber = load_subscriber(self.cfg.get("subscriber"))
            preview = prepare_preview(html, subscriber)
            try:
                shots = render_all(preview, self.clients, self.outdir / ("screens_fixed" if fixed else "screens"),
                                   self.kb, stub_images=self.cfg.get("stub_images", False),
                                   browser_cfg=self.cfg.get("browser"))
            except Exception as exc:  # noqa: BLE001
                self.notes.append(f"Rendering non eseguito: {exc}")
                shots = []
        if fixed:
            self.screens_fixed = shots
        else:
            self.screens = shots
            self.rendered = bool(shots)
        return shots

    # -- link ----------------------------------------------------------------------------
    def check_links(self) -> list:
        with self.timer.phase("link"):
            self.link_results = linkmod.check_urls(linkmod.extract_urls(self.html))
            self.extra = [f for f in self.extra if f.kind != "link" or not f.rule.startswith("L-")]
            self.extra.extend(linkmod.link_findings(self.link_results))
            if self.analyzed:
                self._renumber()
        return self.link_results

    # -- invio reale ---------------------------------------------------------------------
    def seed_test(self, mc: MarketingCloud | None = None, graph: Graph | None = None, **kw) -> list:
        seed_cfg, mcc, m365 = self.cfg["seed"], self.cfg["marketing_cloud"], self.cfg["microsoft365"]
        if not seed_cfg["mailboxes"] or not seed_cfg["recipients"]:
            raise RuntimeError("Invio reale non configurato: compila 'seed.recipients' e 'seed.mailboxes' in config.yaml.")
        if mc is None:
            if not is_set(mcc["definition_key"]):
                raise RuntimeError("Manca marketing_cloud.definition_key (definizione di invio transazionale).")
            mc = MarketingCloud(mcc["subdomain"], mcc["client_id"], mcc["client_secret"], mcc["account_id"])
        if graph is None and any(m.get("kind") == "graph" for m in seed_cfg["mailboxes"]):
            graph = Graph(m365["tenant_id"], m365["client_id"], m365["client_secret"])
        with self.timer.phase("seed"):
            since = datetime.now(timezone.utc) - timedelta(seconds=30)
            for rcpt in seed_cfg["recipients"]:
                mc.send_test(mcc["definition_key"], rcpt["email"], rcpt.get("contact_key", ""),
                             {"QARun": self.outdir.name})
            self.seed_results = wait_for_delivery(seed_cfg["mailboxes"], since, seed_cfg["subject_contains"],
                                                  seed_cfg["wait_seconds"], seed_cfg["poll_seconds"], graph=graph, **kw)
            self.extra = [f for f in self.extra if f.kind != "seed"] + seed_findings(self.seed_results)
            if self.analyzed:
                self._renumber()
        self.seeded = True
        return self.seed_results

    # -- correzioni proposte e verificate ------------------------------------------------
    def apply_patches(self, patches: list) -> dict:
        """Applica sostituzioni testuali e le accetta solo se il motore di regole conferma il miglioramento."""
        if not self.analyzed:
            self.analyze()
        before = list(self.findings_core)
        candidate, applied, rejected = self.html, [], []
        for p in patches or []:
            find, repl = str(p.get("find", "")), str(p.get("replace", ""))
            if "%%" in find or "%%" in repl:
                rejected.append({"find": find[:80], "motivo": "AMPscript e stringhe di personalizzazione (%%...%%) non si modificano"})
                continue
            if not find or candidate.count(find) != 1:
                rejected.append({"find": find[:80], "motivo": "testo non trovato o ambiguo (deve comparire una sola volta)"})
                continue
            candidate = candidate.replace(find, repl)
            applied.append({"find": find[:80], "replace": repl[:80], "motivo": p.get("reason", "")})
        if not applied:
            return {"accepted": False, "applied": 0, "rejected": rejected, "reason": "nessuna modifica applicabile"}
        after = analyze(candidate, self.clients, self.kb)
        new_rules = {f.rule for f in after} - {f.rule for f in before}
        new_serious = [f for f in after if f.rule in new_rules and SEV_RANK[f.severity] >= SEV_RANK["media"]]
        sig_before, sig_after = _signature(self.html), _signature(candidate)
        preserved = (sig_after["links"] >= sig_before["links"] and sig_after["images"] >= sig_before["images"]
                     and sig_after["text"] >= 0.9 * sig_before["text"])
        # i problemi di gravita' bassa si "risolvono" anche cancellando gli stili: contano solo se gli stili restano
        improved = (serious_score(after) < serious_score(before)
                    or (serious_score(after) == serious_score(before) and score(after) < score(before)
                        and sig_after["style"] >= 0.5 * sig_before["style"]))
        accepted = improved and not new_serious and preserved
        result = {"accepted": accepted, "applied": len(applied), "rejected": rejected,
                  "before": summarize(before), "after": summarize(after),
                  "new_findings": [f.rule for f in new_serious]}
        if improved and not new_serious and not preserved:
            result["reason"] = "la correzione elimina link, immagini o testo dell'email"
        if accepted:
            if not self.fixed_html:
                self.initial_findings = copy.deepcopy(self.findings)
            self.html = candidate
            self.fixed_html = candidate
            self.fix_log.extend(applied)
            self.analyze()
        return result

    def diff(self) -> str:
        if not self.fixed_html:
            return ""
        return "".join(difflib.unified_diff(self.original_html.splitlines(True), self.fixed_html.splitlines(True),
                                            "originale.html", "corretto.html"))

    # -- uscita --------------------------------------------------------------------------
    @property
    def base_findings(self) -> list:
        """Problemi dell'email originale (prima di eventuali correzioni)."""
        if not self.initial_findings:
            return self.findings
        known = {f.id for f in self.initial_findings}
        return self.initial_findings + [f for f in self.extra if f.id not in known]

    def verdicts(self, after_fix: bool = False) -> dict:
        return client_verdicts(self.findings if after_fix else self.base_findings, self.clients)

    def finalize(self, mode: str | None = None, upload: bool = False, record_metrics: bool = True) -> dict:
        from . import report
        if mode:
            self.mode = mode
        if not self.analyzed:
            self.analyze()
        with self.timer.phase("report"):
            self.report_paths = report.write_all(self)
        if upload:
            self.report_paths["sharepoint_url"] = self.upload_report()
        if record_metrics:
            log_run(self.cfg["metrics_dir"], self.name, self.mode, self.seeded, self.timer, summarize(self.findings))
        return self.report_paths

    def upload_report(self, graph: Graph | None = None) -> str:
        m365 = self.cfg["microsoft365"]
        sp = m365["sharepoint"]
        if graph is None:
            graph = Graph(m365["tenant_id"], m365["client_id"], m365["client_secret"])
        if not is_set(sp["hostname"], sp["site_path"]):
            raise RuntimeError("SharePoint non configurato: compila microsoft365.sharepoint (hostname, site_path).")
        site = graph.site_id(sp["hostname"], sp["site_path"])
        data = Path(self.report_paths["html"]).read_bytes()
        stamp = self.outdir.name
        return graph.upload_file(site, sp["folder"], f"{stamp}.html", data, "text/html")
