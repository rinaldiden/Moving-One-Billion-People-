#!/usr/bin/env python3
"""test_fonte_percorso.py — il PERCORSO VERO (ruota + giroscopio in avanti) passa SOLO da training/virtuale/percorso_vero.py
(Daniele 21/12/2026 22:13, 11:34 a 596 s: il percorso continuava dopo la fermata e la svolta fatta da fermo sembrava una curva;
era gia' stato corretto a mano in due script diversi: stesso errore due volte = controllo nel codice).

Fallisce se uno script .py sotto training/ integra l'imbardata del giroscopio e ne fa coseni/seni (cioe' si disegna un percorso)
senza importare percorso_vero, e non e' in uno dei due elenchi qui sotto:
  VECCHI  = integrano il percorso vero per conto loro, scritti prima del 21/12: DA SISTEMARE (si tolgono quando si toccano);
  ALTRO   = integrano qualcos'altro (corridoio PREVISTO dalla curvatura, moto della bici all'INDIETRO come a bordo): non e' il
            percorso vero. Uno script nuovo di questo tipo lo dichiara con la riga «# percorso_vero: non integra il percorso vero».
Caso vero: la versione del 21/12 di video_confronto.percorso_vero (prima della correzione) deve essere presa.
Uso: python3 training/virtuale/test_fonte_percorso.py
"""
import glob, os, re, sys

QUI = os.path.dirname(os.path.abspath(__file__))
TRAIN = os.path.abspath(os.path.join(QUI, ".."))
TRIG_HEADING = re.compile(r"\b(cos|sin)\(\s*(self\.)?(psi|yaw|theta|head\w*|p0|th)\b")
GIRO = re.compile(r"\b(\w*gz\w*|gyro\w*|imbardata\w*|omega)\b")
INTEGRA = re.compile(r"cumsum\([^\n]*\b(\w*gz\w*|yaw\w*|omega|gyro\w*|r_st)\b|\+=[^\n]*\b(\w*gz\w*|yaw\w*|omega|gyro\w*)\b[^\n]*\*\s*dt\b")
TRIG = re.compile(r"\b(cos|sin)\(")
USA = re.compile(r"^\s*(import percorso_vero|from percorso_vero import)", re.M)
DICHIARATO = "# percorso_vero: non integra il percorso vero"
VECCHI = {  # prima del 21/12/2026, percorso vero fatto in casa: continua anche dopo le fermate. DA SISTEMARE.
    "depth/corridoio_replay_001.py", "depth/verifica_v7_001.py", "depth/verifica_v8_001.py",
    "perception_pipeline/maestro_video.py",                  # etichette di posizione futura (tempo["{h}s"]) dal mondo
    "segmentation/dataset_corridoio/etichette_percorso.py",  # etichette del percorso per il dataset del corridoio
    "traiettoria/misura_due_letture.py", "traiettoria/prove_corridoio.py",
    "vtest/check_traj.py", "vtest/curve_trajectory.py",
}
ALTRO = {  # non e' il percorso vero
    "depth/ego_001.py", "traiettoria/corridoio_due_letture.py", "vtest/project_path.py",   # corridoio previsto dalla curvatura
    "virtuale/tracce_asmile.py",                                                         # moto della bici all'indietro (tracce)
}


def integra(testo):
    return bool((TRIG_HEADING.search(testo) and GIRO.search(testo)) or (INTEGRA.search(testo) and TRIG.search(testo)))


def colpevoli(testo_di):
    out = []
    for rel, testo in testo_di.items():
        if rel in VECCHI or rel in ALTRO or rel.endswith(("percorso_vero.py", "test_fonte_percorso.py")):
            continue
        if integra(testo) and not USA.search(testo) and DICHIARATO not in testo:
            out.append(rel)
    return out


SBAGLIATA = '''
    def percorso_vero(t, bias, zmax=Z_MAX):
        j = int(np.searchsorted(tv, t)); x, z, psi, s_ = -cor.x_cam, 0.0, 0.0, 0.0; X, Z = [x], [z]
        while j + 1 < len(tv) and s_ < zmax and tv[j] - t < 30:
            dt = tv[j + 1] - tv[j]; ds = vv[j] * dt
            psi += math.radians(cor.par["gz_segno"] * (gza[j] - bias)) * dt
            x += math.sin(psi) * ds; z += math.cos(psi) * ds; s_ += ds; j += 1
'''
SBAGLIATA_NP = 'yaw = np.cumsum(np.radians(-(D["gz"][i0:j] - bias)) * dt)\nz = np.cumsum(ds * np.cos(yaw))\n'


def main():
    files = {os.path.relpath(p, TRAIN): open(p, errors="replace").read()
             for p in glob.glob(os.path.join(TRAIN, "**", "*.py"), recursive=True)}
    # casi veri: le due forme sbagliate (video_confronto e confronto_giro_* prima del 21/12) devono essere prese
    assert colpevoli({"virtuale/video_confronto.py": SBAGLIATA}) == ["virtuale/video_confronto.py"]
    assert colpevoli({"virtuale/nuovo.py": SBAGLIATA_NP}) == ["virtuale/nuovo.py"]
    assert colpevoli({"virtuale/nuovo.py": "import percorso_vero as PV\n" + SBAGLIATA}) == []
    spariti = sorted(r for r in VECCHI | ALTRO if r not in files)
    c = colpevoli(files)
    if c:
        print("PERCORSO VERO FATTO IN CASA in:\n  " + "\n  ".join(c) + "\nusa training/virtuale/percorso_vero.py "
              "(finisce alla fermata) o dichiara «" + DICHIARATO + "»")
        sys.exit(1)
    if spariti:
        print("nota: in elenco ma non ci sono piu' (togli dall'elenco):", ", ".join(spariti))
    print(f"ok: {len(files)} script, percorso vero solo da percorso_vero.py (vecchi da sistemare: {len(VECCHI)}, altro: {len(ALTRO)})")


if __name__ == "__main__":
    main()
