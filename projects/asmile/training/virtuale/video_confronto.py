#!/usr/bin/env python3
"""video_confronto.py — STANDARD dopo ogni giro in ombra (Daniele 03/12: "voglio video con corridoio e decisioni mie e di
Asmile in parallelo"). Non ricalcola niente: disegna sul video della sessione le decisioni che ASMILE HA PRESO A BORDO
(registro /data/logging/asmile/*.jsonl) e accanto quello che ha fatto DANIELE (velocita' e decelerazione dalla ruota del
sensor_hub). Stesso orologio per tutto (t_ms CLOCK_BOOTTIME di camere, sensori e registro).
Sopra: fotogramma rettificato, corridoio 1,30 m curvo (sterzo+ruota+imbardata) fino a 15 m, oggetti del registro con
distanza. Sotto: le due righe DANIELE / ASMILE e una striscia degli ultimi 20 s (rosso = Daniele frena, colori = livello
di Asmile). Scrive anche <uscita>.md con i disaccordi (Asmile frena/emergenza in moto senza frenata di Daniele, Daniele
frena e Asmile no, emergenze DA FERMO) per il maestro e i casi dubbi.
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/video_confronto.py <sessione> <sensori.csv> <registro_asmile.jsonl>
         <uscita.mp4> [--ogni 1]
"""
import argparse, json, math, os, subprocess, sys, time
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
AUT = os.path.join(ROOT, "pi", "autonomous")
sys.path.insert(0, AUT); sys.path.insert(0, os.path.join(ROOT, "logger", "depth"))
sys.path.insert(0, os.path.join(ROOT, "training", "segmentation", "dataset_corridoio"))
from piccolino.oggetti import Oggetti, CROP, W_IN, Z_MAX, MEZZA_LARGHEZZA_M   # noqa: E402
from corridoio import Corridoio, VelRuota                  # noqa: E402
import sterzo_calib as SC   # noqa: E402  calib sterzo per EPOCA del file (07/12: dal 04/12 l'encoder sale verso SX)
from stereo_common import Calib                            # noqa: E402
from costruisci import _leggi_uno                          # noqa: E402

LIVELLI = ["normale", "pronto", "stretto", "frenata", "emergenza"]
COL = {"normale": (0, 160, 0), "pronto": (0, 200, 200), "stretto": (0, 200, 255), "frenata": (0, 140, 255), "emergenza": (0, 0, 255)}
FRENA_DANIELE = 0.8        # m/s^2 di decelerazione dalla ruota (media 0,5 s) = Daniele frena
IN_MOTO = 1.0              # m/s (3,6 km/h): sotto e' "fermo"
STRISCIA_S = 20.0


def leggi_registro(path):
    """campioni di Asmile per t_ms: livello (campione=normale, pronto, stretto, frenata, emergenza) + policy."""
    dec, pol = [], []
    for l in open(path, errors="ignore"):
        try:
            r = json.loads(l)
        except ValueError:
            continue
        c = r.get("cosa")
        if c in ("campione", "pronto", "stretto", "frenata", "emergenza") and "t_ms" in r:
            dec.append((r["t_ms"] / 1000, "normale" if c == "campione" else c, r))
        elif c == "policy" and "t_ms" in r:
            pol.append((r["t_ms"] / 1000, r))
    dec.sort(key=lambda x: x[0]); pol.sort(key=lambda x: x[0])
    return dec, pol


def episodi(ts, flag, min_s=0.3, unisci_s=1.0):
    """intervalli [t0, t1] dove flag e' vero (uniti se a meno di unisci_s, tenuti se lunghi almeno min_s)."""
    ep = []
    for t, f in zip(ts, flag):
        if not f:
            continue
        if ep and t - ep[-1][1] <= unisci_s:
            ep[-1][1] = t
        else:
            ep.append([t, t])
    return [e for e in ep if e[1] - e[0] >= min_s]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sessione"); ap.add_argument("sensori"); ap.add_argument("registro"); ap.add_argument("uscita")
    ap.add_argument("--ogni", type=int, default=1)
    a = ap.parse_args()
    from montaggio import epoca_sessione
    ep = epoca_sessione(a.sessione)
    cal = Calib.load(ep["calib"] if ep else os.path.join(ROOT, "logger", "depth", "calib_asmile-001.json")); R = cal.rectify()
    f, cx, cy = R["focal_px"], R["P1"][0, 2], R["P1"][1, 2]
    ogg = Oggetti(f, cx, cy, montaggio_path=ep["montaggio"] if ep else None)
    lim = SC.calib_file(a.sensori)                            # epoca sterzo del file sensori (07/12), non gli zeri di oggi
    cor = Corridoio("asmile-001", calib=lim); vr = VelRuota(cor.par["m_per_count_ruota"])
    sens = _leggi_uno(a.sensori)
    dec, pol = leggi_registro(a.registro)
    # velocita' e decelerazione di Daniele su tutta la sessione (per la striscia e i disaccordi)
    vr2 = VelRuota(cor.par["m_per_count_ruota"]); tv = np.array([s[0] for s in sens]); vv = np.array([vr2.update(s[0], s[2]) for s in sens])
    acc = np.zeros_like(vv)
    if len(tv) > 30:
        w = 25                                                           # ~0,5 s a 50 Hz
        vs = np.convolve(vv, np.ones(w) / w, mode="same"); acc = np.gradient(vs, tv)
    frena = (-acc > FRENA_DANIELE) & (vv > IN_MOTO)
    gza = np.array([s_[3] for s_ in sens])

    def percorso_vero(t, bias, zmax=Z_MAX):
        """CORRIDOIO REALE (col senno di poi): da t in avanti integro ruota + giroscopio fino a zmax metri percorsi.
        Coordinate camera come Corridoio.percorso (asse bici a -x_cam, x + destra)."""
        j = int(np.searchsorted(tv, t)); x, z, psi, s_ = -cor.x_cam, 0.0, 0.0, 0.0; X, Z = [x], [z]; fermo = 0.0
        while j + 1 < len(tv) and s_ < zmax and tv[j] - t < 30:
            dt = tv[j + 1] - tv[j]; ds = vv[j] * dt
            # 21/12 (Daniele 22:13, 11:34 a 596 s «ci sono andato dritto»): se la bici si FERMA (0,5 s sotto 1 km/h) il percorso vero
            # finisce li'; prima continuava dopo la fermata e disegnava come "curva" la svolta fatta da fermo davanti al muro
            fermo = fermo + dt if vv[j] < 0.28 else 0.0
            if fermo >= 0.5 and s_ > 0.2:
                break
            psi += math.radians(cor.par["gz_segno"] * (gza[j] - bias)) * dt
            x += math.sin(psi) * ds; z += math.cos(psi) * ds; s_ += ds; j += 1
            if ds > 0:
                X.append(x); Z.append(z)
        return np.array(Z), np.array(X)
    sess_dir = a.sessione
    if not os.path.isdir(sess_dir):   # 21/12: maestro_auto passa il NOME della sessione (fallito dal 19/12): cartella di #001
        sess_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "asmile-loggers", "asmile-001",
                                os.path.basename(a.sessione))
    import sys as _s
    _s.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "perception_pipeline"))
    import tempi_video   # 21/12: tempi del fotogramma DECODIFICATO del video che si legge (right = camera di Asmile)
    tms = tempi_video.tempi(os.path.join(sess_dir, "frames_right.csv"))
    cw, ch, y0 = CROP; x0 = (1280 - cw) // 2; sc = W_IN / cw
    vid = sess_dir + "_right.h264" if os.path.exists(sess_dir + "_right.h264") else os.path.join(sess_dir, "video_right.h264")
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-loglevel", "quiet", "-f", "h264", "-i", vid, "-fps_mode", "passthrough",
                          "-pix_fmt", "gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
    OW, OH, BH = 1024, 576, 150
    vw = cv2.VideoWriter(a.uscita, cv2.VideoWriter_fourcc(*"mp4v"), 15.0 / a.ogni, (OW, OH + BH))
    si = di = pi_ = 0; v = 0.0; i = -1; n = 0; t0 = time.time()
    k2 = OW / W_IN; zr = np.array([3, 5, 10, 15], float)

    def proj(X, Z):
        ang = math.atan2(ogg.h_cam, Z) - math.radians(ogg.pitch_deg)
        return int((cx + f * X / Z - x0) * sc * k2), int((cy + f * math.tan(ang) - y0) * sc * k2)

    while True:
        b = p.stdout.read(1024000)
        if len(b) < 1024000:
            break
        i += 1
        if i >= len(tms):
            break
        ti = tms[i] / 1000.0
        while si < len(sens) and sens[si][0] <= ti:
            tt, st, cum, gz = sens[si]; v = vr.update(tt, cum); cor.update(tt, st, v, gz); si += 1
        while di + 1 < len(dec) and dec[di + 1][0] <= ti:
            di += 1
        while pi_ + 1 < len(pol) and pol[pi_ + 1][0] <= ti:
            pi_ += 1
        if i % a.ogni:
            continue
        g = np.frombuffer(b, np.uint8).reshape(800, 1280)
        rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
        base = cv2.cvtColor(cv2.resize(rect[y0:y0 + ch, x0:x0 + cw], (OW, OH), interpolation=cv2.INTER_AREA), cv2.COLOR_GRAY2BGR)
        d_ok = dec and abs(dec[di][0] - ti) < 1.0
        liv, rd = (dec[di][1], dec[di][2]) if d_ok else (None, {})
        po = pol[pi_][1] if pol and abs(pol[pi_][0] - ti) < 1.0 else {}
        cl = COL.get(liv, (128, 128, 128))
        zs = np.linspace(max(cor.muso, 3.0), Z_MAX, 30); xs = cor.x_percorso(zs)
        sx = [proj(xx - MEZZA_LARGHEZZA_M, zz) for xx, zz in zip(xs, zs)]; dx = [proj(xx + MEZZA_LARGHEZZA_M, zz) for xx, zz in zip(xs, zs)]
        cv2.polylines(base, [np.array(sx + dx[::-1], np.int32)], True, cl, 2, cv2.LINE_AA)
        zv, xv = percorso_vero(ti, cor.bias)                # dove Daniele e' passato davvero (azzurro)
        err5 = err10 = None
        if len(zv) > 3 and zv[-1] > 3.0:
            zz_ = np.linspace(max(cor.muso, 3.0), min(zv[-1], Z_MAX), 25); xx_ = np.interp(zz_, zv, xv)
            sv = [proj(xx - MEZZA_LARGHEZZA_M, zz) for xx, zz in zip(xx_, zz_)]; dv = [proj(xx + MEZZA_LARGHEZZA_M, zz) for xx, zz in zip(xx_, zz_)]
            cv2.polylines(base, [np.array(sv, np.int32)], False, (255, 200, 0), 2, cv2.LINE_AA)
            cv2.polylines(base, [np.array(dv, np.int32)], False, (255, 200, 0), 2, cv2.LINE_AA)
            stima = lambda z: float(cor.x_percorso(np.array([z]))[0])
            if zv[-1] >= 5: err5 = float(np.interp(5, zv, xv)) - stima(5)
            if zv[-1] >= 10: err10 = float(np.interp(10, zv, xv)) - stima(10)
        cv2.rectangle(base, (OW - 330, 6), (OW - 6, 50), (0, 0, 0), -1)
        cv2.putText(base, "azzurro = dove sei passato davvero", (OW - 322, 22), 0, 0.45, (255, 200, 0), 1, cv2.LINE_AA)
        cv2.putText(base, "colore = stima di Asmile (encoder)" + (f"  err 5m {err5:+.2f}" if err5 is not None else ""),
                    (OW - 322, 42), 0, 0.45, cl, 1, cv2.LINE_AA)
        for zz in zr:
            xx = float(cor.x_percorso(np.array([zz]))[0]); p1 = proj(xx - MEZZA_LARGHEZZA_M, zz); p2 = proj(xx + MEZZA_LARGHEZZA_M, zz)
            cv2.line(base, p1, p2, (255, 255, 255), 1); cv2.putText(base, f"{zz:.0f} m", (p2[0] + 4, p2[1] + 4), 0, 0.4, (255, 255, 255), 1)
        for o in (rd.get("oggetti") or [])[:6]:
            if o.get("d") is None:
                continue
            z = max(float(o["d"]), 1.0); xm = float(cor.x_percorso(np.array([z]))[0]) + 0.5 * (o.get("xr0", 0) + o.get("xr1", 0))
            u_, v_ = proj(xm, z); dentro = o.get("zona") == "dentro"
            cv2.circle(base, (u_, v_), 5, (0, 0, 255) if dentro else (200, 200, 200), -1)
            cv2.putText(base, f"{o.get('classe')} {o['d']:.1f}m {o.get('moto') or ''}", (u_ - 40, max(14, v_ - 12)), 0, 0.45,
                        (255, 255, 255) if dentro else (180, 180, 180), 1, cv2.LINE_AA)
        # --- barra sotto: DANIELE / ASMILE + striscia ultimi 20 s
        bar = np.zeros((BH, OW, 3), np.uint8)
        k = int(np.searchsorted(tv, ti)); k = min(max(k, 0), len(tv) - 1) if len(tv) else 0
        a_d = float(acc[k]) if len(tv) else 0.0; fr = bool(frena[k]) if len(tv) else False
        cv2.putText(bar, f"DANIELE  {v * 3.6:4.1f} km/h  decel {max(-a_d, 0):.1f} m/s2  " + ("FRENA" if fr else ("fermo" if v < IN_MOTO else "guida")),
                    (8, 24), 0, 0.6, (60, 60, 255) if fr else (230, 230, 230), 2 if fr else 1, cv2.LINE_AA)
        da_fermo = liv in ("frenata", "emergenza") and v < IN_MOTO
        txt_a = f"ASMILE   {(liv or 'nessun dato').upper()}  {rd.get('motivo') or ''}" + (f"  d {rd['d']:.1f} m" if rd.get("d") else "") \
            + (f"  vuole {rd['a_voluta']:.1f} m/s2" if rd.get("a_voluta") else "") + ("   [DA FERMO]" if da_fermo else "")
        cv2.putText(bar, txt_a[:105], (8, 52), 0, 0.6, cl, 2, cv2.LINE_AA)
        cv2.putText(bar, f"policy {po.get('stato', '-')} {po.get('motivo', '')}   |   ombra: comanda={rd.get('comanda', False)}   "
                    f"{os.path.basename(sess_dir)} f{i}  ritardo {rd.get('ritardo_s', 0) or 0:.2f} s",
                    (8, 76), 0, 0.42, (190, 190, 190), 1, cv2.LINE_AA)
        # striscia: riga Daniele (rosso se frena) e riga Asmile (colore del livello), adesso a destra
        X0, X1 = 90, OW - 10; W_ = X1 - X0
        cv2.putText(bar, "Daniele", (8, 106), 0, 0.42, (220, 220, 220), 1); cv2.putText(bar, "Asmile", (8, 134), 0, 0.42, (220, 220, 220), 1)
        ta = ti - STRISCIA_S
        j0, j1 = np.searchsorted(tv, ta), np.searchsorted(tv, ti)
        for j in range(j0, j1, 5):
            x = X0 + int((tv[j] - ta) / STRISCIA_S * W_)
            cv2.line(bar, (x, 96), (x, 110), (40, 40, 230) if frena[j] else ((80, 80, 80) if vv[j] < IN_MOTO else (0, 110, 0)), 3)
        lo = np.searchsorted([d[0] for d in dec], ta) if dec else 0
        for t_, l_, _ in dec[lo:di + 1]:
            x = X0 + int((t_ - ta) / STRISCIA_S * W_); cv2.line(bar, (x, 124), (x, 138), COL[l_], 3)
        cv2.line(bar, (X1, 92), (X1, 142), (255, 255, 255), 1); cv2.putText(bar, "-20 s", (X0, 92), 0, 0.35, (160, 160, 160), 1)
        vw.write(np.vstack([base, bar])); n += 1
        if n % 600 == 0:
            print(f"{n} fotogrammi, {(time.time() - t0) / n * 1000:.0f} ms/fot", flush=True)
    p.kill(); vw.release()
    # --- disaccordi per il maestro
    td = np.array([d[0] for d in dec]); ld = [d[1] for d in dec]
    va = np.interp(td, tv, vv) if len(tv) else np.zeros(len(td))
    fra = np.interp(td, tv, frena.astype(float)) > 0.5 if len(tv) else np.zeros(len(td), bool)
    em_fermo = episodi(td, [(l in ("frenata", "emergenza")) and v_ < IN_MOTO for l, v_ in zip(ld, va)])
    as_sola = episodi(td, [(l in ("frenata", "emergenza")) and v_ >= IN_MOTO and not f_ for l, v_, f_ in zip(ld, va, fra)])
    ep_d = episodi(tv, frena)
    dan_solo = [e for e in ep_d if not any((l in ("frenata", "emergenza")) for t_, l in zip(td, ld) if e[0] - 2 <= t_ <= e[1])]
    hh = lambda t: f"{int(t // 60):02d}:{t % 60:04.1f}"
    t_ini = tms[0] / 1000 if tms else 0
    with open(os.path.splitext(a.uscita)[0] + ".md", "w") as fo:
        fo.write(f"# Confronto Daniele / Asmile — {os.path.basename(sess_dir)}\n\nVideo: `{a.uscita}` (minuti:secondi dall'inizio del video)\n\n")
        fo.write(f"Frenate di Daniele (decel > {FRENA_DANIELE} m/s2 in moto): **{len(ep_d)}**; Asmile le anticipa (frenata/emergenza "
                 f"entro 2 s prima): **{len(ep_d) - len(dan_solo)}**\n\n")
        for tit, L in (("Asmile frena/emergenza DA FERMO (da togliere: Daniele 03/12)", em_fermo),
                       ("Asmile frena/emergenza in moto SENZA frenata di Daniele", as_sola),
                       ("Daniele frena e Asmile NO", dan_solo)):
            fo.write(f"## {tit}: {len(L)}\n\n" + "".join(f"- {hh(e[0] - t_ini)} – {hh(e[1] - t_ini)} ({e[1] - e[0]:.1f} s)\n" for e in L) + "\n")
    print(f"FATTO {n} fotogrammi -> {a.uscita}")


if __name__ == "__main__":
    main()
