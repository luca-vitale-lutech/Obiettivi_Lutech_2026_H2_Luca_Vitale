"""Regole di rilevamento: da codice HTML/CSS a funzionalita' della base di conoscenza.

Ogni funzionalita' ha un impatto:
  layout       -> se il client non la supporta il layout/contenuto si rompe (n=alta, a=media)
  style        -> se non supportata l'aspetto degrada (n=media, a=bassa)
  progressive  -> miglioramento facoltativo, il messaggio resta leggibile (n=bassa, a=nessuna)
"""
from __future__ import annotations

import re

IMPACT = {
    # layout
    "css-display-flex": "layout", "css-display-grid": "layout", "css-position": "layout",
    "css-float": "layout", "css-background-image": "layout", "css-variables": "layout",
    "html-form": "layout", "html-link": "layout", "html-button-submit": "layout",
    "html-input-text": "layout", "html-select": "layout", "html-textarea": "layout",
    "html-input-checkbox": "layout", "html-input-radio": "layout", "html-dialog": "layout",
    "html-object": "layout",
    # style
    "css-border-radius": "style", "css-box-shadow": "style", "css-text-shadow": "style",
    "css-object-fit": "style", "css-aspect-ratio": "style", "css-opacity": "style",
    "css-transform": "style", "css-filter": "style", "css-backdrop-filter": "style",
    "css-clip-path": "style", "css-mix-blend-mode": "style", "css-min-width": "style",
    "css-min-height": "style", "css-max-height": "style", "css-z-index": "style",
    "css-gap": "style", "css-background-size": "style", "css-box-sizing": "style",
    "css-linear-gradient": "style", "css-radial-gradient": "style", "css-unit-rem": "style",
    "css-unit-vw": "style", "css-unit-vh": "style", "css-unit-calc": "style",
    "css-function-clamp": "style", "css-function-min": "style", "css-function-max": "style",
    "css-rgba": "style", "css-modern-color": "style", "css-inset": "style",
    "css-border-image": "style", "css-at-import": "style", "html-style": "style",
    "html-svg": "style", "html-background": "style", "html-anchor-links": "style",
    "html-image-maps": "style", "image-webp": "style", "image-svg": "style",
    "image-avif": "style", "image-base64": "style", "css-overflow": "style",
    "css-max-width": "style",
    # progressive
    "css-transition": "progressive", "css-animation": "progressive", "css-at-keyframes": "progressive",
    "css-pseudo-class-hover": "progressive", "css-at-media-prefers-color-scheme": "progressive",
    "css-at-media": "progressive", "css-at-font-face": "progressive", "css-at-supports": "progressive",
    "css-pseudo-class-nth-child": "progressive", "css-pseudo-class-first-child": "progressive",
    "css-pseudo-element-before": "progressive", "css-pseudo-element-after": "progressive",
    "css-selector-attribute": "progressive", "css-pseudo-class-not": "progressive",
    "css-pseudo-class-has": "progressive", "css-nesting": "progressive",
    "html-video": "progressive", "html-audio": "progressive", "html-picture": "progressive",
    "html-srcset": "progressive", "html-loading-attribute": "progressive", "html-popover": "progressive",
    "html-progress": "progressive", "html-meter": "progressive", "html-marquee": "progressive",
    "image-apng": "progressive",
}

# Funzionalita' molto diffuse: il caso "parziale" e' rumore, si segnala solo "non supportato".
ONLY_UNSUPPORTED = {"css-max-width", "css-overflow", "css-background-size", "css-at-media",
                    "css-selector-attribute", "css-rgba", "css-important", "css-z-index"}

PROP_MAP = {
    "max-width": "css-max-width", "min-width": "css-min-width", "max-height": "css-max-height",
    "min-height": "css-min-height", "border-radius": "css-border-radius", "box-shadow": "css-box-shadow",
    "text-shadow": "css-text-shadow", "position": "css-position", "float": "css-float",
    "gap": "css-gap", "row-gap": "css-gap", "column-gap": "css-gap", "object-fit": "css-object-fit",
    "aspect-ratio": "css-aspect-ratio", "opacity": "css-opacity", "transform": "css-transform",
    "transition": "css-transition", "animation": "css-animation", "filter": "css-filter",
    "backdrop-filter": "css-backdrop-filter", "background-image": "css-background-image",
    "background-size": "css-background-size", "z-index": "css-z-index", "overflow": "css-overflow",
    "box-sizing": "css-box-sizing", "clip-path": "css-clip-path", "mix-blend-mode": "css-mix-blend-mode",
    "grid-template-columns": "css-display-grid", "grid-template-rows": "css-display-grid",
    "grid-template-areas": "css-display-grid", "grid-gap": "css-display-grid",
    "flex-direction": "css-display-flex", "flex-wrap": "css-display-flex", "flex": "css-display-flex",
    "justify-content": "css-display-flex", "align-items": "css-display-flex",
    "inset": "css-inset", "border-image": "css-border-image",
}

AT_MAP = {"media": "css-at-media", "font-face": "css-at-font-face", "import": "css-at-import",
          "keyframes": "css-at-keyframes", "-webkit-keyframes": "css-at-keyframes",
          "supports": "css-at-supports"}

# elementi HTML -> funzionalita'
TAG_MAP = {"svg": "html-svg", "video": "html-video", "audio": "html-audio", "picture": "html-picture",
           "form": "html-form", "button": "html-button-submit", "select": "html-select",
           "textarea": "html-textarea", "dialog": "html-dialog", "object": "html-object",
           "embed": "html-object", "map": "html-image-maps", "marquee": "html-marquee",
           "progress": "html-progress", "meter": "html-meter"}
INPUT_MAP = {"checkbox": "html-input-checkbox", "radio": "html-input-radio"}

FEATURE_LABEL = {
    "css-display-flex": "Flexbox (display:flex e proprieta' correlate)",
    "css-display-grid": "CSS Grid",
    "css-background-image": "Immagine di sfondo CSS",
    "css-at-media": "Media query (@media)",
    "html-style": "Blocco <style> nell'head",
    "html-link": "Foglio di stile esterno (<link>)",
    "html-form": "Form HTML",
    "html-button-submit": "Elemento <button>",
    "html-anchor-links": "Link ancora interni (#sezione)",
    "image-base64": "Immagini incorporate in base64 (data URI)",
}

FIX = {
    "css-display-flex": "Usa un layout a tabelle annidate (<table role=\"presentation\">) con <td> affiancati; per lo stacking su mobile usa @media con display:block sui <td>.",
    "css-display-grid": "Sostituisci la griglia con tabelle annidate; per mobile usa @media con display:block sui <td>.",
    "css-position": "Evita position/top/left: ricostruisci la sovrapposizione con tabelle o con un'immagine unica.",
    "css-float": "Sostituisci float con <td> affiancati o con l'attributo align sulle immagini.",
    "css-background-image": "Imposta sempre un colore di sfondo di riserva (bgcolor e background-color) con testo leggibile su di esso; per Outlook desktop usa VML (commento condizionale) oppure sposta l'immagine in un <img>.",
    "css-variables": "Sostituisci var(--x) con valori espliciti, magari generati in fase di build.",
    "html-form": "Non inserire form: usa un link a una landing page (Cloud Page) con il modulo.",
    "html-button-submit": "Usa un link <a> stilizzato come bottone (bulletproof button) al posto di <button>.",
    "html-link": "Inlinea gli stili: i fogli di stile esterni non vengono caricati dai client.",
    "css-border-radius": "Degradazione accettabile (angoli quadrati); per bottoni usa VML o un'immagine se il design lo richiede.",
    "css-box-shadow": "Degradazione accettabile; non affidarti all'ombra per la leggibilita'.",
    "css-text-shadow": "Degradazione accettabile; non usare l'ombra per rendere leggibile il testo.",
    "css-object-fit": "Dai all'immagine le dimensioni finali (width/height) invece di ritagliarla via CSS.",
    "css-aspect-ratio": "Imposta width e height espliciti sull'immagine.",
    "css-opacity": "Usa colori gia' schiariti invece di opacity.",
    "css-transform": "Evita le trasformazioni o usa immagini gia' pronte.",
    "css-filter": "Applica il filtro all'immagine prima di caricarla.",
    "css-min-width": "Imposta width esplicita su <td>/<table> invece di min-width.",
    "css-min-height": "Imposta height esplicita sul <td> invece di min-height.",
    "css-max-height": "Imposta height esplicita sul <td>/<img>.",
    "css-gap": "Sostituisci gap con padding sui <td>.",
    "css-linear-gradient": "Imposta un background-color di riserva accanto al gradiente.",
    "css-radial-gradient": "Imposta un background-color di riserva accanto al gradiente.",
    "css-unit-rem": "Usa px per dimensioni e font.",
    "css-unit-vw": "Usa larghezze in % o px.",
    "css-unit-vh": "Usa px per le altezze.",
    "css-unit-calc": "Calcola il valore a priori e usa px o %.",
    "css-function-clamp": "Usa un valore fisso in px e, se serve, una @media per cambiarlo su mobile.",
    "css-function-min": "Usa un valore fisso in px.",
    "css-function-max": "Usa un valore fisso in px.",
    "css-rgba": "Usa colori esadecimali (#rrggbb).",
    "css-modern-color": "Usa colori esadecimali (#rrggbb).",
    "css-inset": "Evita inset/position.",
    "css-at-import": "Rimuovi @import e inlinea i font/stili con un fallback di sistema.",
    "css-at-font-face": "Indica sempre uno stack di font di riserva (Arial, Helvetica, sans-serif).",
    "css-at-media": "Il layout deve restare leggibile anche senza media query (larghezza 600px, testo >= 14px).",
    "css-at-media-prefers-color-scheme": "Prevedi colori che funzionino anche con l'inversione automatica del dark mode (logo con sfondo trasparente).",
    "css-pseudo-class-hover": "L'effetto hover e' solo accessorio: lo stato normale deve essere gia' chiaro.",
    "html-style": "Inlinea gli stili essenziali sugli elementi (alcuni client scartano o limitano il <style>).",
    "html-svg": "Sostituisci l'SVG con PNG/JPG.",
    "html-background": "Aggiungi anche bgcolor/background-color come riserva.",
    "html-anchor-links": "I link ancora (#sezione) non funzionano in tutti i client: usa link a una pagina web.",
    "html-image-maps": "Usa piu' immagini con link separati al posto della mappa immagine.",
    "image-webp": "Usa PNG o JPG.",
    "image-avif": "Usa PNG o JPG.",
    "image-svg": "Usa PNG o JPG.",
    "image-base64": "Ospita le immagini su un URL https (Content Builder) invece di incorporarle in base64.",
    "html-video": "Inserisci un'immagine di anteprima cliccabile che porta al video.",
    "html-audio": "Usa un link alla pagina con l'audio.",
    "html-picture": "Assicurati che dentro <picture> ci sia un <img> di riserva completo (src, alt, width).",
    "html-srcset": "Imposta sempre src, width e alt sull'<img> di riserva.",
}

_VALUE_PATTERNS = [
    (re.compile(r"\bvar\(", re.I), "css-variables"),
    (re.compile(r"\bcalc\(", re.I), "css-unit-calc"),
    (re.compile(r"\bclamp\(", re.I), "css-function-clamp"),
    (re.compile(r"\bmin\(", re.I), "css-function-min"),
    (re.compile(r"\bmax\(", re.I), "css-function-max"),
    (re.compile(r"\d(?:\.\d+)?rem\b", re.I), "css-unit-rem"),
    (re.compile(r"\d(?:\.\d+)?v[wW]\b"), "css-unit-vw"),
    (re.compile(r"\d(?:\.\d+)?v[hH]\b"), "css-unit-vh"),
    (re.compile(r"\b(?:rgba|hsla)\(", re.I), "css-rgba"),
    (re.compile(r"\b(?:oklch|oklab|lab|lch|color)\(", re.I), "css-modern-color"),
    (re.compile(r"\blinear-gradient\(", re.I), "css-linear-gradient"),
    (re.compile(r"\bradial-gradient\(", re.I), "css-radial-gradient"),
]


def features_for_decl(prop: str, value: str) -> list:
    slugs = []
    if prop in PROP_MAP:
        slugs.append(PROP_MAP[prop])
    v = value.lower()
    if prop == "display":
        if re.search(r"\b(inline-)?flex\b", v):
            slugs.append("css-display-flex")
        elif re.search(r"\b(inline-)?grid\b", v):
            slugs.append("css-display-grid")
    if prop in ("background", "background-image") and "url(" in v:
        slugs.append("css-background-image")
    for pattern, slug in _VALUE_PATTERNS:
        if pattern.search(value):
            slugs.append(slug)
    return slugs


def features_for_selector(selector: str) -> list:
    slugs = []
    s = selector.lower()
    if ":hover" in s:
        slugs.append("css-pseudo-class-hover")
    if re.search(r":nth-(last-)?(child|of-type)\(", s):
        slugs.append("css-pseudo-class-nth-child")
    if ":first-child" in s:
        slugs.append("css-pseudo-class-first-child")
    if re.search(r"::?before\b", s):
        slugs.append("css-pseudo-element-before")
    if re.search(r"::?after\b", s):
        slugs.append("css-pseudo-element-after")
    if re.search(r"\[[^\]]+\]", s):
        slugs.append("css-selector-attribute")
    if ":not(" in s:
        slugs.append("css-pseudo-class-not")
    if ":has(" in s:
        slugs.append("css-pseudo-class-has")
    return slugs


def features_for_at_rule(prelude: str) -> list:
    m = re.match(r"@([\w-]+)", prelude)
    if not m:
        return []
    name = m.group(1).lower()
    slugs = [AT_MAP[name]] if name in AT_MAP else []
    if name == "media" and "prefers-color-scheme" in prelude.lower():
        slugs.append("css-at-media-prefers-color-scheme")
    return slugs


def severity_for(slug: str, level: str) -> str | None:
    """Gravita' di una funzionalita' su un client dato il livello di supporto (y/a/n/u)."""
    impact = IMPACT.get(slug, "style")
    if level == "n":
        return {"layout": "alta", "style": "media", "progressive": "bassa"}[impact]
    if level == "a" and slug not in ONLY_UNSUPPORTED:
        return {"layout": "media", "style": "bassa", "progressive": None}[impact]
    return None
