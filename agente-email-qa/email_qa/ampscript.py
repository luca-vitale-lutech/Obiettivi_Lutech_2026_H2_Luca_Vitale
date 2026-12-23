"""Controlli statici su AMPscript e stringhe di personalizzazione di Marketing Cloud."""
from __future__ import annotations

import re

from .models import Finding

BLOCK_RE = re.compile(r"%%\[(.*?)\]%%", re.S)
INLINE_RE = re.compile(r"%%=(.*?)=%%", re.S)
STRING_RE = re.compile(r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'")
COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
VAR_RE = re.compile(r"(?<!@)@([A-Za-z_]\w*)")

UNSUB_HINT = re.compile(r"unsub|profile_center|subscription_center|listunsubscribe|disiscri|annulla\s+l.iscrizione|cancella\s+l.iscrizione", re.I)


def _code_of(html: str) -> list:
    return [m.group(1) for m in BLOCK_RE.finditer(html)] + [m.group(1) for m in INLINE_RE.finditer(html)]


def _clean(code: str) -> str:
    return STRING_RE.sub('""', COMMENT_RE.sub("", code))


def check_ampscript(html: str) -> list:
    findings = []
    starts_block, ends_block = html.count("%%["), html.count("]%%")
    starts_inline = len(re.findall(r"%%=", html))
    ends_inline = len(re.findall(r"=%%", html))
    if starts_block != ends_block:
        findings.append(Finding(
            "MC-AMP-BLOCCO", "alta", "Blocco AMPscript non chiuso",
            f"Trovati {starts_block} '%%[' e {ends_block} ']%%': l'email mostrera' codice grezzo o andra' in errore.",
            "Chiudi ogni blocco %%[ ... ]%% con ]%%.", kind="marketing-cloud", count=abs(starts_block - ends_block)))
    if starts_inline != ends_inline:
        findings.append(Finding(
            "MC-AMP-INLINE", "alta", "Espressione AMPscript inline non chiusa",
            f"Trovati {starts_inline} '%%=' e {ends_inline} '=%%'.",
            "Chiudi ogni espressione %%=funzione()=%% con =%%.", kind="marketing-cloud",
            count=abs(starts_inline - ends_inline)))

    blocks = [_clean(m.group(1)) for m in BLOCK_RE.finditer(html)]
    joined = "\n".join(blocks)
    n_if = len(re.findall(r"\bIF\b", joined, re.I))
    n_endif = len(re.findall(r"\bENDIF\b", joined, re.I))
    if n_if != n_endif:
        findings.append(Finding(
            "MC-AMP-IF", "alta", "IF/ENDIF non bilanciati",
            f"Trovati {n_if} IF e {n_endif} ENDIF: l'anteprima di Marketing Cloud mostrera' un errore di sintassi.",
            "Aggiungi o rimuovi l'ENDIF mancante in modo che ogni IF abbia il suo ENDIF.",
            kind="marketing-cloud", count=abs(n_if - n_endif)))
    n_for = len(re.findall(r"\bFOR\b", joined, re.I))
    n_next = len(re.findall(r"\bNEXT\b", joined, re.I))
    if n_for != n_next:
        findings.append(Finding(
            "MC-AMP-FOR", "alta", "FOR/NEXT non bilanciati",
            f"Trovati {n_for} FOR e {n_next} NEXT.", "Ogni FOR richiede il proprio NEXT.",
            kind="marketing-cloud", count=abs(n_for - n_next)))

    assigned = set()
    for code in blocks:
        for m in re.finditer(r"\b(?:SET|VAR)\b([^\n\]]*)", code, re.I):
            segment = m.group(0)
            if re.match(r"\s*VAR\b", segment, re.I):
                assigned.update(v.lower() for v in VAR_RE.findall(segment))
            else:
                first = VAR_RE.search(segment)
                if first:
                    assigned.add(first.group(1).lower())
        assigned.update(v.lower() for v in re.findall(r"\bFOR\s+@(\w+)", code, re.I))
    used = set()
    for code in _code_of(html):
        used.update(v.lower() for v in VAR_RE.findall(_clean(code)))
    missing = sorted(used - assigned)
    if missing:
        findings.append(Finding(
            "MC-AMP-VAR", "media", "Variabile AMPscript usata ma mai valorizzata",
            "Variabili senza SET: " + ", ".join("@" + v for v in missing) + ". L'email mostrera' un valore vuoto.",
            "Valorizza la variabile con SET prima di usarla (o correggi il nome: AMPscript non distingue maiuscole/minuscole ma un refuso produce un valore vuoto).",
            kind="marketing-cloud", count=len(missing)))
    return findings


def has_unsubscribe(anchors) -> bool:
    for a in anchors:
        href = a.get("href", "") or ""
        text = a.get_text(" ", strip=True)
        if UNSUB_HINT.search(href) or UNSUB_HINT.search(text):
            return True
    return False
