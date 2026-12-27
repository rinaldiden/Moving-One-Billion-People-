"""Controllo del capo (IMPARA c, 28/12): lo stesso tipo di errore due volte nella pedalata (E286 freno NaN = 20 A,
E288 impulso t NaN = stop che non scatta) -> un controllo che prova OGNI ingresso, non solo quelli gia' visti.

Invarianti, per ogni modo A/B/C e per ogni campo numerico di Ingressi (e per il t di impulso):
  1. con un valore impossibile (NaN, +inf, -inf) in un campo, a pedali FERMI la corrente torna a 0 entro stop_max_ms + 50 ms;
  2. la corrente non e' mai NaN/inf e mai sopra il tetto assoluto;
  3. sui campi di sicurezza (freno, ruota, batteria, istanti) il valore impossibile da' 0 A subito.
Uso: python3 agents/prove/pedalata_nan_ovunque/test_nan_ovunque.py  (legge ~/asmile_rilasci/sorgente_v133, non scrive nulla li').
"""
import dataclasses
import math
import os
import sys
import unittest

SORG = os.path.expanduser(os.environ.get("ASMILE_SORGENTE", "~/asmile_rilasci/sorgente_v133"))
sys.path.insert(0, SORG)
from pi.assist import pedalata as P  # noqa: E402
from pi.assist.test_pedalata import ing, regime  # noqa: E402

CATTIVI = (float("nan"), float("inf"), float("-inf"))
SICUREZZA = ("freno_angolo_gradi", "t_freno_ms", "v_ruota_kmh", "t_v_ms", "v_batt", "t_master_ms")
NUMERICI = [f.name for f in dataclasses.fields(P.Ingressi)
            if f.name not in ("livello", "master_on", "asmile_frena", "leva_tirata", "imu_acc")]
TETTO = max(P.I_MOTORE_ASSOLUTA_A, 25.0)


def _ok(i):
    return isinstance(i, float) and math.isfinite(i) and 0.0 <= i <= TETTO + 1e-9


class NanOvunque(unittest.TestCase):
    def _a_regime(self, modo):
        p = P.Pedalata(P.Config(modo=modo))
        t, u = regime(p, 0, 3.0)
        self.assertGreater(u.corrente_a, 1.0, "precondizione: deve assistere")
        return p, t

    def test_campo_impossibile_pedali_fermi_va_a_zero(self):
        for modo in ("A", "B", "C"):
            for campo in NUMERICI:
                for v in CATTIVI:
                    with self.subTest(modo=modo, campo=campo, v=v):
                        p, t = self._a_regime(modo)
                        stop = p.cfg.stop_max_ms + 50
                        u = None
                        for k in range(1, stop // 10 + 2):  # nessun impulso nuovo: pedali fermi
                            u = p.passo(t + 10 * k, ing(t + 10 * k, **{campo: v}))
                            self.assertTrue(_ok(float(u.corrente_a)), (campo, v, u.corrente_a))
                        self.assertEqual(u.corrente_a, 0.0, f"{modo} {campo}={v}: {u.corrente_a} A a pedali fermi")

    def test_campo_sicurezza_impossibile_zero_subito(self):
        for modo in ("A", "B", "C"):
            for campo in SICUREZZA:
                for v in CATTIVI:
                    with self.subTest(modo=modo, campo=campo, v=v):
                        p, t = self._a_regime(modo)
                        u = p.passo(t + 10, ing(t + 10, **{campo: v}))
                        self.assertEqual(u.corrente_a, 0.0, f"{modo} {campo}={v}: {u.corrente_a} A")

    def test_impulso_t_impossibile_non_blocca_lo_stop(self):
        for modo in ("A", "B", "C"):
            for v in CATTIVI:
                with self.subTest(modo=modo, v=v):
                    p, t = self._a_regime(modo)
                    try:
                        p.impulso(v)
                    except (ValueError, TypeError):
                        pass
                    tt = t + p.cfg.stop_max_ms + 50
                    u = p.passo(tt, ing(tt))
                    self.assertEqual(u.corrente_a, 0.0, f"{modo} impulso({v}): {u.corrente_a} A a pedali fermi")


if __name__ == "__main__":
    unittest.main()
