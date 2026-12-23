# Linee guida d'uso – Agente QA email Marketing Cloud

Versione 1.0 · Team Marketing Cloud · destinatari: colleghi che preparano e consegnano campagne email

## A cosa serve

Controlla un'email di Marketing Cloud **prima dell'invio** e dice, per Gmail, Outlook desktop, Outlook web, Apple Mail e Yahoo, se si vedrà bene e cosa correggere. Sostituisce il giro manuale “invio di test → apertura su ogni provider → screenshot → note”. L'elaborazione richiede pochi secondi (più il tempo del modello AI, se lo usi).

## Prima di iniziare (una volta sola)

**Opzione A – online, niente da installare (consigliata).** Ti basta l'accesso al repository del team su GitHub. Il referente ha già impostato le credenziali come *secret* del repository.

**Opzione B – sul tuo PC.**

1. Installa Python 3.10 o superiore e Chrome o Edge.
2. Scarica la cartella `agente-email-qa` da SharePoint (o dal repository del team) ed esegui `pip install -r requirements.txt`.
3. Copia `config.example.yaml` in `config.yaml`. Le credenziali di Marketing Cloud e Microsoft 365 **non si scrivono nel file**: si impostano come variabili d'ambiente (`MC_CLIENT_SECRET`, `M365_CLIENT_SECRET`, …). Chiedi i valori al referente del team.
4. Facoltativo, per i commenti dell'AI: installa Ollama e scarica il modello indicato in `config.yaml` (`ollama pull qwen2.5:7b`), oppure indica in `config.yaml` l'endpoint aziendale (per esempio Azure OpenAI).

## Uso online in 3 passi (opzione A)

1. Nel repository vai su **Actions → Agente QA email (online) → Run workflow**.
2. In **Email da verificare** scrivi `mc:name:Nome dell'email`, oppure il nome di un file HTML caricato nella cartella `agente-email-qa/email-da-verificare` (*Add file → Upload files*). Lascia la modalità su `agent` e premi **Run workflow**.
3. Dopo circa 30 secondi apri il run:
   - il riepilogo mostra l'esito per client e i problemi da correggere;
   - l'artifact `report-qa-email` contiene il report HTML con gli screenshot.

## Uso sul PC in 3 passi (opzione B)

1. **Lancia il controllo** dalla cartella `agente-email-qa`:
   - da file: `python -m email_qa agent percorso/email.html`
   - da Content Builder: `python -m email_qa agent "mc:name:Nome dell'email"`
   - solo regole, senza AI: sostituisci `agent` con `check`.
2. **Apri il report** indicato al termine (`output/…/report.html`).
3. **Correggi in Content Builder** i problemi di gravità *alta* e *media*, poi rilancia il controllo finché i client non sono tutti **OK**.

Per il controllo completo prima della consegna aggiungi `--links --seed --upload`: verifica i link, invia davvero l'email alle caselle di test, controlla arrivo/spam/SPF/DKIM/DMARC e carica il report su SharePoint.

## Come leggere il report

| Esito | Significato | Azione |
|---|---|---|
| **KO** | almeno un problema di gravità *alta* su quel client (layout rotto, contenuto mancante, link di disiscrizione assente, AMPscript errato, email in spam) | correggere prima dell'invio |
| **ATTENZIONE** | almeno un problema di gravità *media* (aspetto degradato, alt mancanti, immagini senza larghezza) | correggere o accettare consapevolmente |
| **OK** | restano solo avvisi di gravità *bassa* | si può inviare |

Ogni problema ha un ID stabile (per esempio `css-display-flex`), i client coinvolti, un esempio nel codice e **come correggerlo**. La sezione *Commento dell'agente AI* riassume le priorità; **fa fede l'elenco dei problemi**, prodotto dalle regole. Se l'AI ha applicato correzioni, trovi `email.fixed.html` e `fix.diff`: le correzioni sono già verificate dalle regole, ma vanno comunque riportate e riviste in Content Builder.

## Cose da sapere

- Le anteprime sono **emulazioni**: mostrano dove il layout si rompe, ma non sono una foto del client reale. Per campagne ad alto valore fai sempre un controllo visivo a campione su Outlook desktop e Gmail.
- L'AMPscript non viene eseguito in anteprima: la personalizzazione reale si vede solo con l'invio di test (`--seed`).
- Non inserire dati reali di clienti negli HTML di prova. L'anteprima usa il contatto di test definito in `config.yaml`.
- Online: in un repository pubblico log e report sono visibili a tutti. Per email di clienti usa solo il repository privato del team.
- Se il modello AI non risponde, l'agente lo dichiara e produce comunque il report con le sole regole.

## Problemi frequenti

| Sintomo | Causa probabile | Soluzione |
|---|---|---|
| `Nessun browser disponibile per il rendering` | Chrome/Edge assenti | installa Chrome oppure `playwright install chromium` |
| `Autenticazione Marketing Cloud fallita` | variabili d'ambiente mancanti o package scaduto | controlla `MC_*` e lo scope del package API |
| `Invio reale non configurato` | `seed.recipients` / `seed.mailboxes` vuoti | compila la sezione `seed` di `config.yaml` |
| Email “non ricevuta” sulla casella seed | oggetto diverso da `seed.subject_contains`, suppression list, attesa troppo breve | verifica l'oggetto e aumenta `wait_seconds` |
| Troppi avvisi di gravità bassa | normale per email con `<style>` e media query | sono informativi: non bloccano l'invio |

## Aggiornamenti e contatti

- Dati di compatibilità: `python -m email_qa kb-update` (periodico, ad esempio a ogni trimestre).
- Nuovo caso che l'agente sbaglia (falso positivo o difetto mancato): invia l'HTML a Luca Vitale; viene aggiunto al *golden set* e controllato da `python -m email_qa bench`.
