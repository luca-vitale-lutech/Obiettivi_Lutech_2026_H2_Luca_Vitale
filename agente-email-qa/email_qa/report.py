"""Generazione del report: HTML autonomo (immagini incorporate), Markdown e JSON."""
from __future__ import annotations

import base64
import json
import re
from datetime import datetime
from html import escape
from pathlib import Path

from .analyzer import summarize

SEV_LABEL = {"alta": "ALTA", "media": "MEDIA", "bassa": "BASSA"}
VERDICT_CLASS = {"OK": "ok", "ATTENZIONE": "warn", "KO": "ko"}
SUPPORT_LABEL = {"y": "si", "a": "parziale", "n": "NO", "u": "?"}
_CODE_SPAN = re.compile(r"(`[^`]*`)")


def _md(text, cell: bool = False) -> str:
    """Testo per il Markdown: i tag citati (<td>, <link>…) restano testo invece di diventare HTML su GitHub."""
    text = " ".join(str(text).split()) if cell else str(text)
    parts = _CODE_SPAN.split(text)
    for i in range(0, len(parts), 2):   # fuori dagli span di codice
        parts[i] = parts[i].replace("<", "\\<")
    out = "".join(parts)
    return out.replace("|", "\\|") if cell else out

CSS = """
body{font-family:Arial,Helvetica,sans-serif;margin:0;background:#f2f4f5;color:#1d2b36}
.wrap{max-width:1100px;margin:0 auto;padding:24px}
h1{margin:0 0 4px 0;font-size:26px}h2{margin:32px 0 12px 0;font-size:19px;border-bottom:2px solid #1f3a4d;padding-bottom:4px}
.meta{color:#52616b;font-size:13px}
.cards{display:flex;flex-wrap:wrap;gap:12px;margin-top:16px}
.card{flex:1 1 170px;background:#fff;border-radius:8px;padding:14px;border-top:6px solid #999;box-shadow:0 1px 3px rgba(0,0,0,.12)}
.card.ok{border-color:#2e9e5b}.card.warn{border-color:#e0a100}.card.ko{border-color:#d33b3b}
.card b{display:block;font-size:13px;color:#52616b}.card span{font-size:22px;font-weight:bold}
table{border-collapse:collapse;width:100%;background:#fff;font-size:13px}
th,td{border:1px solid #d5dbdf;padding:7px 9px;text-align:left;vertical-align:top}th{background:#1f3a4d;color:#fff}
.sev{font-weight:bold;border-radius:4px;padding:2px 7px;color:#fff;white-space:nowrap}
.sev.alta{background:#d33b3b}.sev.media{background:#e0a100}.sev.bassa{background:#6b7c88}
.y{background:#e3f5ea}.a{background:#fff4d1}.n{background:#fbdcdc;font-weight:bold}
code,pre{background:#eef1f3;border-radius:4px;font-size:12px}pre{padding:8px;overflow:auto;white-space:pre-wrap}
.shots{display:flex;flex-wrap:wrap;gap:12px}.shot{background:#fff;padding:8px;border-radius:8px;box-shadow:0 1px 3px rgba(0,0,0,.12)}
.shot img{display:block;max-width:100%;max-height:640px;object-fit:contain;border:1px solid #d5dbdf}
.shot.mobile{flex:0 0 290px}.shot.desktop{flex:1 1 420px}.shot figcaption{font-size:12px;margin-top:6px;color:#52616b}
.ai{background:#fff;border-left:6px solid #5b4bd6;padding:12px 16px;border-radius:4px}
.note{background:#fff8e1;border-left:6px solid #e0a100;padding:8px 12px;margin:8px 0;font-size:13px}
"""


def _img(path: str) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(Path(path).read_bytes()).decode("ascii")


def _clients_label(session, f) -> str:
    labels = session.kb["clients"]
    if f.client_severity:
        return ", ".join(labels[c] for c in f.client_severity if c in labels)
    return "tutti"


def _shots_html(s, shots, title: str) -> list:
    labels = s.kb["clients"]
    out = [f"<h3>{escape(title)}</h3><div class='shots'>"]
    for sh in shots:
        out.append(f"<figure class='shot {sh.viewport}'><img src='{_img(sh.path)}' alt='{escape(sh.label)}'>"
                   f"<figcaption>{escape(labels[sh.client])} · {sh.viewport}{' · dark mode' if sh.dark else ''}</figcaption></figure>")
    out.append("</div>")
    return out


def render_html(s) -> str:
    labels = s.kb["clients"]
    base = s.base_findings
    fixed = bool(s.fixed_html)
    remaining = {f.rule for f in s.findings}
    verdicts = s.verdicts()
    counts = summarize(base)
    out = [f"<!DOCTYPE html><html lang='it'><head><meta charset='utf-8'><title>Report QA email - {escape(s.name)}</title>",
           f"<style>{CSS}</style></head><body><div class='wrap'>",
           f"<h1>Report QA email: {escape(s.name)}</h1>",
           f"<div class='meta'>Generato il {datetime.now():%d/%m/%Y %H:%M} · sorgente: {escape(s.source or 'file locale')} · "
           f"modalita': {escape(s.mode)} · base di conoscenza Can I email del {escape(s.kb.get('generated', ''))}</div>"]
    out.append("<h2>Esito per client di posta</h2><div class='cards'>")
    for c in s.clients:
        v = verdicts[c]
        out.append(f"<div class='card {VERDICT_CLASS[v]}'><b>{escape(labels[c])}</b><span>{v}</span></div>")
    out.append("</div>")
    if fixed:
        after = s.verdicts(after_fix=True)
        out.append("<h3>Dopo le correzioni proposte e verificate</h3><div class='cards'>")
        for c in s.clients:
            out.append(f"<div class='card {VERDICT_CLASS[after[c]]}'><b>{escape(labels[c])}</b><span>{after[c]}</span></div>")
        out.append("</div>")
    out.append(f"<p>Problemi trovati: <b>{counts['alta']}</b> alta · <b>{counts['media']}</b> media · "
               f"<b>{counts['bassa']}</b> bassa. <i>KO</i> = almeno un problema di gravita' alta su quel client; "
               f"<i>ATTENZIONE</i> = almeno uno di gravita' media.</p>")
    for n in s.notes:
        out.append(f"<div class='note'>{escape(n)}</div>")

    if s.ai.get("summary"):
        out.append("<h2>Commento dell'agente AI</h2><div class='ai'>")
        out.append(f"<p>{escape(s.ai['summary'])}</p>")
        if s.ai.get("visual_notes"):
            out.append(f"<p><b>Osservazioni sulle anteprime (non verificate):</b> {escape(s.ai['visual_notes'])}</p>")
        out.append("<p class='meta'>Il commento e' redatto dall'AI; l'elenco dei problemi qui sotto e' prodotto dal motore di regole "
                   "(deterministico) e fa fede.</p></div>")

    out.append("<h2>Problemi rilevati</h2>")
    if not base:
        out.append("<p>Nessun problema rilevato dal motore di regole.</p>")
    else:
        out.append("<table><tr><th>ID</th><th>Gravita'</th><th>Problema</th><th>Client coinvolti</th><th>Occ.</th><th>Come correggere</th></tr>")
        comments = s.ai.get("comments", {})
        for f in base:
            extra = ""
            if f.snippet:
                extra += f"<details><summary>esempio</summary><pre>{escape(f.snippet)}</pre></details>"
            if comments.get(f.id):
                extra += f"<div class='ai' style='margin-top:6px'><b>AI:</b> {escape(comments[f.id])}</div>"
            if fixed:
                extra += "<div class='meta'>Stato dopo la correzione: " + ("<b>residuo</b>" if f.rule in remaining else "<b>risolto</b>") + "</div>"
            src = f" <a href='{escape(f.source)}'>fonte</a>" if f.source else ""
            out.append(f"<tr><td>{escape(f.id)}</td><td><span class='sev {f.severity}'>{SEV_LABEL[f.severity]}</span></td>"
                       f"<td><b>{escape(f.title)}</b><br>{escape(f.detail)}{extra}</td>"
                       f"<td>{escape(_clients_label(s, f))}</td><td>{f.count}</td><td>{escape(f.fix)}{src}</td></tr>")
        out.append("</table>")

    compat = [f for f in base if f.kind == "compat"]
    if compat:
        out.append("<h2>Matrice di compatibilita'</h2><table><tr><th>Funzionalita'</th>"
                   + "".join(f"<th>{escape(labels[c])}</th>" for c in s.clients) + "</tr>")
        from .kb import support
        for f in compat:
            cells = "".join(f"<td class='{support(s.kb, f.rule, c)}'>{SUPPORT_LABEL[support(s.kb, f.rule, c)]}</td>" for c in s.clients)
            out.append(f"<tr><td>{escape(f.title)}</td>{cells}</tr>")
        out.append("</table>")

    if s.screens:
        out.append("<h2>Anteprime per client (emulazione)</h2>"
                   "<div class='note'>Le anteprime sono un'emulazione basata sui dati di compatibilita': rimuovono cio' che il client non "
                   "supporta. Non sostituiscono la verifica sul client reale. L'AMPscript non e' eseguito in anteprima.</div>")
        out.extend(_shots_html(s, s.screens, "Email originale"))
        if s.screens_fixed:
            out.extend(_shots_html(s, s.screens_fixed, "Email corretta"))

    if s.seed_results:
        out.append("<h2>Invio reale sulle caselle di test</h2><table><tr><th>Casella</th><th>Provider</th><th>Ricevuta</th>"
                   "<th>Cartella</th><th>SPF</th><th>DKIM</th><th>DMARC</th><th>Dimensione</th></tr>")
        for r in s.seed_results:
            out.append(f"<tr><td>{escape(r.mailbox)}</td><td>{escape(r.provider)}</td><td>{'si' if r.found else 'NO ' + escape(r.note)}</td>"
                       f"<td>{escape(r.folder)}</td><td>{escape(r.spf)}</td><td>{escape(r.dkim)}</td><td>{escape(r.dmarc)}</td>"
                       f"<td>{r.size_bytes / 1024:.0f} KB</td></tr>")
        out.append("</table>")

    if s.fix_log:
        out.append("<h2>Correzioni applicate e verificate</h2><table><tr><th>Prima</th><th>Dopo</th><th>Motivo</th></tr>")
        for p in s.fix_log:
            out.append(f"<tr><td><code>{escape(p['find'])}</code></td><td><code>{escape(p['replace'])}</code></td><td>{escape(p['motivo'])}</td></tr>")
        out.append("</table><p class='meta'>Ogni correzione e' stata accettata solo dopo una nuova analisi che ha confermato "
                   "meno problemi e nessun problema nuovo di gravita' media/alta. File: email.fixed.html</p>")

    out.append("<h2>Tempi</h2><table><tr><th>Fase</th><th>Secondi</th></tr>")
    for k, v in s.timer.phases.items():
        out.append(f"<tr><td>{escape(k)}</td><td>{v:.1f}</td></tr>")
    out.append(f"<tr><td><b>Totale</b></td><td><b>{s.timer.total:.1f}</b></td></tr></table>")
    out.append("</div></body></html>")
    return "".join(out)


def render_md(s) -> str:
    counts = summarize(s.base_findings)
    lines = [f"# Report QA email: {s.name}", "",
             f"Modalita': {s.mode} · {datetime.now():%d/%m/%Y %H:%M}", "", "## Esito per client", ""]
    for c, v in s.verdicts().items():
        lines.append(f"- {s.kb['clients'][c]}: **{v}**")
    lines += ["", f"Problemi: {counts['alta']} alta, {counts['media']} media, {counts['bassa']} bassa.", ""]
    if s.notes:
        lines += ["## Note", ""] + [f"- {_md(n)}" for n in s.notes] + [""]
    if s.ai.get("summary"):
        lines += ["## Commento AI", "", _md(s.ai["summary"]), ""]
    lines += ["## Problemi", "", "| ID | Gravita' | Problema | Come correggere |", "|---|---|---|---|"]
    for f in s.base_findings:
        lines.append(f"| {_md(f.id, True)} | {f.severity} | {_md(f'{f.title}: {f.detail}', True)} | {_md(f.fix, True)} |")
    return "\n".join(lines) + "\n"


def to_json(s) -> dict:
    return {
        "name": s.name, "source": s.source, "mode": s.mode, "clients": s.clients,
        "verdicts": s.verdicts(), "verdicts_after_fix": s.verdicts(after_fix=True) if s.fixed_html else {},
        "summary": summarize(s.base_findings),
        "summary_after_fix": summarize(s.findings) if s.fixed_html else {},
        "findings": [f.to_dict() for f in s.base_findings],
        "remaining_after_fix": [f.rule for f in s.findings] if s.fixed_html else [],
        "screens": [x.to_dict() for x in s.screens], "screens_fixed": [x.to_dict() for x in s.screens_fixed],
        "seed": [r.to_dict() for r in s.seed_results],
        "links": s.link_results, "fix_log": s.fix_log, "ai": s.ai, "notes": s.notes,
        "timings": {k: round(v, 2) for k, v in s.timer.phases.items()},
        "kb_generated": s.kb.get("generated", ""),
    }


def write_all(s) -> dict:
    out = Path(s.outdir)
    paths = {"html": out / "report.html", "md": out / "report.md", "json": out / "report.json"}
    paths["html"].write_text(render_html(s), encoding="utf-8")
    paths["md"].write_text(render_md(s), encoding="utf-8")
    paths["json"].write_text(json.dumps(to_json(s), indent=1, ensure_ascii=False), encoding="utf-8")
    if s.fixed_html:
        (out / "email.fixed.html").write_text(s.fixed_html, encoding="utf-8")
        (out / "fix.diff").write_text(s.diff(), encoding="utf-8")
        paths["fixed_html"] = out / "email.fixed.html"
    return {k: str(v) for k, v in paths.items()}
