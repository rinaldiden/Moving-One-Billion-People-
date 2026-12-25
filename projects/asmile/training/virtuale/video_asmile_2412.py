#!/usr/bin/env python3
"""video_asmile_2412.py — un episodio del giro 24/12 17:26 visto CON GLI OCCHI DI ASMILE (Daniele 24/12 sera: «riesci a montarmi il
video con regole di asmile, decisioni e segmenti? ... in base a quello che ha deciso asmile, che e' quello che mi interessa»).

Sopra il fotogramma della camera di Asmile (right, rettificato e ritagliato come a bordo, ingresso.py):
  - SEGMENTI: la stessa rete del Pi (asmile_seg_..._s4m_s0_int8_nhwc_rs.onnx dell'albero 1.2.18) sullo stesso ingresso 512x288;
  - CORRIDOIO di Asmile 1,30 m (dritto: la curvatura che usa Asmile non e' nel registro e nel giro era «non valida», rapporto);
  - OGGETTI dell'ultima decisione di Asmile (asmile_v1): tenuti = riquadro pieno, scartati = riquadro grigio col filtro (F1, F2...);
Sotto: regola + motivo di Asmile, cosa ha chiesto al freno e allo sterzo, cosa hanno fatto servo e manubrio (hub), cosa hai fatto tu.
Rallentato 2 volte. Nessun dato del maestro.
Uso:  ~/.asmile_depth_venv/bin/python training/virtuale/video_asmile_2412.py 10001 [prima_s dopo_s]
Uscita locale (mai su git): asmile-loggers/_clip_casi_001/session_20261224_172619/asmile_<n>.mp4
"""
import bisect, math, os, subprocess, sys, textwrap
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import frenate_giro_2412 as G        # noqa: E402  file del giro, hub e orologio gia' sistemati
B = G.B

MODELLO = os.path.expanduser("~/asmile_rilasci/_albero_v1_2_18/modelli/asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx")
W, HI, HP = 1280, 720, 330           # immagine 1280x720 + pannello sotto
LENTO = 2                            # ogni fotogramma scritto 2 volte (15 fps -> mezza velocita')
MORSO = 35.0

# colori dei segmenti (BGR) per id di classe del Pi (classi_pi.json)
COL = {}
for i in (43,): COL[i] = (120, 90, 60)                    # strada
for i in (45, 46, 31): COL[i] = (200, 80, 200)            # marciapiede, cordolo, gradino
for i in (50,): COL[i] = (40, 90, 170)                    # muri
for i in (49, 37): COL[i] = (90, 150, 200)                # edifici, arco
for i in (39, 25, 26, 41, 22): COL[i] = (230, 220, 0)     # porta, vetri, cancello
for i in (0, 1, 58): COL[i] = (0, 0, 255)                 # persone
for i in (3, 4, 5, 6, 7, 8, 57): COL[i] = (0, 140, 255)   # veicoli
for i in (2,): COL[i] = (0, 200, 255)
for i in (47, 48): COL[i] = (60, 160, 60)                 # prato, alberi
for i in (32, 33, 40, 44, 54): COL[i] = (230, 230, 230)   # vernice a terra
LEGENDA = [("strada", 43), ("marciapiede/cordolo", 45), ("muri", 50), ("edifici", 49), ("porta/vetro", 39), ("persona", 0), ("veicolo", 4)]
ALTRO = (180, 60, 180)                                    # ogni altro ostacolo
NIENTE = {51}                                             # cielo: niente colore

AZ = {"niente": ((150, 150, 150), "LIBERO"), "allerta": ((0, 220, 255), "ALLERTA"), "rallenta": ((0, 160, 255), "RALLENTA"),
      "frena_dolce": ((0, 90, 255), "FRENA DOLCE"), "frena": ((0, 60, 255), "FRENA"), "emergenza": ((0, 0, 255), "EMERGENZA"),
      "sterzo_correzione": ((255, 170, 60), "STERZA")}
REG = {"B3": "muro/ostacolo davanti in curva", "S8": "centro fra i muri (sposta verso il lato piu' libero)", "B4": "fermo al centro: passa di lato",
       "B1": "ostacolo sul bordo", "SG": "chiude la distanza: frena", "O1": "ostacolo fermo al centro", "O2": "passaggio stretto", "V1": "varco stretto",
       "A1": "muro sul bordo", "A2": "persona a lato", "AC": "accanto alla curva", "CC": "segue la curva", "C1": "curva stretta: velocita' max",
       "E3": "emergenza", "P5": "bici davanti"}


def font(sz, bold=False):
    from PIL import ImageFont
    p = "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf"
    return ImageFont.truetype(p, sz)


def geo():
    import stop_maestro as S
    U = S.Unita("asmile-001", B.CALIB); R = U.R
    K = R["P1"][:3, :3].astype(float); HC, PI_ = U.h0, U.pitch0
    sc = W / B.CW

    def proj(X, Z, h=0.0):            # X destra, Z avanti, h altezza dalla strada (m) -> pixel nell'immagine 1280x720
        zc = Z * math.cos(PI_) + (HC - h) * math.sin(PI_); yc = (HC - h) * math.cos(PI_) - Z * math.sin(PI_)
        if zc < 0.3:
            return None
        return int((K[0, 0] * X / zc + K[0, 2] - B.X0) * sc), int((K[1, 1] * yc / zc + K[1, 2] - B.Y0) * sc)
    return S, R, proj


def carica():
    v1, cf, cs = [], {}, {}
    for d in G.righe(os.path.join(G.BO, G.BORDO)):
        c = d.get("cosa")
        if c == "asmile_v1":
            v1.append(d)
        elif c == "asmile_comando_freno":
            cf[d["seq"]] = d
        elif c == "asmile_comando_sterzo":
            cs[d["seq"]] = d
    v1.sort(key=lambda d: d["t_mono"])
    att = [d for d in G.righe(os.path.join(G.BO, G.STERZO)) if d.get("cosa") == "sterzo_attuazione"]
    return v1, cf, cs, att


def main():
    import cv2, onnxruntime as ort
    from PIL import Image, ImageDraw
    n = int(sys.argv[1]); prima = float(sys.argv[2]) if len(sys.argv) > 2 else 4.5; dopo = float(sys.argv[3]) if len(sys.argv) > 3 else 3.0
    tc = G.T0V + G.FINESTRE[n]; a, b = tc - prima, tc + dopo
    seg = ort.InferenceSession(MODELLO, providers=["CPUExecutionProvider"]); nome_in = seg.get_inputs()[0].name
    S, R, proj = geo(); D = G.sensori(); v1, cf, cs, att = carica()
    tdec = [d["t_mono"] for d in v1]
    fin = [d for d in v1 if a - 1.0 <= d["t_mono"] <= b]
    L = B.limiter(G.SESS); Lt = [x["t"] for x in L]
    sd = os.path.join(B.LOGS, G.SESS); tR = G.tempi_video.tempi(os.path.join(sd, "frames_right.csv"))
    dest = os.path.join(B.CASI, G.SESS); os.makedirs(dest, exist_ok=True); out = os.path.join(dest, f"asmile_{n}.mp4")
    pw = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{HI + HP}", "-r", "15", "-i", "-",
                           "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    lut = np.zeros((256, 3), np.uint8); msk = np.zeros(256, bool)
    for i in range(61):
        if i in NIENTE:
            continue
        lut[i] = COL.get(i, ALTRO); msk[i] = True
    F14, F17, F20, F26 = font(15), font(17), font(20, True), font(28, True)
    scritti = 0
    for i, g in S.decodifica(sd + "_right.h264"):
        if i >= len(tR):
            break
        t = tR[i] / 1000.0
        if t < a:
            continue
        if t > b:
            break
        rif = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)[B.Y0:B.Y0 + B.CH, B.X0:B.X0 + B.CW]
        ing = cv2.resize(rif, (512, 288), interpolation=cv2.INTER_AREA)
        cls = seg.run(None, {nome_in: ing[None, None].astype(np.float32)})[0][0]
        img = cv2.cvtColor(cv2.resize(rif, (W, HI), interpolation=cv2.INTER_AREA), cv2.COLOR_GRAY2BGR)
        cm = cv2.resize(lut[cls], (W, HI), interpolation=cv2.INTER_NEAREST); mm = cv2.resize(msk[cls].astype(np.uint8), (W, HI), interpolation=cv2.INTER_NEAREST).astype(bool)
        img[mm] = (0.55 * img[mm] + 0.45 * cm[mm]).astype(np.uint8)
        # corridoio di Asmile 1,30 m, dritto, da 0,3 a 12 m
        pts = [proj(-0.65, z) for z in np.linspace(0.6, 12, 30)] + [proj(0.65, z) for z in np.linspace(12, 0.6, 30)]
        pts = np.array([p for p in pts if p], np.int32)
        ov = img.copy(); cv2.fillPoly(ov, [pts], (0, 220, 255)); cv2.addWeighted(ov, 0.15, img, 0.85, 0, dst=img)
        cv2.polylines(img, [pts], True, (0, 220, 255), 2, cv2.LINE_AA)
        # ultima decisione di Asmile gia' presa a quest'ora
        k = bisect.bisect_right(tdec, t) - 1; d = v1[k] if k >= 0 else {}
        nuova = k >= 0 and t - d["t_mono"] < 0.12
        etich = []
        for o in d.get("oggetti", []):
            x0, x1, z = o["xr0"], o["xr1"], o["d"]
            if z < 0.5 or z > 25:
                continue
            p0, p1, q0 = proj(x0, z), proj(x1, z), proj(x0, z, 1.2)
            if not (p0 and p1 and q0):
                continue
            col = (0, 255, 0) if o.get("tenuto") else (170, 170, 170)
            r0 = (max(min(p0[0], p1[0]), -50), q0[1]); r1 = (min(max(p0[0], p1[0]), W + 50), p0[1])
            if r1[0] - r0[0] < 4:
                r1 = (r0[0] + 4, r1[1])
            if o.get("tenuto"):
                cv2.rectangle(img, r0, r1, col, 3)
            else:
                for xx in range(r0[0], r1[0], 14):
                    cv2.line(img, (xx, r0[1]), (min(xx + 7, r1[0]), r0[1]), col, 2); cv2.line(img, (xx, r1[1]), (min(xx + 7, r1[0]), r1[1]), col, 2)
                for yy in range(r0[1], r1[1], 14):
                    cv2.line(img, (r0[0], yy), (r0[0], min(yy + 7, r1[1])), col, 2); cv2.line(img, (r1[0], yy), (r1[0], min(yy + 7, r1[1])), col, 2)
            etich.append(((max(r0[0], 4), max(r0[1] - 20, 4)), f"{o['classe']} {z:.1f} m" + ("" if o.get("tenuto") else f"  scartato {o.get('perche')}"), o.get("tenuto")))
        tela = np.zeros((HI + HP, W, 3), np.uint8); tela[:HI] = img; tela[HI:] = (24, 20, 18)
        pil = Image.fromarray(tela[:, :, ::-1]); dr = ImageDraw.Draw(pil)
        for (x, y), s, ten in etich:
            dr.text((x, y), s, font=F17, fill=(60, 255, 60) if ten else (215, 215, 215), stroke_width=3, stroke_fill=(0, 0, 0))
        j = G.ix(D["t"], t)
        vk = float(np.nan_to_num(D["v"][j])) * 3.6; sv = float(np.nan_to_num(D["servo"][j])); man = float(G.deg(D["steer"][j]))
        im = float(np.nan_to_num(D["imot"][j])); dec = float(np.nan_to_num(D["dec"][j]))
        dr.text((12, 10), f"{G.ora(t)}   video {G.tv(t):.1f} s   ruota {vk:4.1f} km/h", font=F20, fill=(255, 255, 255), stroke_width=3, stroke_fill=(0, 0, 0))
        dr.text((12, 36), "rallentato x2  -  giallo = corridoio di Asmile 1,30 m  -  verde = oggetto TENUTO da Asmile  -  grigio = SCARTATO (filtro)",
                font=F14, fill=(230, 230, 230), stroke_width=2, stroke_fill=(0, 0, 0))
        xl = 12
        for nm, cid in LEGENDA:
            c = COL[cid]; dr.rectangle([xl, HI - 26, xl + 16, HI - 10], fill=(c[2], c[1], c[0])); dr.text((xl + 20, HI - 28), nm, font=F14, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0)); xl += 30 + int(dr.textlength(nm, font=F14))
        c = ALTRO; dr.rectangle([xl, HI - 26, xl + 16, HI - 10], fill=(c[2], c[1], c[0])); dr.text((xl + 20, HI - 28), "altro ostacolo", font=F14, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
        # ---- pannello: la decisione di Asmile
        y = HI + 10
        az = d.get("azione", "niente"); colr, lab = AZ.get(az, ((200, 200, 200), az.upper()))
        rg = d.get("regola", "-")
        dr.text((12, y), "ASMILE DECIDE:", font=F20, fill=(200, 200, 200))
        dr.text((190, y - 4), f"{lab}", font=F26, fill=(colr[2], colr[1], colr[0]))
        dr.text((190 + dr.textlength(lab, font=F26) + 16, y + 2), f"regola {rg}" + (f" = {REG[rg]}" if rg in REG else ""), font=F20, fill=(255, 255, 255))
        if nuova:
            dr.text((W - 210, y), "● decisione nuova", font=F20, fill=(255, 220, 0))
        y += 36
        for riga in textwrap.wrap("motivo: " + (d.get("motivo") or "-"), 135)[:3]:
            dr.text((12, y), riga, font=F17, fill=(235, 235, 200)); y += 22
        y = HI + 130
        # freno
        fq = None
        for kk in range(k, max(k - 30, -1), -1):
            if v1[kk]["seq"] in cf:
                fq = cf[v1[kk]["seq"]]; break
        li = min(max(bisect.bisect_left(Lt, t), 0), len(L) - 1); lr = L[li]
        fr = f"chiesto al freno: {fq.get('livello') or 'niente'}" + (f", fino a {fq['v_obiettivo'] * 3.6:.1f} km/h, {fq.get('a_voluta')} m/s²" if fq and fq.get("v_obiettivo") is not None else "") if fq else "chiesto al freno: niente"
        dr.text((12, y), "FRENO", font=F20, fill=(255, 120, 90)); dr.text((100, y + 2), fr, font=F17, fill=(255, 255, 255))
        bx0, bw = 100, 420; y2 = y + 30
        dr.rectangle([bx0, y2, bx0 + bw, y2 + 18], outline=(120, 120, 120))
        dr.rectangle([bx0, y2, bx0 + int(bw * min(sv, 60) / 60), y2 + 18], fill=(255, 90, 60) if sv >= MORSO else (200, 160, 60))
        xm = bx0 + int(bw * MORSO / 60); dr.line([xm, y2 - 4, xm, y2 + 22], fill=(255, 255, 255), width=2)
        dr.text((bx0 + bw + 10, y2 - 1), f"servo {sv:4.0f}°  " + ("MORDE" if sv >= MORSO else "non morde (pastiglie da 35°)") + f"   comanda: {lr.get('vince')}", font=F17, fill=(255, 255, 255))
        # sterzo
        y = HI + 195
        sq = cs.get(d.get("seq")) if d else None
        corsa = next((c for c in att if c["t_ms"] / 1000.0 <= t <= c["t_ms_fine"] / 1000.0 + 0.05), None)
        stz = f"chiesto: {sq['lato'].upper()} {sq['gradi']}° ({sq.get('regola')})" if sq and sq.get("lato") else "chiesto: niente di nuovo"
        if corsa:
            stz += f"   |   motore in corsa verso {corsa['lato'].upper()} {corsa['gradi']}° ({corsa['regola']})"
        dr.text((12, y), "STERZO", font=F20, fill=(90, 170, 255)); dr.text((110, y + 2), stz, font=F17, fill=(255, 255, 255))
        y2 = y + 30; cx = 100 + bw // 2
        dr.rectangle([100, y2, 100 + bw, y2 + 18], outline=(120, 120, 120)); dr.line([cx, y2 - 4, cx, y2 + 22], fill=(255, 255, 255), width=1)
        xm = cx + int(bw / 2 * max(-1, min(1, man / 30)))
        dr.rectangle([min(cx, xm), y2 + 2, max(cx, xm), y2 + 16], fill=(90, 170, 255))
        dr.text((100 + bw + 10, y2 - 1), f"manubrio {abs(man):4.1f}° {'DX' if man > 0 else 'SX'}   motore {abs(im):4.1f} A   (SX  |  DX, scala 30°)", font=F17, fill=(255, 255, 255))
        # Daniele
        y = HI + 262
        dan = []
        if dec >= 0.8 and sv < 33:
            dan.append(f"FRENI TU {dec:.1f} m/s²")
        if corsa and abs(im) >= 15:
            jj0, jj1 = max(j - 5, 0), min(j + 5, len(D["t"]) - 1)
            vel = (float(G.deg(D["steer"][jj1])) - float(G.deg(D["steer"][jj0]))) / max(D["t"][jj1] - D["t"][jj0], 1e-3)
            if vel * (1 if corsa["lato"] == "dx" else -1) < 2.0:
                dan.append(f"TIENI IL MANUBRIO CONTRO il motore ({abs(im):.0f} A)")
        dr.text((12, y), "TU", font=F20, fill=(120, 255, 120)); dr.text((60, y + 2), "   ".join(dan) or "-", font=F17, fill=(255, 255, 255))
        # linea del tempo delle decisioni
        y = HI + HP - 22
        for dd in fin:
            x = int(12 + (W - 24) * (dd["t_mono"] - a) / (b - a))
            if 12 <= x <= W - 12:
                cc = AZ.get(dd["azione"], ((200, 200, 200), ""))[0]; dr.rectangle([x - 3, y, x + 3, y + 14], fill=(cc[2], cc[1], cc[0]))
        xp = int(12 + (W - 24) * (t - a) / (b - a)); dr.line([xp, y - 6, xp, y + 18], fill=(255, 255, 255), width=3)
        fr_ = np.asarray(pil)[:, :, ::-1].copy()
        for _ in range(LENTO):
            pw.stdin.write(fr_.tobytes())
        if abs(t - tc) < 0.04:
            cv2.imwrite(out[:-4] + ".jpg", fr_, [cv2.IMWRITE_JPEG_QUALITY, 85])
        scritti += 1
    pw.stdin.close(); pw.wait()
    print(scritti, "fotogrammi ->", out)


if __name__ == "__main__":
    main()
