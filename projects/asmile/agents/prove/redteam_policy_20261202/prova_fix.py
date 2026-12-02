"""Prova della correzione proposta SENZA toccare stati.py: nel _transizione, 'tieni_fermo' conta come condizione di cur (rinfresca t_cond)."""
import sys,os
sys.path.insert(0,os.path.dirname(__file__))
import scenari_redteam as R, sim_chiuso as S
from scenari import SCENARI
from policy.parametri import carica
from policy import stati
P=carica()
orig=stati.Policy._transizione
def nuova(self,t,prop,motivo):
    if self.stato in ("STOP","EMERGENZA") and prop=="STOP" and motivo.startswith("fermo davanti"):
        self.t_cond=t          # la condizione di tenere e' presente: rinfresca il timer di rilascio
    return orig(self,t,prop,motivo)
def run(tag):
    tot=0; bad=0
    for sc in SCENARI+R.SC:
        if sc["nome"] in ("persona_appare_a_4m_a_4ms","persona_appare_a_2m_a_2ms","bambino_fermo_1.0m_fuori_corridoio","muro_12kmh","muro_12kmh_buchi","muro_12kmh_buchi60"): continue
        for seme in range(40):
            S.SIM["p_buco"]=sc.get("buchi",0.10)
            r=S.corri(sc,"policy",P,seme); tot+=1
            if r["urto"] or not r["ok"]: bad+=1
    S.SIM["p_buco"]=0.10
    print(tag,"corse",tot,"urti/mancati",bad)
run("attuale")
stati.Policy._transizione=nuova
run("con fix")
from collections import Counter
c=Counter()
for sc in SCENARI+R.SC:
    if sc["nome"] in ("persona_appare_a_4m_a_4ms","persona_appare_a_2m_a_2ms","bambino_fermo_1.0m_fuori_corridoio","muro_12kmh","muro_12kmh_buchi","muro_12kmh_buchi60"): continue
    for seme in range(40):
        S.SIM["p_buco"]=sc.get("buchi",0.10); r=S.corri(sc,"policy",P,seme)
        if r["urto"] or not r["ok"]: c[(sc["nome"],"URTO" if r["urto"] else "mancato")]+=1
print(dict(c))
