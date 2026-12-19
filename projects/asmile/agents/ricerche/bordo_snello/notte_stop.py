#!/usr/bin/env python3
"""notte_stop.py — asmile-bordo-snello 19/12 sera, v1.2.11 punti 5 e 16 (STOP di notte, notte nel set).
Comparto 1 (segmentazione) e basta: regole, L1, corridoio, freno non si toccano. Asmile in uso (s4m_s0 int8 nhwc_rs) CONGELATO.

Misura la PRIMA VISTA dello STOP della segmentazione (non la prima azione L1: quella cade sempre a decel 0,68, dipende dalla
velocita'). Per ogni fotogramma (3,75 Hz, ingresso VERO di bordo Ingresso 'rif'): pixel stop {33 linea a terra, 11 cartello}
(oppure testa stop > SOGLIA) sul PIANO STRADA dentro una fascia diritta davanti (X da -0,65 a +1,15 m: corridoio 1,30 m allungato
di 0,5 m a destra come LS_DESTRA della L1, Z <= 15 m; la fascia NON curva con lo sterzo: approssimazione dichiarata).
Distanza della prima vista = odometro (v dei registri asmile_v1 integrata) fino alla LINEA, ancorata alle distanze L1 registrate.

Passi:
  estrai NOME VIDEO_H264 FRAMES_CSV        fotogrammi ogni PASSO=4 (3,75 Hz) -> OUT/NOME/bordo/fNNNNNN.png + idx.json
  vede   NOME ONNX TAG                     -> OUT/NOME/vede_TAG.json (per fotogramma: t, px stop nella fascia, z vicino/lontano)
  esame  TAG [TAG...]                      prime viste sugli STOP e falsi stop fuori dalle finestre -> json + tabella
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python notte_stop.py ...
"""
import csv, json, os, subprocess, sys
import numpy as np, cv2, onnxruntime as ort

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
BASE = os.path.expanduser("~/asmile_rilasci/_albero_v1_2_10")
LOG = os.path.join(ASM, "asmile-loggers", "asmile-001")
OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/notte1912/")
PASSO = 4
SOGLIA = float(os.environ.get("SOGLIA", "0.5"))
PX_MIN = int(os.environ.get("PX_MIN", "25"))          # come LS_PX_MIN della L1 (25 px a 144x256 = ~100 px a 288x512): vedi esame
X_SX, X_DX, Z_MAX = -0.65, 1.15, 15.0

# STOP veri (sessione -> eventi): t_l1 = prima azione L1 nei registri (s dal primo fotogramma right), finestra di avvicinamento
GIRI = {
    "notte": dict(video="session_20261219_180454_right.h264", frames="session_20261219_180454/frames_right.csv",
                  reg="giro_20261219_1805_registri/asmile_20261219_180455.jsonl", luce="notte",
                  stop=[("notte_152", 151.5, 138, 158.5), ("notte_309", 308.9, 296, 311.5)]),
    "g1446": dict(video="giro_20261219_1446_video/video_right.h264", frames="giro_20261219_1446_video/frames_right.csv",
                  reg="giro_20261219_1446_registri/raw/asmile/asmile_20261030_180042.jsonl", luce="giorno",
                  stop=[("g1446_182", 181.9, 168, 184.5)]),
    "g1637": dict(video="session_20261216_163753_right.h264", frames="session_20261216_163753/frames_right.csv",
                  reg="giro_20261216_1637_registri/asmile_20261216_163757.jsonl", luce="giorno (16:37, tramonto)",
                  stop=[("g1637_126", 126.1, 112, 128.5)]),
    "g1642": dict(video="session_20261216_164246_right.h264", frames="session_20261216_164246/frames_right.csv",
                  reg="giro_20261216_1642_registri/asmile_20261216_164246.jsonl", luce="giorno (16:42, tramonto)",
                  stop=[("g1642_44", 44.1, 30, 46.5)]),
}


def geometria():
    sys.path[:0] = [os.path.join(BASE, "logger", "depth"), os.path.join(BASE, "pi", "autonomous")]
    from stereo_common import Calib
    from piccolino.oggetti import Oggetti
    cal = Calib.load(os.path.join(BASE, "logger", "depth", "calib_asmile-001.json")); R = cal.rectify()
    P = R["P1"]; o = Oggetti(P[0, 0], P[0, 2], P[1, 2], unita="asmile-001")
    zr = o.z_riga                                          # 288 righe
    u = o.x0 + (np.arange(512) + 0.5) / o.sc
    Z = np.repeat(zr[:, None], 512, 1); X = (u[None, :] - o.cx) * Z / o.f
    fascia = np.isfinite(Z) & (Z <= Z_MAX) & (X >= X_SX) & (X <= X_DX)
    return R, fascia, Z


def estrai(nome):
    g = GIRI[nome]
    sys.path[:0] = [os.path.join(BASE, "pi", "autonomous")]
    from asmile.ingresso import Ingresso
    R, _, _ = geometria(); ing = Ingresso(R)
    tR = [int(r["t_ms"]) for r in csv.DictReader(open(os.path.join(LOG, g["frames"])))]
    os.makedirs(OUT + nome + "/bordo", exist_ok=True)
    pr = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-v", "error", "-f", "h264", "-i", os.path.join(LOG, g["video"]),
                           "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE,
                          stdin=subprocess.DEVNULL)
    idx = []
    for i in range(len(tR)):
        b = pr.stdout.read(1024000)
        if len(b) < 1024000:
            break
        if i % PASSO:
            continue
        im = ing(np.frombuffer(b, np.uint8).reshape(800, 1280), "rif")
        cv2.imwrite(OUT + nome + "/bordo/f%06d.png" % i, im)
        idx.append(dict(f=i, t=round((tR[i] - tR[0]) / 1000.0, 3)))
    pr.kill()
    json.dump(idx, open(OUT + nome + "/idx.json", "w"))
    print(nome, len(idx), "fotogrammi fino a", idx[-1]["t"], "s")


def sess(p, th=3):
    so = ort.SessionOptions(); so.intra_op_num_threads = th; so.inter_op_num_threads = 1
    return ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])


def stop_mask(s, img, soglia=SOGLIA):
    o = s.run(None, {"gray": img.astype(np.float32)[None, None]})
    c = o[0].reshape(288, 512); st = np.isin(c, (33, 11))
    if len(o) > 1:
        st = st | (o[1][0, 0] > soglia)
    return st


def vede(nome, onnx_p, tag):
    _, fascia, Z = geometria(); s = sess(onnx_p)
    idx = json.load(open(OUT + nome + "/idx.json")); res = []
    soglie = [float(x) for x in os.environ.get("SOGLIE", str(SOGLIA)).split(",")]
    for r in idx:
        img = cv2.imread(OUT + nome + "/bordo/f%06d.png" % r["f"], 0)
        o = s.run(None, {"gray": img.astype(np.float32)[None, None]})
        c = o[0].reshape(288, 512); seg = np.isin(c, (33, 11))
        riga = dict(f=r["f"], t=r["t"])
        for k, st in [("seg", seg)] + ([("t%g" % q, seg | (o[1][0, 0] > q)) for q in soglie] if len(o) > 1 else []):
            m = st & fascia; n = int(m.sum())
            riga[k] = [n, round(float(Z[m].min()), 2) if n else None, round(float(np.median(Z[m])), 2) if n else None]
        res.append(riga)
    json.dump(res, open(OUT + nome + "/vede_%s.json" % tag, "w"))
    print(nome, tag, "fatto", len(res))


def odometro(nome):
    g = GIRI[nome]
    T0 = int(next(csv.DictReader(open(os.path.join(LOG, g["frames"]))))["t_ms"])
    tv, l1 = [], []
    for l in open(os.path.join(LOG, g["reg"])):
        if '"asmile_v1"' not in l:
            continue
        r = json.loads(l)
        if r.get("cosa") != "asmile_v1" or r.get("v") is None:
            continue
        t = (r["t_ms"] - T0) / 1000.0; tv.append((t, float(r["v"])))
        if r.get("regola") == "L1" and "STOP a " in r.get("motivo", ""):
            l1.append((t, float(r["motivo"].split("STOP a ")[1].split(" m")[0])))
    tv.sort(); t = np.array([a for a, _ in tv]); v = np.array([b for _, b in tv])
    od = np.concatenate([[0], np.cumsum(np.diff(t) * (v[1:] + v[:-1]) / 2)])
    return (lambda q: float(np.interp(q, t, od))), l1


def esame(tags):
    out = {}
    for nome, g in GIRI.items():
        od, l1 = odometro(nome)
        for tag in tags:
            p = OUT + nome + "/vede_%s.json" % tag
            if not os.path.exists(p):
                continue
            V = json.load(open(p)); chiavi = [k for k in V[0] if k not in ("f", "t")]
            for k in chiavi:
                nomek = tag if k == "seg" else tag + "_" + k
                if k == "seg" and tag != "in_uso" and any(c != "seg" for c in chiavi):
                    continue                                   # le classi sono identiche all'in uso (testa = uscita in piu')
                ev = {}
                fuori = np.ones(len(V), bool)
                for (sid, t_l1, a, b) in g["stop"]:
                    anc = [od(t) + d for t, d in l1 if a <= t <= b + 1 and d >= 2.0]
                    xl = float(np.median(anc)) if anc else None
                    w = [i for i, r in enumerate(V) if a <= r["t"] <= b]
                    for i, r in enumerate(V):
                        if a - 2 <= r["t"] <= b + 6:
                            fuori[i] = False
                    vis = [V[i][k][0] >= PX_MIN for i in w]
                    prima = None
                    for j in range(len(w) - 1):                 # 2 fotogrammi di fila (come 'ferma nel mondo' a 3,75 Hz)
                        if vis[j] and vis[j + 1]:
                            prima = w[j]; break
                    ev[sid] = dict(t_l1=t_l1, d_l1_prima=[d for t, d in l1 if abs(t - t_l1) < 0.05][:1],
                                   t_prima_vista=V[prima]["t"] if prima is not None else None,
                                   d_prima_vista_odo=round(xl - od(V[prima]["t"]), 1) if (prima is not None and xl) else None,
                                   z_prima_vista_piano=V[prima][k][2] if prima is not None else None,
                                   fotogrammi_visti=int(sum(vis)), fotogrammi=len(w))
                # falsi: fuori dalle finestre STOP, fotogrammi con >= 150 px stop nella fascia, ed episodi (2 di fila con >= PX_MIN)
                ff = [i for i in range(len(V)) if fuori[i]]
                f150 = [V[i]["t"] for i in ff if V[i][k][0] >= 150]
                ep = []
                for j in range(len(ff) - 1):
                    i1, i2 = ff[j], ff[j + 1]
                    if i2 == i1 + 1 and V[i1][k][0] >= PX_MIN and V[i2][k][0] >= PX_MIN:
                        if not ep or V[i1]["t"] - ep[-1] > 3:
                            ep.append(V[i1]["t"])
                out.setdefault(nomek, {})[nome] = dict(luce=g["luce"], stop=ev, falsi_fotogrammi_150px=len(f150),
                                                       falsi_episodi=len(ep), t_episodi=ep[:40], n_fuori=len(ff))
    json.dump(out, open(OUT + "esame_%s.json" % "_".join(tags), "w"), indent=1)
    for nk, d in out.items():
        print("==", nk)
        for nome, x in d.items():
            ss = "; ".join("%s: prima vista %s s %s m (piano %s), L1 %s" % (s, e["t_prima_vista"], e["d_prima_vista_odo"],
                                                                         e["z_prima_vista_piano"], e["d_l1_prima"]) for s, e in x["stop"].items())
            print("  %s [%s] %s | falsi: %d fotogrammi>=150px, %d episodi su %d" % (nome, x["luce"], ss, x["falsi_fotogrammi_150px"],
                                                                                 x["falsi_episodi"], x["n_fuori"]))
    return out


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "estrai":
        estrai(sys.argv[2])
    elif c == "vede":
        vede(sys.argv[2], sys.argv[3], sys.argv[4])
    elif c == "esame":
        esame(sys.argv[2:])
