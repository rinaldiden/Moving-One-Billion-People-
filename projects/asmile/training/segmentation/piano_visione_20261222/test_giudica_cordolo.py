#!/usr/bin/env python3
"""test_giudica_cordolo.py — prova del giudice del fronte cordolo (D071, Fase 0), PRIMA di ogni esame.
1) sintetico: la stessa rete contro se' stessa NON e' migliore (K1 NO); una rete costruita +0,15 su tutti i tratti passa K1-K3;
   un calo di persona oltre il rumore fa cadere K4; +6% di ms fa cadere K5; un metro con 40 tratti fa cadere K0.
2) vero (--vero): Asmile in uso contro se' stesso col metro vero (metro_d071, rif 'senza_uso' a 72x128 finche' l'etichetta fine
   d'esame non c'e'): deve uscire "NON passa" con K1 NO.
Uso: test_giudica_cordolo.py [--vero]"""
import json, os, subprocess, sys
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import giudica_d071 as J

base = dict(nome="in_uso", rif="fine_senza_uso", n_tratti=60, recall=0.18, recall_uso=0.18, diff_recall=0.0, diff_ic95=[0.0, 0.0],
            p90_cm=38.0, p90_uso_cm=38.0, p90_diff_ic95=[0.0, 0.0], inventati=365, inventati_uso=365,
            protette={"parchetto": {n: dict(nuova=0.6, in_uso=0.6, ic95=[0.0, 0.0]) for n in J.CORD_PROTETTE}},
            ms_rel_p50=1.0, ms_rel_p99=1.0)
v = J.giudica_cordolo(base); k = {x["id"]: x["ok"] for x in v["criteri"]}
assert not v["passa"] and not k["K1"] and k["K0"] and k["K2"] and k["K3"] and k["K4"] and k["K5"], v
meglio = dict(base, recall=0.33, diff_recall=0.15, diff_ic95=[0.08, 0.22], diff_recall_seme2=0.13, inventati=300)
assert J.giudica_cordolo(meglio)["passa"], J.giudica_cordolo(meglio)
assert not J.giudica_cordolo(dict(meglio, diff_recall_seme2=-0.01))["passa"]
assert not J.giudica_cordolo(dict(meglio, diff_recall=0.09))["passa"]
assert not J.giudica_cordolo(dict(meglio, p90_cm=45.0, p90_diff_ic95=[2.0, 12.0]))["passa"]
assert not J.giudica_cordolo(dict(meglio, inventati=366))["passa"]
pg = {"session_20261219_180454": {"persona": dict(nuova=0.49, in_uso=0.53, ic95=[-0.06, -0.01]), "veicolo": dict(nuova=0.8, in_uso=0.8, ic95=[0, 0]),
                                  "muri": dict(nuova=0.2, in_uso=0.2, ic95=[0, 0])}}
r = J.giudica_cordolo(dict(meglio, protette=pg)); assert not r["passa"] and r["criteri"][4]["valore"][0]["classe"] == "persona di notte", r
assert not J.giudica_cordolo(dict(meglio, ms_rel_p50=1.06))["passa"]
assert not J.giudica_cordolo(dict(meglio, n_tratti=40))["passa"]
assert not J.giudica_cordolo(dict(meglio, rif="senza_uso"))["passa"]
print("sintetico OK: in uso contro se' stesso ->", v["verdetto"])
if "--vero" in sys.argv:
    out = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/d071/prova_giudice_in_uso.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    sys.path.insert(0, os.path.join(QUI, "..", "testa_cordoli")); import cordoli_testa as T
    subprocess.run([sys.executable, os.path.join(QUI, "metro_d071.py"), "--cand", T.IN_USO, "--nome", "in_uso_contro_se_stesso",
                    "--rif", "senza_uso", "--valuta", os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/rete_intera/prova_in_uso/valuta_rete.json"),
                    "--ms", "--out", out], check=True)
    m = json.load(open(out)); m["rif"] = J.CORD_RIF                       # solo per la prova: K0 lo si guarda a parte
    v = J.giudica_cordolo(m); k = {x["id"]: x["ok"] for x in v["criteri"]}
    print(v["verdetto"], {x["id"]: (x["ok"], x["valore"]) for x in v["criteri"]})
    assert not v["passa"] and not k["K1"], "in uso contro se' stesso non deve risultare migliore"
    assert m["diff_recall"] == 0 and m["inventati"] == m["inventati_uso"]
    print("vero OK: Asmile in uso NON e' migliore di se' stesso (n_tratti", m["n_tratti"], ")")
