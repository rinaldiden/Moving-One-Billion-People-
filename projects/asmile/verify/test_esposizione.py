"""Test di esposizione.py: falliscono se la logica manca o e' sbagliata. Dati sintetici, nessun hardware."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import esposizione as E

MPC = 2.1219e-05
HEAD = "t_ms,wall,enc_wheel_cum"


def scrivi(cartella, nome, righe, wall_giorno="2026-12-16"):
    p = os.path.join(cartella, nome)
    with open(p, "w") as f:
        f.write(HEAD + "\n")
        for t, c in righe:
            f.write("%d,%sT10:00:00.000,%d\n" % (t, wall_giorno, c))
    return p


def corsa(v_ms, secondi, passo=20):
    """cum che cresce a v_ms costanti."""
    return [(k * passo, int(v_ms * k * passo / 1000.0 / MPC)) for k in range(int(secondi * 1000 / passo) + 1)]


class Esposizione(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def test_da_ferma_zero_km(self):
        t, c = zip(*[(k * 20, 0) for k in range(3000)])
        self.assertEqual(E.calcola(list(t), list(c), MPC)["km"], 0.0)

    def test_jitter_encoder_da_fermo_non_e_moto(self):
        t = [k * 20 for k in range(3000)]
        c = [k % 2 for k in range(3000)]          # +-1 count
        self.assertEqual(E.calcola(t, c, MPC)["km"], 0.0)

    def test_corsa_nota(self):                    # 2 m/s per 100 s = 200 m, 100 s
        t, c = zip(*corsa(2.0, 100))
        r = E.calcola(list(t), list(c), MPC)
        self.assertAlmostEqual(r["km"], 0.2, delta=0.004)
        self.assertAlmostEqual(r["ore"], 100 / 3600.0, delta=0.0005)

    def test_glitch_encoder_scartato(self):       # salto di 12 milioni di count in un passo
        s = corsa(2.0, 20)
        s = s[:500] + [(t, c + 12_000_000) for t, c in s[500:]]
        t, c = zip(*s)
        self.assertLess(E.calcola(list(t), list(c), MPC)["km"], 0.05)   # ~40 m veri, non 250 m

    def test_buco_nel_log_non_conta(self):        # 60 s senza righe nel mezzo
        a = corsa(2.0, 10)
        b = [(t + 70000, c + 100000) for t, c in a]
        t, c = zip(*(a + b))
        self.assertLess(E.calcola(list(t), list(c), MPC)["km"], 0.045)

    def test_data_30_ottobre_marcata_finta(self):
        self.assertTrue(E.data_sessione("2026-10-30T18:00:22.100", "sensors_20261030_180022.csv")[1])
        self.assertTrue(E.data_sessione("2026-12-16T16:27:10.0", "sensors_20261030_180022_ab12cd34.csv")[1])
        self.assertFalse(E.data_sessione("2026-12-16T16:27:10.0", "sensors_20261216_162710.csv")[1])
        self.assertTrue(E.data_sessione(None, "x.csv")[1])

    def test_analizza_end_to_end(self):
        scrivi(self.d, "sensors_20261216_162710.csv", corsa(2.0, 100))
        scrivi(self.d, "sensors_20261030_180022_ab12cd34.csv", corsa(1.0, 100), "2026-10-30")
        scrivi(self.d, "sensors_20261217_100000.csv", [(k * 20, 0) for k in range(3000)], "2026-12-17")
        righe, _ = E.analizza(self.d)
        per = {r["sessione"]: r for r in righe}
        self.assertEqual(per["20261216_162710"]["data_finta"], "no")
        self.assertAlmostEqual(per["20261216_162710"]["km"], 0.2, delta=0.005)
        self.assertEqual(per["20261030_180022_ab12cd34"]["data_finta"], "si")
        self.assertEqual(per["20261217_100000"]["km"], 0.0)
        self.assertEqual(per["20261217_100000"]["in_moto"], "no")

    def test_copia_identica_contata_una_volta(self):
        sub = os.path.join(self.d, "copia"); os.makedirs(sub)
        scrivi(self.d, "sensors_20261216_162710.csv", corsa(2.0, 60))
        scrivi(sub, "sensors_20261216_162710.csv", corsa(2.0, 60))
        self.assertEqual(len(E.analizza(self.d)[0]), 1)

    def test_byte_nul_tollerati(self):
        p = scrivi(self.d, "sensors_20261216_162710.csv", corsa(2.0, 30))
        with open(p, "ab") as f:
            f.write(b"\x00" * 50 + b"\n12,2026")
        self.assertAlmostEqual(E.analizza(self.d)[0][0]["km"], 0.06, delta=0.003)

    def test_versione_dal_file_di_bordo(self):
        scrivi(self.d, "sensors_20261216_162710.csv", corsa(2.0, 30))
        open(os.path.join(self.d, "stato_asmile-v1.2.8b_20261216_163935.json"), "w").write("{}")
        self.assertEqual(E.analizza(self.d)[0][0]["versione"], "v1.2.8b")


if __name__ == "__main__":
    unittest.main()
