# Report QA email: aurora_newsletter_primavera

Modalita': deterministico · 23/12/2026 11:38

## Esito per client

- Gmail (web + app): **OK**
- Outlook desktop (Windows, motore Word): **OK**
- Outlook.com / web: **OK**
- Apple Mail (macOS + iOS): **OK**
- Yahoo Mail (web + app): **OK**

Problemi: 0 alta, 0 media, 2 bassa.

## Problemi

| ID | Gravita' | Problema | Come correggere |
|---|---|---|---|
| css-at-media | bassa | Media query (@media): non supportato su: Outlook desktop (Windows, motore Word). | Il layout deve restare leggibile anche senza media query (larghezza 600px, testo >= 14px). |
| html-style | bassa | Blocco <style> nell'head: supporto parziale su: Gmail (web + app), Outlook desktop (Windows, motore Word). Nota: Partial. Not supported inside the `<body>`. Buggy. `<style>` elements need to be declared before their rules are used. | Inlinea gli stili essenziali sugli elementi (alcuni client scartano o limitano il <style>). |
