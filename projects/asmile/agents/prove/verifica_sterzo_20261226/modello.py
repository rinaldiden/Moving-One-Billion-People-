"""Modello atteso + voto di 'eseguita giusta' per lo sterzo #001 (solo lettura dei log, nessun motore)."""
import numpy as np
V,AC,TD,GIOCO=20.0,60.0,0.040,4.0      # gradi/s, gradi/s2, tempo morto s (p95 ritardo 39 ms), gioco_max_gradi

def dist(tau):                         # gradi percorsi in tau s con rampa trapezoidale (parte da fermo)
    tau=max(0.0,tau); ta=V/AC
    return 0.5*AC*tau**2 if tau<ta else V*V/(2*AC)+V*(tau-ta)
def tempo(g):                          # s per fare g gradi (+ tempo morto)
    da=V*V/AC
    return TD+(2*np.sqrt(g/AC) if g<da else g/V+V/(2*AC))
def atteso(g,D):                       # gradi attesi in D s di azione, per g chiesti
    return min(g,dist(D-TD))
def riga(s):
    sg=1 if s['lato']=='dx' else -1
    g=s['gradi']; D=(s['t_ms_fine']-s['t_ms'])/1000
    f=sg*s['gradi_fatti']; ea=atteso(g,D)
    return dict(g=g,D=D,f=f,ea=ea,r=f/ea if ea>0.5 else np.nan,I=s['i_mot_max'],esito=s['esito'],arr=bool(s['arrivato']),
                T=tempo(g),agg=s.get('target_aggiornati',0),pre=s.get('_pre',np.nan))
# soglie (derivate in soglie.py dai giri 22/24/26 dic; vedi risultato)
SOGLIE=dict(r_corto=0.5,I_alta=15.0,f_ferma=1.0,lento=1.6,gioco=GIOCO,verso_giro=0.25)
def voto(x,S=SOGLIE):
    if x['f']<-S['gioco'] and not (x['I']>=S['I_alta']): return 'VERSO SBAGLIATO'
    if x['I']>=S['I_alta'] and x['f']<S['f_ferma']: return 'CONTRO DANIELE'
    if x['esito']=='TETTO_35A': return 'CONTRO DANIELE'
    if x['f']<-S['gioco']: return 'VERSO SBAGLIATO'
    if x['arr'] and x['D']>S['lento']*x['T']+0.1: return 'LENTO'
    if x['r']==x['r'] and x['r']<S['r_corto'] and x['ea']>2*S['gioco']*0+1.5: return 'CORTO'
    return 'OK'
def voto_giro(rows,S=SOGLIE):
    """Giudizio sul giro: AMT22/segno invertito = tante azioni 'pulite' (corrente non alta) col manubrio dalla parte opposta."""
    pul=[x for x in rows if x['I']<S['I_alta'] and x['ea']>2.0]
    if len(pul)<3: return 'DATI POCHI',len(pul),np.nan
    neg=np.mean([x['f']<-1.0 for x in pul])
    return ('VERSO SBAGLIATO (giro)' if neg>S['verso_giro'] else 'OK'),len(pul),float(neg)
