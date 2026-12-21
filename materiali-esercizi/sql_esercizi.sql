-- ============================================================
-- Esercizio 6 - Query per Automation Studio (Aurora Outdoor)
-- Data action consigliata per tutte: Overwrite
-- Il confronto tra testi non distingue maiuscole/minuscole, ma
-- usa comunque i valori esatti dei file: 'SI', 'Gold'.
-- ============================================================

-- Query A -> DE ES_Audience_Test (sendable, Primary Key ContactKey)
-- Atteso: 3 righe (C001, C002, C003)
SELECT ContactKey, FirstName, LastName, EmailAddress, Regione, Tier
FROM ES_Contatti
WHERE Consenso = 'SI' AND Test = 'SI'

-- Query B -> DE ES_Gold_Consenso (Primary Key ContactKey)
-- Atteso: 6 righe (C001, C005, C010, C014, C018, C021)
SELECT ContactKey, FirstName, EmailAddress, Tier
FROM ES_Contatti
WHERE Tier = 'Gold' AND Consenso = 'SI'

-- Query C -> DE ES_Riepilogo_Tier (Primary Key Tier)
-- Atteso: Gold 7, Silver 6, Bronze 8
SELECT Tier, COUNT(*) AS Totale
FROM ES_Contatti
GROUP BY Tier

-- ------------------------------------------------------------
-- Bonus: contatti con nome mancante, con testo alternativo
-- ------------------------------------------------------------
SELECT ContactKey,
       ISNULL(NULLIF(FirstName, ''), 'Cliente') AS Nome,
       EmailAddress
FROM ES_Contatti
WHERE Consenso = 'SI'

-- ------------------------------------------------------------
-- Esercizio finale: audience della campagna (Query F)
-- Target: ES_Campagna_Audience (sendable, Primary Key ContactKey)
-- ------------------------------------------------------------
SELECT ContactKey, FirstName, LastName, EmailAddress, Regione, Tier
FROM ES_Contatti
WHERE Consenso = 'SI' AND Test = 'SI'
