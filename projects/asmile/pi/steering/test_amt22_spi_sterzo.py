#!/usr/bin/env python3
"""Test sul Mac (nessun hardware) del montaggio 08/12: daemon AMT22 in SPI diretto, set-zero, ultima posizione, micro-impulso,
sterzo_fluido in gradi di manubrio. Bus SPI finto (al posto di spidev/ioctl) e VESC finta (seriale che registra i comandi).
Uso: python3 pi/steering/test_amt22_spi_sterzo.py
"""
import ctypes, io, json, os, struct, sys, tempfile, time, unittest
from contextlib import redirect_stdout
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import amt22_spi_sterzo as A
import amt22_set_zero_sterzo as Z
import sterzo_posizione as SP
import sterzo_calib as SC
from test_sterzo_calib_epoche import epoca_nuova_completa, file_pi


class EncoderFinto:
    """AMT22 finto sul bus: posizione, letture sbagliate a comando, set-zero che salva lo zero e si resetta."""
    def __init__(self, pos=8000, err_ogni=0):
        self.pos = pos; self.zero = 0; self.err_ogni = err_ogni; self.n = 0; self.messaggi = []; self.muto = False

    def messaggio(self, segmenti):
        self.messaggi.append(segmenti); self.n += 1
        tx = b"".join(t for t, _ in segmenti)
        letta = (self.pos - self.zero) % A.CPR
        w = A.con_checkbit(letta)
        if self.muto or (self.err_ogni and self.n % self.err_ogni == 0):
            w ^= 1 << 3                                              # un bit sbagliato: checkbit non torna
        if tx == bytes(A.CMD_ZERO):
            self.zero = self.pos
        return bytes([w >> 8, w & 0xFF])


class Protocollo(unittest.TestCase):
    def test_esempio_datasheet(self):
        self.assertEqual(A.decodifica(0x61, 0xAB), (8619, True))

    def test_filo_staccato(self):
        self.assertFalse(A.decodifica(0x00, 0x00)[1]); self.assertFalse(A.decodifica(0xFF, 0xFF)[1])

    def test_tutte_le_posizioni(self):
        for p in range(A.CPR):
            w = A.con_checkbit(p)
            self.assertEqual(A.decodifica(w >> 8, w & 0xFF), (p, True))
            for b in range(14):                                     # ogni bit di dato sbagliato da solo viene scartato
                x = w ^ (1 << b)
                self.assertFalse(A.decodifica(x >> 8, x & 0xFF)[1])

    def test_messaggio_tempi(self):
        e = EncoderFinto(); enc = A.Amt22(e)
        self.assertEqual(enc.leggi(), (8000, True))
        seg = e.messaggi[-1]
        self.assertEqual([(len(t), d) for t, d in seg], [(0, 3), (1, 3), (1, 3)])      # TCLK, TB, TR >= 2,5/2,5/3 us
        self.assertEqual(b"".join(t for t, _ in seg), b"\x00\x00")
        enc.set_zero(); self.assertEqual(b"".join(t for t, _ in e.messaggi[-1]), b"\x00\x70")
        self.assertEqual(enc.leggi()[0], 0)

    def test_ioctl_linux(self):
        """BusLinux: Mode 0, 8 bit, velocita', e il messaggio a 3 trasferimenti impacchettato come struct spi_ioc_transfer."""
        chiamate = []

        def ioctl(fd, req, arg):
            chiamate.append((req, arg if isinstance(arg, bytes) else arg.raw))
            if req == A.SPI_IOC_MESSAGE(3):
                for i in range(3):
                    tx, rx, n, hz, dly, bpw, *_ = A._XFER.unpack_from(arg.raw, i * 32)
                    if n:
                        ctypes.memmove(rx, bytes([0x61 if i == 1 else 0xAB]), 1)
            return 0
        fake = mock.MagicMock(); fake.ioctl = ioctl
        with mock.patch.dict(sys.modules, {"fcntl": fake}), mock.patch.object(A.os, "open", lambda *a: 99):
            bus = A.BusLinux("/dev/spidev1.0", 500000)
            self.assertEqual(A.Amt22(bus).leggi(), (8619, True))
        self.assertEqual(A._XFER.size, 32)
        self.assertEqual(chiamate[0], (0x40016B01, struct.pack("=B", 0)))         # SPI_IOC_WR_MODE, mode 0
        self.assertEqual(chiamate[1], (0x40016B03, struct.pack("=B", 8)))
        self.assertEqual(chiamate[2], (0x40046B04, struct.pack("=I", 500000)))
        req, raw = chiamate[3]
        self.assertEqual(req, 0x40606B00)                                        # SPI_IOC_MESSAGE(3): 3 x 32 byte
        d = [A._XFER.unpack_from(raw, i * 32) for i in range(3)]
        self.assertEqual([(x[2], x[3], x[4], x[6]) for x in d], [(0, 500000, 3, 0), (1, 500000, 3, 0), (1, 500000, 3, 0)])

    def test_filtro(self):
        f = A.Filtro(); f.ultimo = 1000
        self.assertIsNone(f.passa(1001, False)); self.assertEqual(f.n_err, 1)
        self.assertEqual(f.passa(1003, True), 1003)
        self.assertIsNone(f.passa(9000, True))                                   # salto impossibile: aspetta conferma
        self.assertEqual(f.passa(9002, True), 9002)                              # confermato dalla lettura dopo
        self.assertIsNone(f.passa(200, True)); self.assertEqual(f.passa(9004, True), 9004)   # picco isolato: scartato


class Daemon(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.f = {k: os.path.join(self.d, k) for k in ("steer", "steer_t", "compat", "stato")}

    def corri(self, enc, durata=0.4, cal=None, salvato=None):
        if salvato is not None:
            SP.salva(salvato, cal, data_dir=self.d)
        pc = mock.patch.object(SC, "calib_bordo", (lambda *a, **k: cal) if cal else mock.Mock(side_effect=SC.CalibSterzoErrore("no")))
        with pc, redirect_stdout(io.StringIO()):
            return A.daemon(A.Amt22(enc), hz=1000, durata=durata, data_dir=self.d, reg=lambda *a, **k: None, stato=self.f["stato"],
                            file_steer=self.f["steer"], file_t=self.f["steer_t"], file_compat=self.f["compat"])

    def test_file_e_frequenza(self):
        e = EncoderFinto(pos=8000, err_ogni=10)
        fil = self.corri(e, durata=0.5)
        self.assertEqual(open(self.f["steer"]).read(), "8000")                   # stesso formato di oggi: intero
        x = open(self.f["steer_t"]).read().split()
        self.assertEqual(int(x[0]), 8000); self.assertEqual(int(x[5]), os.getpid())
        self.assertGreater(int(x[3]), 300)                                       # >= ~1 kHz anche sul Mac (meno il 10% scartato)
        self.assertGreater(fil.n_err, 20)                                        # checkbit sbagliati contati e scartati
        self.assertEqual(open(self.f["compat"]).read(), "8000")
        self.assertEqual(SP.carica(data_dir=self.d)["raw"], 8000)                # ultima posizione salvata alla fine

    def test_muto_file_vecchi(self):
        e = EncoderFinto(pos=8000); e.muto = True
        self.corri(e, durata=0.2)
        self.assertFalse(os.path.exists(self.f["steer"]))                        # nessuna lettura valida: nessun file fresco

    def test_controllo_avvio(self):
        p, ep = epoca_nuova_completa(self.d)
        cal = SC.calib_bordo(path=file_pi(self.d, ep), epoche_path=p)
        self.corri(EncoderFinto(pos=8010), durata=0.05, cal=cal, salvato=8000)
        st = json.load(open(self.f["stato"])); self.assertTrue(st["ok"], st)
        self.corri(EncoderFinto(pos=8000 + 1500), durata=0.05, cal=cal, salvato=8000)     # 1500 passi = 14,6 gradi di manubrio
        st = json.load(open(self.f["stato"])); self.assertFalse(st["ok"]); self.assertIn("gradi di manubrio", st["perche"])
        os.remove(SP.file_pos(data_dir=self.d))
        self.corri(EncoderFinto(pos=8000), durata=0.05, cal=cal)
        self.assertFalse(json.load(open(self.f["stato"]))["ok"])                # niente posizione salvata: conferma a mano
        self.corri(EncoderFinto(pos=8000), durata=0.05, cal=None, salvato=8000)
        self.assertIn("calib", json.load(open(self.f["stato"]))["perche"])      # epoca incompleta: legge ma non da' via libera

    def test_salva_durante(self):
        p, ep = epoca_nuova_completa(self.d)
        cal = SC.calib_bordo(path=file_pi(self.d, ep), epoche_path=p)
        self.assertEqual(SC.passi_da_gradi_manubrio(SP.SALVA_OGNI_GRADI, cal), 102)


class ViaLibera(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.st = os.path.join(self.d, "stato.json"); self.et = os.path.join(self.d, "et")
        p, ep = epoca_nuova_completa(self.d)
        self.cal = SC.calib_bordo(path=file_pi(self.d, ep), epoche_path=p)

    def scrivi_enc(self, eta=0.0, pid=None):
        open(self.et, "w").write("%d %.6f 0 1 0 %d" % (8000, time.monotonic() - eta, pid or os.getpid()))

    def test_casi(self):
        self.assertFalse(SP.via_libera(self.cal, self.st, self.et)[0])                       # nessuno stato
        SP.scrivi_stato(False, "diversa", path=self.st); self.scrivi_enc()
        self.assertFalse(SP.via_libera(self.cal, self.st, self.et)[0])
        SP.scrivi_stato(True, "ok", path=self.st)
        self.assertTrue(SP.via_libera(self.cal, self.st, self.et)[0])
        self.scrivi_enc(eta=0.5); self.assertFalse(SP.via_libera(self.cal, self.st, self.et)[0])   # lettura vecchia
        self.scrivi_enc(pid=1); self.assertFalse(SP.via_libera(self.cal, self.st, self.et)[0])     # daemon ripartito
        self.scrivi_enc(); d = json.load(open(self.st)); d["boot_id"] = "altro"; json.dump(d, open(self.st, "w"))
        self.assertFalse(SP.via_libera(self.cal, self.st, self.et)[0])                       # altro avvio del Pi

    def test_epoca_diversa(self):
        ok, why = SP.controlla_avvio(8000, self.cal, {"raw": 8000, "epoca": "dal 07/12"})
        self.assertFalse(ok); self.assertIn("epoca", why)


class SetZero(unittest.TestCase):
    def kw(self, **k):
        d = dict(chiedi=lambda t: "ZERO", tty=True, ruota_fn=lambda: (5, True), dormi=lambda s: None, daemon_attivo=False,
                 reg_dir=tempfile.mkdtemp())
        d.update(k); return d

    def test_ok(self):
        e = EncoderFinto(pos=3000)
        with redirect_stdout(io.StringIO()):
            ok, msg = Z.set_zero(A.Amt22(e), **self.kw())
        self.assertTrue(ok, msg); self.assertEqual(A.Amt22(e).leggi()[0], 0); self.assertIn("4 denti", msg)

    def test_rifiuti(self):
        e = EncoderFinto(pos=3000)
        with redirect_stdout(io.StringIO()):
            self.assertFalse(Z.set_zero(A.Amt22(e), **self.kw(tty=False))[0])
            self.assertFalse(Z.set_zero(A.Amt22(e), **self.kw(daemon_attivo=True))[0])
            self.assertFalse(Z.set_zero(A.Amt22(e), **self.kw(ruota_fn=lambda: (None, False)))[0])
            r = iter([(5, True), (900, True)])
            self.assertFalse(Z.set_zero(A.Amt22(e), **self.kw(ruota_fn=lambda: next(r)))[0])        # bici che si muove
            self.assertFalse(Z.set_zero(A.Amt22(e), **self.kw(chiedi=lambda t: "zero"))[0])        # conferma sbagliata
        self.assertEqual(e.zero, 0)                                               # mai mandato il comando

    def test_sterzo_in_movimento(self):
        class Mobile(EncoderFinto):
            def messaggio(self, s):
                self.pos += 3; return super().messaggio(s)
        with redirect_stdout(io.StringIO()):
            ok, msg = Z.set_zero(A.Amt22(Mobile(pos=3000)), **self.kw())
        self.assertFalse(ok); self.assertIn("movimento", msg)


class SerFinta:
    def __init__(self): self.w = []
    def write(self, b): self.w.append(b)
    def close(self): pass


class Impulso(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.p, ep = epoca_nuova_completa(self.d)
        self.cal = SC.calib_bordo(path=file_pi(self.d, ep), epoche_path=self.p)

    def corri(self, pos0, risposta, argv=("--i", "3")):
        import impulso_verso_001 as IV
        st = {"pos": pos0}; correnti = []

        def send_current(ser, a):
            correnti.append(a)
            if a: st["pos"] += risposta(a)
        with mock.patch.object(IV.SC, "calib_bordo", lambda *a, **k: self.cal), \
             mock.patch.object(SP, "via_libera", lambda cal: (True, "")), \
             mock.patch.object(IV, "rd", lambda: st["pos"]), mock.patch.object(IV, "ruota", lambda: (5, True)), \
             redirect_stdout(io.StringIO()) as out:
            r = IV.main(list(argv), ser=SerFinta(), send_current=send_current, vai=lambda t: True,
                        uart_libera=lambda u: (True, ""), dormi=lambda s: None)
        return r, correnti, out.getvalue()

    def test_verso_che_torna(self):
        # epoca: sale verso SX, corrente positiva -> SX = encoder SALE. Manubrio a destra (raw sotto il centro) -> verso SX = +I
        r, corr, out = self.corri(8000 - 1000, lambda a: 20 if a > 0 else -20)
        self.assertEqual(r, ("SX", True), out); self.assertGreater(corr[0], 0); self.assertEqual(corr[-1], 0)
        self.assertLessEqual(max(abs(c) for c in corr), 3.0)

    def test_verso_che_non_torna(self):
        r, corr, out = self.corri(8000 - 1000, lambda a: -20 if a > 0 else 20)
        self.assertEqual(r, ("DX", False)); self.assertIn("NON TORNA", out)

    def test_fermo_e_tetti(self):
        r, corr, out = self.corri(8000 - 1000, lambda a: 0)
        self.assertIsNone(r); self.assertIn("non si e' mosso", out)
        with self.assertRaises(SystemExit): self.corri(8000, lambda a: 0, argv=("--i", "7"))
        with self.assertRaises(SystemExit): self.corri(8000 + 5120 - 100, lambda a: 0)          # vicino al finecorsa


class SterzoFluido(unittest.TestCase):
    """solo gradi di manubrio e soglie allo stesso angolo; guadagni/tetti invariati; --scala obbligatorio sulla 1:5."""
    def setUp(self):
        import sterzo_fluido_001 as sf
        self.sf = sf; self.d = tempfile.mkdtemp()

    def corri(self, epoche, cal_path, argv, pos):
        sf = self.sf
        with mock.patch.object(sf, "EPOCHE", epoche), mock.patch.object(sf, "CAL", cal_path), \
             mock.patch.object(sf, "uart_libera", lambda u: (True, "")), mock.patch.object(sf, "wheel", lambda: ("5", True)), \
             mock.patch.object(sf, "rd_enc", lambda: (pos, time.time())), mock.patch.object(sf.time, "sleep", lambda s: None), \
             mock.patch.object(SP, "via_libera", lambda cal: (True, "")), redirect_stdout(io.StringIO()) as out:
            sf.main(argv)
            self.lim = sf.limiti(sf.calib())
        return out.getvalue()

    def test_nuova_senza_scala_rifiuta(self):
        p, ep = epoca_nuova_completa(self.d)
        with self.assertRaises(SystemExit) as cm:
            self.corri(p, file_pi(self.d, ep), ["vai", "--target", "7000", "--dry-run"], 8000)
        self.assertIn("--scala", str(cm.exception))

    def test_nuova_gradi_di_manubrio(self):
        p, ep = epoca_nuova_completa(self.d)
        out = self.corri(p, file_pi(self.d, ep), ["vai", "--target", "7000", "--scala", "1", "--dry-run"], 8000)
        self.assertEqual(self.sf.DEG, 360.0 / 16384 / 2.25); self.assertEqual(self.sf.RER, 2.25)
        self.assertIn(f"errore={-1000 * 360.0 / 16384 / 2.25:+.1f} deg", out)                         # 1000 count = 9,8 gradi di manubrio
        self.assertIn("kp 3.00 A/deg", out)                                                      # guadagni NON toccati con --scala 1
        c, lo, hi, hlo, hhi = self.lim
        self.assertEqual((lo, hi), (8000 - 5120 + 450, 8000 + 5120 - 450))                      # 200 count x 2,25 = stesso angolo
        self.assertEqual((hlo, hhi), (8000 - 5120 + 135, 8000 + 5120 - 135))                    # 60 x 2,25
        self.assertEqual(self.sf.cnt(46), 104)

    def test_vecchia_come_prima(self):
        """epoca 07/12 (piantone): stessi numeri di prima (DEG 360/16384, margini 200/60, scala 5/18,75)."""
        e = json.load(open(SC.file_epoche())); e["epoche"] = e["epoche"][:-1]
        p = os.path.join(self.d, "ep.json"); json.dump(e, open(p, "w"))
        lim = os.path.join(SC.ROOT, "fleet", "001", "data", "steering_limits_asmile-001.json")
        out = self.corri(p, lim, ["vai", "--target", "3000", "--dry-run"], 2440)
        self.assertEqual(self.sf.DEG, 360.0 / 16384); self.assertEqual(self.sf.RER, 1.0)
        self.assertIn("scala guadagni 0.267", out)
        c, lo, hi, hlo, hhi = self.lim
        self.assertEqual((lo, hi, hlo, hhi), (344 + 200, 4520 - 200, 344 + 60, 4520 - 60))
        self.assertEqual(self.sf.cnt(46), 46)


if __name__ == "__main__":
    unittest.main(verbosity=1)
