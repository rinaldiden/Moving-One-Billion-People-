#!/usr/bin/env python3
"""confronta_seg_maestro.py — Asmile segmenta COME IL MAESTRO? (Daniele 03/12: "se abbiamo allenato corretto Asmile deve
segmentare come il maestro qui sul Mac, senza mancare nulla").
Per ogni oggetto che il maestro (SAM 3, training/segmentation/seg_teacher_student.py -> _seg_auto/<sessione>/objects_left.csv)
ha trovato su un fotogramma della camera sinistra, fa girare la segmentazione di Asmile (modello del manifesto, pacchetto
pi/autonomous/asmile) SULLO STESSO fotogramma e guarda se nel riquadro del maestro c'e' la stessa classe (prompt SAM 3 ->
classe di Asmile da classi_pi.json). Mancato = meno del 10% del riquadro con quella classe.
Scrive <uscita>.md (per classe: viste dal maestro, trovate da Asmile, mancate con istante) e <uscita>_mancati/ con le
immagini dei mancati (riquadro del maestro + segmentazione di Asmile).
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/confronta_seg_maestro.py <sessione> <uscita_senza_estensione>
"""
import csv, json, os, subprocess, sys, collections
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "pi", "autonomous")); sys.path.insert(0, os.path.join(ROOT, "logger", "depth"))
from asmile import ingresso, segmentazione                 # noqa: E402
from stereo_common import Calib                            # noqa: E402

COPERTURA_MIN = 0.10


def main():
    sess, out = sys.argv[1], sys.argv[2]
    nome = os.path.basename(sess.rstrip("/"))
    M = json.load(open(os.path.join(ROOT, "config", "asmile_001.json")))
    cal = Calib.load(os.path.join(ROOT, M["calib"])); R = cal.rectify(); ing = ingresso.Ingresso(R)
    if os.environ.get("ASMILE_SEG_MODELLO"):     # round5 (04/12): misurare un modello candidato invece di quello del manifesto
        M["pacchetti"]["segmentazione"]["modello"] = os.path.basename(os.environ["ASMILE_SEG_MODELLO"])
    seg = segmentazione.Segmentazione(os.path.expanduser(f"~/.asmile_seg_models/pi/{M['pacchetti']['segmentazione']['modello']}"), 4)
    cl = json.load(open(os.path.join(ROOT, "training", "segmentation", "modello_pi", "classi_pi.json")))["classi"]
    da_prompt = collections.defaultdict(set)
    for c in cl:
        for p in c.get("prompt") or []:
            da_prompt[p.lower()].add(c["id"])
    nomi = {c["id"]: c["it"] for c in cl}
    ogg = collections.defaultdict(list)
    for r in csv.DictReader(open(os.path.join(ROOT, "asmile-loggers", "_seg_auto", nome, "objects_left.csv"))):
        ogg[int(r["frame"])].append(r)
    # mappa grezza sinistra (1280x800) -> ingresso di Asmile 512x288: si inverte la mappa di ingresso 'altra' campionandola
    mx, my = cv2.convertMaps(ing.m["altra"][0], ing.m["altra"][1], cv2.CV_32FC1)
    gx, gy = (mx + 0.5) * 2 - 0.5, (my + 0.5) * 2 - 0.5                       # coordinate nella grezza piena

    def riquadro(x1, y1, x2, y2):
        dentro = (gx >= x1) & (gx <= x2) & (gy >= y1) & (gy <= y2)
        return dentro
    vid = sess + "_left.h264" if os.path.exists(sess + "_left.h264") else os.path.join(sess, "video_left.h264")
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-loglevel", "quiet", "-f", "h264", "-i", vid, "-fps_mode", "passthrough",
                          "-pix_fmt", "gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
    tot, ok, mancati = collections.Counter(), collections.Counter(), collections.defaultdict(list)
    senza_classe = collections.Counter()
    od = out + "_mancati"; os.makedirs(od, exist_ok=True)
    i = -1; ultimo = max(ogg) if ogg else -1; t0 = None
    while i < ultimo:
        b = p.stdout.read(1024000)
        if len(b) < 1024000:
            break
        i += 1
        if i not in ogg:
            continue
        g = np.frombuffer(b, np.uint8).reshape(800, 1280); img = ing(g, "altra"); cls = seg.classi(img)
        for r in ogg[i]:
            c = r["classe"].lower(); ids = da_prompt.get(c)
            t = int(r["t_ms"]); t0 = t if t0 is None else t0
            if not ids:
                senza_classe[c] += 1; continue
            m = riquadro(float(r["x1"]), float(r["y1"]), float(r["x2"]), float(r["y2"]))
            if m.sum() < 4:
                continue                                           # fuori dal ritaglio di Asmile
            cop = float(np.isin(cls[m], list(ids)).mean()); tot[c] += 1
            if cop >= COPERTURA_MIN:
                ok[c] += 1; continue
            vis = collections.Counter(nomi.get(int(k), "?") for k in cls[m].ravel()).most_common(2)
            mancati[c].append((i, (t - t0) / 1000, round(cop, 2), vis))
            if len(mancati[c]) <= 6:
                im = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR); ys, xs = np.nonzero(m)
                cv2.rectangle(im, (int(xs.min()), int(ys.min())), (int(xs.max()), int(ys.max())), (0, 0, 255), 2)
                cv2.putText(im, f"maestro: {c}  Asmile: {vis[0][0]}", (5, 18), 0, 0.5, (0, 0, 255), 1, cv2.LINE_AA)
                cv2.imwrite(os.path.join(od, f"{c.replace(' ', '_')}_f{i}.jpg"), im)
    p.kill()
    with open(out + ".md", "w") as f:
        f.write(f"# Asmile contro maestro — segmentazione, {nome} (camera sinistra)\n\nModello di Asmile: "
                f"`{M['pacchetti']['segmentazione']['modello']}`. Mancato = meno del {int(COPERTURA_MIN * 100)}% del riquadro del maestro "
                f"con la stessa classe.\n\n| classe del maestro | viste dal maestro | trovate da Asmile | mancate |\n|---|---|---|---|\n")
        for c, n in tot.most_common():
            f.write(f"| {c} | {n} | {ok[c]} ({ok[c] / n * 100:.0f}%) | **{n - ok[c]}** |\n")
        if senza_classe:
            f.write("\nClassi del maestro che Asmile NON HA proprio (nessuna classe corrispondente): "
                    + ", ".join(f"{c} ({n})" for c, n in senza_classe.most_common()) + "\n")
        for c, L in mancati.items():
            f.write(f"\n## {c}: mancate {len(L)}\n\n" + "".join(f"- f{fr} ({t:.1f} s): copertura {cop}, Asmile vede {vis}\n" for fr, t, cop, vis in L[:40]))
    print(open(out + ".md").read())


if __name__ == "__main__":
    main()
