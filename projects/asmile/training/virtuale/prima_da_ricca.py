#!/usr/bin/env python3
"""prima_da_ricca.py — la POLICY DI PRIMA (catena di bordo + corridoio arancione + regole di oggi di pi/autonomous/policy, NIENTE
modificato) rigiocata dai dati GREZZI di estrai_catena_ricca.py (classi 288x512 + distanza stereo 36x64 per fotogramma), senza rifare
segmentazione e stereo. E' la stessa cosa che fa rigioca_corridoio_v5.py --arancione nella variante 'bordo_asmile_arancione'
(catena_bordo: oggetti.py + linea/cartello stop dalle maschere, poi gira_completo), ma per i giri SENZA registro di bordo (01/12: il
registro _asmile_bordo non c'e', e rigioca_corridoio_v5 lo vuole per le altre varianti).
Controllo: su un giro che ha gia' regole_<sess>_arancione.json (114254) la serie deve venire IDENTICA (--controlla).
Uscita: ~/.asmile_seg_models/pi/runs/tempo_v5/regole_<sess>_arancione.json (solo la chiave serie.bordo_asmile_arancione, stesso
formato: t, stato, v, motivo, cat, classe, d) + arancione_<sess>.npz, come rigioca_corridoio_v5 (li leggono asmile_nuovo.prima e il video).
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/virtuale/prima_da_ricca.py <sessione> [--controlla]
"""
import argparse, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rigioca_corridoio_v5 as V5          # noqa: E402
import rigioca_moto_relativo as RG          # noqa: E402


def serie_prima(sess):
    import maestro_video as M
    testa, fot, *_ = V5.leggi(sess)
    R0 = np.load(os.path.join(V5.RUN, f"ricca_{sess}.npz"))
    CL, ZZ = R0["classi"], R0["Z"].astype(np.float32)
    ogg = M.OggettiStereo(float(R0["f"]), float(R0["cx"]), float(R0["cy"]), montaggio_path=os.path.join(V5.ASM, testa["montaggio"]))
    cl = {c["it"]: c["id"] for c in json.load(open(os.path.join(V5.ASM, "training", "segmentation", "modello_pi", "classi_pi.json")))["classi"]}
    Xara = V5.corridoio_arancione(testa, fot)
    cs = []
    for n, r in enumerate(fot):
        x = V5.riempi(Xara[n]) if Xara[n] is not None else None
        if x is None:
            x = np.zeros(len(V5.ZG))
        cv_ = M.CorVero(x, V5.MUSO)
        bl = [dict(d=o["d"], xr0=o["xr0"], xr1=o["xr1"], h=o["h"], classe=o["classe"], fonte=o["fonte"], zona=o["zona"],
                   x=round(0.5 * (o["xs0"] + o["xs1"]), 2)) for o in ogg.misura(CL[n], ZZ[n], cv_)]
        bl += V5.stop_dalle_maschere(CL[n], ZZ[n], cv_, ogg, cl["linea di stop a terra"], cl["cartello stop"], V5.MUSO)
        cs.append((r["t_ms"] / 1000.0, r["v"], bl, "campione"))
    ser = V5.gira_completo(cs, RG.carica_policy(V5.ASM))
    return testa, fot, Xara, [(round(x[0], 3), x[2], x[1], x[4], x[5]) + (tuple(x[6:8]) if len(x) > 6 else (None, None)) for x in ser]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sessione"); ap.add_argument("--controlla", action="store_true"); a = ap.parse_args()
    testa, fot, Xara, ser = serie_prima(a.sessione)
    p = os.path.join(V5.RUN, f"regole_{a.sessione}_arancione.json")
    if a.controlla:
        old = json.load(open(p))["serie"]["bordo_asmile_arancione"]
        ug = sum(1 for x, y in zip(ser, old) if x[0] == y[0] and x[1] == y[1] and x[3] == y[3])
        print(f"controllo {a.sessione}: {ug}/{len(old)} campioni uguali (t, stato, motivo); lunghezze {len(ser)} / {len(old)}")
        return
    if os.path.exists(p):
        raise SystemExit(f"{p} esiste gia': non lo sovrascrivo (usa --controlla)")
    np.savez_compressed(os.path.join(V5.RUN, f"arancione_{a.sessione}.npz"), t_ms=np.array([r["t_ms"] for r in fot]), x=Xara)
    json.dump(dict(sessione=a.sessione, fonte="prima_da_ricca.py (catena di bordo dai dati grezzi + arancione + policy di oggi)",
                   serie={"bordo_asmile_arancione": ser}), open(p, "w"))
    print("->", p, len(ser), "campioni")


if __name__ == "__main__":
    main()
