#!/usr/bin/env python3
"""valuta_stop_1112.py — misura delle etichette dello stop del maestro sul giro comandato 11/12 (506 fotogrammi dei 7 tratti,
etichette corrette A MANO in agents/ricerche/bordo_snello/stop_giro1112_mano.json = la verita').
PRIMA = SAM 3 da solo (lab_hr_sam3, regole di pittura del dataset); DOPO = stop_maestro.py (geometria dalle due camere + tempo +
prove esterne). Per fotogramma: stop se linea >= 150 px o cartello >= 30 px (a 512x288), come il "preso" di stop_giro1112.
Per caso: i 10 stop veri (14:44:58 e' una zebratura = negativo) presi se >= 1 fotogramma positivo nella finestra [-3 s, +1 s].
Uso: ~/.asmile_depth_venv/bin/python valuta_stop_1112.py [out.json]"""
import json, os, sys
import numpy as np, cv2
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import stop_maestro as S
B = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/stop1112/")
CASI = [("14:41:13", 1697, "A"), ("14:44:00", 1864, "B"), ("14:44:03", 1867, "B"), ("14:44:45", 1909, "C"), ("14:44:58", 1922, "C"),
        ("14:45:39", 1963, "D"), ("14:46:10", 1994, "E"), ("14:47:57", 2101, "F"), ("14:48:03", 2107, "F"), ("14:48:18", 2122, "G"),
        ("14:48:28", 2132, "G")]
FALSO = {"14:44:58"}


def stop_in(lab):
    return int((lab == 33).sum()) >= 150 or int((lab == 11).sum()) >= 30


def main(out):
    R = [json.loads(l) for l in open(B + "stop.jsonl")]
    sam = {json.loads(l)["file"]: json.loads(l) for l in open(B + "stop_sam3.jsonl")}
    vero, prima, cand_sam3, lsam = {}, {}, {}, {}
    for r in R:
        rel = r["file"].split(os.sep, 1)[1]
        vero[r["frame"]] = stop_in(cv2.imread(B + "lab/" + rel, 0))
        ls = cv2.resize(cv2.imread(sam[r["file"]]["lab_hr_sam3"], 0), (512, 288), interpolation=cv2.INTER_NEAREST)
        prima[r["frame"]] = stop_in(ls); cand_sam3[r["t"]] = int((np.isin(ls, (33, 11)) & S.COR).sum()); lsam[r["frame"]] = ls
    T = {r["frame"]: r["t"] for r in R}
    U = S.Unita("asmile-001", os.path.join(S.ASM, "logger", "depth", "calib_asmile-001.json"))
    E = S.Esterne(S.registro_sensori_001("session_20261211_143045"))
    sd = os.path.join(S.LOGS, "asmile-001", "session_20261211_143045")
    cp = S.coppie_001(sd, "moto_502_1252", indici=sorted(T))
    sam3 = lambda t: cand_sam3.get(min(cand_sam3, key=lambda k: abs(k - t)))
    res, Fs, ev = S.analizza("asmile-001", "session_20261211_143045", cp, U, E, sam3=sam3, salva=bool(os.environ.get("STOP_SET")))
    pos_t = set()
    for e in ev:
        if e["esito"] == "positivo":
            pos_t |= {f["t"] for f in e["f"]} | {b["t"] for b in e.get("indietro", [])}
    dopo = {fr: (round(T[fr], 3) in pos_t) for fr in T}
    # UNIONE col veto: SAM 3 resta dove la geometria non lo smentisce (zebratura/pedonali nel fotogramma, o negativo difficile:
    # candidato senza striscia trasversale e senza fermata), piu' i positivi del maestro (scritte, linee, senno di poi)
    byt = {round(F["t"], 3): F for F in Fs}; negt = {round(r["t"], 3) for r in res["negativi"]}
    veto = {}
    for fr in T:                                                                  # veto PER PIXEL: si tolgono i pixel stop di SAM 3 sopra
        F = byt.get(round(T[fr], 3))                                              # zebrature/pedonali riconosciute; il fotogramma resta stop
        if F is None:                                                             # solo se ne restano abbastanza
            veto[fr] = False; continue
        ls = lsam[fr].copy(); z = S.maschera_ids(F, F["no_ids"], dil=9)
        ls[z & np.isin(ls, (33, 11))] = 43
        veto[fr] = (round(T[fr], 3) in negt) or not stop_in(ls)
    unione = {fr: dopo[fr] or (prima[fr] and not veto[fr]) for fr in T}
    # CONFERMATO: SAM 3 tenuto solo dentro la finestra di un evento positivo del maestro (dal primo fotogramma col senno di poi
    # all'ultimo visto +1 s) e non smentito: e' la regola che usa il set automatico
    fin = [(min([f["t"] for f in e["f"]] + [b["t"] for b in e.get("indietro", [])]) - 0.3, e["t1"] + 1.0) for e in ev if e["esito"] == "positivo"]
    conf = {fr: dopo[fr] or (prima[fr] and not veto[fr] and any(a <= T[fr] <= b for a, b in fin)) for fr in T}
    def conta(P):
        tp = sum(P[f] and vero[f] for f in T); fp = sum(P[f] and not vero[f] for f in T); fn = sum(vero[f] and not P[f] for f in T)
        return dict(veri=tp, falsi=fp, mancati=fn)
    casi = []
    for ora, t, k in CASI:
        w = [f for f in T if t - 3 <= T[f] <= t + 1]
        casi.append(dict(ora=ora, tratto=k, falso=ora in FALSO, vero_in_etichetta=sum(vero[f] for f in w),
                         prima=sum(prima[f] for f in w) >= 1, dopo=sum(dopo[f] for f in w) >= 1, unione=sum(unione[f] for f in w) >= 1, confermato=sum(conf[f] for f in w) >= 1))
    ris = dict(fotogrammi=len(T), con_stop_vero=sum(vero.values()), prima_sam3=conta(prima), dopo_maestro=conta(dopo), unione_col_veto=conta(unione), sam3_confermato=conta(conf),
               stop_presi_confermato=sum(c["confermato"] for c in casi if not c["falso"]), zebratura_presa_confermato=any(c["confermato"] for c in casi if c["falso"]),
               stop_presi_unione=sum(c["unione"] for c in casi if not c["falso"]), zebratura_presa_unione=any(c["unione"] for c in casi if c["falso"]),
               veti_su_sam3=dict(giusti=sum(prima[f] and veto[f] and not vero[f] for f in T), sbagliati=sum(prima[f] and veto[f] and vero[f] for f in T)),
               casi=casi, stop_presi_prima=sum(c["prima"] for c in casi if not c["falso"]),
               stop_presi_dopo=sum(c["dopo"] for c in casi if not c["falso"]),
               zebratura_presa_prima=any(c["prima"] for c in casi if c["falso"]), zebratura_presa_dopo=any(c["dopo"] for c in casi if c["falso"]),
               eventi=[dict(tipo=e["tipo"], t0=e["t0"], t1=e["t1"], n=len(e["f"]), esito=e["esito"], prove=e.get("prove"), contro=e.get("contro"),
                            z=[f["z"] for f in e["f"]], indietro=[(b["t"], b["z"]) for b in e.get("indietro", [])]) for e in ev if len(e["f"]) >= 2],
               negativi=len(res["negativi"]), dubbi_negativi=len(res["dubbi_negativi"]))
    ris["fp_t"] = [round(T[f], 1) for f in sorted(T) if dopo[f] and not vero[f]]
    ris["fn_t"] = [round(T[f], 1) for f in sorted(T) if vero[f] and not dopo[f]]
    ris["fp_conf_t"] = [round(T[f], 1) for f in sorted(T) if conf[f] and not vero[f]]
    ris["fp_unione_t"] = [round(T[f], 1) for f in sorted(T) if unione[f] and not vero[f]]
    ris["fp_prima_t"] = [round(T[f], 1) for f in sorted(T) if prima[f] and not vero[f]]
    json.dump(ris, open(out, "w"), indent=1, default=float)
    print(json.dumps({k: v for k, v in ris.items() if k not in ("eventi", "casi")}, default=float))
    for c in casi:
        print(c)
    for e in ris["eventi"]:
        print(e)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(S.SET, "valuta_1112.json"))
