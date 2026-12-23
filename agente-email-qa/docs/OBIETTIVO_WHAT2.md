# Obiettivo What 2 – stato di avanzamento e cosa resta da fare

**Processo automatizzato:** verifica che un'email di Marketing Cloud si veda bene nei principali provider di posta (Gmail, Outlook desktop/web, Apple Mail, Yahoo).
**Soluzione:** agente AI in [`agente-email-qa`](../README.md). Gira sul PC oppure online su GitHub Actions senza installazioni ([workflow](../../.github/workflows/email-qa.yml)).

## Stato per livello

| Livello | Requisito | Stato | Evidenza |
|---|---|---|---|
| **3** | Processo ripetitivo individuato + PoC basato su AI | Fatto | [`README.md`](../README.md): processo, architettura, limiti |
| **3** | Script / prompt strutturati che automatizzano almeno una fase | Fatto | `python -m email_qa check/agent`; prompt di sistema e strumenti in `email_qa/agent.py` |
| **3** | Collaudo su almeno 1 caso d'uso reale | Fatto *(sui materiali dell'obiettivo What 1)*; **consigliato anche su un'email reale di progetto** | `template_base.html` (ES_Template_Base) e newsletter Aurora Outdoor in [`esempi/report-esempio`](../esempi/report-esempio); 72 test automatici |
| **3** | Presentazione al team | Materiale pronto, **da svolgere** | [`PRESENTAZIONE_TEAM.pptx`](PRESENTAZIONE_TEAM.pptx) (10 minuti, demo inclusa) |
| **4** | Soluzione funzionante integrata con Marketing Cloud e/o Microsoft 365 | Codice pronto e testato con risposte simulate; **da validare sul tenant** | `mc.py` (Content Builder, Transactional Messaging), `graph.py` (SharePoint, caselle M365), `seed.py` (IMAP) |
| **4** | Riduzione documentata dei tempi ≥ 30 % | Strumento di misura pronto; **serve la baseline manuale** | `python -m email_qa tempi` + protocollo qui sotto |
| **4** | Linee guida sintetiche su SharePoint | Documento pronto, **da caricare** | [`LINEE_GUIDA_UTILIZZO.docx`](LINEE_GUIDA_UTILIZZO.docx) (sorgente `.md`) |
| **5** | Automazione end-to-end che azzera le attività manuali intermedie | Un solo comando copre l'intero processo; **da provare con credenziali reali** | `python -m email_qa agent "mc:name:…" --links --seed --upload` |
| **5** | Riduzione ≥ 50 % e accuratezza 100 % (zero rework) | Metodo e controlli pronti; **da dimostrare su campagne reali** | `bench` (10/10 sul golden set) + protocollo qui sotto |
| **5** | Asset standard della practice, riutilizzabile | Fatto | configurazione parametrica, `pyproject.toml`, golden set estendibile, aggiornamento dati di compatibilità |

## Risultati già misurati (ambiente di sviluppo)

- **Accuratezza sul golden set:** 10/10 email, precisione 100 %, richiamo 100 % (`python -m email_qa bench`). Le attese sono scritte a mano a partire dai difetti inseriti di proposito.
- **Template reale** `template_base.html`: 5 client OK, 1 solo avviso di gravità bassa (`<title>` vuoto).
- **Newsletter “moderna”** (flex, position, sfondo CSS, WebP…): Gmail, Outlook desktop, Outlook web e Yahoo **KO**, Apple Mail ATTENZIONE; 5 problemi alti, 14 medi, 6 bassi.
- **Tempo di elaborazione automatica:** 2,1–2,6 secondi per analisi e 9 anteprime (9 esecuzioni in [`metrics/runs.csv`](../metrics/runs.csv)).
- **Esecuzione online:** il workflow su `main` (avvio manuale, newsletter di primavera, link inclusi) ha completato il run in 37 secondi complessivi e ha prodotto riepilogo, report e 9 screenshot, senza installare nulla sul PC.
- **Test:** 72 test automatici (`python -m pytest -q`), nessuna chiamata di rete reale.

## Cosa serve da te (non posso farlo io)

La [guida completa](GUIDA_COMPLETA.md) descrive ogni passo con link diretti e testi pronti da inviare all'IT. In sintesi:

0. **Repository privato.** Oggi il repository è pubblico. Prima di analizzare email reali rendilo privato oppure spostalo nell'organizzazione aziendale (guida, sezione 5.1).
1. **Baseline manuale (livelli 4 e 5).** Cronometra 2–3 verifiche manuali complete su email reali, con lo stesso perimetro dell'agente (stessi client, desktop e mobile, report finale). Registrale in `metrics/baseline_manuale.csv` (`data,operatore,email,minuti,note`); puoi farlo anche dal browser (guida, sezione 6). Ogni run online mostra il confronto nella sezione *Tempo risparmiato* del riepilogo; dal PC lo calcola `python -m email_qa tempi`.
   - Il tempo automatico include un tempo fisso per avvio e lettura del report: 3 minuti online, 2 dal PC.
   - Non conta l'attesa non presidiata dell'invio reale.
   - Con questo criterio la soglia del 50 % si supera se la verifica manuale dura più di circa 6 minuti online, o 4 dal PC. La misura reale lo documenta.
2. **Modello AI.** Online servono un endpoint aziendale compatibile con OpenAI, per esempio Azure OpenAI, e i secret `LLM_BASE_URL`, `LLM_MODEL` e `LLM_API_KEY` (guida, sezione 5.2). Dal PC si può usare anche Ollama. GitHub Models è stato ritirato il 30/07/2026 e non è utilizzabile. Verifica con l'IT che l'HTML delle email dei clienti possa essere inviato al servizio scelto. La modalità `agent` è stata provata solo con un modello simulato: lanciala su 2–3 email e controlla commenti e correzioni.
3. **Marketing Cloud.** Per leggere le email serve un Installed Package con componente API Integration Server-to-Server e permessi in sola lettura: Email, Saved Content, Documents and Images (guida, sezione 5.3). Per l'invio reale dal PC servono anche Email: Send e una Email Definition transazionale che punta all'asset da testare. Verifica una volta `mc:name:…` su un asset reale, in particolare se è basato su template con slot e blocchi.
4. **Microsoft 365.** Per il report su SharePoint serve un'app Entra ID con `Sites.Selected` e ruolo *write* solo sul sito del team (guida, sezione 5.4). Per l'invio reale dal PC serve anche `Mail.Read`, limitato alle caselle seed con una Application Access Policy.
5. **Caselle seed (solo dal PC, facoltativo).** Crea 3–5 caselle di test (Gmail, Outlook.com, Yahoo, iCloud, M365) con password per app o IMAP abilitato e inseriscile in `seed.mailboxes`. Non usare indirizzi di clienti.
6. **Validazione dell'accuratezza (livello 5).** Esegui l'agente su almeno 10 email reali di campagne passate e fai verificare i risultati a un collega sui client veri, annotando falsi positivi e difetti mancati. Ogni errore diventa un caso nel golden set (`NOME.html` + `NOME.expected.json`) e una correzione delle regole. L'obiettivo "zero rework" è raggiunto quando `bench` resta al 100 % e i controlli sulle email reali non producono più errori.
7. **Presentazione e linee guida.** Fissa la presentazione agli allineamenti interni usando `PRESENTAZIONE_TEAM.pptx` e completa la slide dei risultati con i tuoi tempi. Carica su SharePoint le linee guida (`LINEE_GUIDA_UTILIZZO.docx`) e, se vuoi, un report di esempio.

## Traccia della presentazione (10 minuti)

1. Il problema: verifica manuale su più provider, ripetitiva e soggetta a errori (1 min).
2. La soluzione e il principio “regole per i fatti, AI per orchestrare e spiegare” (2 min).
3. Demo online: **Actions → Agente QA email (online) → Run workflow** con `aurora_newsletter_moderna.html` → riepilogo, report e anteprime Outlook desktop e Apple Mail a confronto (3 min).
4. Demo: errore AMPscript (togli un `%%[ ENDIF ]%%` dalla newsletter di primavera) → l'agente lo segnala come gravità alta (1 min).
5. Integrazione Marketing Cloud + Microsoft 365 e riuso come asset della practice (2 min).
6. Risultati misurati, limiti, prossimi passi (1 min).
