"""Motore di analisi: HTML -> elenco di Finding verificabili (nessuna AI coinvolta)."""
from __future__ import annotations

import re
from collections import OrderedDict

from bs4 import BeautifulSoup

from . import rules
from .ampscript import check_ampscript
from .css import parse_css, parse_decls, walk_rules
from .kb import load_kb, support, note
from .models import Finding, SEV_RANK
from .quality import check_quality

ALL_CLIENTS = ["gmail", "outlook_desktop", "outlook_web", "apple_mail", "yahoo"]


def _clip(text: str, limit: int = 160) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[:limit] + "..."


def collect_hits(soup) -> "OrderedDict[str, dict]":
    hits: "OrderedDict[str, dict]" = OrderedDict()

    def add(slug: str, example: str):
        h = hits.setdefault(slug, {"count": 0, "example": example})
        h["count"] += 1

    styles = [s for s in soup.find_all("style") if s.get_text(strip=True)]
    if styles:
        add("html-style", "<style> con %d caratteri" % sum(len(s.get_text()) for s in styles))
    for st in styles:
        for rule, _parent in walk_rules(parse_css(st.get_text())):
            if rule.prelude.startswith("@"):
                for slug in rules.features_for_at_rule(rule.prelude):
                    add(slug, rule.prelude)
            else:
                for slug in rules.features_for_selector(rule.prelude):
                    add(slug, rule.prelude)
            for d in rule.decls:
                for slug in rules.features_for_decl(d.prop, d.value):
                    add(slug, f"{rule.prelude or '*'} {{ {d.prop}: {_clip(d.value, 60)} }}")

    for el in soup.find_all(style=True):
        for d in parse_decls(el["style"]):
            for slug in rules.features_for_decl(d.prop, d.value):
                add(slug, f"<{el.name} style=\"{d.prop}: {_clip(d.value, 60)}\">")

    for el in soup.find_all(True):
        name = el.name.lower()
        if name in rules.TAG_MAP:
            add(rules.TAG_MAP[name], _clip(str(el)))
        if name == "input":
            slug = rules.INPUT_MAP.get((el.get("type") or "text").lower(), "html-input-text")
            add(slug, _clip(str(el)))
        if name == "link" and "stylesheet" in " ".join(el.get("rel") or []).lower():
            add("html-link", _clip(str(el)))
        if el.get("background") is not None and name in ("table", "td", "body", "th", "tr"):
            add("html-background", _clip(str(el)))
        if el.get("srcset"):
            add("html-srcset", _clip(str(el)))
        if el.get("loading") and name == "img":
            add("html-loading-attribute", _clip(str(el)))
        if name == "a":
            href = (el.get("href") or "").strip()
            if href.startswith("#") and len(href) > 1:
                add("html-anchor-links", _clip(str(el)))
        if name == "img":
            src = (el.get("src") or "").strip().lower()
            if src.startswith("data:"):
                add("image-base64", _clip(str(el), 100))
            path = re.sub(r"[?#].*$", "", src)
            for ext, slug in ((".webp", "image-webp"), (".svg", "image-svg"), (".avif", "image-avif"), (".apng", "image-apng")):
                if path.endswith(ext):
                    add(slug, _clip(str(el)))
    return hits


def _compat_finding(slug: str, hit: dict, kb: dict, clients: list) -> Finding | None:
    feat = kb["features"].get(slug)
    if not feat:
        return None
    levels, sev_by_client = {}, {}
    for c in clients:
        level = support(kb, slug, c)
        sev = rules.severity_for(slug, level)
        if sev:
            levels[c] = level
            sev_by_client[c] = sev
    if not sev_by_client:
        return None
    worst = max(sev_by_client.values(), key=lambda s: SEV_RANK[s])
    labels = kb["clients"]
    no = [labels[c] for c, v in levels.items() if v == "n"]
    partial = [labels[c] for c, v in levels.items() if v == "a"]
    parts = []
    if no:
        parts.append("non supportato su: " + ", ".join(no))
    if partial:
        parts.append("supporto parziale su: " + ", ".join(partial))
    notes = []
    for c, v in levels.items():
        n = note(kb, slug, c)
        if v == "a" and n and n not in notes:
            notes.append(n)
    detail = "; ".join(parts) + "."
    if notes:
        detail += " Nota: " + " ".join(notes[:2])
    title = rules.FEATURE_LABEL.get(slug, feat["title"])
    return Finding(
        rule=slug, severity=worst, title=title, detail=detail,
        fix=rules.FIX.get(slug, f"Evita la funzionalita' o prevedi un'alternativa (vedi {feat['url']})."),
        kind="compat", clients=levels, client_severity=sev_by_client, count=hit["count"],
        snippet=hit["example"], source=feat["url"],
    )


def analyze(html: str, clients: list | None = None, kb: dict | None = None) -> list:
    clients = clients or ALL_CLIENTS
    kb = kb or load_kb()
    soup = BeautifulSoup(html, "html.parser")
    findings = []
    for slug, hit in collect_hits(soup).items():
        f = _compat_finding(slug, hit, kb, clients)
        if f:
            findings.append(f)
    findings.extend(check_quality(html, soup, clients))
    findings.extend(check_ampscript(html))
    findings.sort(key=lambda f: (-SEV_RANK[f.severity], f.kind, f.rule))
    for f in findings:
        f.id = f.rule        # ID stabile: non cambia se si correggono altri problemi
    return findings


def client_verdicts(findings: list, clients: list) -> dict:
    """Esito per client: KO (almeno una gravita' alta), ATTENZIONE (media), OK."""
    out = {}
    for c in clients:
        worst = 0
        for f in findings:
            sev = f.client_severity.get(c) if f.client_severity else f.severity
            if sev:
                worst = max(worst, SEV_RANK[sev])
        out[c] = {3: "KO", 2: "ATTENZIONE"}.get(worst, "OK")
    return out


def summarize(findings: list) -> dict:
    return {s: sum(1 for f in findings if f.severity == s) for s in ("alta", "media", "bassa")}
