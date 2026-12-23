# Report QA email: aurora_newsletter_moderna

Modalita': deterministico · 23/12/2026 11:38

## Esito per client

- Gmail (web + app): **KO**
- Outlook desktop (Windows, motore Word): **KO**
- Outlook.com / web: **KO**
- Apple Mail (macOS + iOS): **ATTENZIONE**
- Yahoo Mail (web + app): **KO**

Problemi: 5 alta, 14 media, 6 bassa.

## Problemi

| ID | Gravita' | Problema | Come correggere |
|---|---|---|---|
| css-background-image | alta | Immagine di sfondo CSS: non supportato su: Outlook desktop (Windows, motore Word); supporto parziale su: Yahoo Mail (web + app). Nota: Partial. Does not support multiple values. The comma between two values is removed. | Imposta sempre un colore di sfondo di riserva (bgcolor e background-color) con testo leggibile su di esso; per Outlook desktop usa VML (commento condizionale) oppure sposta l'immagine in un <img>. |
| css-display-flex | alta | Flexbox (display:flex e proprieta' correlate): non supportato su: Outlook desktop (Windows, motore Word); supporto parziale su: Gmail (web + app). Nota: Not supported with non Google accounts. | Usa un layout a tabelle annidate (<table role="presentation">) con <td> affiancati; per lo stacking su mobile usa @media con display:block sui <td>. |
| css-position | alta | position: non supportato su: Gmail (web + app), Outlook desktop (Windows, motore Word); supporto parziale su: Outlook.com / web, Apple Mail (macOS + iOS), Yahoo Mail (web + app). Nota: Partial. Supports `sticky` but not `relative`, `absolute` and `fixed`. Partial. Supports `relative`, `absolute` but not `sticky` and `fixed`. | Evita position/top/left: ricostruisci la sovrapposizione con tabelle o con un'immagine unica. |
| css-variables | alta | CSS Variables (Custom Properties): non supportato su: Gmail (web + app), Outlook desktop (Windows, motore Word), Outlook.com / web, Yahoo Mail (web + app). | Sostituisci var(--x) con valori espliciti, magari generati in fase di build. |
| html-link | alta | Foglio di stile esterno (<link>): non supportato su: Gmail (web + app), Outlook.com / web, Yahoo Mail (web + app). | Inlinea gli stili: i fogli di stile esterni non vengono caricati dai client. |
| Q-IMG-WIDTH | media | Immagini senza attributo width: 2 immagine/i senza width: Outlook desktop le ridimensiona in base ai DPI e puo' deformare il layout. | Aggiungi width (e height) in pixel come attributi HTML. |
| css-aspect-ratio | media | aspect-ratio: non supportato su: Gmail (web + app), Outlook desktop (Windows, motore Word), Outlook.com / web, Yahoo Mail (web + app). | Imposta width e height espliciti sull'immagine. |
| css-background-size | media | background-size: non supportato su: Outlook desktop (Windows, motore Word). | Evita la funzionalita' o prevedi un'alternativa (vedi https://www.caniemail.com/features/css-background-size/). |
| css-border-radius | media | border-radius: non supportato su: Outlook desktop (Windows, motore Word); supporto parziale su: Yahoo Mail (web + app). Nota: Partial support. Shorthand for setting elliptical borders with the slash `/` notation is not supported e.g. `border-radius: 27% 73% 70% 30% / 30% 34% 66% 70%;`. | Degradazione accettabile (angoli quadrati); per bottoni usa VML o un'immagine se il design lo richiede. |
| css-box-shadow | media | box-shadow: non supportato su: Gmail (web + app), Outlook desktop (Windows, motore Word), Yahoo Mail (web + app). | Degradazione accettabile; non affidarti all'ombra per la leggibilita'. |
| css-gap | media | gap, column-gap, row-gap: non supportato su: Outlook desktop (Windows, motore Word), Yahoo Mail (web + app); supporto parziale su: Gmail (web + app), Outlook.com / web. Nota: Partial. Supports column-gap for flexbox. | Sostituisci gap con padding sui <td>. |
| css-min-height | media | min-height property: non supportato su: Outlook desktop (Windows, motore Word). | Imposta height esplicita sul <td> invece di min-height. |
| css-object-fit | media | object-fit: non supportato su: Outlook desktop (Windows, motore Word), Yahoo Mail (web + app); supporto parziale su: Gmail (web + app). Nota: Partial. Not supported with non Google accounts. | Dai all'immagine le dimensioni finali (width/height) invece di ritagliarla via CSS. |
| css-opacity | media | opacity: non supportato su: Outlook desktop (Windows, motore Word). | Usa colori gia' schiariti invece di opacity. |
| css-overflow | media | overflow: non supportato su: Outlook desktop (Windows, motore Word). | Evita la funzionalita' o prevedi un'alternativa (vedi https://www.caniemail.com/features/css-overflow/). |
| css-rgba | media | rgba(): non supportato su: Outlook desktop (Windows, motore Word). | Usa colori esadecimali (#rrggbb). |
| css-text-shadow | media | text-shadow: non supportato su: Gmail (web + app), Outlook desktop (Windows, motore Word), Outlook.com / web. | Degradazione accettabile; non usare l'ombra per rendere leggibile il testo. |
| css-unit-rem | media | rem unit: non supportato su: Outlook desktop (Windows, motore Word), Yahoo Mail (web + app). | Usa px per dimensioni e font. |
| image-webp | media | webP image format: non supportato su: Outlook desktop (Windows, motore Word); supporto parziale su: Gmail (web + app). Nota: Partial: Converts file to jpg. | Usa PNG o JPG. |
| css-at-font-face | bassa | @font-face: non supportato su: Gmail (web + app), Outlook.com / web, Yahoo Mail (web + app). | Indica sempre uno stack di font di riserva (Arial, Helvetica, sans-serif). |
| css-at-media | bassa | Media query (@media): non supportato su: Outlook desktop (Windows, motore Word). | Il layout deve restare leggibile anche senza media query (larghezza 600px, testo >= 14px). |
| css-at-media-prefers-color-scheme | bassa | @media (prefers-color-scheme): non supportato su: Gmail (web + app), Outlook desktop (Windows, motore Word), Yahoo Mail (web + app). | Prevedi colori che funzionino anche con l'inversione automatica del dark mode (logo con sfondo trasparente). |
| css-pseudo-class-hover | bassa | :hover: non supportato su: Gmail (web + app), Outlook desktop (Windows, motore Word). | L'effetto hover e' solo accessorio: lo stato normale deve essere gia' chiaro. |
| css-transition | bassa | transition: non supportato su: Gmail (web + app), Outlook desktop (Windows, motore Word), Outlook.com / web. | Evita la funzionalita' o prevedi un'alternativa (vedi https://www.caniemail.com/features/css-transition/). |
| html-style | bassa | Blocco <style> nell'head: supporto parziale su: Gmail (web + app), Outlook desktop (Windows, motore Word). Nota: Partial. Not supported inside the `<body>`. Buggy. `<style>` elements need to be declared before their rules are used. | Inlinea gli stili essenziali sugli elementi (alcuni client scartano o limitano il <style>). |
