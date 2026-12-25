"""D084.2 A: valutazione PER GIORNO tenuto fuori (01/12: 6 sessioni, nessuna in allenamento/val) del maestro di bordo e degli
studenti, stessa misura di train_stereo.valuta (errore relativo mediano per fascia, etichette stereo piene). Gira su CPU (MPS libero).
Uso: ~/.asmile_depth_venv/bin/python valuta_giorno.py S3 S3r ..."""
import json, os, sys, numpy as np, torch
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
from studenti import Studente                              # noqa: E402
import train_stereo as TS                                   # noqa: E402
from train_stereo import AsmileStereoFine, Calib, DS_DIR, RUNS  # noqa: E402
torch.set_num_threads(4)


def main():
    cal = Calib.load(os.path.join(TS.ASM, "logger", "depth", "calib_asmile-001.json")); R = cal.rectify()
    n = float(np.linalg.norm(cal.T)); fB = R["focal_px"] * n / (1000.0 if n > 10 else 1.0)
    sp = json.load(open(os.path.join(os.path.dirname(TS.__file__), "split_distanza.json")))
    rows = [json.loads(l) for l in open(os.path.join(DS_DIR, "indice.jsonl"))]
    rows = [r for r in rows if os.path.exists(os.path.join(DS_DIR, "imgB", r["file"])) and os.path.exists(os.path.join(DS_DIR, "dist_piena", r["file"]))]
    TS.DIST = "dist_piena"
    TS.EGO = np.load(os.path.expanduser("~/.asmile_seg_models/pi/maschera_ego_stereo_512x288.npy")) if os.environ.get("EGO") == "1" else None   # guaina del freno fuori
    giorni = {"01/12 (tenuto fuori)": [r for r in rows if r["sessione"] in sp["prova"] and "_20261201_" in r["sessione"]],
              "01/12 sera-notte 21:15-21:52 (tenuto fuori)": [r for r in rows if r["sessione"] in sp["prova"] and "_20261201_21" in r["sessione"]],
              "prova intera": [r for r in rows if r["sessione"] in sp["prova"]]}
    mae = AsmileStereoFine(mezza=False); mae.load_state_dict(torch.load(os.path.expanduser("~/.asmile_seg_models/pi/runs/piccolino_stereo_fine4_v3d/migliore.pt"), map_location="cpu", weights_only=False)["modello"])
    reti = {"bordo fine4_v3d": mae.eval()}
    for s in sys.argv[1:]:
        ck = torch.load(os.path.join(RUNS, f"piccolino_d084_{s}", "migliore.pt"), map_location="cpu", weights_only=False)
        net = Studente(ck["studente"]); net.load_state_dict(ck["modello"]); reti[s] = net.eval()
    out = {}
    for g, rr in giorni.items():
        out[g] = {"n": len(rr)}
        for k, net in reti.items():
            out[g][k] = TS.valuta(net, rr, fB, "cpu"); print(g, k, json.dumps(out[g][k]), flush=True)
    json.dump(out, open(os.path.join(QUI, "..", "misure", "valuta_giorno_%s%s.json" % ("_".join(sys.argv[1:]), "_ego" if os.environ.get("EGO") == "1" else "")), "w"), indent=1)


if __name__ == "__main__":
    main()
