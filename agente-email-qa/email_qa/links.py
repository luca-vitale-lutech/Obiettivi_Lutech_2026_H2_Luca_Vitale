"""Verifica opzionale dei link e delle immagini (richiede rete)."""
from __future__ import annotations

import re

import requests
from bs4 import BeautifulSoup

from .models import Finding

SKIP = re.compile(r"%%|\{\{|\$\{|^mailto:|^tel:|^#|^javascript:", re.I)
UA = {"User-Agent": "Mozilla/5.0 (compatible; EmailQA/1.0)"}
SOFT_CODES = {401, 403, 405, 429, 999}   # spesso bloccano i bot: non sono prova di link rotto


def extract_urls(html: str) -> list:
    soup = BeautifulSoup(html, "html.parser")
    urls = []
    for tag, attr in (("a", "href"), ("img", "src")):
        for el in soup.find_all(tag):
            u = (el.get(attr) or "").strip().replace("&amp;", "&")
            if u.lower().startswith(("http://", "https://")) and not SKIP.search(u) and u not in urls:
                urls.append(u)
    return urls


def check_urls(urls: list, timeout: float = 10, session=None) -> list:
    session = session or requests.Session()
    results = []
    for u in urls:
        try:
            r = session.head(u, allow_redirects=True, timeout=timeout, headers=UA)
            if r.status_code in SOFT_CODES or r.status_code >= 400:
                r = session.get(u, allow_redirects=True, timeout=timeout, headers=UA, stream=True)
                r.close()
            results.append({"url": u, "status": r.status_code, "error": ""})
        except requests.RequestException as exc:
            results.append({"url": u, "status": 0, "error": type(exc).__name__})
    return results


def link_findings(results: list) -> list:
    broken = [r for r in results if r["status"] >= 400 and r["status"] not in SOFT_CODES]
    unreachable = [r for r in results if r["status"] == 0]
    out = []
    if broken:
        out.append(Finding("L-BROKEN", "alta", "Link o immagini non raggiungibili (errore HTTP)",
                           "; ".join(f"{r['status']} {r['url']}" for r in broken[:5]),
                           "Correggi l'URL o ripubblica la risorsa prima dell'invio.", kind="link",
                           count=len(broken), snippet=broken[0]["url"]))
    if unreachable:
        out.append(Finding("L-UNREACHABLE", "media", "Link non verificabili (rete/timeout)",
                           "; ".join(f"{r['error']} {r['url']}" for r in unreachable[:5]),
                           "Riprova dalla rete aziendale; se l'errore persiste controlla l'URL.", kind="link",
                           count=len(unreachable), snippet=unreachable[0]["url"]))
    return out
