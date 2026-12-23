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


def unclosed_delimiters(html: str) -> tuple:
    """Conta blocchi %%[ e espressioni %%= senza chiusura, scorrendo il testo in ordine.

    Le stringhe di personalizzazione (%%nome%%, anche dopo un '=' come in ?id=%%_subscriberkey%%)
    non sono aperture e non vengono contate.
    """
    unclosed = {"%%[": 0, "%%=": 0}
    closers = {"%%[": "]%%", "%%=": "=%%"}
    pos = 0
    opener = re.compile(r"%%\[|%%=")
    while True:
        m = opener.search(html, pos)
        if not m:
            break
        kind = m.group(0)
        end = html.find(closers[kind], m.end())
        nxt = opener.search(html, m.end())
        if end == -1 or (nxt is not None and nxt.start() < end):
            unclosed[kind] += 1
            pos = m.end()
        else:
            pos = end + 3
    return unclosed["%%["], unclosed["%%="]


def check_ampscript(html: str) -> list:
    findings = []
    open_blocks, open_inline = unclosed_delimiters(html)
    if open_blocks:
        findings.append(Finding(
            "MC-AMP-BLOCCO", "alta", "Blocco AMPscript non chiuso",
            f"{open_blocks} blocco/i '%%[' senza ']%%': l'email mostrera' codice grezzo o andra' in errore.",
            "Chiudi ogni blocco %%[ ... ]%% con ]%%.", kind="marketing-cloud", count=open_blocks))
    if open_inline:
        findings.append(Finding(
            "MC-AMP-INLINE", "alta", "Espressione AMPscript inline non chiusa",
            f"{open_inline} espressione/i '%%=' senza '=%%'.",
            "Chiudi ogni espressione %%=funzione()=%% con =%%.", kind="marketing-cloud", count=open_inline))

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
        assigned.update(v.lower() for v in re.findall(r"\bSET\s+@(\w+)", code, re.I))
        for m in re.finditer(r"\bVAR\s+((?:@\w+\s*,?\s*)+)", code, re.I):
            assigned.update(v.lower() for v in VAR_RE.findall(m.group(1)))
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
