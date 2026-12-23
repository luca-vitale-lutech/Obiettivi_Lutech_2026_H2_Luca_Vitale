# Guida completa – Agente QA email (obiettivo What 2)

Versione 1.0 · 23 dicembre 2026 · per Luca Vitale

Questa guida spiega come usare l'agente QA email e cosa resta da fare per chiudere l'obiettivo What 2. Si usa tutto dal browser: non serve installare nulla.

## 1. In breve

L'agente controlla un'email di Marketing Cloud e dice se si vede bene su Gmail, Outlook desktop, Outlook web, Apple Mail e Yahoo, e cosa correggere. Gira su GitHub Actions: premi un pulsante e dopo circa un minuto hai l'esito, l'elenco dei problemi e le anteprime.

| Parte | Stato | Cosa devi fare |
|---|---|---|
| Verifica online (regole, anteprime, link) | Pronta e collaudata su `main` | Niente: puoi usarla subito (sezione 3) |
| Agente AI online | Pronto, mai provato con un modello reale | Ottenere un endpoint Azure OpenAI dall'IT (sezione 5.2) |
| Lettura delle email da Marketing Cloud | Pronta, provata solo con risposte simulate | Farti creare un Installed Package (sezione 5.3) |
| Report su SharePoint | Pronto, provato solo con risposte simulate | Farti registrare un'app in Entra ID (sezione 5.4) |
| Misura del tempo risparmiato | Pronta, calcolata in ogni run | Registrare i tempi della verifica manuale (sezione 6) |
| Invio reale su caselle di test | Disponibile solo dal PC | Facoltativo (sezione 8) |

## 2. Link rapidi

Prima di aprire i link accedi a GitHub con l'account `luca-vitale-lutech`. Senza accesso i pulsanti **Run workflow** e **Settings** non compaiono.

| Cosa | Link |
|---|---|
| Avviare una verifica | [Actions → Agente QA email (online)](https://github.com/luca-vitale-lutech/Obiettivi_Lutech_2026_H2_Luca_Vitale/actions/workflows/email-qa.yml) |
| Caricare un'email | [cartella email-da-verificare](https://github.com/luca-vitale-lutech/Obiettivi_Lutech_2026_H2_Luca_Vitale/tree/main/agente-email-qa/email-da-verificare) |
| Inserire le credenziali (secret) | [Settings → Secrets](https://github.com/luca-vitale-lutech/Obiettivi_Lutech_2026_H2_Luca_Vitale/settings/secrets/actions) |
| Inserire le variabili | [Settings → Variables](https://github.com/luca-vitale-lutech/Obiettivi_Lutech_2026_H2_Luca_Vitale/settings/variables/actions) |
| Impostazioni del repository | [Settings](https://github.com/luca-vitale-lutech/Obiettivi_Lutech_2026_H2_Luca_Vitale/settings) |
| Tempi della verifica manuale | [baseline_manuale.csv](https://github.com/luca-vitale-lutech/Obiettivi_Lutech_2026_H2_Luca_Vitale/blob/main/agente-email-qa/metrics/baseline_manuale.csv) |
| Linee guida per i colleghi | [LINEE_GUIDA_UTILIZZO.docx](https://github.com/luca-vitale-lutech/Obiettivi_Lutech_2026_H2_Luca_Vitale/blob/main/agente-email-qa/docs/LINEE_GUIDA_UTILIZZO.docx) |
| Presentazione per il team | [PRESENTAZIONE_TEAM.pptx](https://github.com/luca-vitale-lutech/Obiettivi_Lutech_2026_H2_Luca_Vitale/blob/main/agente-email-qa/docs/PRESENTAZIONE_TEAM.pptx) |
| Stato dell'obiettivo | [OBIETTIVO_WHAT2.md](https://github.com/luca-vitale-lutech/Obiettivi_Lutech_2026_H2_Luca_Vitale/blob/main/agente-email-qa/docs/OBIETTIVO_WHAT2.md) |

## 3. Prima prova (5 minuti, nessuna configurazione)

1. Apri il link **Avviare una verifica**. In alternativa: pagina del repository → scheda **Actions** → nella colonna di sinistra **Agente QA email (online)**.
2. Sopra l'elenco dei run clicca **Run workflow**. Si apre un piccolo modulo: lascia tutti i valori proposti.
   - **Use workflow from**: `Branch: main`.
   - **Email da verificare**: `aurora_newsletter_primavera.html`, un'email di esempio già presente.
   - **agent = agente AI**: `agent`.
   - **Verifica anche i link**: spuntato.
   - **Carica il report su SharePoint**: non spuntato.
3. Clicca il pulsante verde **Run workflow**. Dopo qualche secondo compare una nuova riga nell'elenco; se non la vedi, aggiorna la pagina.
4. Attendi circa un minuto, finché l'icona gialla non diventa una spunta verde, poi clicca la riga.
5. Nella pagina del run trovi due cose:
   - il riquadro **qa summary**, con l'esito per client, l'elenco dei problemi e il tempo risparmiato;
   - in fondo, nella sezione **Artifacts**, il file **report-qa-email**. Cliccalo per scaricare lo zip, estrailo e apri `report.html` con il browser: contiene anche le anteprime di ogni client.

Esito atteso della prova: tutti i client in **ATTENZIONE**, con un solo problema di gravità media. Il motivo è che i link dell'esempio puntano a un dominio inventato (`example-aurora.com`) e non rispondono, quindi la segnalazione è corretta. Vedrai anche l'avviso *Secret LLM_BASE_URL non impostato*: è normale finché non attivi l'AI (sezione 5.2).

Per la demo al team usa `aurora_newsletter_moderna.html`: risulta KO su Gmail, Outlook desktop, Outlook web e Yahoo, e in ATTENZIONE su Apple Mail.

## 4. Verificare una tua email

Prima di caricare email di clienti completa la sezione 5.1, che rende privato il repository.

### 4.1 Da file HTML

1. Procurati l'HTML dell'email. Per le email *HTML Paste* di Content Builder copia tutto il codice dalla vista codice e salvalo in un file con estensione `.html`, per esempio con Blocco note e codifica UTF-8. Per le email costruite a blocchi usa la strada 4.2.
2. Apri il link **Caricare un'email**, clicca **Add file → Upload files**, trascina il file e clicca **Commit changes**.
3. Avvia la verifica come nella sezione 3, ma nel campo **Email da verificare** scrivi il nome del file, per esempio `newsletter_gennaio.html`. Maiuscole e minuscole contano.

Se il nome è sbagliato il run diventa rosso con l'errore **File non trovato**. Nel passo *Verifica email* del job trovi l'elenco dei file presenti nella cartella.

### 4.2 Direttamente da Marketing Cloud (dopo la sezione 5.3)

Nel campo **Email da verificare** scrivi `mc:name:` seguito dal nome esatto dell'email in Content Builder, per esempio `mc:name:Newsletter Gennaio 2027`. In alternativa scrivi `mc:` seguito dall'ID dell'asset, per esempio `mc:123456`. Non serve caricare nessun file: l'agente legge l'email da Content Builder, anche se è costruita a blocchi. Se più email hanno lo stesso nome, usa l'ID.

### 4.3 Le opzioni del modulo

| Campo | Valori | Quando usarlo |
|---|---|---|
| Email da verificare | nome del file, `mc:name:Nome`, `mc:ID` | sempre |
| agent = agente AI / check | `agent` oppure `check` | `agent` usa l'AI, se configurata (altrimenti esegue `check`); `check` usa solo le regole |
| Verifica anche i link | spuntato / non spuntato | togli la spunta se i link della campagna non sono ancora attivi |
| Carica il report su SharePoint | spuntato / non spuntato | dopo la sezione 5.4, per archiviare il report sul sito del team |

## 5. Configurazione da fare una volta sola

### 5.1 Rendi privato il repository (5 minuti, da fare per primo)

Oggi il repository è **pubblico**: chiunque può vedere file, log e report.

1. Apri **Impostazioni del repository** (scheda **Settings**, pagina **General**).
2. Scorri in fondo fino a **Danger Zone**, clicca **Change visibility**, scegli **Change to private** e conferma.

Cosa cambia:

- **Costi.** Con il piano GitHub Free i run dei repository privati usano una quota mensile inclusa di 12 $, cioè circa 2.000 minuti su Linux. Ogni verifica dura meno di un minuto.
- **Spazio.** Gli artifact hanno a disposizione 500 MB. Ogni report pesa circa 1 MB e viene cancellato dopo 7 giorni.
- **Nessun addebito a sorpresa.** Senza un metodo di pagamento registrato, quando la quota finisce i run si fermano.

Chiedi anche al tuo manager se le email dei clienti possono stare su un account GitHub personale. In alternativa chiedi all'IT di trasferire il repository nell'organizzazione GitHub aziendale, se esiste.

### 5.2 Attiva l'AI (Azure OpenAI)

Senza AI la verifica funziona comunque, con regole e anteprime. Per l'obiettivo però serve la parte AI: sceglie i controlli da eseguire, propone correzioni (accettate solo dopo una nuova verifica) e scrive il commento finale.

1. Chiedi all'IT un accesso ad Azure OpenAI: il testo pronto è nell'appendice B. Ti servono tre dati:
   - l'**endpoint**, nella forma `https://NOME-RISORSA.openai.azure.com/openai/v1`;
   - il **nome del deployment** di un modello GPT recente che supporti il *function calling*, per esempio della famiglia GPT-4.1 o GPT-5;
   - la **chiave API**.
2. Apri **Inserire le credenziali (secret)**, clicca **New repository secret** e crea i tre secret della tabella qui sotto, uno alla volta. Per ognuno compila *Name* e *Secret*, poi clicca **Add secret**.
3. Rilancia la prova della sezione 3. Nel riepilogo deve comparire `Modalita': agente AI (nome-del-deployment)` insieme alla sezione **Commento AI**.

| Name | Secret |
|---|---|
| `LLM_BASE_URL` | l'endpoint |
| `LLM_MODEL` | il nome del deployment |
| `LLM_API_KEY` | la chiave API |

Se nel riepilogo compare `deterministico (…)`, il motivo è spiegato nella sezione 9. In modalità `agent` parti dell'HTML dell'email vengono inviate al servizio Azure OpenAI: fatti confermare dall'IT che è consentito.

### 5.3 Collega Marketing Cloud

1. Chiedi all'amministratore di Marketing Cloud un Installed Package (testo pronto nell'appendice B), con questo percorso: **Setup → Platform Tools → Apps → Installed Packages → New → Add Component → API Integration → Server-to-Server**. I permessi sono in sola lettura: **Email: Read**, **Saved Content: Read**, **Documents and Images: Read**.
2. Dal componente API Integration fatti dare *Client Id*, *Client Secret* e *Authentication Base URI* (`https://SOTTODOMINIO.auth.marketingcloudapis.com/`), più il **MID** della Business Unit.
3. Crea i quattro secret della tabella qui sotto.
4. Prova: lancia la verifica scrivendo nel campo **Email da verificare** `mc:name:` seguito dal nome di un'email esistente.

| Name | Valore |
|---|---|
| `MC_SUBDOMAIN` | solo la parte `SOTTODOMINIO` dell'Authentication Base URI |
| `MC_CLIENT_ID` | Client Id |
| `MC_CLIENT_SECRET` | Client Secret |
| `MC_ACCOUNT_ID` | MID della Business Unit |

### 5.4 Collega SharePoint (Microsoft 365)

1. Chiedi all'IT (testo pronto nell'appendice B) di:
   - registrare un'app in Microsoft Entra ID con un *client secret*;
   - darle il permesso applicativo Microsoft Graph **Sites.Selected**, con consenso amministratore;
   - concedere all'app il ruolo **write** solo sul sito SharePoint del team.
2. Crea tre secret: `M365_TENANT_ID` (ID del tenant), `M365_CLIENT_ID` (ID dell'applicazione) e `M365_CLIENT_SECRET` (valore del secret).
3. Apri **Inserire le variabili**, clicca **New repository variable** e crea le due variabili della tabella qui sotto.
4. Nella raccolta documenti principale del sito (*Documenti*) crea la cartella `Report-QA-Email`.
5. Prova: lancia la verifica con la spunta **Carica il report su SharePoint**. Il link al file caricato compare nel riepilogo, alla voce **Report su SharePoint**.

| Name | Value | Esempio |
|---|---|---|
| `SHAREPOINT_HOSTNAME` | dominio SharePoint | `nomeazienda.sharepoint.com` |
| `SHAREPOINT_SITE_PATH` | percorso del sito | `/sites/MarketingCloud` |

## 6. Misurare il tempo risparmiato (livelli 4 e 5)

L'obiettivo chiede una riduzione documentata dei tempi: almeno il 30% per il livello 4 e almeno il 50% per il livello 5.

1. Cronometra 2–3 verifiche **manuali** complete su email reali, con lo stesso perimetro dell'agente: invio di test, apertura su Gmail, Outlook desktop, Outlook web, Apple Mail e Yahoo (desktop e mobile), screenshot, note e report finale.
2. Apri **Tempi della verifica manuale** e clicca la matita (**Edit this file**). Sotto l'intestazione aggiungi una riga per ogni misura, come nell'esempio qui sotto.
3. Clicca **Commit changes…** e poi di nuovo **Commit changes**.
4. Da quel momento ogni run mostra nel riepilogo la sezione **Tempo risparmiato**, con:
   - il tempo manuale medio;
   - il tempo con l'agente;
   - la percentuale di riduzione;
   - per le soglie del 30% e del 50%, l'esito *RAGGIUNTO* o *non raggiunto*.

```
data,operatore,email,minuti,note
2027-01-12,Luca Vitale,Newsletter gennaio,45,5 client desktop e mobile
```

Il tempo con l'agente è dato dai secondi di elaborazione più 3 minuti fissi, che coprono compilazione del modulo, attesa del run, download e lettura del report. Per un dato più solido cronometra anche 2–3 verifiche con l'agente, dal clic su **Run workflow** alla fine della lettura del report, e riporta entrambe le misure nella presentazione.

## 7. Cosa fare per l'obiettivo What 2

### Livello 3 – Raggiungimento

- [x] Processo ripetitivo individuato e PoC basato su AI: questo repository.
- [x] Script e prompt strutturati: motore di regole e agente con strumenti (`email_qa/agent.py`).
- [ ] **Collaudo su un caso d'uso reale**: il collaudo sui materiali di What 1 (template ES_Template_Base e newsletter Aurora Outdoor) è già fatto. Per una prova più solida verifica almeno un'email vera di un progetto (sezione 4) e conserva il link del run e `report.html`.
- [ ] **Presentazione al team**: usa la presentazione per il team e aggiorna la slide *Risultati* con i tuoi numeri. Come demo, lancia dal vivo una verifica su `aurora_newsletter_moderna.html` e mostra riepilogo e anteprime. Annota data e partecipanti dell'allineamento.

### Livello 4 – Superamento

- [ ] **Integrazione con Marketing Cloud e/o Microsoft 365**: sezioni 5.3 e 5.4. Prova: un run con `mc:name:…` e il report caricato su SharePoint.
- [ ] **Riduzione dei tempi di almeno il 30%**: sezione 6. Prova: la sezione *Tempo risparmiato* del riepilogo.
- [ ] **Linee guida su SharePoint**: apri *Linee guida per i colleghi*, scarica il file con il pulsante di download, caricalo sul sito SharePoint del team e condividi il link.

### Livello 5 – Eccellenza

- [ ] **Automazione end-to-end**: un solo run in modalità `agent` con `mc:name:…`, link e SharePoint attivi, senza passaggi manuali intermedi.
- [ ] **Riduzione di almeno il 50% e accuratezza del 100%**:
  - verifica almeno 10 email reali con l'agente e, per ognuna, fai controllare l'esito a un collega sui client veri;
  - annota falsi allarmi e difetti non segnalati nella tabella qui sotto;
  - per ogni errore apri una issue nel repository con l'HTML e la descrizione: l'email diventa un caso del set di prova e le regole vengono corrette (puoi chiederlo a Copilot);
  - il 100% è raggiunto quando le ultime email verificate non richiedono correzioni al report.
- [ ] **Asset standard della practice**: presentalo come strumento riutilizzabile. Per un altro progetto basta caricare le sue email o collegare la sua Business Unit. Dai accesso ai colleghi da **Settings → Collaborators**, oppure spostando il repository nell'organizzazione aziendale.

| Data | Email | Esito dell'agente | Controllo del collega | Falsi allarmi | Difetti non segnalati |
|---|---|---|---|---|---|
| | | | | | |

### Ordine consigliato

1. **Oggi:** fai la prima prova (sezione 3), rendi privato il repository (sezione 5.1) e invia le tre richieste dell'appendice B.
2. **Questa settimana:** misura i tempi manuali (sezione 6) e verifica una prima email reale (sezione 4).
3. **Quando arrivano le credenziali:** completa le sezioni 5.2–5.4 e lancia un run end-to-end.
4. **Poi:** presentazione al team, linee guida su SharePoint e validazione sulle 10 email.

## 8. Usare l'agente dal PC (facoltativo)

La versione per PC serve in due casi: per l'invio reale su caselle di test (arrivo, cartella spam, SPF/DKIM/DMARC su Gmail, Outlook.com, Yahoo, iCloud) oppure se non vuoi usare GitHub. Richiede Python 3.10 o superiore e Chrome o Edge. I passi di installazione sono nel [README](../README.md#installazione-locale-alternativa); le caselle di test si configurano nella sezione `seed` di `config.example.yaml`.

## 9. Problemi frequenti

| Cosa vedi | Perché | Cosa fare |
|---|---|---|
| Manca il pulsante **Run workflow** | Non hai fatto l'accesso, oppure non hai selezionato il workflow a sinistra | Accedi come `luca-vitale-lutech` e apri il link *Avviare una verifica* |
| Manca la scheda **Settings** | Non hai fatto l'accesso, oppure la finestra è stretta | Accedi; se ancora non la vedi, cercala nel menu **…** accanto alle schede |
| Run rosso con **File non trovato** | Il nome è diverso da quello del file caricato | Copia il nome esatto dall'elenco nel passo *Verifica email* |
| Avviso *Secret LLM_BASE_URL non impostato* | L'AI non è configurata | Normale finché non completi la sezione 5.2 |
| `Modalita': deterministico (AI non disponibile)` | L'endpoint del modello non risponde | Controlla `LLM_BASE_URL` con l'IT |
| `deterministico (agente AI … non completato)` con *HTTP 401* nelle **Note** | Chiave errata | Ricontrolla `LLM_API_KEY` |
| Come sopra, ma con *HTTP 404* | Endpoint o nome del deployment errati | `LLM_BASE_URL` deve finire con `/openai/v1`; ricontrolla `LLM_MODEL` |
| Come sopra, ma con *HTTP 400* | Il modello ha rifiutato la richiesta, per esempio perché non supporta il *function calling* | Leggi il messaggio nelle **Note**; se serve, chiedi all'IT un altro deployment |
| Run rosso con *Errore: Autenticazione Marketing Cloud fallita* o *Configurazione Marketing Cloud incompleta* | Secret `MC_*` mancanti o errati, oppure package disattivato | Ricontrolla i quattro secret della sezione 5.3 |
| Run rosso con *Errore: Nessun asset chiamato '…'* | Il nome non coincide con quello in Content Builder | Copia il nome esatto oppure usa `mc:ID` |
| Run rosso con *Errore: SharePoint non configurato* o *Configurazione Microsoft 365 incompleta* | Mancano variabili o secret della sezione 5.4 | Crea quelli mancanti. Il report resta comunque nel riepilogo e nell'artifact |
| Run rosso con *Errore: Sito SharePoint non trovato* o *HTTP 403* | Variabili errate o ruolo *write* non concesso sul sito | Ricontrolla le variabili e chiedi all'IT di verificare il permesso. Il report resta comunque nel riepilogo e nell'artifact |
| *Link non verificabili* sull'email di esempio | Il dominio dell'esempio è inventato | Normale. Sulle email reali la segnalazione indica link davvero non raggiungibili |
| L'artifact non c'è più | Viene conservato per 7 giorni | Rilancia la verifica |

## Appendice A – Elenco di secret e variabili

| Nome | Tipo | Serve per | Chi te lo fornisce |
|---|---|---|---|
| `LLM_BASE_URL` | secret | AI | IT (Azure OpenAI) |
| `LLM_MODEL` | secret | AI | IT (nome del deployment) |
| `LLM_API_KEY` | secret | AI | IT |
| `MC_SUBDOMAIN` | secret | Marketing Cloud | amministratore MC (Authentication Base URI) |
| `MC_CLIENT_ID` | secret | Marketing Cloud | amministratore MC |
| `MC_CLIENT_SECRET` | secret | Marketing Cloud | amministratore MC |
| `MC_ACCOUNT_ID` | secret | Marketing Cloud | amministratore MC (MID) |
| `M365_TENANT_ID` | secret | SharePoint | IT |
| `M365_CLIENT_ID` | secret | SharePoint | IT |
| `M365_CLIENT_SECRET` | secret | SharePoint | IT |
| `SHAREPOINT_HOSTNAME` | variabile | SharePoint | indirizzo del sito del team |
| `SHAREPOINT_SITE_PATH` | variabile | SharePoint | indirizzo del sito del team |

I secret non sono più leggibili dopo il salvataggio, nemmeno da te: puoi solo sostituirli. Non scriverli mai nei file del repository.

## Appendice B – Testi pronti da inviare

### All'IT – accesso ad Azure OpenAI

```
Oggetto: Accesso ad Azure OpenAI per l'agente QA email (obiettivo What 2)

Ciao, per l'obiettivo What 2 sto realizzando un agente AI che controlla
le email di Marketing Cloud prima dell'invio. Gira su GitHub Actions e
usa un endpoint compatibile con l'API OpenAI. Mi servirebbero:
- il deployment di un modello GPT con function calling (per esempio
  GPT-4.1 mini o GPT-5 mini) su una risorsa Azure OpenAI aziendale;
- l'endpoint v1 (https://NOME-RISORSA.openai.azure.com/openai/v1),
  il nome del deployment e una chiave API.

Al modello arrivano parti dell'HTML delle email (testi, link, stili),
senza dati dei destinatari. Volume stimato: qualche decina di verifiche
al mese. Mi confermi anche che è consentito inviare a questo servizio
l'HTML delle email dei clienti?

Grazie, Luca
```

### All'IT – app per SharePoint

```
Oggetto: App Entra ID con Sites.Selected per i report su SharePoint

Ciao, per l'agente QA email (obiettivo What 2) mi servirebbe un'app
registrata in Microsoft Entra ID che carichi i report HTML in una
cartella del sito SharePoint del team:
- permesso applicativo Microsoft Graph Sites.Selected, con consenso
  amministratore (nessun accesso agli altri siti);
- ruolo "write" concesso all'app solo sul sito
  https://NOMEAZIENDA.sharepoint.com/sites/NOME-SITO
  (per esempio con POST /sites/{site-id}/permissions oppure con
  Grant-PnPAzureADAppSitePermission);
- un client secret.

Mi servono ID del tenant, ID dell'applicazione e valore del client
secret.

Grazie, Luca
```

### All'amministratore di Marketing Cloud

```
Oggetto: Installed Package API per l'agente QA email

Ciao, per l'agente QA email (obiettivo What 2) mi servirebbe un
Installed Package nella Business Unit ________:
- Setup > Platform Tools > Apps > Installed Packages > New, poi
  Add Component > API Integration > Server-to-Server;
- permessi in sola lettura: Email (Read), Saved Content (Read),
  Documents and Images (Read).

Mi servono Client Id, Client Secret, Authentication Base URI e MID
della Business Unit. L'agente legge soltanto le email da Content
Builder e non invia nulla.

Grazie, Luca
```

## Per approfondire

- [README](../README.md): come funziona, cosa controlla, limiti noti, uso dal PC.
- [Linee guida d'uso](LINEE_GUIDA_UTILIZZO.md): versione sintetica per i colleghi, da caricare su SharePoint.
- [Stato dell'obiettivo](OBIETTIVO_WHAT2.md): tabella dei livelli con le evidenze.
