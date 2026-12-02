import sys,os
sys.path.insert(0,os.path.dirname(__file__))
import scenari_redteam as R, sim_chiuso as S
from scenari import SCENARI
from policy.parametri import carica
P=carica()
for nome in ("muro_30_11_urto_5kmh","muro_12kmh","sasso_in_mezzo"):
    sc=[s for s in SCENARI if s["nome"]==nome][0]
    for seme in range(40):
        r=S.corri(sc,"policy",P,seme)
        if not r["ok"]: print(nome,seme,"urto",r["urto"],"v_fine",r["v_fine"],"s_fine",r["s_fine"],r["sequenza"][-3:])
for seme in range(40):
    sc=[s for s in R.SC if s["nome"]=="muro_5kmh_rumore3"][0]
    r=S.corri(sc,"policy",P,seme)
    if r["urto"]: print("rumore3",seme,r["urto"],r["sequenza"][-4:])
