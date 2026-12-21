#!/usr/bin/env python3
"""tempi_video.py — t_ms VERO di ogni fotogramma DECODIFICATO di un h264 di #001 (UNA funzione per tutti, 21/12/2026).

frames_<lato>.csv ha una riga per ogni fotogramma della camera, ma l'h264 puo' perderne: il 21/12 (session_20261221_100308)
la right ha perso 12 fotogrammi a k=6287 (buco di 800 ms nei pts). Chi usa "riga k del csv = fotogramma k decodificato" sbaglia
di 0,8 s da li' in poi (stereo spazzatura in tutto il parchetto). pts_<lato>.txt ha una riga per fotogramma DEL VIDEO: il tempo
vero e' pts + scarto csv-pts misurato sui primi fotogrammi (prima di ogni buco). Senza pts: si torna al csv (com'era).
Metodo trovato da asmile-bordo-snello (testa cordoli, cordoli_estrai.tempi).
"""
import csv, os


def _csv(p):
    # 03/12: se #001 si spegne mentre scrive, l'ultima riga resta tronca (t_ms vuoto) -> si salta
    return [int(r["t_ms"]) for r in csv.DictReader(open(p, errors="ignore")) if (r.get("t_ms") or "").strip().isdigit()]


def tempi(frames_csv, pts_txt=None):
    """lista dei t_ms per fotogramma decodificato k. frames_csv = .../frames_left.csv; pts_txt di default accanto (pts_left.txt)."""
    t = _csv(frames_csv) if os.path.exists(frames_csv) else []
    if pts_txt is None:
        d, n = os.path.split(frames_csv)
        pts_txt = os.path.join(d, n.replace("frames_", "pts_").replace(".csv", ".txt"))
    if not os.path.exists(pts_txt):
        return t
    p = [float(x) for x in open(pts_txt) if x.strip() and not x.startswith("#")]
    if not t:
        return [int(round(x)) for x in p]
    n = min(30, len(p), len(t))
    d = sorted(t[i] - p[i] for i in range(n))[n // 2]
    return [int(round(x + d)) for x in p]


if __name__ == "__main__":
    import sys
    sd = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..", "asmile-loggers", "asmile-001",
                                                              "session_20261221_100308")
    for lato in ("left", "right"):
        c = _csv(os.path.join(sd, f"frames_{lato}.csv")); v = tempi(os.path.join(sd, f"frames_{lato}.csv"))
        buchi = [(k, v[k] - v[k - 1]) for k in range(1, len(v)) if v[k] - v[k - 1] > 150]
        print(f"{lato}: righe csv {len(c)}, fotogrammi video {len(v)}, buchi {buchi[:5]}")
