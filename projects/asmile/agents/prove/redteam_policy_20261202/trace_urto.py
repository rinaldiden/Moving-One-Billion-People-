import sys,os
sys.path.insert(0,os.path.dirname(__file__)); 
import scenari_redteam as R, sim_chiuso as S
from policy.parametri import carica
P=carica()
sc=[s for s in R.SC if s["nome"]==sys.argv[1]][0]
bad=0
for seme in range(int(sys.argv[2])):
    r=S.corri(sc,"policy",P,seme,traccia=True)
    if r["urto"]:
        bad+=1
        print("seme",seme,r["urto"],"seq",r["sequenza"])
        for x in r["traccia"][::6]:
            if x["t"]>=float(sys.argv[3]): print(x)
        break
print("urti su",sys.argv[2],":",sum(1 for seme in range(int(sys.argv[2])) if S.corri(sc,"policy",P,seme)["urto"]))
