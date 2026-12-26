#!/usr/bin/env python3
"""stato_regole.py (26/12) -- scrive regole_buone.json: per OGNI regola della 1.3.0 lo stato fra
   buona / buona dopo D082 / in rifacimento / dubbia / tolta / fuori (non e' una regola di guida),
con la fonte (DECISION_LOG e risposte di Daniele) e i conteggi veri dagli st della catena 1.3.0 (st130).
Regola d'uso in dataset.py: entrano nel bersaglio solo 'buona*'; 'buona dopo D082' solo con regole che contengono le D082 (v1221, v130).
Uso: ~/.asmile_depth_venv/bin/python decisore/stato_regole.py"""
import collections, glob, gzip, json, os, pickle, sys
QUI = os.path.dirname(os.path.abspath(__file__))

PROV = "buona (provvisoria: nessun verdetto contrario di Daniele trovato nel DECISION_LOG ne' nelle risposte; da confermare)"
# (regola, stato, perche/fonte)
STATI = [
    # --- in rifacimento: le regole di distanza dai muri (D091/D093), fuori dal bersaglio finche' la v1.3.1 non passa asmile-regressione
    ("S8", "in rifacimento", "D091 + D093: distanziarsi dal margine misurato, curva vera e v, senza tetti fissi; D092.2 (sterzato troppo, cancello). "
                             "Prima D082.4: 4 corse 'troppo' su 8. Fuori finche' la v1.3.1 non ha il PASSA di asmile-regressione"),
    ("B4", "in rifacimento", "D093 (S8/B4/CC), D082.9 veicolo fermo al centro: fermi dritti; D092.2 B4 21 gradi dx contro il cancello"),
    ("CC", "in rifacimento", "D093 (S8/B4/CC): correzione in curva dal margine misurato, senza tetti (8 gradi di sterzo.py)"),
    # --- buone dopo D082 (la 1.3.0 = 1.2.22 = 1.2.21 + tempi le contiene)
    ("B3", "buona dopo D082", "D082.1/.5/.6 frenata sullo spazio di frenata, D020 da k 0,05; D085.4 n.9 (portone: 'sterzerei') = regola nuova "
                              "non ancora scritta, nella 1.3.0 resta la frenata dolce (lato sicuro, Daniele lo sa)"),
    ("O1", "buona dopo D082", "D082.6 niente metri fissi; D085.2 n.3/4/5 (21/12 310,3 / 425,5 / 542,3 s) 'ok la 21', 'ok', 'come la 21'"),
    ("MR", "buona dopo D082", "nuova nella 1.2.21 (D082.1/.3/.6/.8/.11); D085.1 la frenata falsa 16/12 137,9 s tolta; D085.2 n.2 e n.10 giuste; "
                              "D092.1 emergenza nel vicolo giusta ('doveva frenare in emergenza'); D092.3 le MR prima delle curve erano dal corridoio "
                              "dritto (giroscopio muto), non dalla regola: il giro 26/12 entra solo con la correzione C2"),
    ("L1", "buona dopo D082", "D082.10 cartello + strada che finisce/incrocio a T"),
    ("E3", "buona dopo D082", "D082.8 emergenza subito se la dolce non basta, non dopo 1,1 s"),
    ("E1", "buona dopo D082", "D082.8 (decel necessaria > A_PICCO = emergenza); nessun verdetto contrario"),
    # --- dubbie: Daniele ha detto altro e la regola nuova non c'e' ancora (D093: «restano fuori: D092 come regole»)
    ("SG", "dubbia", "D092.4: 'posso arrivare piu' vicino alle persone, 4 o 5 metri, e tengo quella distanza restando dietro' (26/12 389-395 s: SG "
                     "rallenta a 2,6 km/h); D082.8 per l'emergenza. Esce dal dubbio quando la distanza da chi precede e' riscritta e confermata"),
    ("E4", "dubbia", "D092.5: 'emergenza solo se si avvicina davvero; un'auto ferma gia' nel corridoio: frenata o leggera schivata' (26/12 348,1 s E4)"),
    ("V1", "dubbia", "D085.3 'per ora lascia cosi'' (frenata o sterzata, servono piu' esempi) + D085.4 n.8 'rallenta e sterza per stare lontano': "
                     "la scelta frena/sterza non e' decisa; D092.3 V1 prima delle curve dal corridoio dritto"),
    # --- tolte
    ("SN", "tolta", "D050 (19/12): senza sterzo solo allerta, frenano le altre regole e avoid collision"),
    # --- non sono regole di guida da insegnare
    ("Z0", "fuori", "bici ferma: e' il pavimento (nessun azionamento), non un bersaglio"),
    ("PC", "fuori", "solo pre-carica (non frena): uscita a parte, non un'azione"),
    ("C7", "buona (provvisoria: zona senza stereo, nessun verdetto)", "08/12; nessun verdetto contrario"),
]
NOTE_PROV = {
    "B1": "correzione dal bordo (sterzo): non nominata in D091/D093 ma e' una correzione laterale: da guardare con la v1.3.1",
    "P1": "D092.4 riguarda anche le persone davanti (P1 rallenta/allerta a 26/12 389-395 s): da riguardare con la regola nuova di SG",
    "AC": "D028.4", "B2": "#6 #14", "O2": "R2/R5 14/12 frena sempre ai paletti", "O3": "D028.2", "C6": "C6 05-06/12", "X1": "08/12",
    "E4P": "D031.4 (resta con E4 dubbia? no: e' la frenata proporzionale quando c'e' tempo)", "PV": "R4 14/12", "P5": "R9", "P6": "06/12",
    "C1": "curve di Daniele", "S7": "15 km/h", "V2": "C3", "V3": "08/12", "IC": "R4 14/12 IN PROVA", "A1": "R7", "A2": "C6",
    "P2": "R3/R9", "P3": "R3", "P4": "C6", "B3V": "variante di B3", "E2": "#6",
}
FILTRI = [
    {"filtro": "F1", "stato": "buono dopo D082.11", "perche": "solo per cose basse DI LATO; la strada che finisce nel corridoio e' un ostacolo"},
    {"filtro": "F2", "stato": "buono dopo D082.2", "perche": "porta/portone/cancello = struttura"},
    {"filtro": "F10", "stato": "buono dopo D082.3", "perche": "non butta misure coerenti coi punti attorno"},
]
PAVIMENTO = ["collisione nello spazio di frenata (D082.1/.6)", "emergenza se decel necessaria > A_PICCO (D082.8)", "stop",
             "mai verso un lato con ostacolo (D082.5)", "corridoio 1,30 m", "limiti freno/sterzo", "bici ferma = niente"]


import re
INTATTI = set(re.findall(r"GIORNO_INTATTO:\s*(\d{8})", open(os.path.join(QUI, "BANCO_INTATTO.md")).read()))


def conta(st_dir):
    c = collections.Counter(); g = collections.defaultdict(set)
    for f in sorted(glob.glob(os.path.join(st_dir, "session_*.pkl.gz"))):
        s = os.path.basename(f)[:-7]
        if s.split("_")[1] in INTATTI:
            continue                                        # banco intatto: mai guardato, nemmeno contato per regola
        for r in pickle.load(gzip.open(f, "rb"))["recs"]:
            if r["v"] > 1.0 and not r["st"].get("ferma"):
                reg = (r["dec"].get("v130") or {}).get("regola") or "-"
                c[reg] += 1; g[reg].add(s.split("_")[1])
    return c, g


def main():
    st_dir = os.path.expanduser("~/.asmile_seg_models/decisore/st130")
    c, g = conta(st_dir)
    sys.path.insert(0, os.path.expanduser("~/asmile_rilasci/sorgente_v130/training/virtuale"))
    import regole_asmile as RA
    tutte = [r[0] for r in RA.TABELLA if not r[0].startswith("F") and r[0] != "VF"]
    noti = {r: (s, p) for r, s, p in STATI}
    regole = []
    for r in sorted(set(tutte) | set(k for k in c if k != "-"), key=lambda r: -c.get(r, 0)):
        s, p = noti.get(r, (PROV, NOTE_PROV.get(r, "")))
        regole.append(dict(regola=r, decisioni_in_moto=c.get(r, 0), giorni=len(g.get(r, ())), stato=s, perche=p))
    out = dict(creato="2026-12-24", aggiornato="2026-12-26", chi="maestro",
               versione_regole="v1.3.0 (= 1.2.22, regole_asmile sha256 082f8f0ee86c0bfa)",
               nota=("set per la fase A del decisore; lo conferma Daniele. Conteggi = decisioni in moto (v > 1 m/s, non ferma) degli st "
                     "ricostruiti con la catena VERA 1.3.0 (estrai_st.py v2), banco intatto escluso. 'in rifacimento' e 'dubbia' = fuori dal "
                     "bersaglio: i loro fotogrammi non si insegnano finche' non sono decisi."),
               niente_in_moto=c.get("-", 0), regole=regole, filtri=FILTRI, pavimento=PAVIMENTO)
    json.dump(out, open(os.path.join(QUI, "regole_buone.json"), "w"), ensure_ascii=False, indent=1)
    for r in regole:
        print(f"{r['regola']:4s} {r['decisioni_in_moto']:6d} {r['giorni']:2d}g  {r['stato'][:30]}")


if __name__ == "__main__":
    main()
