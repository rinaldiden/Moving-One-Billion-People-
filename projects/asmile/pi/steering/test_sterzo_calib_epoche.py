#!/usr/bin/env python3
"""Test sul Mac (nessun hardware) di sterzo_calib dopo il 09/12 (encoder spostato sull'uscita della 1:5).

1. Le epoche VECCHIE (encoder sul piantone) danno ESATTAMENTE i risultati di prima: confronto con la fotografia presa dal
   codice e dalle epoche del 09/12 PRIMA della modifica (test_dati/sterzo_calib_golden_20261209.json, rifatta da
   test_dati/fotografa_golden_sterzo_calib.py sul codice vecchio). Sono ammessi solo i due campi nuovi (rapporto 1.0, piantone).
2. L'epoca nuova "08/12 encoder su 1:5": finche' centro/finecorsa/verso/dal sono null calib_bordo RIFIUTA; completata, i gradi
   sono gradi di MANUBRIO (encoder / 2,25), passi per giro elettrico ~449, erpm per grado/s col rapporto 11,25, niente giro
   avvolto (corsa che attraversa il salto 16383->0 = rifiuto), sorgente vesc_encoder non ancora implementata = rifiuto.
Uso: python3 pi/steering/test_sterzo_calib_epoche.py
"""
import copy, json, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sterzo_calib as SC

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
GOLD = json.load(open(os.path.join(HERE, "test_dati", "sterzo_calib_golden_20261209.json")))
RAWS = [0, 1, 100, 340, 344, 2028, 2436, 2440, 3000, 4112, 4304, 4500, 4520, 6168, 6606, 8000, 8700, 8884, 10000, 12000, 14000, 16383]
DEGS = [-60.0, -45.5, -20.0, -1.5, 0.0, 0.7, 13.3, 20.0, 45.0, 60.0]
NUOVI = {"rapporto_encoder_manubrio": 1.0, "sorgente_angolo": "amt22_piantone"}
NOME_NUOVA = "08/12 encoder su 1:5"
PI_FILE = os.path.join(ROOT, "fleet", "001", "data", "steering_limits_asmile-001.json")


def foto(cal):
    o = {"cal": cal, "gradi": [SC.gradi(r, cal) for r in RAWS], "passi": [SC.passi(r, cal) for r in RAWS],
         "srotola": [SC.srotola(r, cal) for r in RAWS], "raw_da_gradi": [SC.raw_da_gradi(d, cal) for d in DEGS],
         "limiti": {str(m): SC.limiti_raw(cal, m) for m in (0, 40, 60, 200)} if "encoder_dx_max_raw" in cal else None,
         "nome_lato": [SC.nome_lato(d, cal) for d in (-5, 5)], "lato_raw": [SC.lato_raw(x, cal) for x in ("dx", "sx")],
         "dritto": list(SC.dritto_vero_deg(cal))}
    if cal.get("motore") and cal.get("giri_elettrici_per_giro_piantone"):
        o.update(segno_su=SC.segno_su(cal), ppge=SC.passi_per_giro_elettrico(cal), erpm=SC.erpm_per_deg_s(cal))
    return json.loads(json.dumps(o, sort_keys=True))        # stessa normalizzazione della fotografia (tuple -> liste, chiavi str)


def epoche_senza_nuova(d):
    """file epoche = quello del repo SENZA l'epoca nuova (l'ultima torna a essere quella del 07/12, come sul Pi oggi)."""
    with open(SC.file_epoche()) as fh:
        e = json.load(fh)
    e["epoche"] = [x for x in e["epoche"] if x["nome"] != NOME_NUOVA]
    p = os.path.join(d, "epoche_vecchie.json"); json.dump(e, open(p, "w")); return p


class EpocheVecchieIdentiche(unittest.TestCase):
    maxDiff = None

    def uguale(self, nuovo, vecchio, dove):
        nuovo = copy.deepcopy(nuovo); vecchio = copy.deepcopy(vecchio)
        for k, v in NUOVI.items():                           # soli campi nuovi ammessi, con il valore "come prima"
            for blocco in (nuovo, nuovo.get("cal", {}), nuovo.get("epoca", {})):
                if isinstance(blocco, dict) and k in blocco:
                    self.assertEqual(blocco.pop(k), v, f"{dove}: {k}")
        self.assertEqual(nuovo, vecchio, dove)

    def test_epoca_per_epoca(self):
        for nome, g in GOLD["epoche"].items():
            ep = SC.epoca_nome(nome)
            ep_n = json.loads(json.dumps(ep, sort_keys=True))
            nuova_dal = SC.epoca_nome(NOME_NUOVA).get("dal")
            if nuova_dal and ep_n.get("al") == nuova_dal and g["epoca"].get("al") is None:
                ep_n["al"] = None                            # 10/12: l'epoca nuova e' iniziata, quella prima ora si chiude li'
            self.uguale({"epoca": ep_n}, {"epoca": g["epoca"]}, f"epoca {nome}")
            if g["foto"] is not None:
                self.uguale(foto(SC.calib_da_epoca(ep)), g["foto"], f"calib_da_epoca {nome}")
            if g["foto_sessione"] is not None:
                self.uguale(foto(SC.calib(ep["dal"], raw_sessione=[5000, 5002, 5004, 5010])), g["foto_sessione"], f"sessione {nome}")

    def test_per_data(self):
        dal_nuova = SC.epoca_nome(NOME_NUOVA)["dal"]
        for q, g in GOLD["date"].items():
            if dal_nuova is not None and q >= dal_nuova:
                continue                                     # dopo il montaggio vale l'epoca nuova (voluto)
            self.uguale(foto(SC.calib(q)), g, f"data {q}")

    def test_bordo_07_12(self):
        d = tempfile.mkdtemp()
        b = SC.calib_bordo(path=PI_FILE, epoche_path=epoche_senza_nuova(d)); b.pop("calib_path")
        self.uguale(foto(b), GOLD["bordo"], "calib_bordo 07/12")

    def test_numeri_noti(self):
        z = SC.calib("2026-11-09T09:46"); n = SC.calib("2026-12-07T13:00")
        self.assertEqual(SC.gradi(2440 - 100, n), 100 * 0.02197)
        self.assertEqual(SC.passi_per_giro_elettrico(z), 16384 / 36.5)
        self.assertEqual(SC.erpm_per_deg_s(n), 136.875 * 60.0 / 360.0)


def fino_alla_nuova(e):
    """14/12: dopo l'08/12 sono arrivate altre epoche (zeri rifatti): i test dell'epoca 'nuova' la riportano a essere l'ultima."""
    i = max(k for k, x in enumerate(e["epoche"]) if x["nome"] == NOME_NUOVA)
    e["epoche"] = e["epoche"][:i + 1]
    e["epoche"][-1]["al"] = None
    return e


def epoca_nuova_da_segnare(d):
    """file epoche del repo con l'epoca nuova riportata allo stato 'da segnare' (10/12 l'epoca vera e' completa)."""
    with open(SC.file_epoche()) as fh:
        e = fino_alla_nuova(json.load(fh))
    nuova = [x for x in e["epoche"] if x["nome"] == NOME_NUOVA][-1]
    for x in e["epoche"]:
        if x.get("al") and x.get("al") == nuova.get("dal"):
            x["al"] = None
    nuova.update(dal=None, centro=None, dx_max=None, sx_max=None, sale_verso=None)
    p = os.path.join(d, "epoche_da_segnare.json"); json.dump(e, open(p, "w")); return p


def epoca_nuova_completa(d, **cambi):
    """file epoche del repo con l'epoca nuova COMPLETATA come dopo la prova con Daniele (numeri finti ma realistici)."""
    with open(SC.file_epoche()) as fh:
        e = fino_alla_nuova(json.load(fh))
    e["epoche"][-2]["al"] = "2026-12-10T09:00:00"
    nuova = e["epoche"][-1]
    nuova.update(dal="2026-12-10T09:00:00", centro=8000, sale_verso="SX", dx_max=8000 - 5120, sx_max=8000 + 5120,
                 ripetibilita_centro_deg=0.3)
    nuova.update(cambi)
    p = os.path.join(d, "epoche_nuova.json"); json.dump(e, open(p, "w")); return p, nuova


def file_pi(d, ep, **cambi):
    cal = {"unit": "asmile-001", "encoder_bits": 14, "encoder_steps_per_rev": 16384, "deg_per_step": 0.02197,
           "encoder_center_raw": ep["centro"], "encoder_dx_max_raw": ep["dx_max"], "encoder_sx_max_raw": ep["sx_max"],
           "encoder_pos_increases_to": "SX (sinistra)" if ep["sale_verso"] == "SX" else "DX (destra)",
           "center_repeatability_deg": 0.3, "rapporto_encoder_manubrio": 2.25, "sorgente_angolo": "amt22_1to5"}
    cal.update(cambi)
    cal = {k: v for k, v in cal.items() if v is not None}
    p = os.path.join(d, "steering_limits_asmile-001.json"); json.dump(cal, open(p, "w")); return p


class EpocaNuova(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def test_campi_espliciti(self):
        e = SC.epoca_nome(NOME_NUOVA)
        self.assertEqual((e["sorgente_angolo"], e["rapporto_encoder_manubrio"], e["rapporto_motore_piantone"]), ("amt22_1to5", 2.25, 11.25))
        for x in SC.epoche()["epoche"]:
            self.assertIn("sorgente_angolo", x); self.assertIn("rapporto_encoder_manubrio", x)

    def test_incompleta_rifiuta(self):
        with self.assertRaises(SC.CalibSterzoErrore) as cm:
            SC.calib_bordo(path=PI_FILE, epoche_path=epoca_nuova_da_segnare(self.d))   # epoca nuova ancora da segnare
        self.assertIn("non e' completa", str(cm.exception))

    def test_non_iniziata_non_cambia_le_date(self):
        f = epoca_nuova_da_segnare(self.d)
        self.assertEqual(SC.calib("2026-12-31T10:00", path=f)["epoca"], SC.calib("2026-12-07T13:00", path=f)["epoca"])
        self.assertEqual(SC.epoca(None, path=f)["nome"], NOME_NUOVA)  # il Pi vede l'ultima (incompleta): rifiuta

    def test_completa_gradi_di_manubrio(self):
        p, ep = epoca_nuova_completa(self.d)
        b = SC.calib_bordo(path=file_pi(self.d, ep), epoche_path=p)
        self.assertEqual(b["epoca"], NOME_NUOVA); self.assertEqual(b["rapporto_motore_piantone"], 11.25)
        self.assertAlmostEqual(SC.gradi(8000 - 1000, b), 1000 * 0.02197 / 2.25)            # sale verso SX: scendere = destra
        self.assertAlmostEqual(SC.gradi(8000 + 5120, b), -5120 * 0.02197 / 2.25)          # finecorsa sx = -50 gradi di manubrio
        self.assertAlmostEqual(SC.gradi_per_passo(b), 0.02197 / 2.25)
        self.assertEqual(SC.raw_da_gradi(10.0, b), 8000 - round(10 * 2.25 / 0.02197))
        self.assertAlmostEqual(SC.passi_per_giro_elettrico(b), 16384 / 36.5)               # come il 09/11
        self.assertAlmostEqual(SC.erpm_per_deg_s(b), 82.125 / 6.0)
        self.assertEqual(SC.passi_da_gradi_manubrio(1.0, b), round(2.25 / 0.02197))
        L = SC.limiti_raw(b, 100); self.assertEqual((L["lo"], L["hi"]), (8000 - 5120 + 100, 8000 + 5120 - 100))

    def test_niente_giro_avvolto(self):
        p, ep = epoca_nuova_completa(self.d)
        b = SC.calib_bordo(path=file_pi(self.d, ep), epoche_path=p)
        self.assertEqual(SC.passi(16383, b), -(16383 - 8000))   # oltre il salto: lontanissimo (fuori limiti), non avvolto vicino
        self.assertEqual(SC.srotola(16383, b), 16383)

    def test_corsa_attraverso_il_salto_rifiuta(self):
        p, ep = epoca_nuova_completa(self.d, centro=200, dx_max=16384 - 4920, sx_max=5320)
        with self.assertRaises(SC.CalibSterzoErrore) as cm:
            SC.calib_bordo(path=file_pi(self.d, ep), epoche_path=p)
        self.assertIn("salto", str(cm.exception))

    def test_finecorsa_troppo_vicino_al_salto_rifiuta(self):
        p, ep = epoca_nuova_completa(self.d, centro=5620, dx_max=500, sx_max=10740)
        with self.assertRaises(SC.CalibSterzoErrore) as cm:
            SC.calib_bordo(path=file_pi(self.d, ep), epoche_path=p)
        self.assertIn("dal salto", str(cm.exception))

    def test_file_pi_vecchio_senza_rapporto_rifiuta(self):
        p, ep = epoca_nuova_completa(self.d)
        with self.assertRaises(SC.CalibSterzoErrore):
            SC.calib_bordo(path=file_pi(self.d, ep, rapporto_encoder_manubrio=None), epoche_path=p)
        with self.assertRaises(SC.CalibSterzoErrore):
            SC.calib_bordo(path=file_pi(self.d, ep, rapporto_encoder_manubrio=1.0), epoche_path=p)

    def test_finecorsa_in_gradi_di_manubrio(self):
        p, ep = epoca_nuova_completa(self.d, dx_max=8000 - 800, sx_max=8000 + 800)   # 800 passi = 17,6 gradi di encoder = 7,8 di manubrio (< 10)
        with self.assertRaises(SC.CalibSterzoErrore) as cm:
            SC.calib_bordo(path=file_pi(self.d, ep), epoche_path=p)
        self.assertIn("manubrio", str(cm.exception))

    def test_vesc_encoder_previsto_non_implementato(self):
        p, ep = epoca_nuova_completa(self.d, sorgente_angolo="vesc_encoder")
        with self.assertRaises(SC.CalibSterzoErrore) as cm:
            SC.calib_bordo(path=file_pi(self.d, ep, sorgente_angolo="vesc_encoder"), epoche_path=p)
        self.assertIn("non ancora implementata", str(cm.exception))
        with self.assertRaises(SC.CalibSterzoErrore):
            SC.sorgente({"sorgente_angolo": "boh"})

    def test_data_dopo_il_montaggio_usa_la_nuova(self):
        p, ep = epoca_nuova_completa(self.d)
        c = SC.calib("2026-12-10T10:00", path=p)
        self.assertEqual(c["epoca"], NOME_NUOVA); self.assertEqual(c["rapporto_encoder_manubrio"], 2.25)
        self.assertAlmostEqual(c["gradi_sx_max"], -5120 * 0.02197 / 2.25, places=2)
        self.assertEqual(SC.calib("2026-12-09T10:00", path=p)["rapporto_encoder_manubrio"], 1.0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
