import sys;sys.path.insert(0,'/private/tmp/claude-501/-Users-danielerinaldi-progetti-Moving-One-Billion-People-/57d74bc5-efb9-4c60-8db0-9c5474350025/scratchpad')
from seg import *
import subprocess
# leader a velocita' costante, gap lontano (oltre spazio): ogni STOP e' un falso 'segui'. Confronto col commit precedente 976710e6 via worktree
for hz,nz in((15,0.1),(15,0.3),(15,0.6),(15,1.0),(10,0.5),(5,0.5)):
  for v,cl,gap in((3,'bicycle',30),(1.5,'person',16),(5,'bicycle',40),(2,'person',20)):
    n=0;tot=0;c=0
    for s in range(10):
        r=run(P0,v,gap,v,0,99,cl,hz,nz,dur=10,seed=s,stopL=False);n+=r['nst'];tot+=r['n'];c+=r['res']=='COLLIDE'
    print(f'hz{hz} rumore{nz} v{v} {cl} gap{gap}: frame STOP (falsi) {n}/{tot}')
print('--- leader che frena DOLCE 0.3 e poi mantiene v=0.5*v (non si ferma): seguiamo senza urti? ---')
