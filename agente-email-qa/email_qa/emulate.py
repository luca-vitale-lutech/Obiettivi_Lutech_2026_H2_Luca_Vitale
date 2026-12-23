"""Emulazione approssimata dei client di posta.

Per ogni client si rimuove dall'HTML cio' che la base di conoscenza segna come NON
supportato (livello "n"): proprieta' CSS, at-rule, elementi, attributi, formati immagine,
troncamento a 102 KB per Gmail. E' un'approssimazione basata sui dati di Can I email, non
un rendering reale: serve a vedere in pochi secondi dove il layout si rompe.
"""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

from . import rules
from .css import parse_css, parse_decls, serialize, serialize_decls
from .kb import support

GMAIL_CLIP_BYTES = 102 * 1024
CLIENT_VIEWPORTS = {
    "gmail": ["desktop", "mobile"],
    "outlook_desktop": ["desktop"],
    "outlook_web": ["desktop"],
    "apple_mail": ["desktop", "mobile"],
    "yahoo": ["desktop", "mobile"],
}


def _strip_function(value: str, names: tuple) -> str:
    """Rimuove chiamate tipo url(...) / linear-gradient(...) con parentesi bilanciate."""
    out, i = [], 0
    pattern = re.compile(r"(?:%s)\(" % "|".join(re.escape(n) for n in names), re.I)
    while i < len(value):
        m = pattern.search(value, i)
        if not m:
            out.append(value[i:])
            break
        out.append(value[i:m.start()])
        depth, j = 1, m.end()
        while j < len(value) and depth:
            depth += {"(": 1, ")": -1}.get(value[j], 0)
            j += 1
        i = j
    return re.sub(r"\s{2,}", " ", "".join(out)).strip()


def _filter_decls(decls, unsupported) -> list:
    kept = []
    for d in decls:
        slugs = rules.features_for_decl(d.prop, d.value)
        bad = [s for s in slugs if unsupported(s)]
        if not bad:
            kept.append(d)
            continue
        if d.prop == "background":  # tolgo solo immagine/gradiente, il colore resta
            new = d.value
            if "css-background-image" in bad:
                new = _strip_function(new, ("url",))
            if {"css-linear-gradient", "css-radial-gradient"} & set(bad):
                new = _strip_function(new, ("linear-gradient", "radial-gradient"))
            if new and new != d.value:
                d.value = new
                kept.append(d)
    return kept


def _filter_rules(rule_list, unsupported) -> list:
    kept = []
    for r in rule_list:
        if r.prelude.startswith("@"):
            if any(unsupported(s) for s in rules.features_for_at_rule(r.prelude)):
                continue
            if r.children:
                r.children = _filter_rules(r.children, unsupported)
                if not r.children:
                    continue
            else:
                r.decls = _filter_decls(r.decls, unsupported)
            kept.append(r)
            continue
        if any(unsupported(s) for s in rules.features_for_selector(r.prelude)):
            continue
        r.decls = _filter_decls(r.decls, unsupported)
        if r.decls:
            kept.append(r)
    return kept


def emulate(html: str, client: str, kb: dict) -> str:
    def unsupported(slug: str) -> bool:
        return support(kb, slug, client) == "n"

    if client == "gmail" and len(html.encode("utf-8")) > GMAIL_CLIP_BYTES:
        cut = html.encode("utf-8")[:GMAIL_CLIP_BYTES].decode("utf-8", errors="ignore")
        html = cut + '<p style="font:14px Arial;padding:12px;background:#fff3cd">[Messaggio troncato - Gmail: "Visualizza l\'intero messaggio"]</p>'

    soup = BeautifulSoup(html, "html.parser")

    # i client di posta non eseguono script e non seguono redirect o frame
    for el in soup.find_all(["script", "iframe", "frame", "frameset", "embed"]):
        el.decompose()
    for el in soup.find_all("meta", attrs={"http-equiv": re.compile("refresh", re.I)}):
        el.decompose()
    for el in soup.find_all(True):
        for attr in [a for a in el.attrs if a.lower().startswith("on")]:
            del el[attr]

    for tag_name, slug in rules.TAG_MAP.items():
        if not unsupported(slug):
            continue
        for el in soup.find_all(tag_name):
            if tag_name == "picture" or tag_name == "form":
                el.unwrap()
            else:
                el.decompose()
    for el in soup.find_all("input"):
        slug = rules.INPUT_MAP.get((el.get("type") or "text").lower(), "html-input-text")
        if unsupported(slug):
            el.decompose()
    if unsupported("html-link"):
        for el in soup.find_all("link"):
            if "stylesheet" in " ".join(el.get("rel") or []).lower():
                el.decompose()

    for st in soup.find_all("style"):
        if unsupported("html-style"):
            st.decompose()
            continue
        st.string = serialize(_filter_rules(parse_css(st.get_text()), unsupported))

    for el in soup.find_all(style=True):
        decls = _filter_decls(parse_decls(el["style"]), unsupported)
        if decls:
            el["style"] = serialize_decls(decls)
        else:
            del el["style"]

    if unsupported("html-background"):
        for el in soup.find_all(attrs={"background": True}):
            del el["background"]
    for el in soup.find_all("img"):
        if unsupported("html-srcset") and el.get("srcset"):
            del el["srcset"]
        if unsupported("html-loading-attribute") and el.get("loading"):
            del el["loading"]
        src = (el.get("src") or "").lower()
        path = re.sub(r"[?#].*$", "", src)
        broken = (
            (path.endswith(".webp") and unsupported("image-webp"))
            or (path.endswith(".svg") and unsupported("image-svg"))
            or (path.endswith(".avif") and unsupported("image-avif"))
            or (path.endswith(".apng") and unsupported("image-apng"))
            or (src.startswith("data:") and unsupported("image-base64"))
        )
        if broken:
            el["src"] = "about:blank"
    return str(soup)
