#!/usr/bin/env python3
"""frenate_sospette.py — frenate segnate "di Daniele" che potrebbero essere del LIMITER o del MODELLO (06/12, v1 di Asmile).
NON toglie niente: elenca per Daniele, che decide (poi la decisione va nel registro decisioni_daniele.jsonl con uso non_daniele /
solo_freno_come, e il rigioco la legge da solo: esclusioni_daniele.py).

Per ogni frenata del maestro_video (classe umano/stop_umano) guarda i sensori di #001 da 3 s prima alla fine della frenata:
  - brake_out_deg / brake_target_deg / brake_cmd_deg (servo comandato dal limiter/sensor_hub): > 1 grado = non e' Daniele
  - limiter: lim_source/lim_zone presenti
  - CORRENTE DEL SERVO (INA219, servo_ma): a riposo ~25-45 mA; un blocco > 150 mA lungo >= 0,2 s vuol dire che qualcuno stava
    MUOVENDO il servo anche se brake_out dice 'free' (30/11: il primo modello comandava il servo fuori dal registro di sensor_hub)
  - eventi master_switch (freno di stazionamento) entro 2 s: spiegano la corrente senza essere una frenata del modello
Uso: python3 training/virtuale/frenate_sospette.py [sessioni...]  -> agents/rapporti/frenate_sospette_<data>.json
"""
import csv, json, os, sys, datetime

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import esclusioni_daniele as ED   # noqa: E402
MV = os.path.join(ASM, "asmile-loggers", "_maestro_video"); SEN = os.path.join(ASM, "asmile-loggers", "asmile-001", "_sensors", "sensors")
SESSIONI = ["session_20261203_114254", "session_20261203_171330", "session_20261203_173452", "session_20261201_151327",
            "session_20261130_155957_39cced83"]
I_SOGLIA, BLOCCO_MS = 150.0, 200


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def analizza(sess):
    L = [json.loads(l) for l in open(os.path.join(MV, f"{sess}.jsonl"))]
    h = L[0]; ev = [x for x in L if x["tipo"] == "frenata" and not x.get("prova")]
    esc = ED.esclusioni(sess)
    T, I, OUT, LIM = [], [], [], []
    master = []
    for fn in h["sensori"].split("+"):
        for r in csv.DictReader(open(os.path.join(SEN, fn))):
            t = num(r["t_ms"])
            if t is None:
                continue
            T.append(t); I.append(num(r["servo_ma"])); LIM.append(bool(r["lim_source"] or r["lim_zone"]))
            OUT.append(max([q for q in (num(r["brake_out_deg"]), num(r["brake_target_deg"]), num(r["brake_cmd_deg"])) if q is not None] or [0.0]))
        fa = os.path.join(SEN, fn.replace("sensors_", "actuators_"))
        if os.path.exists(fa):
            master += [num(r["t_ms"]) for r in csv.DictReader(open(fa)) if "master_switch" in (r.get("note") or "")]
    o = sorted(range(len(T)), key=lambda k: T[k]); T = [T[k] for k in o]; I = [I[k] for k in o]; OUT = [OUT[k] for k in o]; LIM = [LIM[k] for k in o]
    t_fine = max(q[1] for q in h["tratti_ms"]) if h.get("tratti_ms") else T[-1]
    riposo = sorted(I[k] for k in range(len(T)) if I[k] is not None and h["t0_ms"] <= T[k] <= t_fine)   # solo dentro il giro
    i_riposo = riposo[len(riposo) // 2] if riposo else None
    righe = []
    for x in ev:
        a, b = x["t_ms"] - 3000, x["t_ms"] + x["durata_s"] * 1000
        idx = [k for k in range(len(T)) if a <= T[k] <= b]
        ii = [I[k] for k in idx if I[k] is not None]
        # blocchi di corrente alta
        blocchi, inizio = [], None
        for k in idx:
            alto = I[k] is not None and I[k] > I_SOGLIA
            if alto and inizio is None:
                inizio = T[k]
            if not alto and inizio is not None:
                if T[k] - inizio >= BLOCCO_MS:
                    blocchi.append((inizio, T[k]))
                inizio = None
        if inizio is not None and idx and T[idx[-1]] - inizio >= BLOCCO_MS:
            blocchi.append((inizio, T[idx[-1]]))
        vicino_master = any(m is not None and a - 2000 <= m <= b + 2000 for m in master)
        out_max = max([OUT[k] for k in idx] or [0.0]); lim = any(LIM[k] for k in idx)
        motivi = []
        if out_max > 1.0 and not vicino_master:
            motivi.append(f"servo comandato dal limiter/sensor_hub fino a {out_max:.0f} gradi")
        if lim:
            motivi.append("limiter attivo (lim_source/lim_zone)")
        if blocchi and not vicino_master:
            b0 = blocchi[0]
            motivi.append(f"corrente servo > {I_SOGLIA:.0f} mA ({len(blocchi)} blocchi, il primo da {(b0[0] - x['t_ms']) / 1000:+.1f} s rispetto "
                          f"all'inizio della decelerazione, picco {max(ii):.0f} mA; a riposo {i_riposo:.0f} mA) con brake_out 'free': qualcuno muoveva il servo")
        tv = x["t_video_s"]; vid = f"{int(tv // 60):02d}:{tv % 60:04.1f}"
        dec = [v for t, v in esc.items() if abs(t - tv) <= ED.TOLL_S]
        righe.append(dict(video=vid, t_ms=x["t_ms"], classe=x.get("classe_regola"), v0_kmh=x["v0_kmh"], durata_s=x["durata_s"], causa=x.get("causa"),
                          sospetta=bool(motivi), motivi=motivi, gia_decisa_da_daniele=(dec[0]["uso"] if dec else None),
                          servo_picco_ma=round(max(ii), 0) if ii else None, master_switch_vicino=vicino_master))
    return dict(sessione=sess, servo_riposo_ma=i_riposo, frenate=righe, n_sospette=sum(r["sospetta"] for r in righe),
                n_sospette_non_decise=sum(r["sospetta"] and not r["gia_decisa_da_daniele"] for r in righe))


def main():
    ss = sys.argv[1:] or SESSIONI
    ris = dict(_nota=__doc__.split("\n")[0], quando=datetime.datetime.now().isoformat(timespec="seconds"), sessioni=[analizza(s) for s in ss])
    out = os.path.join(ASM, "agents", "rapporti", f"frenate_sospette_{datetime.date.today():%Y%m%d}.json")
    json.dump(ris, open(out, "w"), indent=1, ensure_ascii=False)
    for s in ris["sessioni"]:
        print(f"{s['sessione']}: {len(s['frenate'])} frenate, sospette {s['n_sospette']} (non ancora decise {s['n_sospette_non_decise']}), servo a riposo {s['servo_riposo_ma']} mA")
        for r in s["frenate"]:
            if r["sospetta"]:
                print(f"   {r['video']} {r['classe']} {r['v0_kmh']} km/h causa {r['causa']} | {'GIA DECISA: ' + r['gia_decisa_da_daniele'] if r['gia_decisa_da_daniele'] else 'DA VEDERE'} | {'; '.join(r['motivi'])}")
    print("->", out)


if __name__ == "__main__":
    main()
