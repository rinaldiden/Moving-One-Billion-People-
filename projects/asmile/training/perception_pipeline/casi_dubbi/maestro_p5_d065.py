#!/usr/bin/env python3
"""maestro_p5_d065.py — D065/D066 sulle FRENATE NUOVE della regola P5 della v1.2.12 (D067: «persone che entrano nel corridoio: devi
frenare»). Per ogni frenata P5 nuova del rigioco (rigioco_guida.json, frenate.nuove, regola P5) misura con prove vere:
  - la Persona (o animale/bici) della regola nel registro di bordo (righe asmile_v1, stessa classe, distanza piu' vicina) e come
    si muove nei 3 s dopo: distanza (cala? si allontana?) e scarto laterale dal PERCORSO VERO di Daniele (ruota + giroscopio,
    ricalcolato a ogni istante) -> la Persona entra davvero dove passa Daniele?
  - Daniele frena o rallenta? (velocita' SOLO dall'encoder ruota; frenata = decel > 0,8 m/s2 col servo di Asmile <= 21 gradi)
  - segmentazione del maestro al fotogramma piu' vicino; fotogramma (cn_left) da guardare.
Uso: python3 maestro_p5_d065.py --out misure_p5.json
"""
import argparse, json, math, os, re, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import maestro_ombra_d065 as M                     # noqa: E402
from maestro_tolte_v1212_d065 import leggi_v1, RIG   # noqa: E402

SESS = {"1003": "session_20261221_100308", "1134": "session_20261221_113424", "1655": "session_20261221_165542",
        "1701": "session_20261221_170120"}
VIVI = ("persona", "animale", "bici", "cane", "gatto")


def oggetto(r, cl, dm):
    c = [o for o in (r.get("oggetti") or []) if str(o.get("classe", "")).startswith(cl) and o.get("d") is not None
         and o.get("xr0") is not None]
    return min(c, key=lambda o: abs(o["d"] - dm)) if c else None


def main():
    p = argparse.ArgumentParser(); p.add_argument("--out", required=True); a = p.parse_args()
    rig = json.load(open(RIG)); out = []
    for g, sess in SESS.items():
        nuove = [e for e in rig[g]["frenate"].get("nuove", []) if e["regola"] == "P5"]
        if not nuove:
            continue
        meta = json.loads(open(os.path.join(M.LOGS, "_ombra_freno", sess + ".jsonl")).readline())
        with open(os.path.join(M.LOGS, sess, "frames_left.csv")) as fh:
            next(fh); t_first = int(fh.readline().split(",")[1])
        tmin = min(e["tv"] for e in nuove) * 1000 + t_first - 20000; tmax = max(e["tv"] for e in nuove) * 1000 + t_first + 25000
        cal = M.SC.calib(quando=time.strftime("%Y-%m-%dT%H:%M:%S", time.strptime(sess[8:23], "%Y%m%d_%H%M%S")))
        S = M.prepara_sensori(M.leggi_sensori(meta["file_sensori"], tmin, tmax), cal)
        V1 = leggi_v1(M.registro_sessione(sess)); OM = M.leggi_ombra(sess); SG = M.leggi_seg(sess)
        for e in nuove:
            mm = re.match(r"\s*(\w+) ([\d.]+) m", e["motivo"]); cl, dm = mm.group(1), float(mm.group(2))
            t0 = e["tv"] + t_first / 1000
            m = dict(giro=g, sessione=sess, tv=e["tv"], ora=e["ora"], motivo=e["motivo"], classe=cl, d=dm, v_kmh_rigioco=e["v_kmh"])
            w = M.finestra(S, t0 - 0.5, t0 + 3.0); vs, acc = S["vs"], S["acc"]
            m["v0_kmh"] = round(float(vs[M.finestra(S, t0, t0 + 0.1)][0]) * 3.6, 1); m["vmin_kmh"] = round(float(np.nanmin(vs[w])) * 3.6, 1)
            br = [b if b is not None else 0.0 for b in S["br"][w]]; tt = S["t"][w]
            dd = [round(float(tt[k] - t0), 1) for k in range(len(br)) if acc[w][k] < -0.8 and br[k] <= 21.0 and vs[w][k] > 0.3]
            m["daniele_frena_s"] = dd[0] if dd else None
            m["daniele_dec_max"] = round(float(max([-acc[w][k] for k in range(len(br)) if br[k] <= 21.0] or [0])), 2)
            m["servo_max_deg"] = max(br) if br else None
            m["giro_3s_deg"] = round(float(np.sum(S["yaw"][w][:-1] * np.diff(S["t"][w]))), 1)
            # la Persona nel tempo: distanza e scarto dal percorso VERO (ricalcolato a ogni istante)
            traccia = []
            for r in V1:
                ts = r["t_ms"] / 1000
                if not (t0 - 0.3 <= ts <= t0 + 3.0):
                    continue
                o = oggetto(r, cl, dm if not traccia else traccia[-1]["d"])
                if o is None or (traccia and abs(o["d"] - traccia[-1]["d"]) > 1.5):
                    continue
                z, x, _ = M.percorso_vero(S, ts)
                near = [q for q in OM if abs(q["ts"] - ts) <= 0.4]
                k = min(near, key=lambda q: abs(q["ts"] - ts)).get("k") if near else 0.0
                Z = o["d"] + M.MUSO; L = 2.5; xp = (k or 0.0) * L * (Z - L * (1 - math.exp(-Z / L)))
                X0, X1 = o["xr0"] + xp, o["xr1"] + xp
                gap = None
                if z[-1] >= Z - 0.2:
                    xt = float(x[int(np.argmin(np.abs(z - Z)))])
                    gap = 0.0 if X0 <= xt <= X1 else min(abs(X0 - xt), abs(X1 - xt))
                traccia.append(dict(t=round(ts - t0, 2), d=o["d"], xr=[o["xr0"], o["xr1"]], zona=o.get("zona"), moto=o.get("moto"),
                                    gap=None if gap is None else round(gap, 2)))
            m["traccia_n"] = len(traccia)
            if traccia:
                gaps = [x["gap"] for x in traccia if x["gap"] is not None]
                m["gap_min_m"] = min(gaps) if gaps else None
                m["gap_inizio_m"] = gaps[0] if gaps else None
                if len(traccia) >= 3:
                    tt_ = [x["t"] for x in traccia]; d_ = [x["d"] for x in traccia]
                    m["d_pendenza_ms"] = round(float(np.polyfit(tt_, d_, 1)[0]), 2)
                    v0 = m["v0_kmh"] / 3.6
                    m["velocita_persona_ms"] = round(m["d_pendenza_ms"] + v0, 2)     # + = va nella nostra direzione (si allontana)
                m["moto"] = traccia[0].get("moto")
            m["traccia"] = traccia[:12]
            m["seg"] = M.seg_vicino(SG, int(t0 * 1000))
            out.append(m)
    json.dump(out, open(a.out, "w"), indent=1, default=float)
    for m in out:
        print(m["giro"], m["tv"], m["classe"], m["d"], "v", m["v0_kmh"], "min", m["vmin_kmh"], "DanF", m["daniele_frena_s"],
              m["daniele_dec_max"], "servo", m["servo_max_deg"], "gap0", m.get("gap_inizio_m"), "gapmin", m.get("gap_min_m"),
              "pend", m.get("d_pendenza_ms"), "vP", m.get("velocita_persona_ms"), m.get("moto"), "n", m["traccia_n"])


if __name__ == "__main__":
    main()
