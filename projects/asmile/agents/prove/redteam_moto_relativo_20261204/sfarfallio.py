import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from seg import run, P0
# redteam 04/12: persona a 1,5 m/s a 6,25 m davanti (d), noi 1,5 m/s, rumore 0,3 m: fotogrammi di STOP su 3000 (20 s x 10 semi)
n=tot=0;ming=99
for s in range(10):
    r=run(P0,1.5,6.25+0.3,1.5,0,99,'person',15,0.3,dur=20,seed=s,stopL=False); n+=r['nst']; tot+=r.get('n',300); ming=min(ming,r['ming'])
print('sfarfallio: fotogrammi STOP',n,'/',tot,' distanza minima',ming)
# fermate con rumore 0,1 m dietro un leader che si ferma: distanza minima (obiettivo >= 3,0 m)
worst=[]
for v,cl in((1.5,'person'),(3,'bicycle'),(5,'bicycle'),(6,'car')):
  for aL in(0.3,0.5,1.0,2.0,4.0):
    for gf in(1.5,3.0):
      for s in range(5):
        r=run(P0,v,v*gf+3,v,aL,4,cl,15,0.1,dur=30,seed=s); worst.append((r['ming'],v,cl,aL,gf,s,r['res']))
worst.sort(); print('fermate: distanza minima peggiore',worst[:6]); print('sotto 3,0 m:',sum(1 for w in worst if w[0]<3.0),'/',len(worst))
