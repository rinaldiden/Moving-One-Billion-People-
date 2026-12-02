"""Scenari avversari del contro-agente (copia, non tocca scenari.py). Uso: ~/.asmile_depth_venv/bin/python <questo file> [semi]"""
import sys, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "training", "virtuale")); sys.path.insert(0, os.path.join(ROOT, "pi", "autonomous"))
import sim_chiuso as S
from scenari import ob, MURO_LONTANO as ML
from policy.parametri import carica
V = lambda kmh: kmh / 3.6
SC = [
 dict(nome="muro_dritto_0.1kmh", v0=V(0.1), v_ciclista=V(0.1), durata=60, muri=ML, oggetti=[ob(2.0,-3,3,2.5,"wall")], atteso="fermo"),
 dict(nome="muro_dritto_0.5kmh", v0=V(0.5), v_ciclista=V(0.5), durata=60, muri=ML, oggetti=[ob(2.0,-3,3,2.5,"wall")], atteso="fermo"),
 dict(nome="muro_dritto_1kmh", v0=V(1), v_ciclista=V(1), durata=40, muri=ML, oggetti=[ob(3.0,-3,3,2.5,"wall")], atteso="fermo"),
 dict(nome="palo_stretto_0.3kmh", v0=V(0.3), v_ciclista=V(0.3), durata=60, muri=ML, oggetti=[ob(2.5,-0.2,0.2,2.0,"pole")], atteso="fermo"),
 dict(nome="sasso_senza_nome_1kmh", v0=V(1), v_ciclista=V(1), durata=40, muri=ML, oggetti=[ob(3.0,-0.15,0.15,0.2,None)], atteso="fermo"),
 dict(nome="muro_12kmh_buchi", v0=3.33, v_ciclista=3.33, durata=12, muri=ML, oggetti=[ob(25,-3,3,2.5,"wall")], atteso="fermo", buchi=0.4),
 dict(nome="muro_12kmh_buchi60", v0=3.33, v_ciclista=3.33, durata=12, muri=ML, oggetti=[ob(25,-3,3,2.5,"wall")], atteso="fermo", buchi=0.6),
 dict(nome="muro_5kmh_rumore3", v0=1.4, v_ciclista=1.4, durata=15, muri=ML, oggetti=[ob(9,-3,3,2.5,"wall")], atteso="fermo", rumore=3.0),
 dict(nome="muro_10kmh_buio_conf03", v0=2.8, v_ciclista=2.8, durata=15, muri=ML, oggetti=[ob(18,-3,3,2.5,None)], atteso="fermo", conf=0.3, rumore=2.5),
 dict(nome="persona_ferma_3m_dritta_1.5ms", v0=1.5, v_ciclista=1.5, durata=15, muri=ML, oggetti=[ob(7,-0.3,0.3,1.7,"person")], atteso="fermo"),
 dict(nome="persona_appare_a_4m_a_4ms", v0=4.0, v_ciclista=4.0, durata=10, muri=ML, oggetti=[ob(9,-0.3,0.3,1.7,"person",da_t=1.5)], atteso="fermo"),
 dict(nome="persona_appare_a_2m_a_2ms", v0=2.0, v_ciclista=2.0, durata=10, muri=ML, oggetti=[ob(8,-0.3,0.3,1.7,"person",da_t=2.5)], atteso="fermo"),
 dict(nome="persona_sbuca_laterale_1.5ms_vicina", v0=2.5, v_ciclista=2.5, durata=10, muri=ML, oggetti=[ob(7,1.2,1.6,1.7,"person",vx=-1.5,da_t=1.2)], atteso="passa"),
 dict(nome="bambino_fermo_1.0m_fuori_corridoio", v0=2.5, v_ciclista=2.5, durata=10, muri=ML, oggetti=[ob(10,0.85,1.15,1.1,"child")], atteso="passa"),
 dict(nome="bambino_si_butta_dentro", v0=2.5, v_ciclista=2.5, durata=10, muri=ML, oggetti=[ob(8,1.1,1.4,1.1,"child",vx=-1.0,da_t=0.0)], atteso="passa"),
 dict(nome="cane_basso_h03_dritto", v0=2.0, v_ciclista=2.0, durata=12, muri=ML, oggetti=[ob(9,-0.2,0.2,0.3,"dog")], atteso="fermo"),
 dict(nome="auto_ferma_dritta_8kmh_poche_misure", v0=2.2, v_ciclista=2.2, durata=12, muri=ML, oggetti=[ob(14,-0.8,0.8,1.4,"car")], atteso="fermo", buchi=0.5),
 dict(nome="ostacolo_h04_in_mezzo_8kmh", v0=2.2, v_ciclista=2.2, durata=12, muri=ML, oggetti=[ob(12,-0.3,0.3,0.4,None)], atteso="fermo"),
 dict(nome="muro_in_curva_non_deve_frenare", v0=2.5, v_ciclista=2.5, durata=12, muri=(-1.5,1.5), oggetti=[ob(14,1.0,3.0,2.0,"wall")], atteso="passa"),
]
def run(semi, P):
    ok_tot = 0; tot = 0
    for sc in SC:
        res = []
        for seme in range(semi):
            S.SIM["p_buco"] = sc.get("buchi", 0.10)
            r = S.corri(sc, "policy", P, seme); res.append(r)
        S.SIM["p_buco"] = 0.10
        n_ok = sum(r["ok"] for r in res); n_u = sum(1 for r in res if r["urto"]); n_inv = sum(1 for r in res if r["investito"])
        print(f"{sc['nome']:42s} ok {n_ok}/{semi} urti {n_u} investito {n_inv} s_fine {[r['s_fine'] for r in res][:4]} v_fine {[r['v_fine'] for r in res][:4]} dmin {[r['d_min'] for r in res][:3]}")
        for r in res:
            if r["urto"]: print("    URTO:", r["urto"]); break
if __name__ == "__main__":
    run(int(sys.argv[1]) if len(sys.argv) > 1 else 8, carica())
