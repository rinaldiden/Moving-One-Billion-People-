"""riserva del master (ridondanza 2) con hub, avoid, servo e lock finti."""
import json, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from avoid_collision import riserva
from speed_limiter_v3.controllo import carica_soglie

CFG = carica_soglie(); CAV = CFG["avoid_collision"]; K = CFG["encoder"]["m_per_count"]


class Mondo:
    def __init__(self, v0=3.0):
        self.t, self.v, self.cum, self.ang = 100.0, v0, 0.0, 0.0
    def ora(self): return self.t
    def dormi(self, dt):
        self.v = max(0.0, self.v - max(0.0, self.ang - 4.0) * 0.06 * dt); self.cum += self.v * dt / K; self.t += dt


def prova(msg_fn, v0=3.0, file_ok=None, togli_a=None):
    M = Mondo(v0); log = []
    class Servo:
        def pwm(s, a): M.ang = a; log.append(a)
    class Lock:
        def close(s): pass
    def leggi(p):
        if togli_a is not None and M.t >= togli_a and file_ok and os.path.exists(file_ok):
            os.remove(file_ok)
        if p == riserva.HUB: return dict(t_ms=int(M.t * 1000), enc_wheel_cum=M.cum)
        return msg_fn(M.t)
    riserva._leggi = leggi
    fatto = riserva.frena_di_riserva(CAV, K, Servo, None, lambda s, tieni, da=None: log.append(0.0), lambda x: 0.0,
                                     lambda a: None, lambda: Lock(), ora=M.ora, dormi=M.dormi,
                                     file_ok=file_ok)
    return fatto, M, log


def test_riserva_frena_fino_allo_stop_su_emergenza_e_rilascia():
    fatto, M, log = prova(lambda t: dict(t_mono=t, comanda=True, livello="emergenza", v_obiettivo=0.0, a_voluta=1.5))
    assert fatto and M.v < 0.5 and max(log) <= riserva.RISERVA_TETTO_DEG and log[-1] == 0.0


def test_riserva_si_ferma_se_avoid_dice_libero():
    fatto, M, log = prova(lambda t: dict(t_mono=t, comanda=True, livello=None))
    assert not fatto and log[-1] == 0.0


def test_serve_riserva_solo_se_comanda_e_giovane():
    riserva._leggi = lambda p: dict(t_mono=10.0, comanda=False, livello="emergenza")
    assert not riserva.serve_riserva(CAV, ora=lambda: 10.1)
    riserva._leggi = lambda p: dict(t_mono=10.0, comanda=True, livello="emergenza")
    assert riserva.serve_riserva(CAV, ora=lambda: 10.1, file_ok=None) and not riserva.serve_riserva(CAV, ora=lambda: 12.0, file_ok=None)


def test_riserva_solo_con_interruttore_comanda_ok(tmp_path):
    """10/12: senza /data/asmile_comanda_ok la riserva del master non frena per Asmile, anche con comanda=true."""
    riserva._leggi = lambda p: dict(t_mono=10.0, comanda=True, livello="emergenza")
    ok = tmp_path / "asmile_comanda_ok"
    assert not riserva.serve_riserva(CAV, ora=lambda: 10.1, file_ok=str(ok))
    ok.write_text("prova")
    assert riserva.serve_riserva(CAV, ora=lambda: 10.1, file_ok=str(ok))


def test_riserva_rilegge_l_interruttore_durante_la_frenata(tmp_path):
    """asmile-sicurezza 10/12: /data/asmile_comanda_ok tolto a meta' riserva -> si rilascia subito."""
    ok = tmp_path / "asmile_comanda_ok"; ok.write_text("prova")
    em = lambda t: dict(t_mono=t, comanda=True, livello="emergenza", v_obiettivo=0.0, a_voluta=1.5)
    fatto, M, log = prova(em, v0=4.0, file_ok=str(ok), togli_a=100.5)
    assert fatto and log[-1] == 0.0 and M.t < 100.5 + 0.1 and M.v > 0.5      # uscita appena tolto, bici non ancora ferma
