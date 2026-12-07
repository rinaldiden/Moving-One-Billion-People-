#!/usr/bin/env python3
"""studia_curva_salis.py — come Daniele fa la curva a sinistra verso piazza Salis, passaggio per passaggio (8 passaggi del
25/11 riconosciuti dalle immagini, curva_salis_passaggi.json + il riferimento): velocita' (ruota), sterzo al piantone (calib
13/11: centro 4112, 0,02197 gradi/step, + = destra; dal 07/12 via sterzo_calib per epoca), imbardata, freno (servo), allineati sul PUNTO DI MASSIMA IMBARDATA della
curva e messi in funzione della distanza (m) da quel punto. Uscita: curva_salis_profilo.json (profilo medio v(s), sterzo(s))
+ grafico png per Daniele.
Uso: ~/.asmile_depth_venv/bin/python training/traiettoria/studia_curva_salis.py
"""
import csv, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
SENS = os.path.join(ASM, "asmile-loggers", "asmile-001", "_sensors", "sensors")
MAN = os.path.join(ASM, "training", "segmentation", "dataset_corridoio", "manifest.csv")
M_COUNT = 2.1219e-05
sys.path.insert(0, os.path.join(ASM, "pi", "steering"))
import sterzo_calib as SC   # noqa: E402  sterzo in gradi (+ destra) con centro e VERSO dell'epoca del file (07/12)


def leggi(p):
    cols = ("t_ms", "enc_wheel_cum", "enc_steer_raw", "imu_gz_dps", "brake_out_deg", "lim_speed_ms")
    out = {c: [] for c in cols}
    for x in csv.DictReader(open(p)):
        try:
            v = [float(x[c]) if x.get(c) not in (None, "") else np.nan for c in cols]
        except ValueError:
            continue
        if np.isnan(v[0]) or np.isnan(v[1]):
            continue
        for c, a in zip(cols, v):
            out[c].append(a)
    return {c: np.array(a) for c, a in out.items()}


def main():
    P = json.load(open(os.path.join(HERE, "curva_salis_passaggi.json")))
    pas = {s: v["fotogramma"] for s, v in P["passaggi"].items() if s.startswith("session_20261125")}
    pas["session_20261125_120812"] = 86
    man = {}
    for r in csv.DictReader(open(MAN)):
        if r["sessione"] in pas:
            man.setdefault(r["sessione"], []).append((int(r["frame"]), int(r["t_ms"]), r["sorgente_corridoio"]))
    cache, profili = {}, []
    for s, f in sorted(pas.items()):
        righe = sorted(man.get(s, []))
        if not righe:
            print(s, "niente nel manifest"); continue
        fr, tm, src = min(righe, key=lambda x: abs(x[0] - f))
        nome = next((w for w in src.split() if w.startswith("sensors_")), None)
        if not nome:
            print(s, "file sensori sconosciuto"); continue
        if nome not in cache:
            cache[nome] = leggi(os.path.join(SENS, nome))
        d = cache[nome]; t = d["t_ms"] / 1000.0; tc = tm / 1000.0
        w = (t > tc - 15) & (t < tc + 12)
        if w.sum() < 200:
            print(s, "sensori assenti attorno al passaggio"); continue
        tt, dist = t[w], (d["enc_wheel_cum"][w] - d["enc_wheel_cum"][w][0]) * M_COUNT
        v = np.convolve(np.gradient(dist, tt), np.ones(25) / 25, "same")
        gz = np.convolve(d["imu_gz_dps"][w], np.ones(15) / 15, "same")
        st = SC.gradi(d["enc_steer_raw"][w], SC.calib_file(os.path.join(SENS, nome)))
        # vertice = massima imbardata a SINISTRA (gz +) entro +-6 s dal fotogramma riconosciuto
        near = np.abs(tt - tc) < 6
        iv = np.nonzero(near)[0][np.argmax(gz[near])]
        s_rel = dist - dist[iv]
        yaw_tot = float(np.trapezoid(np.clip(gz[np.abs(s_rel) < 15], 0, None), tt[np.abs(s_rel) < 15]))
        griglia = np.arange(-25, 15.5, 0.5)
        prof = dict(sessione=s, file=nome, t_vertice=round(float(tt[iv]), 2), svolta_deg=round(yaw_tot, 1),
                    v_kmh=np.round(np.interp(griglia, s_rel, v * 3.6), 2).tolist(),
                    sterzo_deg=np.round(np.interp(griglia, s_rel, st), 2).tolist(),
                    freno_deg=np.round(np.interp(griglia, s_rel, np.nan_to_num(d["brake_out_deg"][w])), 1).tolist())
        profili.append(prof)
        vv = np.array(prof["v_kmh"]); ss = np.array(prof["sterzo_deg"])
        print(f"{s}: svolta {yaw_tot:+.0f} gradi | v a -20 m {vv[10]:.1f}, a -5 m {vv[40]:.1f}, al vertice {vv[50]:.1f}, a +10 m {vv[70]:.1f} km/h | "
              f"sterzo max sx {-ss.min():.1f} gradi a {griglia[np.argmin(ss)]:+.1f} m | freno max {max(prof['freno_deg']):.0f} gradi")
    if not profili:
        return
    V = np.array([p["v_kmh"] for p in profili]); S = np.array([p["sterzo_deg"] for p in profili])
    griglia = np.arange(-25, 15.5, 0.5)
    out = dict(curva="sinistra verso piazza Salis (Tirano)", passaggi=len(profili), griglia_m=griglia.tolist(),
               v_kmh_mediana=np.round(np.median(V, 0), 2).tolist(), v_kmh_p25=np.round(np.percentile(V, 25, 0), 2).tolist(),
               v_kmh_p75=np.round(np.percentile(V, 75, 0), 2).tolist(), sterzo_deg_mediana=np.round(np.median(S, 0), 2).tolist(),
               sterzo_deg_p25=np.round(np.percentile(S, 25, 0), 2).tolist(), sterzo_deg_p75=np.round(np.percentile(S, 75, 0), 2).tolist(),
               profili=profili, nota="s = metri dal punto di massima imbardata (vertice); + dopo. Sterzo + = destra.")
    json.dump(out, open(os.path.join(HERE, "curva_salis_profilo.json"), "w"), indent=1)
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    for p in profili:
        ax[0].plot(griglia, p["v_kmh"], color="0.75", lw=1); ax[1].plot(griglia, -np.array(p["sterzo_deg"]), color="0.75", lw=1)
    ax[0].plot(griglia, out["v_kmh_mediana"], "b", lw=2.5, label="mediana"); ax[0].set_ylabel("velocità km/h"); ax[0].legend()
    ax[1].plot(griglia, -np.array(out["sterzo_deg_mediana"]), "r", lw=2.5); ax[1].set_ylabel("sterzo a SINISTRA (gradi)")
    ax[1].set_xlabel("metri dal vertice della curva"); ax[0].set_title(f"Curva verso piazza Salis — {len(profili)} passaggi di Daniele (25/11)")
    for a in ax:
        a.axvline(0, color="k", lw=0.8); a.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(os.path.expanduser("~/Desktop/asmile_curva_piazza_salis/come_la_fai_tu.png"), dpi=110)
    print("profilo medio e grafico scritti")


if __name__ == "__main__":
    main()
