"""Fotografa i risultati di sterzo_calib PRIMA della modifica (epoche vecchie), per il test di non regressione."""
import json, os, sys
R = "/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile"
sys.path.insert(0, os.path.join(R, "pi", "steering"))
import sterzo_calib as SC
RAWS = [0, 1, 100, 340, 344, 2028, 2436, 2440, 3000, 4112, 4304, 4500, 4520, 6168, 6606, 8000, 8700, 8884, 10000, 12000, 14000, 16383]
DEGS = [-60.0, -45.5, -20.0, -1.5, 0.0, 0.7, 13.3, 20.0, 45.0, 60.0]
DATE = ["2026-11-09T09:46", "2026-11-10T12:00", "2026-11-25T10:00", "2026-12-04T14:25:00", "2026-12-07T13:00", "2026-12-09T10:00", "2026-12-31T23:00"]
def foto(cal):
    o = {"cal": cal, "gradi": [SC.gradi(r, cal) for r in RAWS], "passi": [SC.passi(r, cal) for r in RAWS],
         "srotola": [SC.srotola(r, cal) for r in RAWS], "raw_da_gradi": [SC.raw_da_gradi(d, cal) for d in DEGS],
         "limiti": {m: SC.limiti_raw(cal, m) for m in (0, 40, 60, 200)} if "encoder_dx_max_raw" in cal else None,
         "nome_lato": [SC.nome_lato(d, cal) for d in (-5, 5)], "lato_raw": [SC.lato_raw(x, cal) for x in ("dx", "sx")],
         "dritto": list(SC.dritto_vero_deg(cal))}
    if cal.get("motore") and cal.get("giri_elettrici_per_giro_piantone"):
        o.update(segno_su=SC.segno_su(cal), ppge=SC.passi_per_giro_elettrico(cal), erpm=SC.erpm_per_deg_s(cal))
    return o
G = {"epoche": {}, "date": {}, "bordo": None}
for e in SC.epoche()["epoche"]:
    ep = SC.epoca_nome(e["nome"])
    G["epoche"][e["nome"]] = {"epoca": ep, "foto": foto(SC.calib_da_epoca(ep)) if ep["centro"] is not None else None,
                              "foto_sessione": foto(SC.calib(ep["dal"], raw_sessione=[5000, 5002, 5004, 5010])) if ep["centro"] is None else None}
for d in DATE:
    G["date"][d] = foto(SC.calib(d))
b = SC.calib_bordo(path=os.path.join(R, "fleet", "001", "data", "steering_limits_asmile-001.json"))
b.pop("calib_path")
G["bordo"] = foto(b)
json.dump(G, open(os.path.join(R, "pi", "steering", "test_dati", "sterzo_calib_golden_20261209.json"), "w"), indent=0, sort_keys=True)
print("ok", len(G["epoche"]), "epoche", len(G["date"]), "date")
