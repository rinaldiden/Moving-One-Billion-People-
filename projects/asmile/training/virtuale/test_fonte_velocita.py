#!/usr/bin/env python3
"""test_fonte_velocita.py — la velocita' di #001 viene SOLO dall'encoder ruota (velocita_ruota.py, Daniele 21/12/2026).

Fallisce se uno script .py sotto training/ legge lim_speed_ms o gps_speed_ms e non e' fra quelli vecchi elencati qui sotto
(scritti prima della regola: si tolgono dalla lista quando si toccano). Il GPS come solo controllo si dichiara nel file con
la riga «# fonte_velocita: ruota (gps solo controllo)».
Caso vero: frenate_giro_2112.py del 21/12 prima della correzione (lim_speed_ms -> 0 km/h su tutto il giro) deve fallire.
Uso: python3 training/virtuale/test_fonte_velocita.py
"""
import glob, os, re, sys

QUI = os.path.dirname(os.path.abspath(__file__))
TRAIN = os.path.abspath(os.path.join(QUI, ".."))
VIETATE = re.compile(r"\b(lim_speed_ms|gps_speed_ms)\b")
DICHIARATO = "# fonte_velocita: ruota (gps solo controllo)"
VECCHI = {  # prima del 21/12/2026
    "prepare_and_train.py", "keyframe_extractor.py", "build_dataset_v2.py", "shadow_analyzer.py", "training_dataset.py",
    "visualizer.py", "build_dataset.py", "set_manovre/estrai_manovre_asmile2.py", "set_manovre/inventario.py",
    "traiettoria/studia_curva_salis.py", "eventi/decel_frenate_20261123.py", "eventi/soglie_dalle_guide.py",
    "vtest/curve_trajectory.py", "virtuale/confronto_giro_1412.py", "virtuale/asmile_v1_ombra.py", "virtuale/ferma_asmile.py",
    "sim2real/harvest.py", "virtuale/asmile_v1_2_3/asmile_v1_ombra_v1_2_3.py",
}


def colpevoli(testo_di):
    out = []
    for rel, testo in testo_di.items():
        if rel in VECCHI or rel.endswith(("velocita_ruota.py", "test_fonte_velocita.py")):
            continue
        if VIETATE.search(testo) and DICHIARATO not in testo:
            out.append(rel)
    return out


def main():
    files = {os.path.relpath(p, TRAIN): open(p, errors="replace").read()
             for p in glob.glob(os.path.join(TRAIN, "**", "*.py"), recursive=True)}
    # caso vero di Daniele: la versione sbagliata del 21/12 deve essere presa
    sbagliata = 'v=f(x["lim_speed_ms"]) or f(x["gps_speed_ms"])'
    assert colpevoli({"virtuale/frenate_giro_2112.py": sbagliata}) == ["virtuale/frenate_giro_2112.py"]
    c = colpevoli(files)
    if c:
        print("VELOCITA' NON DALLA RUOTA in:\n  " + "\n  ".join(c) + "\nusa training/virtuale/velocita_ruota.py")
        sys.exit(1)
    print(f"ok: {len(files)} script, velocita' solo dalla ruota (vecchi esclusi: {len(VECCHI)})")


if __name__ == "__main__":
    main()
