"""clip_frenate.py — per ogni frenata #001 del 25/11 taglia un video da PRIMA s prima a DOPO s dopo, con sopra velocità
(encoder ruota), sterzo, tempo dalla frenata e una curva della velocità; serve a Daniele per rispondere ai casi dubbi
guardando il contesto. Uscita: <out>/frenata_NN.mp4 (640x400, H.264) + frenate.json con i dati di ogni caso.

uso: python3 clip_frenate.py <cartella_uscita>
"""
import csv, json, os, subprocess, sys
import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from perche_frenate_001 import carica_sensori, OUT as CSV_FRENATE, T0_VIDEO, ROOT

PRIMA, DOPO, FPS = 6.0, 6.0, 15      # 27/11 Daniele: «se vedevi ancora due secondi vedevi che ho svoltato» -> 6 s anche dopo
VIDEO = os.path.join(ROOT, "asmile-loggers/asmile-001/session_20261125_095037_left.h264")
W, H = 640, 400


def scrivi_clip(path, frames, f0, t_br, tw, v, st, dur, n):
    """frames: [(indice, immagine WxH)], f0 = fotogramma della frenata, t_br = suo istante (orologio dei sensori tw);
    v in km/h, st sterzo in gradi. Scrive l'mp4 con velocita', sterzo, riquadro FRENA e curva della velocita'."""
    m = (tw >= t_br - PRIMA) & (tw <= t_br + DOPO)
    tt, vv = tw[m] - t_br, v[m]
    vmax = max(20.0, float(vv.max()) if len(vv) else 20.0)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "27", "-preset", "slow",
                           "-pix_fmt", "yuv420p", "-movflags", "+faststart", path], stdin=subprocess.PIPE)
    for fi, img in frames:
        t = (fi - f0) / FPS
        k = np.searchsorted(tw, t_br + t)
        vk = v[min(k, len(v) - 1)] if len(v) else float("nan")
        sk = st[min(k, len(st) - 1)] if len(st) else float("nan")
        frena = 0 <= t <= dur
        cv2.rectangle(img, (0, 0), (W, 30), (0, 0, 0), -1)
        cv2.putText(img, f"#{n}  t {t:+.1f} s   {vk:4.1f} km/h   sterzo {sk:+.0f} gr", (8, 21),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
        if frena:
            cv2.rectangle(img, (2, 2), (W - 3, H - 3), (0, 0, 255), 4)
            cv2.putText(img, "FRENA", (W - 100, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 255), 2, cv2.LINE_AA)
        # curva velocità in basso: grigio = finestra, rosso = durata frenata, linea bianca = adesso
        gx0, gy0, gw, gh = 8, H - 58, W - 16, 50
        ov = img.copy()
        cv2.rectangle(ov, (gx0, gy0), (gx0 + gw, gy0 + gh), (0, 0, 0), -1)
        img[:] = cv2.addWeighted(ov, 0.55, img, 0.45, 0)
        X = lambda s: int(gx0 + (s + PRIMA) / (PRIMA + DOPO) * gw)
        Y = lambda kmh: int(gy0 + gh - kmh / vmax * gh)
        cv2.rectangle(img, (X(0), gy0), (X(dur), gy0 + gh), (0, 0, 120), -1)
        if len(tt) > 1:
            pts = np.array([[X(a), Y(b)] for a, b in zip(tt, vv)], np.int32)
            cv2.polylines(img, [pts], False, (0, 220, 255), 2, cv2.LINE_AA)
        cv2.line(img, (X(t), gy0), (X(t), gy0 + gh), (255, 255, 255), 1)
        cv2.putText(img, f"{vmax:.0f}", (gx0 + 2, gy0 + 12), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (200, 200, 200), 1)
        ff.stdin.write(img.tobytes())
    ff.stdin.close(); ff.wait()


def main(out):
    os.makedirs(out, exist_ok=True)
    rows = list(csv.DictReader(open(CSV_FRENATE)))
    d, _ = carica_sensori()
    tw, v, st = d.tw.values, d.v.values * 3.6, d.steer.values
    casi = []
    for r in rows:
        f0 = int(r["frame"])
        casi.append(dict(r=r, a=max(0, f0 - int(PRIMA * FPS)), b=f0 + int(DOPO * FPS), f0=f0, frames=[]))
    cap = cv2.VideoCapture(VIDEO)
    i = 0
    fine = max(c["b"] for c in casi)
    while i <= fine:
        ok, img = cap.read()
        if not ok: break
        for c in casi:
            if c["a"] <= i <= c["b"]: c["frames"].append((i, cv2.resize(img, (W, H))))
        i += 1
    meta = []
    for c in casi:
        r, n = c["r"], int(c["r"]["n"])
        t_br = T0_VIDEO + c["f0"] / FPS
        dur = float(r["durata_s"] or 0)
        path = os.path.join(out, f"frenata_{n:02d}.mp4")
        scrivi_clip(path, c["frames"], c["f0"], t_br, tw, v, st, dur, n)
        meta.append(dict(n=n, video=os.path.basename(path), t_video_s=float(r["t_video_s"]), v0=r["v0_kmh"], v1=r["v1_kmh"],
                         durata_s=r["durata_s"], dec_picco=r["dec_picco"], perche_regola=r["perche_regola"],
                         perche_visivo=r["perche_visivo"], nota_visiva=r["nota_visiva"], conf_visivo=r["conf_visivo"],
                         in_coda=r["in_coda_daniele"] == "True", sterzo_max=r["sterzo_max_deg"]))
    json.dump(meta, open(os.path.join(out, "frenate.json"), "w"), ensure_ascii=False, indent=1)
    print(len(meta), "clip in", out)


if __name__ == "__main__":
    main(sys.argv[1])
