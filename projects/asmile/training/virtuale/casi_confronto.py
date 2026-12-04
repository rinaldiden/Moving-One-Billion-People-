#!/usr/bin/env python3
"""casi_confronto.py — i disaccordi di un giro in ombra (video_confronto.py -> <uscita>.md) diventano CASI DUBBI uno per uno
sulla pagina http://localhost:8766/ (pagina_casi.py), con lo spezzone del video di confronto (6 s prima, 6 s dopo:
regola di Daniele 27/11). Daniele 03/12: "vediamole una a una cosi' capiamo come addestrare Asmile e il maestro impara".
Non mette i casi DA FERMO (Daniele 03/12: da togliere comunque) ne' quelli fuori dal video.
Uso: python3 training/virtuale/casi_confronto.py asmile-loggers/asmile-001/_confronti/confronto_<sess>_v3.md
"""
import os, re, subprocess, sys
import cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ASM, "training", "set_manovre"))
from casi import scrivi                                    # noqa: E402

PRIMA, DOPO = 6.0, 6.0
TIPI = {"Asmile frena/emergenza in moto SENZA frenata di Daniele": "asmile_frena_daniele_no",
        "Daniele frena e Asmile NO": "daniele_frena_asmile_no"}
DOMANDE = {
    "asmile_frena_daniele_no": ("Giro {ora} (min {mm}): Asmile {ver} in ombra frena per {dur:.1f} s, tu NON freni. Doveva frenare?",
                                ["si', doveva frenare", "no: ostacolo vero ma fuori dalla mia traiettoria",
                                 "no, bastava rallentare un po'", "no, l'ostacolo non c'era (errore di Asmile)",
                                 "no, era la guaina/il manubrio davanti alla camera", "non so"]),
    "daniele_frena_asmile_no": ("Giro {ora} (min {mm}): TU freni per {dur:.1f} s, Asmile {ver} no. Perche' hai frenato?",
                                ["ostacolo/Persona davanti: Asmile doveva vederlo", "curva/svolta: rallento per girare",
                                 "incrocio/precedenza/stop", "frenata di prova o senza motivo (non insegnare)", "non so"]),
}


def sec(s):
    m, x = s.split(":")
    return int(m) * 60 + float(x)


def leggi_md(p):
    tipo, out = None, []
    for l in open(p):
        if l.startswith("## "):
            tipo = next((v for k, v in TIPI.items() if l[3:].startswith(k)), None)
        elif tipo and l.startswith("- "):
            m = re.match(r"- (-?\d+:[\d.]+) – (-?\d+:[\d.]+) \(([\d.]+) s\)", l)
            if m:
                out.append((tipo, m.group(1), sec(m.group(1)), sec(m.group(2)), float(m.group(3))))
    return out


def main():
    md = os.path.abspath(sys.argv[1]); vid = os.path.splitext(md)[0] + ".mp4"
    sess = "session_" + re.search(r"confronto_(\d{8}_\d{6})", md).group(1)
    m_ver = re.search(r"_(v\w+)\.md$", md); ver = m_ver.group(1) if m_ver else "v?"   # 04/12: versione dal nome (era v3 fissa)
    ora = f"{sess[17:19]}:{sess[19:21]} del {sess[14:16]}/{sess[12:14]}"
    dur_v = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", vid]))
    cdir = os.path.join(ASM, "asmile-loggers", "_clip_casi_001", sess + "_ombra_" + ver); os.makedirs(cdir, exist_ok=True)
    cap = cv2.VideoCapture(vid); n_ok = n_salt = 0
    for i, (tipo, mm, t0, t1, dur) in enumerate(leggi_md(md), 1):
        if t0 < 0 or t1 > dur_v:
            n_salt += 1; continue
        a = max(0.0, t0 - PRIMA); clip = os.path.join(cdir, f"{tipo}_{int(t0 * 10):05d}.mp4")
        if not os.path.exists(clip):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a:.2f}", "-i", vid, "-t", f"{t1 + DOPO - a:.2f}", "-an",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p",
                            "-movflags", "+faststart", clip], check=True)
        cap.set(cv2.CAP_PROP_POS_MSEC, (t0 + t1) / 2 * 1000); ok, img = cap.read()
        q, opts = DOMANDE[tipo]
        cid, st = scrivi(sess, (f"{t0:.1f}s", f"{t1:.1f}s"), "ombra_freno",
                         q.format(ora=ora, mm=mm, dur=dur, ver=ver), opts, {"sensors": {"durata_s": dur}},
                         [{"reading": f"video_confronto {ver}, {tipo}, {mm}", "confidence": 0.5}],
                         img=img if ok else None, tag=ver + "_" + tipo, created=__import__("datetime").date.today().isoformat(),
                         extra=dict(unita="asmile-001", tipo=tipo, t_video_s=[t0, t1], modello=f"asmile_{ver}_bordo",
                                    clip=os.path.relpath(clip, ASM), video=os.path.relpath(vid, ASM),
                                    uso=f"ombra_{ver}_freno+maestro_perche"))
        n_ok += st == "scritto"
    print(f"{sess}: {n_ok} casi scritti, {n_salt} fuori dal video saltati")
    # 04/12 Daniele: ogni caso con la spiegazione proposta dal maestro (registro di bordo + sensori), lui puo' correggerla
    subprocess.run([sys.executable, os.path.join(HERE, "spiega_casi_ombra.py"), "--sessione", sess], check=False)


if __name__ == "__main__":
    main()
