"""Controlli di qualita' non legati a una specifica funzionalita' CSS."""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

from .ampscript import has_unsubscribe
from .css import parse_css, walk_rules
from .models import Finding

GMAIL_CLIP_BYTES = 102 * 1024
GMAIL_WARN_BYTES = 80 * 1024
GENERIC_FONTS = ("sans-serif", "serif", "monospace", "cursive", "fantasy", "system-ui")


def _snippet(tag, limit: int = 160) -> str:
    text = re.sub(r"\s+", " ", str(tag)).strip()
    return text if len(text) <= limit else text[:limit] + "..."


def _visible_text(soup) -> str:
    clone = BeautifulSoup(str(soup), "html.parser")
    for t in clone(["style", "script", "head", "title"]):
        t.decompose()
    return re.sub(r"\s+", " ", clone.get_text(" ", strip=True))


def _px_width(value: str):
    m = re.search(r"(?<![\w-])width\s*:\s*(\d+)px", value or "", re.I)
    return int(m.group(1)) if m else None


def check_quality(html: str, soup, clients: list) -> list:
    out = []
    raw_bytes = len(html.encode("utf-8"))

    if raw_bytes > GMAIL_CLIP_BYTES:
        out.append(Finding("Q-GMAIL-CLIP", "alta", "Email oltre il limite di Gmail (102 KB)",
                           f"L'HTML pesa {raw_bytes / 1024:.0f} KB: Gmail tronca il messaggio (\"Messaggio troncato\"), nascondendo footer, link di disiscrizione e pixel di tracciamento.",
                           "Riduci l'HTML: sposta gli stili ripetuti in <style>, elimina commenti e codice morto, riduci i blocchi duplicati.",
                           clients={"gmail": "n"}, client_severity={"gmail": "alta"}))
    elif raw_bytes > GMAIL_WARN_BYTES:
        out.append(Finding("Q-GMAIL-CLIP", "media", "Email vicina al limite di Gmail (102 KB)",
                           f"L'HTML pesa {raw_bytes / 1024:.0f} KB: Marketing Cloud aggiunge link di tracking e puo' superare i 102 KB dopo l'invio.",
                           "Riduci l'HTML sotto ~80 KB.", clients={"gmail": "a"}, client_severity={"gmail": "media"}))

    if not re.match(r"\s*(?:<!--(?:(?!-->).)*-->\s*)*<!doctype\s+html", html, re.I | re.S):
        out.append(Finding("Q-DOCTYPE", "bassa", "DOCTYPE mancante",
                           "Senza DOCTYPE alcuni client usano la modalita' quirks e cambiano margini e dimensioni.",
                           "Aggiungi <!DOCTYPE html> come prima riga."))
    html_tag = soup.find("html")
    if not html_tag or not html_tag.get("lang"):
        out.append(Finding("Q-LANG", "bassa", "Attributo lang mancante su <html>",
                           "Gli screen reader non sanno in che lingua leggere l'email.", 'Usa <html lang="it">.'))
    head = soup.find("head")
    has_charset = bool(soup.find("meta", attrs={"charset": True}) or
                       soup.find("meta", attrs={"http-equiv": re.compile("content-type", re.I)}))
    if not has_charset:
        out.append(Finding("Q-CHARSET", "media", "Codifica caratteri non dichiarata",
                           "Lettere accentate (e, a, o...) possono apparire corrotte.",
                           'Aggiungi <meta charset="utf-8"> nell\'head.'))
    if not soup.find("meta", attrs={"name": re.compile("^viewport$", re.I)}):
        out.append(Finding("Q-VIEWPORT", "media", "Meta viewport mancante",
                           "Su mobile alcuni client riducono l'email invece di adattarla.",
                           'Aggiungi <meta name="viewport" content="width=device-width, initial-scale=1">.'))
    title = soup.find("title")
    if head is not None and (title is None or not title.get_text(strip=True)):
        out.append(Finding("Q-TITLE", "bassa", "<title> vuoto o mancante",
                           "Il titolo compare nella visualizzazione nel browser e per l'accessibilita'.",
                           "Inserisci l'oggetto dell'email nel <title>."))

    imgs = soup.find_all("img")
    no_alt = [i for i in imgs if i.get("alt") is None]
    if no_alt:
        out.append(Finding("Q-ALT", "media", "Immagini senza attributo alt",
                           f"{len(no_alt)} immagine/i senza alt: con le immagini bloccate (default in Outlook) il destinatario non vede nulla.",
                           'Aggiungi alt descrittivo (o alt="" se decorativa).', count=len(no_alt), snippet=_snippet(no_alt[0])))
    if "outlook_desktop" in clients:
        no_w = [i for i in imgs if not (i.get("width") or "").strip()]
        if no_w:
            out.append(Finding("Q-IMG-WIDTH", "media", "Immagini senza attributo width",
                               f"{len(no_w)} immagine/i senza width: Outlook desktop le ridimensiona in base ai DPI e puo' deformare il layout.",
                               "Aggiungi width (e height) in pixel come attributi HTML.",
                               clients={"outlook_desktop": "n"}, client_severity={"outlook_desktop": "media"},
                               count=len(no_w), snippet=_snippet(no_w[0])))
    http_imgs = [i for i in imgs if (i.get("src") or "").lower().startswith("http://")]
    if http_imgs:
        out.append(Finding("Q-HTTP-IMG", "media", "Immagini caricate via http (non sicuro)",
                           f"{len(http_imgs)} immagine/i con URL http://: molti client le bloccano o mostrano avvisi.",
                           "Usa URL https:// (le immagini di Content Builder sono gia' https).",
                           count=len(http_imgs), snippet=_snippet(http_imgs[0])))

    text = _visible_text(soup)
    if imgs and len(text) < 40:
        out.append(Finding("Q-IMG-ONLY", "media", "Email composta quasi solo da immagini",
                           f"Testo visibile: {len(text)} caratteri. Con immagini bloccate l'email appare vuota e aumenta il rischio spam.",
                           "Inserisci testo reale (live text) per i messaggi principali e il pulsante di call to action."))

    tables = soup.find_all("table")
    if tables and any(t.get("role") != "presentation" for t in tables):
        n = sum(1 for t in tables if t.get("role") != "presentation")
        out.append(Finding("Q-TABLE-ROLE", "bassa", "Tabelle di layout senza role=\"presentation\"",
                           f"{n} tabella/e senza role: gli screen reader le leggono come dati tabellari.",
                           'Aggiungi role="presentation" alle tabelle usate solo per il layout.', count=n,
                           snippet=_snippet(next(t for t in tables if t.get("role") != "presentation"))))

    wide = []
    for el in soup.find_all(["table", "td", "div"]):
        w = el.get("width", "")
        px = int(w) if str(w).isdigit() else _px_width(el.get("style", ""))
        if px and px > 640:
            wide.append((px, el))
    if wide:
        px, el = max(wide, key=lambda x: x[0])
        out.append(Finding("Q-WIDTH", "media", "Larghezza fissa superiore a 640 px",
                           f"Trovata larghezza di {px}px: nei riquadri di anteprima e su mobile compare lo scorrimento orizzontale.",
                           "Usa 600 px di larghezza massima (width:100%;max-width:600px).", snippet=_snippet(el)))

    anchors = soup.find_all("a")
    empty = [a for a in anchors if (a.get("href") or "").strip() in ("", "#")]
    if empty:
        out.append(Finding("Q-HREF-VUOTO", "media", "Link vuoti o segnaposto",
                           f"{len(empty)} link senza destinazione reale (href vuoto o \"#\").",
                           "Inserisci l'URL di destinazione.", kind="link", count=len(empty), snippet=_snippet(empty[0])))
    js = [a for a in anchors if (a.get("href") or "").strip().lower().startswith("javascript:")]
    if js:
        out.append(Finding("Q-HREF-JS", "alta", "Link javascript:",
                           "I client di posta bloccano javascript: e i filtri antispam penalizzano il messaggio.",
                           "Sostituisci con un URL https.", kind="link", count=len(js), snippet=_snippet(js[0])))
    http_links = [a for a in anchors if (a.get("href") or "").strip().lower().startswith("http://")]
    if http_links:
        out.append(Finding("Q-HTTP-LINK", "bassa", "Link non sicuri (http)",
                           f"{len(http_links)} link con http://.", "Usa https:// dove disponibile.",
                           kind="link", count=len(http_links), snippet=_snippet(http_links[0])))

    if not has_unsubscribe(anchors):
        out.append(Finding("MC-UNSUB", "alta", "Link di disiscrizione assente",
                           "Non e' stato rilevato alcun link di disiscrizione: obbligatorio per legge e per Marketing Cloud.",
                           'Aggiungi un link con %%unsub_center_url%% o %%profile_center_url%% (come nel footer di ES_Template_Base).',
                           kind="marketing-cloud"))
    if not re.search(r"%%\s*Member_(Addr|Busname)\s*%%", html, re.I) and not re.search(
            r"\b(?i:via|viale|piazza|corso|largo|strada)\s+[A-Z][\w'’]+(?:\s+\w+){0,3}?,?\s+\d{1,4}\b", text) and not re.search(
            r"\b\d{1,5}\s+[A-Z]\w+(?:\s+[A-Z]\w+)?\s+(?:Street|St\.|Avenue|Ave\.?|Road|Rd\.)", text):
        out.append(Finding("MC-ADDRESS", "media", "Indirizzo del mittente non rilevato",
                           "Non e' presente l'indirizzo fisico del mittente (CAN-SPAM / buone pratiche).",
                           "Inserisci %%Member_Addr%% e %%Member_Busname%% nel footer.", kind="marketing-cloud"))

    unsafe_font = None
    for el in soup.find_all(style=True):
        m = re.search(r"font-family\s*:\s*([^;]+)", el["style"], re.I)
        if m and not any(g in m.group(1).lower() for g in GENERIC_FONTS):
            unsafe_font = el
            break
    if unsafe_font is None:
        for st in soup.find_all("style"):
            for rule, _parent in walk_rules(parse_css(st.get_text())):
                if rule.at_name == "font-face":  # qui font-family e' il nome del font, non uno stack
                    continue
                for d in rule.decls:
                    if d.prop == "font-family" and not any(g in d.value.lower() for g in GENERIC_FONTS):
                        unsafe_font = st
                        break
    if unsafe_font is not None:
        out.append(Finding("Q-FONT-FALLBACK", "bassa", "Font senza alternativa generica",
                           "Un font-family non termina con sans-serif/serif: se il font manca il client usa un carattere imprevedibile.",
                           "Termina ogni font-family con sans-serif (o serif).", snippet=_snippet(unsafe_font)))
    return out
