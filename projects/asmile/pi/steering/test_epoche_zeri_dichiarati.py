"""24/12 (D078.7): il 23/12 sera il capo ha DEDOTTO «sale verso SX» dai soli min/max degli zeri, senza farlo dichiarare a Daniele:
gli zeri erano sbagliati (sinistra/destra scambiate). Stesso errore due volte = controllo, non memoria.

Regole sulle epoche di config/epoche_sterzo_001.json:
 1. un'epoca dal 24/12 in poi ha centro, DX e SX DICHIARATI da Daniele: centro_nota, dx_max_nota, sx_max_nota contengono «Daniele»;
 2. sale_verso coincide con il segno di (dx_max - centro): se l'AMT22 sale andando a DX, dx_max > centro (e sx_max < centro), e viceversa;
 3. segno del motore coerente: se l'epoca dichiara pilotaggio.segno_corrente_su, deve essere uguale a sterzo_calib.segno_su
    (= verso encoder x motore.corrente_positiva_porta_a): incoerente = errore;
 4. i finecorsa stanno lontani dal salto 16383->0 e il centro e' fra i finecorsa (stesse soglie di calib_bordo).
Fallisce con le zeri del 23/12 sera se si scambiano le note o il verso (test negativi qui sotto).

Uso: python3 test_epoche_zeri_dichiarati.py [file epoche.json]     (senza argomento: config/epoche_sterzo_001.json della radice)"""
import copy
import json
import os
import sys
import unittest

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import sterzo_calib as SC  # noqa: E402

FILE = os.path.join(QUI, "..", "..", "config", "epoche_sterzo_001.json")
DAL_CONTROLLO = "2026-12-24"            # epoche da questa data: posizioni dichiarate da Daniele obbligatorie
DAL_ENCODER_1A1 = "2026-12-17"          # prima del 17/12 l'encoder stava sulla 1:5 (storia, regole del salto diverse): non si ricontrollano


def errori_epoca(d, e):
    err = []
    nome = e.get("nome", "?")
    c, dx, sx = e.get("centro"), e.get("dx_max"), e.get("sx_max")
    if c is None or dx is None or sx is None:
        return err                       # epoca ancora da segnare: calib_bordo la rifiuta da solo
    if str(e.get("dal") or "")[:10] >= DAL_CONTROLLO:
        for k, nota in (("centro", "centro_nota"), ("dx_max", "dx_max_nota"), ("sx_max", "sx_max_nota")):
            if "daniele" not in str(e.get(nota) or "").lower():
                err.append(f"{nome}: {nota} non cita Daniele: la posizione {k} non e' dichiarata da lui (mai dedotta dai min/max)")
    try:
        v = SC._verso_da_testo(e.get("sale_verso"))
    except SC.CalibSterzoErrore as ex:
        return err + [f"{nome}: {ex}"]
    segno_dx = (dx > c) - (dx < c)
    segno_sx = (sx > c) - (sx < c)
    if segno_dx != v or segno_sx != -v:
        err.append(f"{nome}: sale_verso={e.get('sale_verso')} ma dx_max-centro={dx - c:+d} e sx_max-centro={sx - c:+d}: "
                   f"con verso {'DX' if v > 0 else 'SX'} DX deve essere {'sopra' if v > 0 else 'sotto'} il centro")
    cpr = int(d.get("encoder_steps_per_rev", 16384))
    m = int(round(float(e.get("margine_salto_min_gradi_encoder", 20.0)) / float(d.get("deg_per_step", 0.02197))))
    if not min(dx, sx) < c < max(dx, sx):
        err.append(f"{nome}: il centro {c} non sta fra i finecorsa {sorted((dx, sx))}")
    if min(dx, sx) < m or max(dx, sx) > cpr - 1 - m:
        err.append(f"{nome}: finecorsa a meno di {m} passi dal salto 16383->0")
    pil = e.get("pilotaggio") or {}
    if "segno_corrente_su" in pil:
        try:
            cal = SC.calib_da_epoca(SC._completa(d, e, d.get("unita", "asmile-001")))
            atteso = SC.segno_su(cal)
        except (SC.CalibSterzoErrore, KeyError) as ex:
            return err + [f"{nome}: segno del motore non calcolabile: {ex}"]
        if pil["segno_corrente_su"] != atteso:
            err.append(f"{nome}: pilotaggio.segno_corrente_su={pil['segno_corrente_su']} ma verso encoder {e.get('sale_verso')} x "
                       f"motore.corrente_positiva_porta_a={(d.get('motore') or {}).get('corrente_positiva_porta_a')} danno {atteso:+d}")
    return err


def errori_file(path):
    d = json.load(open(path))
    err = []
    for e in d["epoche"]:
        if str(e.get("dal") or "")[:10] >= DAL_ENCODER_1A1:
            err += errori_epoca(d, e)
    return err


class EpocheDichiarate(unittest.TestCase):
    def setUp(self):
        self.d = json.load(open(FILE))
        self.nuova = next(e for e in self.d["epoche"] if str(e.get("dal") or "")[:10] >= DAL_CONTROLLO)

    def test_file_reale(self):
        self.assertEqual(errori_file(FILE), [])

    def test_ultima_epoca_calib_bordo_accetta(self):
        e = SC.epoca(None, "asmile-001", FILE)
        cal = SC.calib_da_epoca(e)
        import tempfile
        f = tempfile.mktemp(suffix=".json")
        json.dump(dict(cal, unit="asmile-001"), open(f, "w"))
        try:
            out = SC.calib_bordo(path=f, epoche_path=FILE)
        finally:
            os.unlink(f)
        self.assertEqual(out["epoca"], e["nome"])

    def test_24_12_valori_di_daniele(self):
        e = self.nuova
        self.assertEqual((e["centro"], e["dx_max"], e["sx_max"], e["sale_verso"]), (10475, 12777, 8179, "DX"))
        cal = SC.calib_da_epoca(SC._completa(self.d, e, "asmile-001"))
        self.assertEqual(SC.segno_su(cal), -1)              # corrente positiva = SX = AMT22 scende
        self.assertEqual(e["pilotaggio"]["segno_corrente_su"], -1)

    # ---- il controllo deve FALLIRE sugli errori del 23/12
    def _con(self, **cambi):
        d = copy.deepcopy(self.d)
        e = next(x for x in d["epoche"] if x["nome"] == self.nuova["nome"])
        for k, v in cambi.items():
            if k.startswith("pil_"):
                e["pilotaggio"][k[4:]] = v
            else:
                e[k] = v
        return errori_epoca(d, e)

    def test_verso_scambiato_fallisce(self):
        self.assertTrue(any("sale_verso" in x for x in self._con(sale_verso="SX")))

    def test_dx_sx_scambiati_fallisce(self):
        self.assertTrue(any("sale_verso" in x for x in self._con(dx_max=8179, sx_max=12777)))

    def test_nota_senza_daniele_fallisce(self):
        for nota in ("centro_nota", "dx_max_nota", "sx_max_nota"):
            self.assertTrue(any(nota in x for x in self._con(**{nota: "min/max dal hub, verso dedotto"})), nota)

    def test_segno_motore_incoerente_fallisce(self):
        self.assertTrue(any("segno_corrente_su" in x for x in self._con(pil_segno_corrente_su=1)))

    def test_vicino_al_salto_fallisce(self):
        self.assertTrue(any("salto" in x for x in self._con(sx_max=300, centro=10475)))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1].endswith(".json"):
        FILE = sys.argv.pop(1)
    unittest.main()
