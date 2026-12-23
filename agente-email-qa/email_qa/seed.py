"""Verifica di consegna sulle caselle seed (Gmail, Outlook.com, Yahoo, iCloud, Microsoft 365...).

Cosa controlla: il messaggio e' arrivato? In posta in arrivo o spam? SPF/DKIM/DMARC superati?
Cosa NON controlla: l'aspetto grafico dentro l'interfaccia del singolo provider (per quello
servono l'emulazione dei client o uno strumento di rendering reale come Litmus / Email on Acid).
"""
from __future__ import annotations

import imaplib
import re
import time
from datetime import datetime, timezone
from email import message_from_bytes
from email.header import decode_header, make_header
from email.utils import parsedate_to_datetime

from .graph import GraphError
from .models import Finding, SeedResult

IMAP_TIMEOUT = 30
FINAL_ERRORS = (RuntimeError, GraphError, imaplib.IMAP4.error)

SPAM_FOLDERS = {"gmail": "[Gmail]/Spam", "yahoo": "Bulk", "outlook": "Junk", "icloud": "Junk"}


def parse_auth(text: str) -> dict:
    out = {}
    for key in ("spf", "dkim", "dmarc"):
        m = re.search(rf"\b{key}=(\w+)", text or "", re.I)
        out[key] = m.group(1).lower() if m else ""
    return out


def _matches(subject: str, needle: str) -> bool:
    return needle.lower() in (subject or "").lower() if needle else True


def check_graph(graph, mbox: dict, since: datetime, subject_contains: str):
    since_iso = since.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for folder, label in (("inbox", "inbox"), ("junkemail", "spam")):
        for msg in graph.list_messages(mbox["user"], folder, since_iso):
            if not _matches(msg.get("subject", ""), subject_contains):
                continue
            headers = " ".join(f"{h.get('name')}: {h.get('value')}" for h in msg.get("internetMessageHeaders") or []
                               if (h.get("name") or "").lower() == "authentication-results")
            auth = parse_auth(headers)
            body = (msg.get("body") or {}).get("content", "")
            return SeedResult(mbox["name"], mbox.get("provider", "Microsoft 365"), True, label, msg.get("subject", ""),
                              msg.get("receivedDateTime", ""), len(body.encode("utf-8")), **auth)
    return None


def check_imap(mbox: dict, since: datetime, subject_contains: str, factory=imaplib.IMAP4_SSL):
    conn = factory(mbox["host"], timeout=IMAP_TIMEOUT)
    try:
        conn.login(mbox["user"], mbox["password"])
        spam = mbox.get("spam_folder") or SPAM_FOLDERS.get(mbox.get("provider_key", ""), "Spam")
        for folder, label in ((mbox.get("inbox_folder", "INBOX"), "inbox"), (spam, "spam")):
            typ, _ = conn.select(f'"{folder}"', readonly=True)
            if typ != "OK":
                continue
            typ, data = conn.search(None, "SINCE", since.astimezone(timezone.utc).strftime("%d-%b-%Y"))
            if typ != "OK" or not data or not data[0]:
                continue
            for mid in reversed(data[0].split()[-30:]):
                typ, parts = conn.fetch(mid, "(RFC822.SIZE BODY.PEEK[HEADER])")
                if typ != "OK":
                    continue
                raw = next((p for p in parts if isinstance(p, tuple)), None)
                if not raw:
                    continue
                msg = message_from_bytes(raw[1])
                subject = str(make_header(decode_header(msg.get("Subject", ""))))
                try:
                    received = parsedate_to_datetime(msg.get("Date"))
                    if received.tzinfo is None:
                        received = received.replace(tzinfo=timezone.utc)
                except (TypeError, ValueError):
                    received = None
                if (received and received < since) or not _matches(subject, subject_contains):
                    continue
                size = re.search(rb"RFC822\.SIZE (\d+)", raw[0])
                auth = parse_auth(" ".join(msg.get_all("Authentication-Results", [])))
                return SeedResult(mbox["name"], mbox.get("provider", mbox["name"]), True, label, subject,
                                  received.isoformat() if received else "", int(size.group(1)) if size else 0, **auth)
        return None
    finally:
        try:
            conn.logout()
        except Exception:  # noqa: BLE001
            pass


def wait_for_delivery(mailboxes: list, since: datetime, subject_contains: str, wait_seconds: float,
                      poll_seconds: float, graph=None, imap_factory=imaplib.IMAP4_SSL,
                      sleep=time.sleep, monotonic=time.monotonic) -> list:
    pending = {m["name"]: m for m in mailboxes}
    results, last_error = {}, {}
    deadline = monotonic() + wait_seconds
    while True:
        for name, mbox in list(pending.items()):
            try:
                if mbox.get("kind", "imap") == "graph":
                    if graph is None:
                        raise RuntimeError("Microsoft 365 non configurato")
                    res = check_graph(graph, mbox, since, subject_contains)
                else:
                    res = check_imap(mbox, since, subject_contains, imap_factory)
            except FINAL_ERRORS as exc:   # credenziali o configurazione errate: inutile riprovare
                results[name] = SeedResult(name, mbox.get("provider", name), False, note=f"errore: {type(exc).__name__}")
                del pending[name]
                continue
            except Exception as exc:  # noqa: BLE001 - errore di rete transitorio: si riprova fino alla scadenza
                last_error[name] = type(exc).__name__
                continue
            if res:
                results[name] = res
                del pending[name]
        if not pending or monotonic() >= deadline:
            break
        sleep(poll_seconds)
    for name, mbox in pending.items():
        note = f"errore: {last_error[name]}" if name in last_error else "non ricevuto entro il tempo massimo"
        results[name] = SeedResult(name, mbox.get("provider", name), False, note=note)
    return [results[m["name"]] for m in mailboxes]


def seed_findings(results: list) -> list:
    out = []
    for r in results:
        if not r.found:
            out.append(Finding("S-NON-RICEVUTA", "alta", f"Email non ricevuta su {r.provider}",
                               f"{r.mailbox}: {r.note or 'nessun messaggio trovato'}.",
                               "Controlla invio, esclusioni/suppression list e reputazione del mittente.",
                               kind="seed", snippet=r.mailbox, id=f"S-NON-RICEVUTA:{r.mailbox}"))
            continue
        if r.folder == "spam":
            out.append(Finding("S-SPAM", "alta", f"Email finita in spam su {r.provider}",
                               f"{r.mailbox}: il messaggio e' nella cartella spam.",
                               "Verifica autenticazione (SPF/DKIM/DMARC), contenuto e reputazione del dominio mittente.",
                               kind="seed", snippet=r.mailbox, id=f"S-SPAM:{r.mailbox}"))
        bad = [f"{k.upper()}={v}" for k, v in (("spf", r.spf), ("dkim", r.dkim), ("dmarc", r.dmarc)) if v and v != "pass"]
        if bad:
            out.append(Finding("S-AUTH", "alta", f"Autenticazione non superata su {r.provider}",
                               f"{r.mailbox}: " + ", ".join(bad) + ".",
                               "Configura/allinea SPF, DKIM e DMARC del dominio mittente (Sender Authentication Package).",
                               kind="seed", snippet=r.mailbox, id=f"S-AUTH:{r.mailbox}"))
    return out
