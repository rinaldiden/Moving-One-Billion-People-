import sys,os
sys.path.insert(0,os.path.dirname(__file__))
import scenari_redteam as R, sim_chiuso as S
from policy.parametri import carica
from policy import stati
P=carica()
orig=stati.Policy.passo
def passo(self,t,sc):
    o=orig(self,t,sc)
    if float(sys.argv[3])<=t<=float(sys.argv[4]):
        c=sc["critico"]; print(round(t,2),o["stato"],o["motivo"][:70],"nblob",len(sc["oggetti"]),"minacce",[(round(m["d"],2),round(m["eta_s"],2)) for m in sc["minacce"]],"v",round(sc["v"],2))
    return o
stati.Policy.passo=passo
sc=[s for s in R.SC if s["nome"]==sys.argv[1]][0]
S.corri(sc,"policy",P,int(sys.argv[2]))
