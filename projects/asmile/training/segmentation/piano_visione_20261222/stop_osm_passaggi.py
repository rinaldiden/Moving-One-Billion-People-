#!/usr/bin/env python3
"""stop_osm_passaggi.py — D071 Fase 1.2: quali dei 23 stop OSM di Tirano hanno gia' almeno 2 PASSAGGI di #001 CON VIDEO sul Mac.
Passaggio = il GPS di #001 (hdop <= 3) passa entro R m dallo stop mentre la camera registra; due passaggi distinti se staccati da
> 60 s. Gli stop senza 2 passaggi sono la lista per il giro in bici di Daniele.
Uso: ~/.asmile_depth_venv/bin/python stop_osm_passaggi.py [R=25]  -> stampa e scrive d071_stop/osm_passaggi.json"""
import glob, json, os, sys
QUI = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path[:0] = [os.path.join(ASM, "training", "perception_pipeline", "stop"), os.path.join(ASM, "training", "perception_pipeline")]
import stop_maestro as S, tempi_video
sys.path.insert(0, os.path.join(ASM, "agents", "ricerche", "bordo_snello")); import fuga
PRIMA_RIMONTAGGIO = ("session_20261201_", "session_20261202_11")


def utile(nome):
    """passaggio che puo' entrare nel set: non vietato (rigioco/test/prova) e con la calib di oggi (dopo il rimontaggio del 02/12)."""
    return not fuga.vietata(nome) and not nome.startswith(PRIMA_RIMONTAGGIO)

R = float(sys.argv[1]) if len(sys.argv) > 1 else 25.0
OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/d071_stop/osm_passaggi.json")


def sessioni_con_video():
    L = os.path.join(S.LOGS, "asmile-001")
    for sd in sorted(glob.glob(os.path.join(L, "session_2026*"))):
        if not os.path.isdir(sd):
            continue
        v = os.path.exists(os.path.join(sd, "video_right.h264")) or os.path.exists(sd + "_right.h264") or glob.glob(os.path.join(sd, "moto_*_right.h264"))
        if v and os.path.exists(os.path.join(sd, "frames_right.csv")):
            yield os.path.basename(sd), sd


def main():
    osm = json.load(open(S.OSM)); stop = [s for s in osm["segnali"] if s["tipo"] == "stop"]
    pas = {s["id"]: [] for s in stop}; viste = []
    for nome, sd in sessioni_con_video():
        try:
            t = tempi_video.tempi(os.path.join(sd, "frames_right.csv"))
            E = S.Esterne(S.registro_sensori_001(nome))
        except Exception:
            continue
        if not t or not E.ok or not E.G:
            continue
        t0, t1 = t[0] / 1000.0, t[-1] / 1000.0
        G = [g for g in E.G if t0 <= g[0] <= t1 and g[3] <= 3]
        if not G:
            continue
        viste.append(nome)
        for s in stop:
            ult = None
            for g in G:
                if S.dist_m(g[1], g[2], s["lat"], s["lon"]) <= R:
                    if ult is None or g[0] - ult > 60:
                        pas[s["id"]].append(dict(sessione=nome, t_video=round(g[0] - t0, 1), utile=utile(nome)))
                    ult = g[0]
    ris = dict(raggio_m=R, sessioni_con_gps=viste, stop=[dict(id=s["id"], lat=s["lat"], lon=s["lon"], passaggi=pas[s["id"]],
                                                              n=len(pas[s["id"]]), n_utili=sum(p["utile"] for p in pas[s["id"]]))
                                                              for s in stop])
    ris["mancano"] = [x for x in ris["stop"] if x["n_utili"] < 2]
    json.dump(ris, open(OUT, "w"), indent=1)
    print("sessioni con video e GPS:", len(viste))
    for x in sorted(ris["stop"], key=lambda x: x["n_utili"]):
        print(x["id"], round(x["lat"], 6), round(x["lon"], 6), "passaggi utili", x["n_utili"], "tutti", x["n"], [p["sessione"][8:] + "@" + str(p["t_video"]) for p in x["passaggi"]][:4])
    print("stop OSM con meno di 2 passaggi utili:", len(ris["mancano"]), "su", len(stop))


if __name__ == "__main__":
    main()
