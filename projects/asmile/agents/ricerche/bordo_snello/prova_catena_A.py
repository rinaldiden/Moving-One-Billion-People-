#!/usr/bin/env python3
"""prova_catena_A.py — asmile-bordo-snello 14/12 (v1.2.5, cambio A): rigioca il giro registrato di oggi con l'albero
pi/autonomous/proposte/asmile_v1_2_3 in modo COMANDA (solo sul Mac: COMANDA_OK finto, uscita catturata in memoria, niente Pi)
e scrive per ogni passo: decisione v1.2 (azione, regola, lato e metri di sterzo), richiesta al limiter (livello, v_obiettivo,
a_voluta, precarica, regola), e ms da inizio guida.passo alla scrittura al limiter. Uso: prova_catena_A.py <out.jsonl> [da] [max]"""
import json, os, sys, tempfile, time
ASM = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
AUT = os.path.join(ASM, "pi", "autonomous", "proposte", "asmile_v1_2_3", "pi", "autonomous")
sys.path.insert(0, AUT); os.chdir(AUT)
out_p = sys.argv[1]; da = sys.argv[2] if len(sys.argv) > 2 else "0"; mx = sys.argv[3] if len(sys.argv) > 3 else "100000"
import asmile.__main__ as AM
from asmile import guida as G
ok = tempfile.NamedTemporaryFile(delete=False); AM.COMANDA_OK = ok.name; AM.LIMITER_OMBRA = "/nonexistent/limiter_ombra"
righe = []
_init, _passo = G.Guida.__init__, G.Guida.passo
def init(self, *a, **k):
    _init(self, *a, **k)
    self.uscita = "cattura"
    def scr(path, m):
        self._w = time.perf_counter()
        righe.append(dict(seq=m.get("seq"), t_ms=m.get("t_ms"), **{k_: m.get(k_) for k_ in ("livello", "v_obiettivo", "a_voluta", "precarica", "regola_v1", "fonte", "comanda")}))
    self._scrivi = scr
def passo(self, t_ms, *a, **k):
    self._w = None; t0 = time.perf_counter(); r = _passo(self, t_ms, *a, **k)
    if self._w is not None:
        righe[-1]["ms_al_limiter_mac"] = round((self._w - t0) * 1000, 2)
    righe.append(dict(passo=self.seq, t_ms=t_ms, ms_passo_mac=round((time.perf_counter() - t0) * 1000, 2),
                      v1={k_: getattr(self, "v1_ult", (0, {}))[1].get(k_) for k_ in ("azione", "regola", "sterzo_lato", "sterzo_m")}))
    return r
G.Guida.__init__, G.Guida.passo = init, passo
L = os.path.join(ASM, "asmile-loggers", "asmile-001")
reg = tempfile.mkdtemp()
sys.argv = ["asmile", "--replay", os.path.join(L, "session_20261214_142603"), "--sensori",
            os.path.join(L, "giro_20261214_registri", "sensors_20261030_180026_d6a83f9d.csv"), "--registro", reg,
            "--modelli", os.environ["MODELLI"], "--comanda", "--da", da, "--max", mx]
os.environ["ASMILE_SEG_CANDIDATO_FILE"] = "/nonexistent"
try:
    AM.main()
finally:
    open(out_p, "w").write("".join(json.dumps(r) + "\n" for r in righe))
    print("righe", len(righe), "registro", reg)
