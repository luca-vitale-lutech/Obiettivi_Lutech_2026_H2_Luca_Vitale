# Email da verificare

Carica qui i file `.html` delle email da controllare con l'agente online.

1. In questa pagina clicca **Add file → Upload files**, trascina il file `.html` e premi **Commit changes**.
2. Vai su **Actions → Agente QA email (online) → Run workflow**. Nel campo **sorgente** scrivi solo il nome del file, per esempio `newsletter_gennaio.html`. Maiuscole e minuscole contano.
3. Dopo circa un minuto apri il run: il riepilogo mostra l'esito per client, mentre il report con le anteprime è nell'artifact `report-qa-email`.

Attenzione: ogni file caricato resta nella cronologia del repository. Carica email di clienti solo se il repository è **privato** e se le regole aziendali lo consentono. Se Marketing Cloud è collegato, non serve caricare nulla: scrivi `mc:name:Nome email` nel campo **sorgente**.

Guida completa: [`../docs/GUIDA_COMPLETA.md`](../docs/GUIDA_COMPLETA.md)
