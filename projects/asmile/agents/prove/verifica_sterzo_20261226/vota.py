"""python3 vota.py  -> soglie dai giri, conteggio voti, contrari 26/12, test positivo/negativo."""
from carica import *; import modello as M
from modello import *
import collections,sys
def righe(p,flip=False):
    X=[]
    for s in sterzo(p):
        if s['cosa']=='sterzo_attuazione' and s.get('gradi_fatti') is not None:
            if flip: s=dict(s,gradi_fatti=-s['gradi_fatti'])
            X.append(riga(s))
    return X
# --- soglie derivate (giri 24/12 + 26/12 = versione corrente; 22/12 solo confronto)
cur=[x for g in('24/12','26/12') for x in righe(GIRI[g][0])]
buoni=[x for x in cur if x['esito']=='FINE_RICHIESTA' and x['ea']>1.5 and x['f']>=1]
R_CORTO=float(np.percentile([x['r'] for x in buoni],5))
arr=[x for x in cur if x['arr']]; LENTO=float(np.percentile([x['D']/x['T'] for x in arr],95))
mov=[x['I'] for x in cur if x['f']>=5]; I_ALTA=float(np.percentile(mov,90))
M.SOGLIE.update(r_corto=round(R_CORTO,2),lento=round(LENTO,1),I_alta=round(I_ALTA,0),f_ferma=1.5)
def voti(X): return collections.Counter(M.voto(x) for x in X)
if __name__=="__main__":
    print('SOGLIE',M.SOGLIE,'(buoni',len(buoni),'arrivati',len(arr),'mov',len(mov),')')
    for g in GIRI:
        X=righe(GIRI[g][0]); print(g,len(X),dict(voti(X)),M.voto_giro(X))
    print('--- TEST')
    X=righe(GIRI['26/12'][0]); assert M.voto_giro(X)[0]=='OK'
    Xf=righe(GIRI['26/12'][0],flip=True); print('26/12 segni invertiti apposta:',M.voto_giro(Xf),dict(voti(Xf)))
    assert M.voto_giro(Xf)[0].startswith('VERSO')
    p=R+"_asmile_bordo/sterzo_20261223_190629.jsonl"; Xr=righe(p); print('23/12 sera AMT22 invertito vero:',M.voto_giro(Xr),dict(voti(Xr)))
    print('TEST OK' if M.voto_giro(Xr)[0].startswith('VERSO') else 'TEST VERO NON SCATTA (dati pochi)')
