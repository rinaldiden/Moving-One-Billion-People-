#!/usr/bin/env python3
"""rigioca_giro_v1_2_3.py — (14/12, solo Mac) RIGIOCA Asmile v1 (regole v1.2.2 attive o candidato v1.2.3) sui giri registrati di #001
con la CATENA DI BORDO: visione di bordo rifatta da estrai_giro_bordo.py negli istanti delle decisioni di bordo + sensor_hub del giro
(sterzo, ruota, giroscopio, IMU, GPS) dato riga per riga ad AsmileV1Ombra come fa Veicolo sul Pi (solo passato).

  --versione v122   training/virtuale/asmile_v1_ombra.py + regole_asmile.py (i file ATTIVI, solo importati)
  --versione v123   asmile_v1_2_3/asmile_v1_ombra_v1_2_3.py + regole_asmile_v1_2_3.py (la copia candidata)
  --corridoio bordo        come a bordo (curvatura dal solo encoder sterzo, zero dell'epoca)
  --corridoio giroscopio   curvatura dal solo giroscopio (peso encoder 0): separa l'effetto delle regole da quello dello zero sbagliato
Giro aperto: le azioni di Asmile non cambiano il moto registrato. Per l'emergenza E3 (v1.2.3) la decel "misurata" e' il massimo fra
quella del giro e quella che darebbe il freno di Asmile tenuto (0 nei primi 1,1 s, poi la decel chiesta, max 1,6): a bordo conta la
decel vera (st['a_freno_proprio'] = None).
VELOCITA': v di ogni decisione = quella del registro di bordo (ruota). Punto di aggancio per la "velocita' di riserva" dell'Arbitro
(pi/autonomous/proposte/velocita_asmile_20261214/, altro agente): --v-fonte arbitro, da collegare quando quel modulo c'e'.
Uscita (fuori da git): ~/.asmile_seg_models/pi/runs/tempo_v5/v123_<giro>_<versione>_<corridoio>.json
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/asmile_v1_2_3/rigioca_giro_v1_2_3.py g1112 --versione v123 --corridoio bordo
"""
import argparse, csv, glob, json, os, sys, time
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
VIRT = os.path.dirname(QUI)
ASM = os.path.abspath(os.path.join(VIRT, "..", ".."))
RUN = os.path.expanduser("~/.asmile_seg_models/pi/runs/tempo_v5")
LOGS = os.path.join(ASM, "asmile-loggers", "asmile-001")
SENS = {"g1112": os.path.join(LOGS, "giro_20261211_registri", "sensors_20261030_180021_e49ffbba.csv"),
        "g1012": os.path.join(LOGS, "session_20261210_173437_registri", "sensors_20261030_180022_33bd22cb.csv")}
REG = {"g1112": [os.path.join(LOGS, "giro_20261211_registri", f) for f in ("asmile_20261211_143049.jsonl", "asmile_20261211_145545.jsonl")],
       "g1012": [os.path.join(LOGS, "session_20261210_173437_registri", "asmile_20261210_173438.jsonl")]}
FRENI = ("frena_dolce", "stop_linea", "emergenza")
PRESA = {}


class RegFinto:
    def __init__(self):
        self.righe = []

    def scrivi(self, cosa, **d):
        self.righe.append(dict(cosa=cosa, **d))


def v_della_decisione(fonte, t_ms, v_registro):
    """14/12: punto di aggancio della velocita'. 'registro' = v del registro di bordo (encoder ruota, come la v1.2.2)."""
    if fonte == "registro":
        return float(v_registro)
    raise SystemExit("v dall'Arbitro (fonti.py: encoder ruota > GPS+IMU > BLE+IMU > IMU): da collegare al modulo di "
                     "pi/autonomous/proposte/velocita_asmile_20261214/ quando e' pronto (non e' di questo lavoro)")


def leggi_sensori(path, t0, t1):
    out = []
    with open(path, errors="ignore") as f:
        for r in csv.DictReader(f):
            try:
                t = float(r["t_ms"])
            except (TypeError, ValueError):
                continue
            if t0 <= t <= t1:
                out.append((t, r))
    return out


def decisioni_bordo(tag):
    D = {}
    for f in REG[tag]:
        for l in open(f):
            if '"asmile_v1"' not in l:
                continue
            try:
                d = json.loads(l)
            except ValueError:
                continue
            if d.get("cosa") == "asmile_v1":
                D[d["t_ms"]] = (d["azione"], d["regola"], d["motivo"], d.get("sterzo_lato"), d.get("sterzo_m"))
    return D


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("giro"); ap.add_argument("--versione", default="v123")
    ap.add_argument("--corridoio", default="bordo"); ap.add_argument("--v-fonte", default="registro")
    a = ap.parse_args()
    sys.path.insert(0, VIRT)
    if a.versione == "v123":
        sys.path.insert(0, QUI)
        import asmile_v1_ombra_v1_2_3 as OM
    elif a.versione == "v122":
        import asmile_v1_ombra as OM
    else:
        raise SystemExit("versione: v122 | v123")
    sys.path.insert(0, QUI)
    from asmile_v1_ombra_v1_2_3 import parametri_corridoio          # solo la funzione (niente catena v1.2.3 per la v122)
    pezzi = sorted(glob.glob(os.path.join(RUN, f"bordo_{a.giro}_*.npz")))
    sess = {}
    for p in pezzi:
        sess.setdefault(os.path.basename(p).split("_")[2], []).append(p)
    BORDO = decisioni_bordo(a.giro)
    ser = []; t_start = time.time()
    for s, lista in sorted(sess.items()):
        Z = [np.load(p) for p in lista]
        Z.sort(key=lambda z: int(z["t_ms"][0]))
        t0, t1 = int(Z[0]["t_ms"][0]) - 5000, int(Z[-1]["t_ms"][-1]) + 10
        righe = leggi_sensori(SENS[a.giro], t0, t1)
        reg = RegFinto()
        om = OM.AsmileV1Ombra(reg, float(Z[0]["f"]), float(Z[0]["cx"]), float(Z[0]["cy"]), os.path.join(ASM, "config", "montaggio_camera_001.json"),
                              **({"corridoio": a.corridoio} if a.versione == "v123" else {}))
        if not om.attiva:
            raise SystemExit(f"Asmile v1 non partito: {reg.righe}")
        if a.versione == "v122" and a.corridoio != "bordo":       # stessa opzione della copia, applicata in memoria (file attivo intatto)
            from corridoio_due_letture import CorridoioDueLetture, PARAMETRI, carica_calib, linea_tesla
            RIS = json.load(open(os.path.join(ASM, "training", "traiettoria", "risultati_linea_tesla.json")))
            par = dict(PARAMETRI, **{k: (float("inf") if v == "inf" else v) for k, v in RIS["varianti"]["T4_tesla_clotoide_ritorno_migliore"].items()})
            om.cor = CorridoioDueLetture(carica_calib("asmile-001"), params=parametri_corridoio(linea_tesla(par), a.corridoio))
        RA = om.AN.RA
        if not getattr(RA.decidi, "_presa", False):               # una volta sola per processo (stesso modulo per ogni sessione)
            def _avvolgi(f):
                def decidi_e_tieni(st):                            # solo per leggere margini e curvatura dopo (non cambia niente)
                    PRESA["st"] = st
                    return f(st)
                decidi_e_tieni._presa = True
                return decidi_e_tieni
            RA.decidi = _avvolgi(RA.decidi)
        presa = PRESA
        j = 0; seq = 0; freno_da = None; a_chiesta = 0.0
        for z in Z:
            for n in range(len(z["t_ms"])):
                tm = int(z["t_ms"][n])
                while j < len(righe) and righe[j][0] <= tm:
                    om.sensore(righe[j][1]); j += 1
                tt = tm / 1000.0
                a_prop = (min(a_chiesta, 1.6) if (freno_da is not None and tt - freno_da >= 1.1) else 0.0)
                om.catena.a_freno_proprio = a_prop
                seq += 1
                dec = om.passo(seq, tm, v_della_decisione(a.v_fonte, tm, z["v"][n]), z["classi"][n], z["Z"][n].astype(np.float32))
                if dec is None:
                    continue
                if dec["azione"] in FRENI:
                    freno_da = tt if freno_da is None else freno_da; a_chiesta = dec.get("decel") or 0.68
                else:
                    freno_da = None
                st = presa.get("st", {})
                b = BORDO.get(tm)
                ser.append(dict(t=round(tt, 3), v=round(float(z["v"][n]), 2), az=dec["azione"], reg=dec["regola"], mot=dec["motivo"][:220],
                                decel=dec.get("decel"), sl=dec.get("sterzo_lato"), sm=round(dec.get("sterzo_m") or 0.0, 2), oid=dec.get("oid"),
                                ten=bool(dec.get("tenuta")), marg=[None if x is None else round(x, 2) for x in st.get("margini", (None, None))],
                                k=round(st.get("k", 0.0), 3), ic=st.get("incrocio_cieco"), a_prop=a_prop,
                                bordo=None if b is None else dict(az=b[0], reg=b[1], mot=b[2][:120], sl=b[3], sm=b[4])))
        errs = [r for r in reg.righe if "errore" in r["cosa"] or "spento" in r["cosa"]]
        if errs:
            print("ERRORI:", errs[:3])
    out = os.path.join(RUN, f"v123_{a.giro}_{a.versione}_{a.corridoio}.json")
    json.dump(dict(giro=a.giro, versione=a.versione, corridoio=a.corridoio, v_fonte=a.v_fonte, serie=ser), open(out, "w"))
    ug = [x for x in ser if x["bordo"]]
    same = sum(1 for x in ug if x["az"] == x["bordo"]["az"] and x["reg"] == x["bordo"]["reg"])
    print(f"{a.giro} {a.versione} {a.corridoio}: {len(ser)} decisioni in {time.time() - t_start:.0f} s; uguali al bordo (azione+regola) "
          f"{same}/{len(ug)} = {same / max(len(ug), 1):.1%} -> {out}")


if __name__ == "__main__":
    main()
