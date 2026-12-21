#!/usr/bin/env python3
"""Verifica automatica delle esportazioni degli esercizi (guida Marketing Cloud).

Uso:
    python verifica_evidenze.py --cartella ./export      # file esportati da Marketing Cloud
    python verifica_evidenze.py --demo                   # prova sui file di risultati-attesi/

Ogni Data Extension va esportata in CSV con il nome indicato nella guida
(es. ES_Contatti.csv). I file mancanti vengono segnalati e non contano come errori.
"""
import argparse
import csv
import io
import sys
from collections import Counter
from pathlib import Path

TEST_KEYS = ["C001", "C002", "C003"]


def leggi(path):
    raw = Path(path).read_bytes().decode("utf-8-sig", errors="replace")
    campione = raw[:2000]
    delim = max([",", ";", "\t"], key=campione.count)
    reader = csv.DictReader(io.StringIO(raw), delimiter=delim)
    righe = []
    for r in reader:
        righe.append({(k or "").strip(): (v or "").strip() for k, v in r.items()})
    return righe


def trova(cartella, nome):
    for cand in (nome + ".csv", nome + "_atteso.csv"):
        p = Path(cartella) / cand
        if p.exists():
            return p
    return None


def pct(v):
    v = v.replace("%", "").replace(",", ".").strip()
    return float(v)


def verifica_contatti(righe):
    esiti = []
    chiavi = sorted(r["ContactKey"] for r in righe)
    per_chiave = {r["ContactKey"]: r for r in righe}
    esiti.append(("21 record totali", len(righe) == 21, "trovati %d" % len(righe)))
    esiti.append(("ContactKey univoche da C001 a C021",
                  chiavi == ["C%03d" % i for i in range(1, 22)], ""))
    esiti.append(("C005 con Tier = Gold", per_chiave.get("C005", {}).get("Tier") == "Gold", ""))
    c12 = per_chiave.get("C012", {})
    esiti.append(("C012 con Regione = Lombardia e Tier = Silver",
                  c12.get("Regione") == "Lombardia" and c12.get("Tier") == "Silver", ""))
    esiti.append(("2 contatti con FirstName vuoto (C008, C014)",
                  sorted(k for k, r in per_chiave.items() if not r.get("FirstName")) == ["C008", "C014"], ""))
    tier = Counter(r["Tier"] for r in righe)
    esiti.append(("Gold/Silver/Bronze = 7/6/8", (tier["Gold"], tier["Silver"], tier["Bronze"]) == (7, 6, 8),
                  str(dict(tier))))
    esiti.append(("18 contatti con Consenso = SI", sum(r["Consenso"] == "SI" for r in righe) == 18, ""))
    return esiti


def verifica_test(righe, nome):
    chiavi = sorted(r["ContactKey"] for r in righe)
    esiti = [("3 record", len(righe) == 3, "trovati %d" % len(righe)),
             ("ContactKey = C001, C002, C003", chiavi == TEST_KEYS, str(chiavi))]
    esiti.append(("indirizzi email compilati e diversi tra loro",
                  all("@" in r.get("EmailAddress", "") for r in righe)
                  and len({r.get("EmailAddress") for r in righe}) == 3, ""))
    return esiti


def verifica_gold(righe):
    chiavi = sorted(r["ContactKey"] for r in righe)
    return [("6 record", len(righe) == 6, "trovati %d" % len(righe)),
            ("ContactKey = C001, C005, C010, C014, C018, C021",
             chiavi == ["C001", "C005", "C010", "C014", "C018", "C021"], str(chiavi)),
            ("tutti Gold", all(r["Tier"] == "Gold" for r in righe), "")]


def verifica_riepilogo(righe):
    d = {r["Tier"]: int(r["Totale"]) for r in righe}
    return [("3 righe", len(righe) == 3, "trovate %d" % len(righe)),
            ("Gold 7, Silver 6, Bronze 8", d == {"Gold": 7, "Silver": 6, "Bronze": 8}, str(d))]


def verifica_metriche(righe):
    atteso = {"Consegnati": 4800, "Delivery rate": 96.00, "Bounce rate": 4.00, "Open rate": 33.75,
              "CTR": 5.63, "CTOR": 16.67, "Unsubscribe rate": 0.38}
    d = {r["Metrica"]: r["Valore"] for r in righe}
    esiti = []
    for k, v in atteso.items():
        try:
            ok = abs(pct(d[k]) - v) <= 0.011
        except (KeyError, ValueError):
            ok = False
        esiti.append((k + " = " + str(v), ok, d.get(k, "mancante")))
    return esiti


CONTROLLI = [
    ("ES_Contatti", "E2 · ES_Contatti dopo l'aggiornamento", verifica_contatti),
    ("ES_Contatti_Test", "E4 · ES_Contatti_Test", lambda r: verifica_test(r, "ES_Contatti_Test")),
    ("ES_Audience_Test", "E6 · Query A", lambda r: verifica_test(r, "ES_Audience_Test")),
    ("ES_Gold_Consenso", "E6 · Query B", verifica_gold),
    ("ES_Riepilogo_Tier", "E6 · Query C", verifica_riepilogo),
    ("ES_Campagna_Audience", "Finale · audience della campagna", lambda r: verifica_test(r, "ES_Campagna_Audience")),
    ("Metriche", "E5 · foglio metriche (colonne Metrica, Valore)", verifica_metriche),
]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cartella", default=".", help="cartella con i CSV esportati")
    ap.add_argument("--demo", action="store_true", help="usa i file di risultati-attesi/")
    args = ap.parse_args(argv)
    cartella = Path(__file__).parent / "risultati-attesi" if args.demo else Path(args.cartella)

    errori = 0
    trovati = 0
    for nome, titolo, fn in CONTROLLI:
        p = trova(cartella, nome)
        print("\n== %s" % titolo)
        if p is None:
            print("   (file %s.csv non trovato: salto)" % nome)
            continue
        trovati += 1
        for descr, ok, dettaglio in fn(leggi(p)):
            print("   [%s] %s%s" % ("OK" if ok else "KO", descr, "" if ok or not dettaglio else "  -> " + dettaglio))
            errori += 0 if ok else 1
    print("\nFile controllati: %d | Controlli falliti: %d" % (trovati, errori))
    return 1 if errori or trovati == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
