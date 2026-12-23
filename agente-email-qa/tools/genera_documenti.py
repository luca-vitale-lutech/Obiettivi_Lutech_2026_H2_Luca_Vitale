"""Genera i documenti per il team: linee guida e guida completa (.docx) e presentazione (.pptx).

Uso (dalla cartella agente-email-qa):  python tools/genera_documenti.py
Richiede: pip install -r requirements-dev.txt
I numeri della presentazione sono letti dai report di esempio, dal golden set e da metrics/.
"""
from __future__ import annotations

import csv
import json
import re
import statistics
import subprocess
import sys
from pathlib import Path

from docx import Document
from docx.shared import Cm, Pt, RGBColor
from pptx import Presentation
from pptx.dml.color import RGBColor as PRGB
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt as PPt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from email_qa.bench import run_bench  # noqa: E402

NAVY, ORANGE, GREY = PRGB(0x1F, 0x3A, 0x4D), PRGB(0xE8, 0x74, 0x2A), PRGB(0x52, 0x61, 0x6B)
OK, WARN, KO = PRGB(0x2E, 0x9E, 0x5B), PRGB(0xE0, 0xA1, 0x00), PRGB(0xD3, 0x3B, 0x3B)


# ------------------------------------------------------------------ docx da Markdown ---
def _runs(par, text):
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"\1 (\2)", text)
    text = re.sub(r"\[([^\]]+)\]\([^)\s]+\)", r"\1", text)
    for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)", text):
        if not part:
            continue
        if part.startswith("**"):
            par.add_run(part[2:-2]).bold = True
        elif part.startswith("`"):
            r = par.add_run(part[1:-1])
            r.font.name = "Consolas"
            r.font.size = Pt(9.5)
        elif part.startswith("*") and len(part) > 2:
            par.add_run(part[1:-1]).italic = True
        else:
            par.add_run(part)


def markdown_to_docx(md_path: Path, out_path: Path):
    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10.5)
    lines = md_path.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            i += 1
        elif line.startswith("# "):
            h = doc.add_heading(line[2:], 0)
            for r in h.runs:
                r.font.color.rgb = RGBColor(0x1F, 0x3A, 0x4D)
            i += 1
        elif line.startswith("## "):
            doc.add_heading(line[3:], 1)
            i += 1
        elif line.startswith("### "):
            doc.add_heading(line[4:], 2)
            i += 1
        elif line.startswith("```"):
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                par = doc.add_paragraph()
                par.paragraph_format.space_after = Pt(0)
                par.paragraph_format.left_indent = Cm(0.5)
                run = par.add_run(lines[i])
                run.font.name = "Consolas"
                run.font.size = Pt(9)
                i += 1
            i += 1
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            table = doc.add_table(rows=len(rows), cols=len(rows[0]))
            table.style = "Light Grid Accent 1"
            for r, row in enumerate(rows):
                for c, text in enumerate(row):
                    cell = table.cell(r, c)
                    cell.text = ""
                    _runs(cell.paragraphs[0], text)
                    for run in cell.paragraphs[0].runs:
                        run.font.size = Pt(9)
                        if r == 0:
                            run.bold = True
            doc.add_paragraph()
        elif re.match(r"\d+\.\s", line):
            # numerazione scritta a mano: lo stile "List Number" proseguirebbe la numerazione tra elenchi diversi
            par = doc.add_paragraph()
            par.paragraph_format.left_indent = Cm(0.9)
            par.paragraph_format.first_line_indent = Cm(-0.6)
            _runs(par, line)
            i += 1
        elif re.match(r"\s*-\s", line):
            item = re.sub(r"^\s*-\s", "", line)
            item = re.sub(r"^\[[xX]\]\s", "☑ ", re.sub(r"^\[ \]\s", "☐ ", item))
            style = "List Bullet 2" if line.startswith(("  ", "\t")) else "List Bullet"
            _runs(doc.add_paragraph(style=style), item)
            i += 1
        else:
            _runs(doc.add_paragraph(), line)
            i += 1
    doc.save(out_path)


# ------------------------------------------------------------------------- pptx ---
def _text(slide, x, y, w, h, text, size=18, bold=False, color=NAVY, align=PP_ALIGN.LEFT):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    lines = text if isinstance(text, list) else [text]
    for n, line in enumerate(lines):
        p = tf.paragraphs[0] if n == 0 else tf.add_paragraph()
        p.alignment = align
        run = p.add_run()
        run.text = line
        run.font.size, run.font.bold, run.font.color.rgb = PPt(size), bold, color
        p.space_after = PPt(6)
    return box


def _rect(slide, x, y, w, h, fill, text="", size=14, color=PRGB(255, 255, 255), bold=True):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    shp.line.fill.background()
    tf = shp.text_frame
    tf.word_wrap = True
    tf.text = text
    for p in tf.paragraphs:
        p.alignment = PP_ALIGN.CENTER
        for r in p.runs:
            r.font.size, r.font.bold, r.font.color.rgb = PPt(size), bold, color
    return shp


def _image(slide, path: Path, x, y, max_w, max_h, crop=None):
    import io
    from PIL import Image
    with Image.open(path) as im:
        if crop:
            im = im.crop(crop)
        w, h = im.size
        buf = io.BytesIO()
        im.convert("RGB").save(buf, "PNG")
    scale = min(max_w / w, max_h / h)
    buf.seek(0)
    pic = slide.shapes.add_picture(buf, Inches(x), Inches(y), Inches(w * scale), Inches(h * scale))
    pic.line.color.rgb = PRGB(0xC9, 0xD3, 0xD8)


def _new(prs, title, subtitle=""):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(0.12))
    bar.fill.solid()
    bar.fill.fore_color.rgb = ORANGE
    bar.line.fill.background()
    _text(s, 0.6, 0.35, 12, 0.8, title, 28, True)
    if subtitle:
        _text(s, 0.6, 1.05, 12, 0.5, subtitle, 16, False, GREY)
    return s


def build_deck(out_path: Path):
    ex = ROOT / "esempi" / "report-esempio"
    moderna = json.loads((ex / "aurora_newsletter_moderna" / "report.json").read_text(encoding="utf-8"))
    runs = list(csv.DictReader((ROOT / "metrics" / "runs.csv").open(encoding="utf-8")))
    avg_s = statistics.mean(float(r["secondi_totali"]) for r in runs) if runs else 0
    bench = run_bench(ROOT / "esempi" / "golden")
    collected = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=ROOT,
                               capture_output=True, text=True).stdout
    m = re.search(r"(\d+) tests? collected", collected)
    n_tests = m.group(1) if m else "?"

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)

    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY
    bg.line.fill.background()
    _text(s, 0.8, 2.2, 11.5, 1.6, "Un agente AI che verifica le email di Marketing Cloud su tutti i provider di posta", 38, True, PRGB(255, 255, 255))
    _text(s, 0.8, 4.4, 11.5, 0.6, "Obiettivo What 2 – automazione di un'attività progettuale con l'AI", 20, False, ORANGE)
    _text(s, 0.8, 5.2, 11.5, 0.6, "Luca Vitale · Team Marketing Cloud", 16, False, PRGB(0xC9, 0xD3, 0xD8))

    s = _new(prs, "Il problema: la verifica multi-provider è manuale", "Prima di ogni campagna, per ogni email")
    steps = ["Invio di test a più caselle (Gmail, Outlook, Yahoo, iCloud…)", "Apertura su desktop e mobile, client per client",
             "Confronto dei layout e screenshot", "Controllo di link, immagini, AMPscript, disiscrizione",
             "Report con i problemi e correzioni, poi nuovo ciclo"]
    for n, t in enumerate(steps):
        _rect(s, 0.8, 1.9 + n * 0.95, 0.7, 0.7, ORANGE, str(n + 1), 20)
        _text(s, 1.7, 1.95 + n * 0.95, 7.2, 0.7, t, 19)
    _rect(s, 9.3, 2.2, 3.4, 2.4, NAVY, "Ripetitivo, lungo, soggetto a dimenticanze", 20)
    _text(s, 9.3, 4.9, 3.4, 1.2, "Tempo manuale: da misurare (baseline)", 14, False, GREY, PP_ALIGN.CENTER)

    s = _new(prs, "La soluzione: un comando, tutto il processo", "python -m email_qa agent \"mc:name:Newsletter\" --links --seed --upload")
    flow = ["Asset in Content Builder", "Analisi con regole Can I email", "Anteprime per client", "Invio reale su caselle seed", "Report su SharePoint"]
    for n, t in enumerate(flow):
        _rect(s, 0.5 + n * 2.5, 2.3, 2.2, 1.3, NAVY, t, 15)
        if n < len(flow) - 1:
            _text(s, 2.65 + n * 2.5, 2.55, 0.4, 0.6, "➜", 24, True, ORANGE)
    _rect(s, 3.0, 4.4, 7.3, 1.0, ORANGE, "Modello AI (Ollama in locale o Azure OpenAI): decide gli strumenti, propone correzioni, scrive il commento", 16)
    _text(s, 0.8, 5.8, 11.8, 0.9, "Integrazioni: Marketing Cloud (REST) · Microsoft 365 (Graph: SharePoint e caselle) · IMAP per Gmail/Yahoo/iCloud", 16, False, GREY)

    s = _new(prs, "Accuratezza: le regole decidono, l'AI spiega", "Tre protezioni contro gli errori del modello")
    for n, (h, t) in enumerate([("Fatti deterministici", "Problemi, gravità e client vengono dal motore di regole basato su ~125 funzionalità Can I email."),
                                ("Correzioni verificate", "Una correzione dell'AI è accettata solo se la nuova analisi ha meno problemi e nessun problema nuovo."),
                                ("ID controllati", "I riferimenti dell'AI a problemi inesistenti vengono scartati; se l'AI non risponde il report esce lo stesso.")]):
        _rect(s, 0.7 + n * 4.1, 2.0, 3.8, 0.9, NAVY, h, 18)
        _text(s, 0.7 + n * 4.1, 3.1, 3.8, 2.6, t, 17)

    s = _new(prs, "Demo 1 – esito per client", "Newsletter Aurora Outdoor “moderna” (flexbox, position, sfondo CSS, WebP…)")
    labels = {"gmail": "Gmail", "outlook_desktop": "Outlook desktop", "outlook_web": "Outlook web", "apple_mail": "Apple Mail", "yahoo": "Yahoo"}
    for n, (c, v) in enumerate(moderna["verdicts"].items()):
        _rect(s, 0.7 + n * 2.45, 2.1, 2.25, 1.6, {"OK": OK, "ATTENZIONE": WARN, "KO": KO}[v], f"{labels[c]}\n{v}", 18)
    sm = moderna["summary"]
    _text(s, 0.7, 4.2, 12, 1.0, f"{sm['alta']} problemi di gravità alta · {sm['media']} media · {sm['bassa']} bassa", 24, True)
    _text(s, 0.7, 5.1, 12, 1.5, ["Ogni problema ha: client coinvolti, esempio nel codice, come correggerlo e il link alla fonte.",
                                 "Elaborazione di analisi + 9 anteprime: circa 2,5 secondi."], 17, False, GREY)

    s = _new(prs, "Demo 2 – la stessa email in due client", "Anteprime emulate: ciò che il client non supporta viene rimosso")
    for n, (name, cap, crop) in enumerate([("apple_mail_desktop.jpg", "Apple Mail", (100, 0, 700, 640)),
                                           ("outlook_desktop_desktop.jpg", "Outlook desktop (motore Word)", (0, 0, 600, 640))]):
        _image(s, ex / "aurora_newsletter_moderna" / "screens" / name, 0.9 + n * 6.2, 1.7, 5.6, 4.7, crop)
        _text(s, 0.9 + n * 6.2, 6.5, 5.6, 0.5, cap, 16, True, NAVY, PP_ALIGN.CENTER)

    s = _new(prs, "Demo 3 – errore AMPscript (“rompi e ripara”)", "Togliendo un %%[ ENDIF ]%% dalla newsletter di primavera")
    _rect(s, 0.8, 2.0, 11.7, 1.0, KO, "ALTA · IF/ENDIF non bilanciati: trovati 2 IF e 1 ENDIF", 20)
    _text(s, 0.8, 3.3, 11.7, 3.2, ["L'anteprima di Marketing Cloud mostrerebbe un errore di sintassi: l'agente lo intercetta prima, senza aprire la UI.",
                                   "Controlli analoghi: blocchi %%[ ]%% non chiusi, FOR/NEXT, variabili mai valorizzate, link di disiscrizione e indirizzo del mittente assenti."], 20)

    s = _new(prs, "Integrazione con Marketing Cloud e Microsoft 365", "Dal Content Builder al report su SharePoint, senza passaggi manuali")
    for n, (h, t) in enumerate([("Marketing Cloud", "Lettura dell'asset (REST) · invio di test con Transactional Messaging"),
                                ("Microsoft 365", "Caselle seed via Graph · upload del report su SharePoint · notifica opzionale"),
                                ("Altri provider", "Gmail, Yahoo, iCloud via IMAP: arrivo, spam, SPF/DKIM/DMARC")]):
        _rect(s, 0.7 + n * 4.1, 2.0, 3.8, 0.9, NAVY, h, 18)
        _text(s, 0.7 + n * 4.1, 3.1, 3.8, 2.4, t, 17)
    _text(s, 0.7, 5.6, 12, 1, "Credenziali in variabili d'ambiente o secret · permessi minimi (Sites.Selected, caselle seed) · uso sul PC oppure online (GitHub Actions).", 16, False, GREY)

    s = _new(prs, "Risultati", "Misure effettuate in fase di sviluppo")
    rows = [("Accuratezza sul golden set", f"{bench['casi_corretti']}/{bench['casi']} email · precisione {bench['precisione_pct']:.0f}% · richiamo {bench['richiamo_pct']:.0f}%"),
            ("Test automatici", f"{n_tests} test, nessuna chiamata di rete reale"),
            ("Tempo di elaborazione automatica", f"{avg_s:.1f} s in media ({len(runs)} esecuzioni, analisi + 9 anteprime)"),
            ("Riduzione del tempo operatore", "[da completare con la baseline manuale: sezione «Tempo risparmiato» del run]"),
            ("Validazione su client e tenant reali", "[da completare: caselle seed, asset Marketing Cloud, SharePoint]")]
    for n, (a, b) in enumerate(rows):
        _rect(s, 0.7, 1.9 + n * 1.0, 4.3, 0.8, NAVY if n < 3 else ORANGE, a, 15)
        _text(s, 5.2, 1.95 + n * 1.0, 7.5, 0.8, b, 17)

    s = _new(prs, "Limiti e prossimi passi")
    _text(s, 0.7, 1.5, 12, 3.6, ["Le anteprime sono emulazioni: non sostituiscono il controllo sul client reale per le campagne critiche.",
                                 "L'AMPscript non è eseguito in anteprima: la personalizzazione reale si vede con l'invio di test.",
                                 "Il golden set va ampliato con le email reali delle campagne: ogni errore diventa un caso di regressione.",
                                 "Riuso: asset parametrico (config.yaml), dati di compatibilità aggiornabili con un comando."], 19)
    _rect(s, 0.7, 5.3, 12, 1.0, ORANGE, "Domande e prova dal vivo: python -m email_qa check <file.html>", 20)
    prs.save(out_path)


def main():
    docs = ROOT / "docs"
    markdown_to_docx(docs / "LINEE_GUIDA_UTILIZZO.md", docs / "LINEE_GUIDA_UTILIZZO.docx")
    markdown_to_docx(docs / "GUIDA_COMPLETA.md", docs / "GUIDA_COMPLETA.docx")
    build_deck(docs / "PRESENTAZIONE_TEAM.pptx")
    print("Creati LINEE_GUIDA_UTILIZZO.docx, GUIDA_COMPLETA.docx e PRESENTAZIONE_TEAM.pptx in", docs)


if __name__ == "__main__":
    main()
