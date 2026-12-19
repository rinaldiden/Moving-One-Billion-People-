#!/usr/bin/env python3
"""rivedi_giro_1612b.py — pagina "VIDEO COMPLETO" del giro delle 15:25 del 16/12 (Asmile v1.2.8 su #001, session_20261216_152540); copia di rivedi_giro_1612a.py.
Daniele 14/12: un unico video di tutto il giro (camera di Asmile, oggetti tenuti da Asmile, corridoio GIALLO di Asmile e VERDE vero) e sotto,
sincronizzate col video, tre righe: ASMILE (cosa ha deciso e fatto: freno/angolo, sterzo gradi chiesti e ottenuti), DANIELE (cosa hai fatto),
MAESTRO (giudizio sui secondi guardati a occhio; "non visto" altrove: niente segmentazione su questa sessione, Daniele 14/12).
Striscia colorata (rosso = il maestro dice sbagliato, giallo = dubbio, verde = giusto). Note di Daniele in pausa: si salvano da sole col tempo
esatto (POST /casi/<sessione>/risposta, frenata = 2000000 + decimi di secondo dal via del video, nota JSON t/ora/fotogramma/testo/pagina rivedi).
Legge: _maestro_giro_1612b/analisi.json, _clip_casi_001/<sessione>/dati_g1612b_152540.json + video_g1612b_152540.mp4 (confronto_giro_1612b.py
pagina), _maestro_giro_1612b/giudizi_maestro.json (giudizi a occhio). Scrive video_rivedi.mp4 (coi corridoi), rivedi_dati.json, rivedi.html.
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/rivedi_giro_1612b.py [--senza-video]
"""
import datetime, json, os, subprocess, sys

import cv2

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import episodi_giro_1612c as EP          # noqa: E402  (corridoi giallo/verde, stessi dell'archivio episodi)

ASM = os.path.abspath(os.path.join(QUI, "..", ".."))
GIRO = os.environ.get("GIRO", "1637")
_SS = {"1637": "163753", "1642": "164246"}[GIRO]
SESS = f"session_20261216_{_SS}"
B = os.path.join(ASM, "asmile-loggers", f"_maestro_giro_1612c_{GIRO}")
P = os.path.join(ASM, "asmile-loggers", "_clip_casi_001", SESS)
OFF = 1797434015.863


def ora(ts, dec=False):
    d = datetime.datetime.fromtimestamp(OFF + ts)
    return d.strftime("%H:%M:%S") + (f".{int(d.microsecond / 1e5)}" if dec else "")


def main():
    A = json.load(open(os.path.join(B, "analisi.json")))
    pz = json.load(open(os.path.join(P, "pezzi.json")))[0]
    D = json.load(open(os.path.join(P, f"dati_{pz['nome']}.json")))
    S = D["stringhe"]; n = D["n"]; T = [x / 1000.0 for x in D["t"]]
    gf = os.path.join(B, "giudizi_maestro.json")
    G = json.load(open(gf)) if os.path.exists(gf) else []
    fd = A.get("frenate_daniele_basse", [])
    sd = A.get("interventi_sterzo_daniele", [])
    SD = {round(s["t0"], 2): s for s in A.get("sterzo_dettaglio", [])}
    perse = A.get("perse", [])
    tab, idx = [], {}

    def s_(x):
        if x not in idx:
            idx[x] = len(tab); tab.append(x)
        return idx[x]
    RA, RD, RM, COL = [], [], [], []
    for i in range(n):
        t = T[i]
        az, reg, mot = S[D["az"][i]], S[D["reg"][i]], S[D["mot"][i]]
        fl, ang, vin = S[D["fl"][i]], D["ang"][i], S[D["vince"][i]]
        a = f"{az or '-'} [{reg}] {mot[:90]}"
        a += f" | FRENO {fl} a {D['av'][i]:.2f} m/s2" if fl else ""
        a += f" | servo {ang:.0f} gradi ({vin})" if ang else " | servo 0"
        c = next((c for c in A["corse_sterzo"] if c["t0"] - 0.05 <= t <= max(c["t1"], c["t0"] + 0.3) + 0.3), None)
        if c:
            dd = SD.get(round(c["t0"], 2), {})
            a += (f" | STERZO {c['lato']} [{c['regola']}] chiesti {dd.get('chiesto', c['gradi_chiesti'])} gradi -> ottenuti {dd.get('fatto_max', c['gradi_fatti'])}"
                  f" ({dd.get('giudizio', c['esito'])}, {dd.get('i_max', c['i_mot_max'])} A)")
        d = f"{D['v'][i]:.1f} km/h, manubrio {D['deg'][i]:+.1f} gradi, decel {D['dec'][i]:+.2f}"
        f = next((f for f in fd if f["t0"] - 0.2 <= t <= f["t1"] + 0.3), None)
        if f:
            d += f" | FRENI TU ({f['v0']}->{f['v1']} km/h, {f['dec']} m/s2)"
        s = next((s for s in sd if s["t0"] <= t <= s["t1"] + 1.0), None)
        if s:
            d += " | STERZO: " + s["daniele"].split(" (")[0]
        g = next((g for g in G if g["t0"] <= t <= g["t1"]), None)
        if g:
            m = f"{g['giudizio'].upper()}: {g['cosa']}" + (f" — {g['nota']}" if g.get("nota") else "")
            col = {"sbagliato": 3, "dubbio": 2, "giusto": 1}.get(g["giudizio"], 0)
        else:
            m, col = "non visto (nessun fotogramma guardato qui)", 0
        p = next((p for p in perse if p["t0"] - 0.5 <= t <= p["t1"] + 0.5 and p["esito"] != "presa"), None)
        if p and not g:
            m = f"(dai dati) frenata {p['esito']}: {p['classe']} a {p['d_min']} m nel corridoio vero — {p['comparto']}"
            col = 2
        RA.append(s_(a)); RD.append(s_(d)); RM.append(s_(m)); COL.append(col)
    marche = ([dict(t=f["t0"], c="asmile", s=f"Asmile frena [{f['regola']}]") for f in A["frenate_asmile"]] +
              [dict(t=f["t0"], c="daniele", s="freni tu") for f in fd] +
              [dict(t=p["t0"], c="persa", s=f"{p['esito']} {p['classe']} {p['d_min']} m") for p in perse if p["esito"] != "presa"])
    out = dict(sessione=SESS, n=n, fps=15, t=D["t"], t0=T[0], off=OFF, tab=tab, a=RA, d=RD, m=RM, col=COL, marche=marche)
    json.dump(out, open(os.path.join(P, "rivedi_dati.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    html = open(os.path.join(QUI, "rivedi_giro.html")).read().replace("__TITOLO__", "Giro 16/12 15:25 (Asmile v1.2.8)")
    open(os.path.join(P, "rivedi.html"), "w").write(html)
    if "--senza-video" not in sys.argv:
        video(D, T)
    print("rivedi:", n, "fotogrammi,", len(G), "giudizi del maestro,", len(marche), "marche ->", P)


def video(D, T):
    out = os.path.join(P, "video_rivedi.mp4")
    if os.path.exists(out) and os.path.getsize(out) > 1000:
        return
    cap = cv2.VideoCapture(os.path.join(P, f"video_{json.load(open(os.path.join(P, 'pezzi.json')))[0]['nome']}.mp4"))
    w = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "1280x400",
                          "-r", "15", "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "25", "-g", "15", "-pix_fmt", "yuv420p",
                          "-movflags", "+faststart", out + ".tmp.mp4"], stdin=subprocess.PIPE)
    for i, t in enumerate(T):
        ok, fr = cap.read()
        if not ok:
            break
        EP.disegna_corridoi(fr, t)
        w.stdin.write(fr.tobytes())
    cap.release(); w.stdin.close(); w.wait()
    os.replace(out + ".tmp.mp4", out)


if __name__ == "__main__":
    main()
