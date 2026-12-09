"""Test locali (nessun hardware): i rifiuti di vesc_return_centro_001 e vesc_mcconf_limiti_001 con seriale finta.
07/12: anche la calib sterzo PER EPOCA (sterzo_calib.calib_bordo): verso dichiarato, finecorsa coerenti col verso, file del Pi uguale
all'ultima epoca, rapporto motore:piantone dichiarato; e il VERSO INVERTITO: 'a destra' = valori che SCENDONO."""
import json, os, sys, tempfile, unittest, struct
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vesc_return_centro_001 as rc
import vesc_mcconf_limiti_001 as mc
import safety_001 as sf
import sterzo_calib as SC
_WHEEL_REALE = rc._wheel

CAL = {"unit": "asmile-001", "encoder_bits": 14, "encoder_steps_per_rev": 16384, "encoder_center_raw": 8000, "deg_per_step": 0.02197,
       "encoder_dx_max_raw": 9500, "encoder_sx_max_raw": 6500, "encoder_pos_increases_to": "DX (destra)",
       "delta_sx_steps": -1500, "delta_dx_steps": 1500, "center_repeatability_deg": 0.3}
# verso INVERTITO come #001 dal 07/12: centro 2440, dx 344 (scende), sx 4520 (sale)
CAL_INV = {"unit": "asmile-001", "encoder_bits": 14, "encoder_steps_per_rev": 16384, "encoder_center_raw": 2440, "deg_per_step": 0.02197,
           "encoder_dx_max_raw": 344, "encoder_sx_max_raw": 4520, "encoder_pos_increases_to": "SX (sinistra)",
           "delta_dx_steps": -2096, "delta_sx_steps": 2080, "center_repeatability_deg": 0.44}
MOTORE = {"corrente_positiva_porta_a": "SX", "coppie_polari": 7}


def epoche_file(d, cal, rapporto=18.75, giri_el=136.875, motore=MOTORE, verso=None):
    """file epoche finto con UNA epoca uguale alla calib (come config/epoche_sterzo_001.json)."""
    e = {"nome": "prova", "dal": "2026-12-04T14:25:00", "al": None, "centro": cal["encoder_center_raw"],
         "sale_verso": verso or ("DX" if "DX" in cal["encoder_pos_increases_to"] else "SX"),
         "dx_max": cal["encoder_dx_max_raw"], "sx_max": cal["encoder_sx_max_raw"], "rapporto_motore_piantone": rapporto,
         "giri_elettrici_per_giro_piantone": giri_el, "dritto_vero_deg": None}
    p = os.path.join(d, "epoche_sterzo_001.json")
    json.dump({"unita": "asmile-001", "encoder_bits": 14, "encoder_steps_per_rev": 16384, "deg_per_step": 0.02197, "motore": motore,
               "epoche": [e]}, open(p, "w"))
    return p


class FakeSer:
    def __init__(self): self.w = []
    def write(self, b): self.w.append(b)
    def close(self): pass


class RC(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); rc.DATA_DIR = self.d
        self.cal = dict(CAL)
        self._wr()
        rc.EPOCHE = epoche_file(self.d, CAL)
        self.pt = [mock.patch.object(rc, "unit", lambda: "asmile-001"),
                   mock.patch.object(rc, "uart_libera", lambda u: (True, "")),
                   mock.patch.object(rc, "ferma_bici", lambda ref=None: True),
                   mock.patch.object(rc, "_wheel", lambda: ("5", True)),
                   mock.patch.object(rc.serial, "Serial", lambda *a, **k: FakeSer()),
                   mock.patch.object(rc, "send_duty", lambda s, d: s.write(("d", d))),
                   mock.patch.object(rc, "send_current", lambda s, d: s.write(("c", d))),
                   mock.patch.object(rc, "rd", lambda: 8600),
                   mock.patch.object(rc, "lcur_max", lambda s: 5.0),
                   mock.patch.object(rc, "vai_interattivo", lambda t: False)]
        for p in self.pt: p.start()
    def tearDown(self):
        for p in self.pt: p.stop()
        rc.EPOCHE = None
    def _wr(self): json.dump(self.cal, open(os.path.join(self.d, "steering_limits_asmile-001.json"), "w"))
    def refuse(self, argv=(), msg=""):
        with self.assertRaises(SystemExit) as c: rc.main(list(argv))
        self.assertIn(msg, str(c.exception.code))

    def test_tetti(self):
        self.refuse(["--imax", "6"], "--imax")
        self.refuse(["--duty", "0.04"], "--duty")
        self.refuse(["--step-ms", "150"], "--step-ms")
    def test_manca_calib(self):
        os.remove(os.path.join(self.d, "steering_limits_asmile-001.json")); self.refuse(msg="manca")
    def test_calib_invalide(self):
        for k, v, m in (("unit", "asmile2", "altra unita"), ("encoder_bits", 12, "14 bit"), ("center_repeatability_deg", 1.5, "> 1")):
            self.cal = dict(CAL); self.cal[k] = v; self._wr(); self.refuse(msg=m)
    def test_uart_occupata(self):
        with mock.patch.object(rc, "uart_libera", lambda u: (False, "servizio power_steering attivo")): self.refuse(msg="non libera")
    def test_bici_in_moto(self):
        with mock.patch.object(rc, "ferma_bici", lambda ref=None: False): self.refuse(msg="NON ferma")
    def test_fuori_range(self):
        with mock.patch.object(rc, "rd", lambda: 8000 + 1490): self.refuse(msg="fuori da")
    def test_lcur_alta(self):
        with mock.patch.object(rc, "lcur_max", lambda s: 15.0): self.refuse(msg="passo A")
    def test_vai_negato_nessun_comando(self):
        sers = []
        with mock.patch.object(rc.serial, "Serial", lambda *a, **k: sers.append(FakeSer()) or sers[-1]):
            rc.main([])
        # solo zeri (stop nel finally), mai duty != 0
        self.assertTrue(all(w[1] == 0 for w in sers[0].w))
    def test_movimento_piccolo(self):
        it = iter([8600, 8602, 8602])  # p, p1 dopo stadio 1
        with mock.patch.object(rc, "vai_interattivo", lambda t: True), mock.patch.object(rc, "rd", lambda: next(it)), \
             mock.patch.object(rc, "pulse", lambda *a, **k: None), mock.patch.object(rc.time, "sleep", lambda x: None):
            import io, contextlib
            b = io.StringIO()
            with contextlib.redirect_stdout(b): rc.main([])
            self.assertIn("< 5", b.getvalue())
    def test_corrente_alta_ferma(self):
        with mock.patch.object(rc, "vai_interattivo", lambda t: True), mock.patch.object(rc, "query_tach", lambda s: {"i_motor": 9.0}), \
             mock.patch.object(rc.time, "sleep", lambda x: None):
            import io, contextlib
            b = io.StringIO()
            with contextlib.redirect_stdout(b): rc.main([])
            self.assertIn("corrente", b.getvalue())
    def test_pulse_fuori_range(self):
        with mock.patch.object(rc, "query_tach", lambda s: {"i_motor": 1.0}), mock.patch.object(rc, "rd", lambda: 9480), mock.patch.object(rc.time, "sleep", lambda x: None):
            r = rc.pulse(FakeSer(), 0.02, 50, 5, 9400, 8000, 6500, 9500, 40)
            self.assertIn("fuori range", r)
    def test_ferma_bici_vecchio(self):
        p = os.path.join(self.d, "w"); open(p, "w").write("1"); os.utime(p, (1, 1))
        self.pt[2].stop()  # ferma_bici reale
        with mock.patch.object(rc, "WHEEL", p), mock.patch.object(rc, "_wheel", _WHEEL_REALE):
            self.assertFalse(rc.ferma_bici())
            self.assertFalse(rc.ferma_bici("1"))
            os.utime(p, None); self.assertTrue(rc.ferma_bici("1")); self.assertFalse(rc.ferma_bici("2"))
        self.pt[2].start()

    def test_calib_senza_verso_rifiuta(self):
        for v in ("", "boh", "DX e SX"):
            self.cal = dict(CAL, encoder_pos_increases_to=v); self._wr(); self.refuse(msg="verso")
    def test_calib_senza_finecorsa_rifiuta(self):
        for k in ("encoder_dx_max_raw", "encoder_sx_max_raw", "encoder_center_raw"):
            self.cal = dict(CAL); del self.cal[k]; self._wr(); self.refuse(msg=k)
    def test_verso_contrario_ai_finecorsa_rifiuta(self):
        self.cal = dict(CAL, encoder_pos_increases_to="SX (sinistra)"); self._wr(); self.refuse(msg="parte sbagliata")
    def test_pi_diverso_da_epoca_rifiuta(self):
        rc.EPOCHE = epoche_file(self.d, dict(CAL, encoder_center_raw=8100)); self.refuse(msg="ultima epoca")
        rc.EPOCHE = epoche_file(self.d, CAL, verso="SX"); self.refuse(msg="verso")
    def test_rapporto_non_dichiarato_rifiuta(self):
        rc.EPOCHE = epoche_file(self.d, CAL, rapporto=None); self.refuse(msg="rapporto")
        rc.EPOCHE = epoche_file(self.d, CAL, motore={}); self.refuse(msg="motore")
    def test_epoche_assenti_rifiuta(self):
        rc.EPOCHE = os.path.join(self.d, "non_esiste.json"); self.refuse(msg="epoche")
    def test_verso_invertito_duty_verso_il_centro(self):
        """encoder che sale verso SX: manubrio a DESTRA del centro = raw SOTTO il centro; per tornare al centro l'encoder deve SALIRE
        e il duty del micro-impulso deve avere il segno che fa salire l'encoder (segno_su = +1 con corrente positiva -> SX)."""
        self.cal = dict(CAL_INV); self._wr(); rc.EPOCHE = epoche_file(self.d, CAL_INV)
        duties = []
        it = iter([2000, 2000, 2000])                          # 440 passi a DESTRA del centro
        def pulse(ser, duty, *a, **k): duties.append(duty); return "fermo qui (test)"
        import io, contextlib
        b = io.StringIO()
        with mock.patch.object(rc, "vai_interattivo", lambda t: True), mock.patch.object(rc, "rd", lambda: next(it)), \
             mock.patch.object(rc, "pulse", pulse), mock.patch.object(rc.time, "sleep", lambda x: None), contextlib.redirect_stdout(b):
            rc.main([])
        self.assertIn("SALIRE", b.getvalue()); self.assertIn("verso SX", b.getvalue())   # sale = manubrio verso SX = verso il centro
        self.assertIn("+9.7 gradi", b.getvalue().replace("+9.67", "+9.7"))                 # 440 passi a destra = +9,67 gradi
        self.assertEqual(len(duties), 1); self.assertGreater(duties[0], 0)                  # +: corrente positiva porta a SX = encoder su
    def test_verso_invertito_motore_al_contrario_si_ferma(self):
        """se allo stadio 1 l'encoder va dalla parte opposta a quella attesa dall'epoca: stop (niente inversione automatica)."""
        self.cal = dict(CAL_INV); self._wr(); rc.EPOCHE = epoche_file(self.d, CAL_INV)
        it = iter([2000, 1950])
        import io, contextlib
        b = io.StringIO()
        with mock.patch.object(rc, "vai_interattivo", lambda t: True), mock.patch.object(rc, "rd", lambda: next(it)), \
             mock.patch.object(rc, "pulse", lambda *a, **k: None), mock.patch.object(rc.time, "sleep", lambda x: None), contextlib.redirect_stdout(b):
            rc.main([])
        self.assertIn("OPPOSTO", b.getvalue())


class Epoche(unittest.TestCase):
    """sterzo_calib: dati vecchi col verso vecchio, dati nuovi col verso nuovo; 'a destra' = + sempre."""
    def test_epoche_del_repo(self):
        v, n, z = SC.calib("2026-11-25T10:00"), SC.calib("2026-12-07T12:30"), SC.calib("2026-11-09T09:46")
        self.assertEqual((v["encoder_center_raw"], SC.verso(v)), (4112, 1))
        self.assertEqual((n["encoder_center_raw"], SC.verso(n)), (2440, -1))
        self.assertEqual((z["encoder_center_raw"], SC.verso(z)), (6606, 1))
        self.assertGreater(SC.gradi(6168, v), 45); self.assertLess(SC.gradi(2028, v), -45)       # 13/11: dx sale
        self.assertGreater(SC.gradi(344, n), 45); self.assertLess(SC.gradi(4520, n), -45)        # 07/12: dx SCENDE
        self.assertAlmostEqual(SC.gradi(2440 - 100, n), 100 * 0.02197)
        # 09/12: l'ultima epoca e' quella dell'encoder sulla 1:5, preparata ma non iniziata: le date dopo il 07/12 restano al 07/12
        self.assertEqual(SC.calib("2026-12-31T10:00")["epoca"], n["epoca"])
    def test_rapporto_per_epoca(self):
        self.assertEqual(SC.epoca("2026-11-25")["rapporto_motore_piantone"], 5.0)
        self.assertEqual(SC.epoca("2026-12-07T13:00")["rapporto_motore_piantone"], 18.75)
    def test_data_finta_rifiutata(self):
        with self.assertRaises(SC.CalibSterzoErrore): SC.calib("2026-10-30T18:00:24")
    def test_epoca_senza_centro(self):
        with self.assertRaises(SC.CalibSterzoErrore): SC.calib("2026-11-12")
        self.assertEqual(SC.calib("2026-11-12", raw_sessione=[5000, 5002, 5004])["encoder_center_raw"], 5002)
    def test_segno_motore_e_lati(self):
        d = tempfile.mkdtemp()
        n = SC.calib_bordo(path=self._scrivi(d, CAL_INV), epoche_path=epoche_file(d, CAL_INV))
        v = SC.calib_bordo(path=self._scrivi(d, CAL, "v"), epoche_path=epoche_file(d, CAL, rapporto=5.0, giri_el=36.5))
        self.assertEqual(SC.segno_su(v), -1); self.assertEqual(SC.segno_su(n), +1)        # 09/11-04/12: -1 (come --sign -1); dal 07/12 +1
        self.assertEqual(SC.lato_raw("dx", n), -1); self.assertEqual(SC.lato_raw("dx", v), +1)   # destra = raw che SCENDONO col verso invertito
        L = SC.limiti_raw(n, 60); self.assertEqual((L["dx"], L["sx"], L["lo"], L["hi"]), (404, 4460, 404, 4460))
        self.assertEqual(SC.nome_lato(-10, n), "DX"); self.assertEqual(SC.nome_lato(-10, v), "SX")
        self.assertAlmostEqual(SC.erpm_per_deg_s(v) * 3.75, SC.erpm_per_deg_s(n))
        self.assertAlmostEqual(SC.passi_per_giro_elettrico(v) / 3.75, SC.passi_per_giro_elettrico(n))
    def test_pi_file_vero_coincide_con_ultima_epoca(self):
        """la copia nel repo del file del Pi (fleet/001/data) deve passare calib_bordo con le epoche del repo."""
        p = os.path.join(SC.ROOT, "fleet", "001", "data", "steering_limits_asmile-001.json")
        ultima = SC.epoca(None)
        if ultima["centro"] is None:     # 09/12: epoca "encoder su 1:5" preparata, da segnare con Daniele -> il Pi rifiuta
            with self.assertRaises(SC.CalibSterzoErrore): SC.calib_bordo(path=p, max_ripetibilita_deg=1.0)
            with open(SC.file_epoche()) as fh: e = json.load(fh)
            e["epoche"] = e["epoche"][:-1]
            ep = os.path.join(tempfile.mkdtemp(), "ep.json"); json.dump(e, open(ep, "w"))
            c = SC.calib_bordo(path=p, max_ripetibilita_deg=1.0, epoche_path=ep)
        else:
            c = SC.calib_bordo(path=p, max_ripetibilita_deg=1.0)
        self.assertEqual((c["encoder_center_raw"], SC.verso(c), c["rapporto_motore_piantone"]), (2440, -1, 18.75))
    def _scrivi(self, d, cal, suf=""):
        p = os.path.join(d, f"sl{suf}.json"); json.dump(cal, open(p, "w")); return p


class Fluido(unittest.TestCase):
    """sterzo_fluido_001.limiti / segno: niente numeri del 09/11, tutto dalla calib; verso invertito -> 'dx' e' il lato BASSO."""
    def test_limiti_e_lati_verso_invertito(self):
        import sterzo_fluido_001 as F
        d = tempfile.mkdtemp(); p = os.path.join(d, "sl.json"); json.dump(CAL_INV, open(p, "w"))
        cal = SC.calib_bordo(path=p, epoche_path=epoche_file(d, CAL_INV))
        c, lo, hi, hlo, hhi = F.limiti(cal)
        self.assertEqual((c, lo, hi, hlo, hhi), (2440, 344 + 200, 4520 - 200, 404, 4460))
        self.assertEqual(F.target_lato("dx", cal, lo, hi), lo); self.assertEqual(F.target_lato("sx", cal, lo, hi), hi)
    def test_sign_contrario_rifiutato(self):
        import sterzo_fluido_001 as F
        d = tempfile.mkdtemp(); p = os.path.join(d, "sl.json"); json.dump(CAL_INV, open(p, "w"))
        with mock.patch.object(F, "CAL", p), mock.patch.object(F, "EPOCHE", epoche_file(d, CAL_INV)):
            with self.assertRaises(SystemExit) as c: F.main(["vai", "--sign", "-1", "--dry-run"])
            self.assertIn("--sign", str(c.exception.code))
    def test_calib_incompleta_rifiutata(self):
        import sterzo_fluido_001 as F
        d = tempfile.mkdtemp(); p = os.path.join(d, "sl.json"); json.dump(dict(CAL_INV, encoder_pos_increases_to=""), open(p, "w"))
        with mock.patch.object(F, "CAL", p), mock.patch.object(F, "EPOCHE", epoche_file(d, CAL_INV)):
            with self.assertRaises(SystemExit) as c: F.main(["vai", "--dry-run"])
            self.assertIn("verso", str(c.exception.code))
    def test_vel_001_verso_invertito(self):
        import sterzo_vel_001 as V
        d = tempfile.mkdtemp(); p = os.path.join(d, "sl.json"); json.dump(CAL_INV, open(p, "w"))
        import io, contextlib
        b = io.StringIO()
        with mock.patch.object(V, "CAL", p), mock.patch.object(V, "EPOCHE", epoche_file(d, CAL_INV)), \
             mock.patch.object(V, "uart_libera", lambda u: (True, "")), mock.patch.object(V, "wheel", lambda: ("5", True)), \
             mock.patch.object(V, "rd", lambda: 2000), mock.patch.object(V.time, "sleep", lambda x: None), contextlib.redirect_stdout(b):
            V.main(["--dry-run"])
        self.assertIn("SALIRE (manubrio verso SX)", b.getvalue())
        with mock.patch.object(V, "CAL", p), mock.patch.object(V, "EPOCHE", epoche_file(d, CAL_INV)):
            with self.assertRaises(SystemExit) as c: V.main(["--sign", "-1", "--dry-run"])
            self.assertIn("--sign", str(c.exception.code))
    def test_tach_map_segno_per_epoca(self):
        from tach_encoder_map import TachMap
        d = tempfile.mkdtemp(); p = os.path.join(d, "sl.json"); json.dump(CAL_INV, open(p, "w"))
        cal = SC.calib_bordo(path=p, epoche_path=epoche_file(d, CAL_INV))
        m = TachMap(path=os.devnull, cal=cal)
        self.assertGreater(m.k_nom, 0)                                    # dal 07/12: tach che sale = encoder che SALE
        self.assertAlmostEqual(m.k_nom, 16384 / (136.875 * 6))


class SF(unittest.TestCase):
    def test_no_tty(self):
        with mock.patch.object(sys, "stdin", mock.Mock(isatty=lambda: False)):
            with self.assertRaises(SystemExit): sf.vai_interattivo("x")
    def test_uart_fuser(self):
        r = mock.Mock(stdout="123 456", returncode=0)
        with mock.patch.object(sf, "_run", lambda c: r): self.assertFalse(sf.uart_libera("/dev/x")[0])
    def test_servizio_attivo(self):
        def run(c):
            return mock.Mock(stdout="" if c[0] in ("fuser", "pgrep") else "active")
        with mock.patch.object(sf, "_run", run): self.assertIn("servizio", sf.uart_libera("/dev/x")[1])
    def test_pgrep(self):
        def run(c):
            return mock.Mock(stdout="999" if c[0] == "pgrep" else ("inactive" if c[0] == "systemctl" else ""))
        with mock.patch.object(sf, "_run", run): self.assertIn("power_steering", sf.uart_libera("/dev/x")[1])
    def test_tutto_libero(self):
        def run(c): return mock.Mock(stdout="inactive" if c[0] == "systemctl" else "")
        with mock.patch.object(sf, "_run", run): self.assertTrue(sf.uart_libera("/dev/x")[0])


def blob(vals):
    b = bytearray(b"\x00\x01\x02\x03" + b"\x00" * 4)
    for v in vals: b += mc.enc(v)
    return b + b"\x00" * (400 - len(b))      # 07/12: la mcconf letta ora stampa anche lo speed PID (offset fino a 354): blob lungo come quello vero


class MC(unittest.TestCase):
    def test_plausibile_segni(self):
        self.assertTrue(mc.plausibile(blob([20, -20, 10, -5, 30])))
        self.assertFalse(mc.plausibile(blob([-20, -20, 10, -5, 30])))   # max negativo
        self.assertFalse(mc.plausibile(blob([20, 20, 10, -5, 30])))     # min positivo
        self.assertFalse(mc.plausibile(blob([20, 0, 10, -5, 30])))      # zero
        self.assertFalse(mc.plausibile(blob([20, -20, 0, -5, 30])))
    def _run_scrivi(self, extra, uart=(True, ""), vai=True, validato=True):
        b = blob([20, -20, 10, -5, 30])
        with mock.patch.object(mc.serial, "Serial", lambda *a, **k: FakeSer()), mock.patch.object(mc, "fw", lambda s: (5, 2)), \
             mock.patch.object(mc, "get", lambda s: b), mock.patch.object(mc, "uart_libera", lambda p: uart), \
             mock.patch.object(mc, "vai_interattivo", lambda t: vai), mock.patch.object(mc.os.path, "exists", lambda p: validato), \
             mock.patch.object(mc, "pack", lambda x: x), mock.patch.object(mc.time, "sleep", lambda x: None), \
             mock.patch.object(mc.os, "makedirs", lambda *a, **k: None), mock.patch("builtins.open", mock.mock_open()), \
             mock.patch.object(sys, "argv", ["x", "scrivi"] + extra):
            mc.main()
    def test_alza_rifiutato(self):
        with self.assertRaises(SystemExit) as c: self._run_scrivi(["--apply", "--l-current-max", "25"])
        self.assertIn("ALZEREBBE", str(c.exception.code))
    def test_segno_sbagliato(self):
        with self.assertRaises(SystemExit) as c: self._run_scrivi(["--apply", "--l-current-min", "8"])
        self.assertIn("plausibili", str(c.exception.code))
    def test_zero(self):
        with self.assertRaises(SystemExit) as c: self._run_scrivi(["--apply", "--l-current-max", "0"])
        self.assertIn("plausibili", str(c.exception.code))
    def test_uart_occupata(self):
        with self.assertRaises(SystemExit) as c: self._run_scrivi(["--apply"], uart=(False, "pid 1"))
        self.assertIn("non libera", str(c.exception.code))
    def test_vai_negato(self):
        with self.assertRaises(SystemExit) as c: self._run_scrivi(["--apply"], vai=False)
        self.assertIn("annullato", str(c.exception.code))
    def test_dry_run_non_scrive(self):
        self._run_scrivi([])
    def test_vai_flag_non_esiste(self):
        with self.assertRaises(SystemExit): self._run_scrivi(["--apply", "--vai"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
