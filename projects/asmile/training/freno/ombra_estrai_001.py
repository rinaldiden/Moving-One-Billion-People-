#!/usr/bin/env python3
"""ombra_estrai_001.py — maestro (30/11), stadio A del set in OMBRA del freno contro ostacoli, asmile #001.
Per ogni campione (default 5 Hz) di una sessione video: piano strada, ostacoli sopra il piano (blob) con distanza dalla
punta del muso e posizione laterale rispetto al percorso CURVO (corridoio.py: sterzo + imbardata) e a quello DRITTO
(per capire le sterzate di evitamento), velocita' encoder, sterzo, imbardata. Niente decisioni qui: le prende lo stadio B
(ombra_analisi_001.py) con le soglie della tabella (config/soglie_attuazione_001.json, profili_frenata).
Percezione = pi/autonomous/avoid_collision/percezione.py (lo STESSO codice di bordo), metodo = ombra 25/11 v2: calib VALIDATA, SGBM mezza ris., piano RANSAC.
Cambi rispetto all'ombra 25/11: (1) tutti i blob in una fascia laterale +-(0.55+1.5) m, non solo dentro la sagoma;
(2) entro 4 m altezza minima 0.10 m (cordoli) invece di 0.25; (3) sensori agganciati per t_ms dal file dello stesso avvio, qualunque sessione.
Uso: ombra_estrai_001.py <sessione> [--step 3] [--out file.jsonl]
"""
import sys, os, json, csv, glob, argparse, time, datetime
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ASM, "training", "depth")); sys.path.insert(0, os.path.join(ASM, "pi", "autonomous"))
import depth_seg_001 as D            # noqa: E402  (Rect, gray_frames, LOGS)
import ombra_ostacoli_001 as O       # noqa: E402  (setup, fit_ground)
from corridoio import Corridoio, VelRuota   # noqa: E402
import sterzo_calib as SC   # noqa: E402  calib sterzo per EPOCA del file (07/12: dal 04/12 l'encoder sale verso SX)
from avoid_collision.percezione import Percezione, carica_config   # noqa: E402  (STESSO codice del Pi)
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
import coppie_stereo as CS   # noqa: E402  09/12: sinistra/destra per orario di scatto, mai per indice

SENS = os.path.join(D.LOGS, "_sensors", "sensors")


FINTA = "2026-10-30"          # data dell'orologio del Pi prima dell'NTP
MANIFEST = os.path.join(D.LOGS, "..", "_terabox", "out", "asmile-001")


def _ep(w):
    return datetime.datetime.fromisoformat(w).timestamp()     # wall = ora locale del Pi (CET), come il Mac


def _testa_coda(f):
    """((t_ms, wall_iso) prima riga, (t_ms, wall_iso) ultima riga), senza leggere tutto il file."""
    with open(f, "rb") as fh:
        head = fh.readline().decode().strip().split(","); first = fh.readline().decode().strip().split(",")
        fh.seek(0, 2); n = fh.tell(); fh.seek(max(0, n - 4000)); last = fh.read().decode(errors="ignore").strip().splitlines()[-1].split(",")
    try:
        it, iw = head.index("t_ms"), head.index("wall")
        return (int(first[it]), first[iw]), (int(last[it]), last[iw])
    except (ValueError, IndexError):
        return None


def giorno_manifest(sess):
    for m in sorted(glob.glob(os.path.join(MANIFEST, "asmile-001_*.manifest.json"))):
        if any(f"/{sess}/" in x["percorso"] for x in json.load(open(m))["file"]):
            return os.path.basename(m)[11:19]
    return None


def scegli_file_sensori(sess, t0, t1, off, cart=None):
    """file sensor_hub dello STESSO avvio della sessione. Sessione con orologio giusto: stesso scarto wall - t_ms (entro 2 s)
    dell'ultima riga del file (dopo l'NTP). Sessione con orologio sbagliato (2026-10-30): scarto 'finto' della prima riga
    entro 2 s + t_ms coperto + giorno vero (manifest TeraBox) = giorno dell'ultima riga del file. Ambiguo -> nessuno."""
    finta = datetime.datetime.fromtimestamp(off + t0 / 1000).date().isoformat() == FINTA
    gm = giorno_manifest(sess) if finta else None
    if gm == FINTA.replace("-", ""):
        gm = None                                              # impacchettato col nome finto: non dice il giorno
    cand = []
    for f in sorted(glob.glob(os.path.join(SENS, "sensors_*.csv"))):
        tc = _testa_coda(f)
        if tc is None:
            continue
        (a0, w0), (a1, w1) = tc
        if a1 < t0 or a0 > t1:
            continue
        try:
            o_vero = _ep(w1) - a1 / 1000; o_finto = _ep(w0) - a0 / 1000
        except ValueError:
            continue
        if not finta and abs(o_vero - off) < 2.0:
            cand.append(f)
        elif finta and abs(o_finto - off) < 2.0 and a0 <= t0 and a1 >= t1 and (gm is None or w1[:10].replace("-", "") == gm):
            cand.append(f)
    if len(cand) <= 1:
        return (cand[0], None) if cand else (None, "0 candidati")
    return scegli_per_contenuto(sess, cand, t0, t1, cart or D.LOGS)


def scegli_per_contenuto(sess, cand, t0, t1, cart):
    """piu' file plausibili (stesso orologio finto): vince quello la cui velocita' ruota correla col MOVIMENTO del video
    (differenza fra fotogrammi a 1/8 di risoluzione, 1 ogni 15). Serve correlazione >= 0.5 e staccata dal secondo di 0.15."""
    sd = os.path.join(cart, sess); fr = [int(r["t_ms"]) for r in csv.DictReader(open(os.path.join(sd, "frames_left.csv")))]
    mov, tt, prev = [], [], None
    for i, img in enumerate(D.gray_frames(os.path.join(cart, f"{sess}_right.h264"))):
        if i >= len(fr):
            break
        if i % 15:
            continue
        sm = cv2.resize(img, (160, 100), interpolation=cv2.INTER_AREA).astype(np.float32)
        if prev is not None:
            mov.append(float(np.abs(sm - prev).mean())); tt.append(fr[i])
        prev = sm
    mov, tt = np.array(mov), np.array(tt)
    sc = []
    for f in cand:
        rr = sensori(f, int(tt[0]) - 2000, int(tt[-1]) + 2000)
        if len(rr) < 100:
            sc.append((-1, f)); continue
        ts = np.array([r[0] * 1000 for r in rr]); cum = np.array([r[2] for r in rr], float)
        v = np.abs(np.interp(tt, ts, cum) - np.interp(tt - 1000, ts, cum))
        sc.append((float(np.corrcoef(mov, v)[0, 1]) if v.std() > 0 else -1, f))
    sc.sort(reverse=True)
    txt = ", ".join(f"{os.path.basename(f)}={c:.2f}" for c, f in sc)
    if sc[0][0] >= 0.5 and (len(sc) == 1 or sc[0][0] - sc[1][0] >= 0.15):
        return sc[0][1], None
    return None, "ambiguo per contenuto: " + txt


def sensori(f, t0, t1):
    rows = []
    with open(f) as fh:
        for r in csv.DictReader(fh):
            try:
                t = int(r["t_ms"])
            except (ValueError, TypeError):
                continue
            if t0 <= t <= t1 and r["enc_steer_raw"] and r["enc_wheel_cum"] and r["imu_gz_dps"]:
                rows.append((t / 1000.0, int(float(r["enc_steer_raw"])), int(float(r["enc_wheel_cum"])), float(r["imu_gz_dps"])))
    rows.sort()
    return rows


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sessione"); ap.add_argument("--step", type=int, default=3)
    ap.add_argument("--out", default=None); ap.add_argument("--max", type=int, default=10**9)
    ap.add_argument("--senza-vis", action="store_true", help="non usare la direzione della strada dalla segmentazione")
    ap.add_argument("--dir", default=D.LOGS, help="cartella con session_X/ e session_X_*.h264 (default asmile-loggers/asmile-001)"); a = ap.parse_args()
    sess = a.sessione; sd = os.path.join(a.dir, sess)
    out = a.out or os.path.join(D.LOGS, "_ombra_freno", sess + ".jsonl")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fr = list(csv.DictReader(open(os.path.join(sd, "frames_left.csv"))))
    meta = json.load(open(os.path.join(sd, "metadata.json")))
    off = meta["clock_map_start"]["wall_minus_boottime_s"]
    t0, t1 = int(fr[0]["t_ms"]), int(fr[-1]["t_ms"])
    f_s, perche = scegli_file_sensori(sess, t0, t1, off, a.dir)
    if f_s is None:
        print("SALTO", sess, "sensori:", perche)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(os.path.splitext(out)[0] + ".salto", "w").write(f"sensori: {perche}\n")    # il motivo resta scritto
        return
    print("sensori:", os.path.basename(f_s))
    sens, fsens = sensori(f_s, t0 - 5000, t1 + 5000), os.path.basename(f_s)
    cal = SC.calib_file(f_s)                                  # epoca sterzo del file sensori (non gli zeri di oggi)
    cor = Corridoio("asmile-001", calib=cal); vr = VelRuota(cor.par["m_per_count_ruota"])
    rc = O.setup()
    CFG = carica_config("asmile-001")
    usa_vis = not a.senza_vis
    P = Percezione(CFG, rc.f, rc.cx, rc.B)
    seg_dir = os.path.join(D.LOGS, "_ombra_freno", "seg", sess)           # maschere del maestro (ombra_seg_001.py), se ci sono
    seg_cl = json.load(open(os.path.join(seg_dir, "classi.json"))) if os.path.exists(os.path.join(seg_dir, "classi.json")) else None
    vL = os.path.join(a.dir, f"{sess}_right.h264"); vR = os.path.join(a.dir, f"{sess}_left.h264")    # cam0 = DESTRA
    si, n, t0 = 0, 0, time.time()
    vis, t_vis = None, -1e9                     # direzione della strada dalla segmentazione (percorso_visione), tenuta 0.4 s
    with open(out, "w") as fo:
        fo.write(json.dumps(dict(meta=True, sessione=sess, n_frame=len(fr), sensori=len(sens), file_sensori=fsens, off=off, metodo="ombra_estrai_001 v1",
                                 calib="calib_asmile-001.json VALIDATA", muso=cor.muso, hw=cor.hw)) + "\n")
        for i, (Lr, Rr) in enumerate(CS.zip_coppie(vL, vR)):
            if Rr is None:   # coppia oltre 5 ms o senza scatto (coppie_stereo, come a bordo)
                continue
            if i >= len(fr) or n >= a.max:
                break
            if i % a.step:
                continue
            ts = int(fr[i]["t_ms"]) / 1000
            tw = ts + off
            while si < len(sens) and sens[si][0] <= ts:
                w_, st_, cum_, gz_ = sens[si]
                cor.update(w_, st_, vr.update(w_, cum_), gz_, vis=vis if (vis and w_ - t_vis <= 0.4) else None); si += 1
            stale = si == 0 or ts - sens[si - 1][0] > 0.5
            L, R = rc(Lr, Rr)
            disp = P.disparita(L, R)
            gg, bl = P.misura(disp, cor)
            for b in bl:
                b["fonte"] = "stereo"
            n_seg = 0
            if seg_cl and gg is not None and not stale:
                fs = next((os.path.join(seg_dir, f"f{j:06d}.npz") for j in sorted(range(i - 2, i + 3), key=lambda j: abs(j - i))
                           if os.path.exists(os.path.join(seg_dir, f"f{j:06d}.npz"))), None)
                if fs:
                    z = np.load(fs); m = json.loads(str(z["meta"]))
                    sb = P.misura_seg(disp, cor, z["cose"], m["cls"], m["conf"], z["sfondo"], seg_cl["sfondo"], m["stop"], CFG["segmentazione"])
                    if usa_vis:
                        vis = P.percorso_da_sfondo(z["sfondo"], seg_cl["sfondo"], cor, CFG["percorso_visione"], CFG["segmentazione"]); t_vis = ts
                    bl = sorted(bl + sb, key=lambda b: b["d"]); n_seg = len(sb)
            row = dict(f=i, ts=round(ts, 3), tw=round(tw, 3), v=round(float(cor.v_f), 3), k=round(float(cor.k), 5), vis=bool(vis and ts - t_vis <= 0.4),
                       sterzo=round(float(cor.steer_deg), 2), stale=stale, cieco=gg is None, blob=[] if stale else bl[:30], n_seg=n_seg)
            if gg is not None:
                row["piano"] = gg
            fo.write(json.dumps(row) + "\n"); n += 1
            if n % 100 == 0:
                print(sess, i, f"{time.time() - t0:.0f}s", flush=True)
    print("fatto", sess, n, f"{time.time() - t0:.0f}s", out)


if __name__ == "__main__":
    main()
