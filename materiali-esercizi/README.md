# Materiali degli esercizi · Obiettivo 3 (Marketing Cloud)

Materiale di supporto alla guida `GUIDA_MARKETING_CLOUD_ESERCITAZIONI_LUCA_VITALE.pptx` (versione PDF nella cartella superiore).
Tutti i dati sono sintetici (azienda fittizia **Aurora Outdoor**). Sostituisci gli indirizzi `testN@tuodominio.example` con le tue caselle di test prima di ogni importazione e non inviare mai a indirizzi reali.

## File

| File | Uso | Esercizio |
|---|---|---|
| `contatti_esercizio.csv` | 20 contatti da importare in `ES_Contatti` | 2 |
| `contatti_aggiornamento.csv` | 3 righe per l'aggiornamento (C005, C012 modificati, C021 nuovo) | 2 |
| `contatti_test.csv` | 3 caselle di test per `ES_Contatti_Test` | 4 |
| `template_base.html` | Codice del template `ES_Template_Base` (header, slot `contenuto`, footer) | 3 |
| `campagna_riferimento.csv` | Dati di una campagna da 5.000 invii per calcolare le metriche | 5 |
| `sql_esercizi.sql` | Query A, B, C, bonus e Query F (campagna finale) | 6, finale |
| `ampscript_esercizi.txt` | Blocchi AMPscript (saluto con fallback, livello, Lookup) | 7, finale |
| `scheda_campagna.csv` | Scheda di consegna della campagna finale (da compilare) | finale |
| `registro_evidenze.csv` | Elenco delle evidenze da consegnare; colonne Esito e Note per il tutor | tutti |
| `risultati-attesi/` | Esportazioni attese delle DE e metriche corrette | 2, 5, 6 |
| `verifica_evidenze.py` | Controllo automatico delle esportazioni | 2, 5, 6, finale |

## Come si dimostra il lavoro

Ogni esercizio chiede una prova verificabile: schermate (`E<n>_<NN>_<descrizione>.png`), esportazioni CSV e messaggi ricevuti.
Salva tutto in `Evidenze_Cognome/E<n>` (`E1` … `E8`, `Finale`). L'elenco completo è nell'Appendice D della guida e in `registro_evidenze.csv`.

## Verifica automatica

Lo script usa solo la libreria standard di Python 3.

```bash
# controlla una cartella di evidenze (cerca ES_Contatti.csv, ES_Audience_Test.csv, ES_Gold_Consenso.csv, ...)
python verifica_evidenze.py --cartella ../Evidenze_Cognome/E2

# prova lo script sui risultati attesi (tutti i controlli devono risultare OK)
python verifica_evidenze.py --demo
```

Per ogni file trovato stampa **OK** o **KO** con il motivo (numero di record diverso, valori errati, colonne mancanti).
I file che non sono presenti vengono segnalati e non contano come errore: servono solo per gli esercizi già svolti.

## Valori attesi di riferimento

- `ES_Contatti`: 20 record dopo il primo import, 21 dopo l'aggiornamento; C005 = Gold, C012 = Lombardia e Silver.
- `ES_Audience_Test` (Query A): 3 righe (C001, C002, C003); `ES_Gold_Consenso` (Query B): 6 righe; `ES_Riepilogo_Tier` (Query C): Gold 7, Silver 6, Bronze 8.
- Metriche della campagna di riferimento: consegnati 4.800, open rate 33,75 %, CTR 5,63 %, CTOR 16,67 %.
