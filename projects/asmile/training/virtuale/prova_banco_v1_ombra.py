#!/usr/bin/env python3
"""prova_banco_v1_ombra.py — prova A BANCO (Mac) di Asmile v1 in ombra COME A BORDO: AsmileV1Ombra riceve le righe grezze del
sensor_hub (sensors_*.csv, 50 Hz) e i fotogrammi (classi + Z della catena ricca), un passo alla volta, con un registro finto; confronta
le azioni con il rigioco del Mac (nuovo_<sess>_v1.json). Differenze attese e piccole: a bordo velocita', decelerazione e imbardata le
calcola il modulo dai sensori (nel rigioco vengono da maestro_video).

Uso: python training/virtuale/prova_banco_v1_ombra.py [--radice CARTELLA] [--sessioni a,b] [--tag v1]
     --radice = la copia del pacchetto (files/) da provare al posto del repo: si importa SOLO il codice impacchettato.
"""
import argparse, collections, json, os, sys, time


class RegFinto:
    def __init__(self):
        self.righe = []

    def scrivi(self, cosa, **kw):
        self.righe.append(dict(cosa=cosa, **kw))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--radice", default=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
    ap.add_argument("--dati", default=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
                    help="repo con asmile-loggers (video/sensori)")
    ap.add_argument("--sessioni", default="session_20261203_114254,session_20261203_173452,session_20261130_155957_39cced83")
    ap.add_argument("--tag", default="v1"); a = ap.parse_args()
    rad = os.path.abspath(a.radice)
    sys.path.insert(0, os.path.join(rad, "training", "virtuale"))
    import numpy as np
    import asmile_v1_ombra as AV
    assert os.path.abspath(AV.__file__).startswith(rad), f"importato {AV.__file__} invece della radice {rad}"
    RUN = os.path.expanduser("~/.asmile_seg_models/pi/runs/tempo_v5")
    SEN = os.path.join(a.dati, "asmile-loggers", "asmile-001", "_sensors", "sensors"); MV = os.path.join(a.dati, "asmile-loggers", "_maestro_video")
    ris = dict(radice=rad, modulo=AV.__file__, sessioni={})
    for sess in a.sessioni.split(","):
        L = [json.loads(l) for l in open(os.path.join(MV, f"{sess}.jsonl"))]
        h = L[0]; fot = [x for x in L if x["tipo"] == "fotogramma"]
        R0 = np.load(os.path.join(RUN, f"ricca_{sess}.npz")); CL, ZZ = R0["classi"], R0["Z"].astype(np.float32)
        reg = RegFinto()
        from corridoio_due_letture import carica_calib                # 07/12: calib sterzo dell'EPOCA del giro (verso invertito dal 04/12)
        cal = carica_calib("asmile-001", file_sensori=os.path.join(SEN, h["sensori"].split("+")[0]))
        O = AV.AsmileV1Ombra(reg, float(R0["f"]), float(R0["cx"]), float(R0["cy"]), os.path.join(rad, h["montaggio"]), calib=cal)
        assert O.attiva, reg.righe
        righe = []
        for fn in h["sensori"].split("+"):
            import csv
            righe += list(csv.DictReader(open(os.path.join(SEN, fn))))
        righe.sort(key=lambda r: float(r["t_ms"] or 0))
        j = 0; ms = []; az = []
        t0 = time.time()
        for n, r in enumerate(fot):
            while j < len(righe) and float(righe[j]["t_ms"] or 0) <= r["t_ms"]:
                O.sensore(righe[j]); j += 1
            dec = O.passo(n, r["t_ms"], r["v"], CL[n], ZZ[n])
            az.append((r["t_ms"] / 1000.0, dec["azione"]) if dec else None)        # None = fotogramma saltato (5 Hz)
            ms.append(reg.righe[-1].get("ms") if reg.righe and reg.righe[-1]["cosa"] == "asmile_v1" else None)
        ser = json.load(open(os.path.join(RUN, f"nuovo_{sess}_{a.tag}.json")))["serie"]
        mac = {round(x[0], 2): x[2] for x in ser}
        cop = [(mac[round(q[0], 2)], q[1]) for q in az if q is not None and round(q[0], 2) in mac]
        az = [q[1] for q in az if q is not None]
        uguali = sum(1 for x, y in cop if x == y)
        frena = ("rallenta", "frena_dolce", "stop_linea", "emergenza")
        fm = sum(1 for x, y in cop if (x in frena) == (y in frena))
        em_mac = sum(1 for x in ser if x[2] == "emergenza"); em_b = sum(1 for y in az if y == "emergenza")
        err = [q for q in reg.righe if q["cosa"] in ("asmile_v1_errore", "asmile_v1_spento")]
        msv = sorted(m for m in ms if m is not None)
        d = dict(fotogrammi=len(fot), passi_v1=len(az), confrontati_col_rigioco=len(cop), stessa_azione=round(uguali / max(len(cop), 1), 4),
                 stesso_frena_si_no=round(fm / max(len(cop), 1), 4),
                 emergenze_mac=em_mac, emergenze_bordo=em_b, errori=len(err), primo_errore=err[0] if err else None,
                 ms_passo_mac_mediana=msv[len(msv) // 2] if msv else None, ms_passo_p99=msv[int(len(msv) * 0.99)] if msv else None,
                 fotogrammi_ferma=sum(1 for q in reg.righe if q["cosa"] == "asmile_v1" and q["ferma"]),
                 comanda_sempre_false=all(q.get("comanda") is False for q in reg.righe if q["cosa"] == "asmile_v1"),
                 secondi=round(time.time() - t0, 1), azioni=dict(collections.Counter(az)))
        d["epoca_sterzo"] = cal.get("epoca")
        ris["sessioni"][sess] = d
        print(sess, json.dumps(d, ensure_ascii=False), flush=True)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "risultati_banco_v1_ombra.json" if a.tag == "v1" else f"risultati_banco_{a.tag}_ombra.json") if rad == a.dati else None
    if out:
        json.dump(ris, open(out, "w"), indent=1, ensure_ascii=False); print("->", out)
    else:
        print(json.dumps(ris, ensure_ascii=False)[:3000])


if __name__ == "__main__":
    main()
