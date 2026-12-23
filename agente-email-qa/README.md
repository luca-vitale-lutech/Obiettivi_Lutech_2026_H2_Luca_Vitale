# Agente QA per email Marketing Cloud

Agente AI che verifica **in pochi secondi e senza interventi manuali** se un'email di Marketing Cloud si vede bene nei principali provider di posta: Gmail, Outlook (desktop e web), Apple Mail, Yahoo. Funziona in locale oppure online su GitHub Actions, senza installare nulla.
Realizza l'obiettivo **What 2 – Sviluppo di una soluzione basata su AI per l'automazione di un'attività progettuale** (stato dei livelli e punti ancora aperti in [`docs/OBIETTIVO_WHAT2.md`](docs/OBIETTIVO_WHAT2.md)).

**Da dove partire:** la [guida completa](docs/GUIDA_COMPLETA.md) spiega passo passo l'uso online, la configurazione e cosa resta da fare per l'obiettivo.

## Il processo che automatizza

Prima della consegna di una campagna, l'operatore: invia l'email di test a più caselle (Gmail, Outlook, Yahoo, iCloud…), la apre su desktop e mobile, confronta i layout, controlla link/immagini/AMPscript, annota i problemi e li scrive in un report. L'agente esegue tutte queste fasi con un solo comando.

```
 Marketing Cloud ──► Content Builder (asset)  ─┐
 file HTML locale ─────────────────────────────┤
                                               ▼
                      ┌──────────── QASession ─────────────┐
   modello AI  ◄────► │ 1 analisi regole (Can I email)     │
 (Ollama locale o     │ 2 anteprime emulate per client     │ ──► report.html / .md / .json
  endpoint OpenAI)    │ 3 link e immagini (opzionale)      │ ──► SharePoint (Microsoft Graph)
  pilota gli          │ 4 invio reale + caselle seed       │
  strumenti           │ 5 correzioni verificate            │
                      └─────────────────────────────────────┘
```

**Principio di progetto (accuratezza):** i *fatti* (problemi, gravità, client coinvolti) li produce solo il motore di regole deterministico, basato sui dati pubblici di [Can I email](https://www.caniemail.com) (licenza MIT). L'AI decide l'ordine delle operazioni, propone correzioni e scrive il commento, ma:

- ogni correzione proposta dall'AI viene **accettata solo se una nuova analisi conferma meno problemi gravi e nessun problema nuovo** di gravità media/alta; è rifiutata se tocca l'AMPscript (`%%…%%`) o se elimina link, immagini o testo dell'email;
- gli ID di problema citati dall'AI sono controllati: quelli inesistenti vengono scartati e segnalati;
- se il modello non risponde o non completa il lavoro, il report viene prodotto comunque in modalità deterministica.

## Uso online, senza installare nulla (GitHub Actions)

Il workflow [`.github/workflows/email-qa.yml`](../.github/workflows/email-qa.yml) esegue l'agente su un runner GitHub, che ha già Python e Chrome. Sul PC serve solo il browser.

1. Carica l'HTML nella cartella [`email-da-verificare/`](email-da-verificare/) con *Add file → Upload files*. Con Marketing Cloud collegato puoi saltare questo passo.
2. Repository → **Actions** → **Agente QA email (online)** → **Run workflow**, poi compila i campi:
   - **Email da verificare**: il nome del file oppure `mc:name:Nome asset` / `mc:ID`. Il file viene cercato in `email-da-verificare/`, poi in `esempi/` e infine come percorso nel repository; se non c'è, il run si ferma con l'elenco dei file disponibili.
   - **modalità**: `agent` oppure `check`;
   - **link** e **SharePoint**: le opzioni da attivare.
3. Dopo circa un minuto apri il run:
   - il riepilogo mostra esito per client, problemi, note e la sezione *Tempo risparmiato*, calcolata rispetto a `metrics/baseline_manuale.csv`;
   - il report HTML con gli screenshot è nell'artifact `report-qa-email`, conservato 7 giorni.

Configurazione in *Settings → Secrets and variables → Actions*:

| Nome | Tipo | Serve per |
|---|---|---|
| `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` | secret | modalità `agent`. Esempio con Azure OpenAI v1: `https://<risorsa>.openai.azure.com/openai/v1`, nome del deployment, chiave. Senza questi secret il workflow esegue `check`. |
| `MC_SUBDOMAIN`, `MC_CLIENT_ID`, `MC_CLIENT_SECRET`, `MC_ACCOUNT_ID` | secret | sorgente `mc:…` |
| `M365_TENANT_ID`, `M365_CLIENT_ID`, `M365_CLIENT_SECRET` | secret | upload su SharePoint |
| `SHAREPOINT_HOSTNAME`, `SHAREPOINT_SITE_PATH` | variabile | upload su SharePoint |

Cose da sapere sull'uso online:

- **Visibilità dei dati.** In un repository pubblico log, riepilogo e artifact sono visibili a chiunque. Per email reali di clienti usa un repository privato o aziendale.
- **Dove va l'HTML.** In modalità `agent` l'HTML dell'email viene inviato al servizio indicato in `LLM_BASE_URL`.
- **Modello AI.** GitHub Models è stato ritirato il 30/07/2026 e non è utilizzabile come modello.
- **Invio reale.** L'invio alle caselle seed (`--seed`) richiede l'elenco delle caselle in `config.yaml`, quindi online non è attivo.

## Installazione locale (alternativa)

Richiede Python ≥ 3.10 e Chrome o Edge installato (per le anteprime).

```bash
cd agente-email-qa
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt                            # oppure: pip install -e .
# se non hai Chrome/Edge:  playwright install chromium
cp config.example.yaml config.yaml                         # poi compila (i segreti nelle variabili d'ambiente)
```

Modello AI locale (opzionale ma consigliato per la modalità `agent`): installare [Ollama](https://ollama.com) e scaricare un modello con tool calling, ad esempio `ollama pull qwen2.5:7b`. I dati dell'email restano sul PC.

## Uso

```bash
# 1. Controllo deterministico di un file HTML (nessuna AI, nessuna rete)
python -m email_qa check esempi/aurora_newsletter_moderna.html

# 2. Agente AI (usa il modello configurato in config.yaml)
python -m email_qa agent esempi/aurora_newsletter_moderna.html

# 3. Direttamente da Marketing Cloud, con link, invio reale sulle caselle seed e upload su SharePoint
python -m email_qa agent "mc:name:Newsletter Primavera" --links --seed --upload

# 4. In una pipeline: codice di uscita 1 se esiste un problema di gravità alta
python -m email_qa check mail.html --fail-on alta

# Verifica di accuratezza e confronto dei tempi
python -m email_qa bench
python -m email_qa tempi
```

Sorgenti accettate: percorso di un file HTML, `mc:<ID asset>` o `mc:name:<nome asset>`.
Opzioni utili: `--clients gmail,outlook_desktop`, `--subscriber ../materiali-esercizi/contatti_esercizio.csv:C002`, `--stub-images` (immagini sostituite da segnaposto, per lavorare offline), `--out cartella`.

Output in `output/<nome>_<data-ora>/`: `report.html` (autonomo, con anteprime incorporate), `report.md`, `report.json`, `screens/`, e se l'AI ha corretto l'email `email.fixed.html`, `fix.diff`, `screens_fixed/`.

## Cosa controlla

| Area | Esempi |
|---|---|
| **Compatibilità per client** (≈125 funzionalità dai dati Can I email) | flexbox/grid, `position`, immagini di sfondo, `border-radius`, `box-shadow`, variabili CSS, `rem`/`calc`, `@media`, `@font-face`, `<svg>`/`<video>`/`<form>`, WebP/base64… con gravità *alta/media/bassa* per ciascun client |
| **Qualità** | limite di 102 KB di Gmail, `alt` mancanti, immagini senza `width` (Outlook desktop), larghezza > 640 px, `<meta viewport>`, charset, DOCTYPE, lingua, font senza alternativa, link vuoti/`javascript:`/http |
| **Marketing Cloud** | blocchi AMPscript non chiusi, `IF/ENDIF` e `FOR/NEXT` non bilanciati (l'errore dell'esercizio “rompi e ripara” della guida), variabili mai valorizzate, link di disiscrizione e indirizzo del mittente assenti |
| **Rendering** | anteprime emulate per client (desktop, mobile, dark mode Apple Mail) con Chromium |
| **Consegna reale** (opzionale) | invio da Marketing Cloud (Transactional Messaging API) a caselle seed Microsoft 365 (Graph) e Gmail/Yahoo/iCloud (IMAP): arrivo, posta in arrivo o spam, SPF/DKIM/DMARC |

## Limiti noti (leggere prima di fidarsi del risultato)

- Le anteprime sono **emulazioni** costruite togliendo ciò che il client non supporta secondo Can I email: servono a individuare in secondi dove il layout si rompe, non sostituiscono la verifica sul client reale (per quella: Litmus / Email on Acid o controllo manuale a campione).
- Per Gmail e Yahoo si applica il **caso peggiore** tra web, iOS e Android; per Outlook desktop l'ultima versione Word-engine documentata da Can I email.
- L'**AMPscript non viene eseguito** in anteprima: i blocchi sono rimossi e le espressioni sostituite da un segnaposto. Il rendering personalizzato reale si ottiene con l'invio di test.
- La verifica sulle caselle seed conferma consegna, cartella e autenticazione, **non** l'aspetto grafico nell'interfaccia del provider.
- Il 100 % di accuratezza misurato da `python -m email_qa bench` vale sul *golden set* di 10 email con difetti noti ([`esempi/golden`](esempi/golden)): è un controllo di regressione, non una garanzia su qualunque email. Va ampliato con le email reali delle campagne (basta aggiungere un `NOME.html` e un `NOME.expected.json`).
- Le integrazioni Marketing Cloud, Microsoft Graph e IMAP sono coperte da test con risposte simulate: vanno validate una volta sul tenant reale (vedi `docs/OBIETTIVO_WHAT2.md`). La lettura di asset basati su template con slot e blocchi (`assemble_html`) è “best effort”.
- La modalità `agent` è stata verificata con un modello simulato (test automatici). Con un modello reale la qualità dei commenti e delle correzioni dipende dal modello scelto; il motore di regole garantisce comunque che i risultati restino corretti.

## Struttura

```
email_qa/
  analyzer.py rules.py quality.py ampscript.py   motore di regole (deterministico)
  knowledge/compat.json kb_build.py              dati Can I email (aggiornabili: python -m email_qa kb-update)
  emulate.py render.py preview.py css.py         anteprime per client
  pipeline.py report.py metrics.py bench.py      sessione, report, tempi, accuratezza
  agent.py llm.py                                agente AI e client OpenAI-compatibile
  mc.py graph.py seed.py links.py                Marketing Cloud, Microsoft 365, caselle seed, link
  cli.py config.py                               interfaccia e configurazione
esempi/        email di esempio Aurora Outdoor + golden/ (accuratezza) + report-esempio/
email-da-verificare/  email da controllare con il workflow online (caricate dal browser)
metrics/       runs.csv (tempi automatici) e baseline_manuale.csv (da compilare)
docs/          guida completa, linee guida per i colleghi, presentazione, stato dell'obiettivo
tests/         72 test (pytest)
tools/         genera_documenti.py (docx e pptx)
```

## Test

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

## Riutilizzo in altri progetti

L'asset è parametrico: elenco client (`clients`), contatto di prova, modello, caselle seed e SharePoint stanno in `config.yaml`. Per un nuovo cliente si copia la cartella, si adatta `config.yaml` e si aggiungono al golden set le email tipiche del cliente. Per aggiornare i dati di compatibilità: `python -m email_qa kb-update` (richiede accesso a GitHub).

Attribuzione: i dati di compatibilità provengono da [Can I email](https://github.com/hteumeuleu/caniemail) (MIT).
