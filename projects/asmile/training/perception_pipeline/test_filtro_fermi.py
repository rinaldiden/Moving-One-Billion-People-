#!/usr/bin/env python3
"""test di filtro_fermi.py: logica dei tratti su dati finti + due sessioni vere se i video sono sul Mac (04/12).
Uso: ~/.asmile_depth_venv/bin/python training/perception_pipeline/test_filtro_fermi.py"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import filtro_fermi as F

T = [i * 1000 for i in range(600)]          # 10 minuti, un fotogramma chiave al secondo


class Tratti(unittest.TestCase):
    def test_tutto_fermo(self):
        self.assertEqual(F.tratti_da([False] * 600, T), [])

    def test_scossone_in_officina(self):     # 5 s di "moto" (bici spostata sul banco): non e' un tratto
        m = [False] * 600; m[100:105] = [True] * 5
        self.assertEqual(F.tratti_da(m, T), [])

    def test_giro_con_contesto(self):        # 60 s in moto -> tratto allargato di 6 s per parte
        m = [False] * 600; m[200:260] = [True] * 60
        self.assertEqual(F.tratti_da(m, T), [[194000, 265000]])

    def test_semaforo_si_tiene(self):        # fermata di 40 s fra due tratti: e' una situazione, un tratto solo
        m = [False] * 600; m[100:160] = [True] * 60; m[200:260] = [True] * 60
        self.assertEqual(len(F.tratti_da(m, T)), 1)

    def test_parcheggio_lungo_divide(self):  # fermata di 3 minuti: due tratti
        m = [False] * 600; m[100:160] = [True] * 60; m[340:400] = [True] * 60
        self.assertEqual(len(F.tratti_da(m, T)), 2)

    def test_rallentamento_breve_non_spezza(self):   # 2 s sotto soglia dentro 30 s di moto non spezzano il tratto
        m = [False] * 600; m[100:130] = [True] * 30; m[112:114] = [False, False]
        self.assertEqual(F.tratti_da(m, T), [[94000, 135000]])


DIR = os.path.join(F.LOGS, "asmile-001")


@unittest.skipUnless(os.path.exists(os.path.join(DIR, "session_20261203_114254_left.h264")), "video non sul Mac")
class Vere(unittest.TestCase):
    def test_giro_vero_non_e_fermo(self):    # 03/12 11:42: 4 min davanti al muro, poi giro
        r = F.analizza("asmile-001", "session_20261203_114254", scrivi=False)
        self.assertIn(r["decisione"], ("mista", "buona")); self.assertGreater(r["secondi_buoni"], 180)

    @unittest.skipUnless(os.path.exists(os.path.join(DIR, "session_20261201_215258_fe73ac28_left.h264")), "video non piu' sul Mac: cancellato il 07/12 per decisione di Daniele (sessione di officina, bici ferma 108 min)")
    def test_garage_e_officina_e_fermo(self):   # 01/12 sera: 108 min in garage al buio, poi sul banco in officina
        r = F.analizza("asmile-001", "session_20261201_215258_fe73ac28", scrivi=False)
        self.assertEqual(r["decisione"], "ferma")


class Imu(unittest.TestCase):
    """04/12 Daniele: 'basta che vedi i video con imu che si muove davvero non con imu ferma' -> decide l'IMU."""
    @unittest.skipUnless(os.path.exists(os.path.join(DIR, "session_20261203_113146_left.h264")), "video non sul Mac")
    def test_imu_ferma_con_gente_davanti_e_ferma(self):   # officina 03/12 11:31: il video si muove (bici maneggiata), l'IMU no
        r = F.analizza("asmile-001", "session_20261203_113146", scrivi=False)
        self.assertEqual(r["decisione_video"], "mista"); self.assertEqual(r["decisione"], "ferma")
        self.assertTrue(r["fonte_moto"].startswith("imu"))

    @unittest.skipUnless(os.path.exists(os.path.join(DIR, "session_20261203_173452_left.h264")), "video non sul Mac")
    def test_imu_in_moto_e_buona(self):                    # giro 03/12 17:34
        r = F.analizza("asmile-001", "session_20261203_173452", scrivi=False)
        self.assertEqual(r["decisione"], "buona"); self.assertTrue(r["fonte_moto"].startswith("imu"))

    def test_da_confermare_non_si_cancella(self):          # video misto ma IMU ferma: i video restano anche con l'interruttore
        import json, tempfile
        with tempfile.TemporaryDirectory() as d:
            for c in ("left", "right"):
                open(os.path.join(d, f"session_x_{c}.h264"), "wb").write(b"0" * 10)
            hold, sw = os.path.join(d, "hold.json"), os.path.join(d, "elimina")
            json.dump({"session_x": {}}, open(hold, "w")); open(sw, "w").close()
            vecchi = F.DA_CONFERMARE, F.ELIMINA
            F.DA_CONFERMARE, F.ELIMINA = hold, sw
            try:
                F.sessione_ferma("asmile-001", "session_x", d, dict(decisione="ferma"))
                self.assertTrue(os.path.exists(os.path.join(d, "session_x_left.h264")))
                json.dump({}, open(hold, "w"))
                F.sessione_ferma("asmile-001", "session_x", d, dict(decisione="ferma"))
                self.assertFalse(os.path.exists(os.path.join(d, "session_x_left.h264")))
            finally:
                F.DA_CONFERMARE, F.ELIMINA = vecchi


if __name__ == "__main__":
    unittest.main(verbosity=1)
