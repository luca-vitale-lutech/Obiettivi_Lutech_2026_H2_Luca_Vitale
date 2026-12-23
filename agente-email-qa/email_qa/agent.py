"""Agente AI: un modello linguistico pilota gli strumenti di controllo e commenta i risultati.

Principio di progetto: i FATTI (problemi, gravita', client) li producono solo gli strumenti
deterministici. L'AI decide l'ordine delle operazioni, propone correzioni (verificate dal motore
di regole prima di essere accettate) e scrive il commento finale. Gli ID citati dall'AI sono
controllati: quelli inesistenti vengono scartati.
"""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path

from .llm import LLMClient, LLMError

SYSTEM_PROMPT = """Sei l'agente "Email QA" del team Marketing Cloud di Lutech. Verifichi che un'email HTML sia corretta e leggibile nei principali provider di posta (Gmail, Outlook desktop e web, Apple Mail, Yahoo) senza intervento manuale.

Regole inderogabili:
1. I fatti (problemi, gravita', client coinvolti) provengono SOLO dagli strumenti. Non inventare problemi e non citare ID che non hai ricevuto.
2. Ordine di lavoro: analyze_email, render_previews, check_links (solo se l'email ha link https reali), review_previews (se disponibile), eventuali correzioni con apply_fixes, render_previews con fixed=true se hai applicato correzioni, infine write_report.
3. apply_fixes: solo modifiche minime e sicure a HTML/CSS. Usa search_source/read_source per copiare il testo ESATTO da sostituire (deve comparire una sola volta). Non toccare AMPscript, personalizzazioni %%...%% o link di tracciamento. Se non sei sicuro, non correggere e spiega nel commento.
4. Non dichiarare mai che l'email e' a posto senza aver chiamato analyze_email e render_previews.
5. Termina SEMPRE con write_report: summary = al massimo 6 frasi in italiano per il responsabile della campagna (rischio principale, client peggiori, cosa fare); comments = un commento per ogni ID di gravita' alta o media con la correzione concreta.
Rispondi sempre in italiano."""

TOOLS = [
    {"type": "function", "function": {"name": "analyze_email", "description": "Analizza l'HTML con il motore di regole e restituisce i problemi trovati e l'esito per client.", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "render_previews", "description": "Genera le anteprime emulate per client e dimensione schermo.", "parameters": {"type": "object", "properties": {"fixed": {"type": "boolean", "description": "true per renderizzare la versione corretta con apply_fixes"}}}}},
    {"type": "function", "function": {"name": "check_links", "description": "Verifica che link e immagini https rispondano (richiede rete).", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "send_seed_test", "description": "Invia l'email dalle caselle di test reali via Marketing Cloud e verifica ricezione, cartella e SPF/DKIM/DMARC. Lento (minuti).", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "search_source", "description": "Cerca un testo nell'HTML sorgente e restituisce estratti esatti.", "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}},
    {"type": "function", "function": {"name": "read_source", "description": "Legge una porzione dell'HTML sorgente (max 3000 caratteri).", "parameters": {"type": "object", "properties": {"offset": {"type": "integer"}, "length": {"type": "integer"}}, "required": ["offset"]}}},
    {"type": "function", "function": {"name": "apply_fixes", "description": "Applica sostituzioni di testo esatte all'HTML. Il motore le accetta solo se riducono i problemi senza crearne di nuovi.", "parameters": {"type": "object", "properties": {"patches": {"type": "array", "items": {"type": "object", "properties": {"find": {"type": "string"}, "replace": {"type": "string"}, "reason": {"type": "string"}}, "required": ["find", "replace"]}}}, "required": ["patches"]}}},
    {"type": "function", "function": {"name": "review_previews", "description": "Chiede a un modello con visione di commentare le anteprime (osservazioni non verificate).", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "write_report", "description": "Genera il report finale. Chiamalo per ultimo.", "parameters": {"type": "object", "properties": {"summary": {"type": "string"}, "comments": {"type": "object", "additionalProperties": {"type": "string"}}}, "required": ["summary"]}}},
]


def _clip(text, n):
    text = re.sub(r"\s+", " ", str(text)).strip()
    return text if len(text) <= n else text[:n] + "..."


class EmailQAAgent:
    def __init__(self, session, llm: LLMClient, max_steps: int = 14, vision: bool = False):
        self.s, self.llm, self.max_steps, self.vision = session, llm, max_steps, vision
        self.done = False
        self.calls: list = []

    # -- strumenti ---------------------------------------------------------------------------
    def _t_analyze_email(self, **_):
        self.s.analyze()
        findings = self.s.findings
        return {
            "esito_per_client": self.s.verdicts(after_fix=bool(self.s.fixed_html)),
            "totali": {sev: sum(1 for f in findings if f.severity == sev) for sev in ("alta", "media", "bassa")},
            "problemi": [{"id": f.id, "gravita": f.severity, "titolo": f.title, "dettaglio": _clip(f.detail, 220),
                          "client": list(f.client_severity) or "tutti", "occorrenze": f.count,
                          "correzione_suggerita": _clip(f.fix, 200), "esempio": _clip(f.snippet, 140)}
                         for f in findings[:40]],
        }

    def _t_render_previews(self, fixed=False, **_):
        if fixed and not self.s.fixed_html:
            return {"errore": "nessuna correzione accettata: niente da renderizzare"}
        shots = self.s.render(fixed=bool(fixed))
        if not shots:
            return {"errore": "rendering non riuscito", "note": self.s.notes[-1:] if self.s.notes else []}
        return {"anteprime": [x.label for x in shots]}

    def _t_check_links(self, **_):
        results = self.s.check_links()
        bad = [r for r in results if r["status"] >= 400 or r["status"] == 0]
        return {"controllati": len(results), "problematici": bad[:10]}

    def _t_send_seed_test(self, **_):
        try:
            res = self.s.seed_test()
        except Exception as exc:  # noqa: BLE001
            return {"errore": str(exc)}
        return {"risultati": [r.to_dict() for r in res]}

    def _t_search_source(self, query="", **_):
        html, out = self.s.html, []
        for m in re.finditer(re.escape(query), html, re.I):
            out.append({"offset": m.start(), "estratto": html[max(0, m.start() - 120): m.end() + 200]})
            if len(out) >= 4:
                break
        return {"risultati": out} if out else {"risultati": [], "nota": "nessuna corrispondenza"}

    def _t_read_source(self, offset=0, length=2000, **_):
        length = max(1, min(int(length or 2000), 3000))
        return {"testo": self.s.html[int(offset): int(offset) + length], "dimensione_totale": len(self.s.html)}

    def _t_apply_fixes(self, patches=None, **_):
        return self.s.apply_patches(patches or [])

    def _t_review_previews(self, **_):
        if not self.vision:
            return {"errore": "revisione visiva non abilitata (llm.vision: false)"}
        if not self.s.screens:
            return {"errore": "genera prima le anteprime con render_previews"}
        wanted = ["apple_mail_desktop", "outlook_desktop_desktop", "gmail_mobile", "yahoo_mobile"]
        picked = [x for w in wanted for x in self.s.screens if Path(x.path).stem == w][:4]
        content = [{"type": "text", "text": "Sono anteprime emulate della stessa email in client diversi. Elenca in italiano, in massimo 5 punti, "
                                            "le anomalie visive evidenti (testo illeggibile, elementi mancanti o sovrapposti, layout rotto) indicando il client."}]
        for x in picked:
            b64 = base64.b64encode(Path(x.path).read_bytes()).decode("ascii")
            content.append({"type": "text", "text": f"Anteprima: {x.label}"})
            content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})
        try:
            with self.s.timer.phase("ai"):
                msg = self.llm.chat([{"role": "user", "content": content}])
        except LLMError as exc:
            return {"errore": str(exc)}
        self.s.ai["visual_notes"] = msg.get("content") or ""
        return {"osservazioni_non_verificate": self.s.ai["visual_notes"]}

    def _t_write_report(self, summary="", comments=None, **_):
        if not self.s.analyzed:
            self._t_analyze_email()
        if not self.s.rendered:
            self.s.render()
        if self.s.fixed_html and not self.s.screens_fixed:
            self.s.render(fixed=True)
        valid = {f.id for f in self.s.base_findings} | {f.id for f in self.s.findings}
        comments = comments if isinstance(comments, dict) else {}
        good = {k: str(v) for k, v in comments.items() if k in valid}
        self.s.ai.update({"summary": str(summary), "comments": good, "model": self.llm.model,
                          "invalid_ids": sorted(set(comments) - valid)})
        self.done = True
        return {"stato": "report generato"}

    # -- ciclo dell'agente -----------------------------------------------------------------
    def _dispatch(self, name: str, args: dict) -> dict:
        fn = getattr(self, f"_t_{name}", None)
        if fn is None:
            return {"errore": f"strumento sconosciuto: {name}"}
        try:
            return fn(**(args if isinstance(args, dict) else {}))
        except TypeError as exc:
            return {"errore": f"argomenti non validi: {exc}"}
        except Exception as exc:  # noqa: BLE001 - l'errore torna al modello come risultato dello strumento
            return {"errore": f"{type(exc).__name__}: {exc}"}

    def run(self) -> dict:
        s = self.s
        goal = (f"Verifica l'email '{s.name}' (sorgente: {s.source or 'file locale'}, {len(s.html)} caratteri) "
                f"sui client: {', '.join(s.kb['clients'][c] for c in s.clients)}.")
        messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": goal}]
        nudged = False
        error = ""
        for step in range(1, self.max_steps + 1):
            try:
                with s.timer.phase("ai"):
                    msg = self.llm.chat(messages, TOOLS)
            except LLMError as exc:
                error = str(exc)
                break
            messages.append({k: v for k, v in msg.items() if v is not None})
            calls = msg.get("tool_calls") or []
            if not calls:
                if self.done:
                    break
                if not nudged:
                    nudged = True
                    messages.append({"role": "user", "content": "Completa il lavoro: chiama gli strumenti necessari e termina con write_report."})
                    continue
                s.ai["summary"] = (msg.get("content") or "").strip()
                break
            for call in calls:
                fn = call.get("function", {})
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except json.JSONDecodeError:
                    args = {}
                result = self._dispatch(fn.get("name", ""), args)
                self.calls.append(fn.get("name", ""))
                messages.append({"role": "tool", "tool_call_id": call.get("id", ""),
                                 "content": json.dumps(result, ensure_ascii=False)})
            if self.done:
                break
        if not self.done:
            # il modello non ha chiamato write_report: la parte deterministica viene comunque completata
            s.notes.append("L'agente AI non ha completato il report" + (f" ({error})" if error else "")
                           + ": rapporto prodotto in modalita' deterministica.")
            if not s.analyzed:
                s.analyze()
            if not s.rendered:
                s.render()
            s.ai.setdefault("model", self.llm.model)
        return {"steps": len(self.calls), "tools": self.calls, "completed_by_ai": self.done, "error": error}
