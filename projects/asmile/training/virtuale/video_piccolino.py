#!/usr/bin/env python3
"""video_piccolino.py — rigioca il piccolino CON LA SUA DEPTH (B4) su un giro registrato di #001 e fa vedere quello che
vedrebbe a bordo (Daniele 02/12, schema del video asmile_depth_segmentazione_20s_corridoio_bici.mp4 ma senza stereo):
oggetti colorati per distanza (rosso vicino -> blu 20 m), corridoio 1,30 m curvo col sensor_hub (sterzo, ruota, imbardata)
fino a 15 m, etichetta "classe distanza stato" su chi e' nel corridoio o sta per entrarci, riquadro del primo oggetto con
tempo al contatto, e la decisione di avoid (decisione.py) calcolata SOLO dagli oggetti del piccolino.
Scrive anche il registro jsonl (un campione per fotogramma elaborato) per il confronto con le frenate di Daniele.
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/video_piccolino.py <sessione> <sensori.csv> <uscita.mp4>
         [--modello B4_int8.onnx] [--ogni 2] [--da F] [--a F]
"""
import argparse, json, math, os, subprocess, sys, time
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
AUT = os.path.join(ROOT, "pi", "autonomous")
sys.path.insert(0, AUT); sys.path.insert(0, os.path.join(ROOT, "logger", "depth"))
sys.path.insert(0, os.path.join(ROOT, "training", "segmentation", "dataset_corridoio"))
from piccolino.oggetti import Oggetti, Moto, stato_moto, CROP, W_IN, H_IN, Z_MAX, MEZZA_LARGHEZZA_M   # noqa: E402
from avoid_collision.decisione import Decisore, profili   # noqa: E402
from avoid_collision.percezione import carica_config      # noqa: E402
from corridoio import Corridoio, VelRuota                  # noqa: E402
import sterzo_calib as SC   # noqa: E402  calib sterzo per EPOCA del file (07/12: dal 04/12 l'encoder sale verso SX)
from stereo_common import Calib                            # noqa: E402
from costruisci import _leggi_uno                          # noqa: E402
from policy.parametri import carica as carica_policy       # noqa: E402
from policy.mondo import Mondo                             # noqa: E402
from policy.stati import Policy                            # noqa: E402

COL_LIV = {None: (0, 160, 0), "pronto": (0, 200, 200), "stretto": (0, 200, 255), "frenata": (0, 140, 255), "emergenza": (0, 0, 255)}


def colore(z):
    t = np.clip(np.asarray(z, np.float32) / 20.0, 0, 1)
    hsv = np.stack([(t * 120).astype(np.uint8), np.full(t.shape, 255, np.uint8), np.full(t.shape, 255, np.uint8)], -1)
    return cv2.cvtColor(hsv.reshape(-1, 1, 3), cv2.COLOR_HSV2BGR).reshape(t.shape + (3,))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sessione"); ap.add_argument("sensori"); ap.add_argument("uscita")
    ap.add_argument("--modello", default=os.path.expanduser("~/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_512x288_61cl_distanza_B4_int8.onnx"))
    ap.add_argument("--ogni", type=int, default=2); ap.add_argument("--da", type=int, default=0); ap.add_argument("--a", type=int, default=10 ** 9)
    a = ap.parse_args()
    import onnxruntime as ort
    s = ort.InferenceSession(a.modello, providers=["CPUExecutionProvider"]); nin = s.get_inputs()[0].name
    from montaggio import epoca_sessione                     # 02/12: calib e montaggio dell'epoca (rimontaggi) della sessione
    ep = epoca_sessione(a.sessione)
    cal = Calib.load(ep["calib"] if ep else os.path.join(ROOT, "logger", "depth", "calib_asmile-001.json")); R = cal.rectify()
    f, cx, cy = R["focal_px"], R["P1"][0, 2], R["P1"][1, 2]
    ogg = Oggetti(f, cx, cy, montaggio_path=ep["montaggio"] if ep else None); moto = Moto()
    print(f"epoca camere: {ep['nome'] if ep else 'config'} (dy {ep['dy'] if ep else '?'} px), montaggio {ogg.montaggio}", flush=True)
    cfg = carica_config("asmile-001")
    lim = SC.calib_file(a.sensori)                            # epoca sterzo del file sensori (07/12), non gli zeri di oggi
    cor = Corridoio("asmile-001", calib=lim); vr = VelRuota(cor.par["m_per_count_ruota"])
    dec = Decisore(cfg, profili("asmile-001"), MEZZA_LARGHEZZA_M)
    PP = carica_policy("asmile-001"); mondo, pol = Mondo(PP), Policy(PP)   # regole dalle guide di Daniele (D017), con le classi
    sens = _leggi_uno(a.sensori); si = 0; v = 0.0
    tms = [int(l.split(",")[1]) for l in open(os.path.join(a.sessione, "frames_left.csv")).read().split("\n")[1:] if l.strip()]
    cw, ch, y0 = CROP; x0 = (1280 - cw) // 2; sc = W_IN / cw
    vid = a.sessione + "_right.h264" if os.path.exists(a.sessione + "_right.h264") else os.path.join(a.sessione, "video_right.h264")
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-loglevel", "quiet", "-f", "h264", "-i", vid, "-fps_mode", "passthrough",
                          "-pix_fmt", "gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
    OW, OH = 1024, 576 + 70
    vw = cv2.VideoWriter(a.uscita, cv2.VideoWriter_fourcc(*"mp4v"), 15.0 / a.ogni, (OW, OH))
    reg = open(os.path.splitext(a.uscita)[0] + ".jsonl", "w")
    zr = np.array([3, 5, 10, 15], float)
    i = -1; n = 0; t0 = time.time()
    while True:
        b = p.stdout.read(1024000)
        if len(b) < 1024000:
            break
        i += 1
        if i >= len(tms) or i > a.a:
            break
        ti = tms[i] / 1000.0
        while si < len(sens) and sens[si][0] <= ti:
            tt, st, cum, gz = sens[si]; v = vr.update(tt, cum); cor.update(tt, st, v, gz); si += 1
        if i < a.da or i % a.ogni:
            continue
        g = np.frombuffer(b, np.uint8).reshape(800, 1280)
        rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
        img = cv2.resize(rect[y0:y0 + ch, x0:x0 + cw], (W_IN, H_IN), interpolation=cv2.INTER_AREA)
        tm = time.time()
        cls, dist = s.run(None, {nin: img[None, None].astype(np.float32)})
        ms = (time.time() - tm) * 1000
        blobs = moto.aggiorna(ti, v, ogg.misura(cls[0], dist[0], cor))
        x = dec.passo(ti, v, blobs, False)
        po = pol.passo(ti, mondo.aggiorna(ti, v, [dict(bb) for bb in blobs]))
        for bb in blobs:
            bb["moto"] = stato_moto(bb, v)
        sens_ok = si > 0 and ti - sens[min(si, len(sens)) - 1][0] < 0.5
        reg.write(json.dumps(dict(f=i, t_ms=tms[i], v=round(v, 2), sensori=sens_ok, livello=x["livello"], d=x.get("d"), motivo=x.get("motivo"), scarti=ogg.scarti,
                                  policy=po["stato"], policy_motivo=po.get("motivo"), policy_a=po.get("a_voluta"),
                                  ms=round(ms, 1), blob=[{k: bb.get(k) for k in ("classe", "zona", "d", "xr0", "xr1", "h", "piede", "z_b4", "vc", "vx", "moto", "traccia")} for bb in blobs[:6]]),
                             ensure_ascii=False) + "\n")
        # ---- disegno
        base = cv2.cvtColor(cv2.resize(img, (OW, 576)), cv2.COLOR_GRAY2BGR)
        mac = ogg.lut[cls[0]]
        obj = np.isin(mac, ogg.contano)
        dz = cv2.resize(dist[0], (OW, 576), interpolation=cv2.INTER_LINEAR)
        objb = cv2.resize(obj.astype(np.uint8), (OW, 576), interpolation=cv2.INTER_NEAREST) > 0
        col = colore(dz); base[objb] = (0.45 * base[objb] + 0.55 * col[objb]).astype(np.uint8)
        k2 = OW / W_IN
        def proj(X, Z):                     # (X, Z) camera -> pixel del disegno
            ang = math.atan2(ogg.h_cam, Z) - math.radians(ogg.pitch_deg)
            vv = cy + f * math.tan(ang); uu = cx + f * X / Z
            return int((uu - x0) * sc * k2), int((vv - y0) * sc * k2)
        zs = np.linspace(max(cor.muso, 3.0), Z_MAX, 30); xs = cor.x_percorso(zs)
        sx = [proj(xx - MEZZA_LARGHEZZA_M, zz) for xx, zz in zip(xs, zs)]; dx = [proj(xx + MEZZA_LARGHEZZA_M, zz) for xx, zz in zip(xs, zs)]
        cv2.polylines(base, [np.array(sx + dx[::-1], np.int32)], True, (255, 255, 255), 1, cv2.LINE_AA)
        for zz in zr:
            xx = float(cor.x_percorso(np.array([zz]))[0]); p1 = proj(xx - MEZZA_LARGHEZZA_M, zz); p2 = proj(xx + MEZZA_LARGHEZZA_M, zz)
            cv2.line(base, p1, p2, (255, 255, 255), 1); cv2.putText(base, f"{zz:.0f} m", (p2[0] + 4, p2[1] + 4), 0, 0.4, (255, 255, 255), 1)
        for bb in blobs[:6]:
            dentro = bb["xr0"] <= MEZZA_LARGHEZZA_M and bb["xr1"] >= -MEZZA_LARGHEZZA_M
            z = bb["z"]; xm = 0.5 * (bb["xs0"] + bb["xs1"])
            u_, v_ = proj(xm, z)
            txt = f"{bb['classe']} {bb['d']:.1f}m" + (f" {bb['moto']}" if bb.get("moto") else "")
            cv2.putText(base, txt, (u_ - 40, max(14, v_ - 60)), 0, 0.45, (255, 255, 255) if dentro else (180, 180, 180), 1, cv2.LINE_AA)
        cl = COL_LIV.get(x["livello"], (0, 160, 0))
        primo = next((bb for bb in blobs if bb["xr0"] <= MEZZA_LARGHEZZA_M and bb["xr1"] >= -MEZZA_LARGHEZZA_M), None)
        if primo:
            vc = primo.get("vc"); ttc = primo["d"] / vc if vc and vc > 0.2 else None
            s1 = f"PRIMO NEL CORRIDOIO: {primo['classe']} {primo['d']:.1f} m" + (f"  TTC {ttc:.1f} s" if ttc else "")
        else:
            s1 = "corridoio libero"
        cv2.rectangle(base, (6, 6), (520, 34), (0, 0, 0), -1); cv2.putText(base, s1, (12, 26), 0, 0.6, cl, 2, cv2.LINE_AA)
        bar = np.zeros((70, OW, 3), np.uint8)
        cv2.putText(bar, f"{os.path.basename(a.sessione)} f{i}  v {v * 3.6:.1f} km/h  curvatura {cor.k:+.3f} 1/m  avoid (solo piccolino): "
                    f"{x['livello'] or 'libero'} {x.get('motivo') or ''} | policy {po['stato']}", (8, 22), 0, 0.48, cl, 1, cv2.LINE_AA)
        cv2.putText(bar, f"depth = B4 a bordo (una camera), corridoio 1,30 m fino a {Z_MAX:.0f} m, montaggio h {ogg.h_cam:.3f} m pitch {ogg.pitch_deg:+.2f}  |  "
                    f"modello {ms:.0f} ms (Mac)" + ("" if sens_ok else "  SENSORI ASSENTI"), (8, 46), 0, 0.42, (200, 200, 200), 1, cv2.LINE_AA)
        leg = colore(np.linspace(0, 20, 200)[None, :])[0]
        bar[58:66, 8:208] = leg; cv2.putText(bar, "0", (8, 56), 0, 0.3, (255, 255, 255), 1); cv2.putText(bar, "20 m", (190, 56), 0, 0.3, (255, 255, 255), 1)
        vw.write(np.vstack([base, bar])); n += 1
        if n % 300 == 0:
            print(f"{n} fotogrammi, {(time.time() - t0) / n * 1000:.0f} ms/fot", flush=True)
    p.kill(); vw.release(); reg.close()
    print(f"FATTO {n} fotogrammi -> {a.uscita}")


if __name__ == "__main__":
    main()
