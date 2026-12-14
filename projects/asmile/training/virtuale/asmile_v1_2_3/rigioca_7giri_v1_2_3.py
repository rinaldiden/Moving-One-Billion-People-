#!/usr/bin/env python3
"""rigioca_7giri_v1_2_3.py — (14/12, solo Mac) REGRESSIONI della v1.2.3 sui 7 giri di riferimento gia' usati per la v1.2
(V1_2_CANDIDATI.md: 5 giri di congela_v1_1.SESS con le 58 frenate di Daniele + 07/12 165941 e 171444; correzioni 114254 21/22).
Stesso rigioco di asmile_nuovo.gira (catena di bordo c1 dai grezzi ricca_<sess>.npz, corridoio NUOVO, bici ferma) e stesso metro di
riconta_serie.py (V5.misura: frena da 2 s prima a 0,5 s dopo l'inizio della frenata di Daniele; esclusioni del registro).
v122 = asmile_nuovo.py + regole_asmile.py ATTIVI (solo importati); v123 = le copie in questa cartella. Per l'emergenza E3 a giro aperto
la catena riceve anche la decel che darebbe il freno di Asmile tenuto (come rigioca_giro_v1_2_3.py).
Uscita: training/virtuale/asmile_v1_2_3/regressioni_7giri_<versione>.json
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/asmile_v1_2_3/rigioca_7giri_v1_2_3.py v122|v123
"""
import json, os, sys, time
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__)); VIRT = os.path.dirname(QUI)
SESS = ["session_20261203_114254", "session_20261203_171330", "session_20261203_173452", "session_20261201_151327",
        "session_20261130_155957_39cced83", "session_20261207_165941", "session_20261207_171444"]
FRENI = ("frena_dolce", "stop_linea", "emergenza")


def gira(AN, sess):
    """= asmile_nuovo.gira (corr NUOVO, ferma=True) + a_freno_proprio per E3."""
    V5, CC = AN.V5, AN.CC
    testa, fot, ev, tf, _, _, _ = V5.leggi(sess)
    R0 = np.load(AN.ricca_di(sess)); CL, ZZ = R0["classi"], R0["Z"].astype(np.float32)
    tieni, tl = [], None
    for n, r in enumerate(fot):
        if tl is None or r["t_ms"] / 1000.0 - tl >= AN.PASSO_S:
            tieni.append(n); tl = r["t_ms"] / 1000.0
    if len(tieni) < len(fot):
        fot = [fot[n] for n in tieni]; CL = CL[tieni]; ZZ = ZZ[tieni]
    S = AN.stati_sensori(testa, fot); FS = AN.stati_ferma(testa, fot, CL)
    XC, *_ = CC.x_su_griglia(S[:, 0], S[:, 1], S[:, 2], CC.NUOVO, AN.ZG)
    C = AN.CatenaV1(float(R0["f"]), float(R0["cx"]), float(R0["cy"]), os.path.join(V5.ASM, testa["montaggio"]))
    freno_da, a_ch = None, 0.0
    for n, r in enumerate(fot):
        t = r["t_ms"] / 1000.0
        C.a_freno_proprio = min(a_ch, 1.6) if (freno_da is not None and t - freno_da >= 1.1) else 0.0
        d = C.fotogramma(t, r["v"], r.get("acc", 0.0), r.get("imbardata_dps", 0.0), CL[n], ZZ[n], XC[n], S[n],
                         ferma=bool(FS[n]["ferma"]), ferma_vista=bool(FS[n]["ferma"]))
        if d["azione"] in FRENI:
            freno_da = t if freno_da is None else freno_da; a_ch = d.get("decel") or 0.68
        else:
            freno_da = None
    C.chiudi()
    return testa, fot, ev, tf, C.ser


def main():
    ver = sys.argv[1]
    sys.path.insert(0, VIRT)
    if ver == "v123":
        sys.path.insert(0, QUI); import asmile_nuovo_v1_2_3 as AN
    else:
        import asmile_nuovo as AN
    import rigioca_moto_relativo as RG
    t00 = time.time(); ris = dict(versione=ver, sessioni={}); tot = dict(frenate_daniele=0, prese=0, in_piu=0, emergenze=0, minuti=0.0)
    for s in SESS:
        testa, fot, ev, tf, ser = gira(AN, s)
        t0v = testa["t0_ms"] / 1000.0; minuti = len(ser) * 0.2 / 60
        m, pr, inp = AN.V5.misura(AN.a_stati(ser), ev, tf, t0v, minuti)
        fren = []
        for x in ev:
            tt = x["t_ms"] / 1000
            w = [q for q in ser if tt - RG.ANTICIPO_S <= q[0] <= tt + RG.TOLL_S and q[2] in AN.FRENA]
            fren.append(dict(video=f"{int(x['t_video_s'] // 60):02d}:{x['t_video_s'] % 60:04.1f}", causa=x["causa"], presa=bool(pr[x["t_ms"]]),
                             regola=(f"{w[0][2]} [{w[0][3]}] {w[0][4][:70]}" if w else "")))
        rpf = {}
        for e in inp:
            k = e["motivo"].split(" ")[0]; rpf[k] = rpf.get(k, 0) + 1
        st = dict(sx=sum(1 for q in ser if q[6] == "sx"), dx=sum(1 for q in ser if q[6] == "dx"))
        cor = AN.tabella_correzioni(s, ser, AN.prima(s) if s in ("session_20261203_114254",) else [], t0v) if s == "session_20261203_114254" else []
        ris["sessioni"][s] = dict(misura=m, frenate_daniele=fren, in_piu=inp, regole_in_piu=rpf, sterzo_passi=st,
                                  correzioni_ok=sum(1 for c in cor if c["esito"] == "ok") if cor else None, correzioni=cor)
        json.dump([list(q[:8]) for q in ser], open(os.path.join(AN.V5.RUN, f"v123_7giri_{ver}_{s}.json"), "w"))
        for k in ("frenate_daniele", "prese", "in_piu", "emergenze"):
            tot[k] += m[k]
        tot["minuti"] = round(tot["minuti"] + minuti, 1)
        print(f"{ver} {s}: prese {m['prese']}/{m['frenate_daniele']} in piu' {m['in_piu']} emerg {m['emergenze']}"
              + (f" correzioni {ris['sessioni'][s]['correzioni_ok']}/22" if cor else ""), flush=True)
    ris["totale"] = tot; ris["minuti_mac"] = round((time.time() - t00) / 60, 1)
    json.dump(ris, open(os.path.join(QUI, f"regressioni_7giri_{ver}.json"), "w"), indent=1, ensure_ascii=False)
    print(ver, tot)


if __name__ == "__main__":
    main()
