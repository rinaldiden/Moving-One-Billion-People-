#!/usr/bin/env python3
"""ombra_render_001.py — disegna sul fotogramma rettificato (sx fisica) corridoio + distanza dell'ostacolo. Uso: frames separati da virgola, --json run.json --out img.jpg [--cols 4]"""
import sys, os, json, argparse, csv
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import depth_seg_001 as D
ap = argparse.ArgumentParser(); ap.add_argument("--frames", required=True); ap.add_argument("--json", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--cols", type=int, default=3); ap.add_argument("--w", type=int, default=640); ap.add_argument("--info", default=""); a = ap.parse_args()
want = [int(x) for x in a.frames.split(",")]
run = json.load(open(a.json)); rows = {r["frame"]: r for r in run["rows"]}
extra = json.load(open(a.info)) if a.info else {}
import ombra_ostacoli_001 as O
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
import coppie_stereo as CS   # noqa: E402  09/12: sinistra/destra per orario di scatto, mai per indice
rc = D.Rect(O.CAL); cor, _ = O.make_corridor(); hw = cor.hw
SESS = "session_20261125_095037"; got = {}
for i, (l, r) in enumerate(CS.zip_coppie(os.path.join(D.LOGS, SESS + "_right.h264"), os.path.join(D.LOGS, SESS + "_left.h264"))):
    if r is None:   # coppia oltre 5 ms o senza scatto (coppie_stereo, come a bordo)
        continue
    if i in want: got[i] = rc(l, r)[0]
    if i >= max(want): break
f, cx, cy = run["f"], rc.cx, rc.cy; tiles = []
for i in want:
    img = cv2.cvtColor(got[i], cv2.COLOR_GRAY2BGR); H = img.shape[0]
    # corridoio |X-0.098|<=0.6 sul piano strada: due bordi da Z=1.5 a 20 m, a riga = vh + f*B/(Z*a)/... uso riga del piano da ground
    g = rows[i].get("ground")
    if g:
        a_, vh = g["a"], 2 * g["vh"]
        def pt(X, Z):                           # punto a terra (X,Z) -> pixel rettificato sx
            d = f * run["B"] / Z
            v = vh + d / a_
            u = cx + f * (X + 0.098) / Z
            return int(u), int(v)
        xp = O.path_xp(cor, rows[i].get("k", 0.0))
        for sgn in (-1, 1):
            pts = np.array([pt(float(xp(Z)) + sgn * hw, Z) for Z in np.geomspace(1.5, 20, 25)], np.int32)
            cv2.polylines(img, [pts], False, (0, 255, 0), 2)
        for Z in (3, 5, 10, 20):
            p1, p2 = pt(float(xp(Z)) - hw, Z), pt(float(xp(Z)) + hw, Z); cv2.line(img, p1, p2, (0, 200, 0), 1); cv2.putText(img, f"{Z}m", (p2[0] + 4, p2[1]), 0, 0.8, (0, 255, 0), 2)
    for o in rows[i]["obs"][:1]:
        b = o["box"]; cv2.rectangle(img, tuple(b[:2]), tuple(b[2:]), (0, 0, 255), 3)
        cv2.putText(img, f"{o['z']:.1f} m", (b[0], max(40, b[1] - 8)), 0, 1.6, (0, 0, 255), 4)
    for k, txt in enumerate(extra.get(str(i), [])):
        cv2.putText(img, txt, (12, 46 + 44 * k), 0, 1.2, (0, 255, 255), 3)
    tiles.append(cv2.resize(img, (a.w, a.w * 800 // 1280)))
while len(tiles) % a.cols: tiles.append(np.zeros_like(tiles[0]))
cv2.imwrite(a.out, np.vstack([np.hstack(tiles[k:k + a.cols]) for k in range(0, len(tiles), a.cols)]), [cv2.IMWRITE_JPEG_QUALITY, 85])
