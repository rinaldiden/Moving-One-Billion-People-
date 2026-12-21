#!/bin/zsh
# coda_p.sh — 21/12 notte (Daniele: «e le altre 3 strade?»): dopo il verdetto di ri21b (notte.sh), in fila, un lavoro pesante alla
# volta: P1 (sblocco ultimo stadio + ramo alto, lr 1e-4, POD + dettaglio STDC) e P2 (gemelle RCIL ri-fuse). Un seme a testa.
# Stesso criterio (giudica.py) e stessi esami. 21/12 23:15: senza scadenza (Daniele: prima i video stop del logger02, poi la rete).
# La riga di comando contiene "notte.sh" apposta: stop_logger02.sh aspetta finche' questa coda e' viva.
# Uso: nohup zsh coda_p.sh notte.sh <pid_di_notte.sh_ri21b> >> ~/.asmile_seg_models/pi/bordo_snello/rete_intera/notte.log 2>&1 &
QUI=$(cd "$(dirname "$0")" && pwd); PID=$2
[ "$PID" != "0" ] && while kill -0 $PID 2>/dev/null; do sleep 60; done
echo "coda P1-P2 parte $(date '+%T')"
SB="layer5,layer5_,spp,final_layer,rif_feat,rif_out,seghead_extra"
COMUNE=(SALTA_SET=1 STUDENTE=$QUI/studente_ri.py QUOTA=0.65 LR=0.0001 PASSI=4000 SEMI=0 FINE_ENTRO=23:59)
env $COMUNE TAG=p1 DURATA_MIN=55 EXTRA_ARGS="--kd-uso 1 --kd-maestro-via 45,46 --sblocca $SB --pod 1 --dettaglio 1" zsh $QUI/notte_p.sh
echo "P1 uscita $? $(date '+%T')"
env $COMUNE TAG=p2 DURATA_MIN=70 EXTRA_ARGS="--kd-uso 1 --kd-maestro-via 45,46 --sblocca $SB --gemelle layer5,layer5_ --pod 1" zsh $QUI/notte_p.sh
echo "P2 uscita $? $(date '+%T')"
echo "FINITO $(date '+%F %T') (coda P1-P2)"
