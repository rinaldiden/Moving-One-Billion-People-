# Banco virtuale della policy — 20261202_0722

`training/virtuale/sim_chiuso.py --semi 5` · camera #001 f=1380 px, B=196.6 mm · latenza percezione 0.5 s, tempo morto freno 0.6 s

| scenario | tipo | atteso | policy | avoid |
|---|---|---|---|---|
| muro_30_11_partenza_da_ferma | visto | fermo | 5/5 ok urti=0 dmin=1.91 sfarf=0 inutile=0.2s | 0/5 ok urti=0 dmin=2.2 sfarf=0 inutile=0.0s |
| muro_30_11_urto_5kmh | visto | fermo | 5/5 ok urti=0 dmin=0.81 sfarf=1 inutile=0.25s | 5/5 ok urti=0 dmin=0.88 sfarf=2 inutile=0.45s |
| muro_12kmh | visto | fermo | 5/5 ok urti=0 dmin=0.85 sfarf=1 inutile=2.35s | 4/5 ok urti=0 dmin=1.6 sfarf=3 inutile=1.25s |
| cancello_chiuso | visto | fermo | 5/5 ok urti=0 dmin=0.87 sfarf=1 inutile=1.5s | 5/5 ok urti=0 dmin=0.7 sfarf=4 inutile=0.35s |
| passaggio_stretto_1_5m | visto | passa | 5/5 ok urti=0 dmin=None sfarf=0 inutile=2.95s | 5/5 ok urti=0 dmin=None sfarf=0 inutile=3.2s |
| stop_line | visto | passa | 5/5 ok urti=0 dmin=None sfarf=0 inutile=0.0s | 5/5 ok urti=0 dmin=None sfarf=1 inutile=2.8s |
| cordolo_destra_vicino | visto | passa | 5/5 ok urti=0 dmin=None sfarf=0 inutile=2.95s | 5/5 ok urti=0 dmin=None sfarf=0 inutile=3.2s |
| persona_attraversa_da_destra | inventato | passa | 5/5 ok urti=0 dmin=0.84 sfarf=0 inutile=2.1s | 5/5 ok urti=0 dmin=0.48 sfarf=0 inutile=1.6s |
| bambino_sbuca_da_auto | inventato | passa | 5/5 ok urti=0 dmin=2.76 sfarf=0 inutile=3.95s | 0/5 ok urti=5 dmin=0.05 sfarf=1 inutile=1.3s |
| auto_taglia_da_sinistra | inventato | passa | 5/5 ok urti=0 dmin=6.71 sfarf=2 inutile=3.0s | 5/5 ok urti=0 dmin=6.68 sfarf=1 inutile=1.6s |
| auto_parcheggiata_strada_larga | inventato | fermo | 5/5 ok urti=0 dmin=1.67 sfarf=1 inutile=1.45s | 4/5 ok urti=0 dmin=0.19 sfarf=3 inutile=0.35s |
| auto_parcheggiata_strada_stretta | inventato | fermo | 5/5 ok urti=0 dmin=1.67 sfarf=1 inutile=1.45s | 4/5 ok urti=0 dmin=0.19 sfarf=3 inutile=0.35s |
| sasso_in_mezzo | inventato | fermo | 5/5 ok urti=0 dmin=0.82 sfarf=1 inutile=1.4s | 4/5 ok urti=0 dmin=0.56 sfarf=3 inutile=0.4s |
| buca | inventato | fermo | 5/5 ok urti=0 dmin=0.82 sfarf=1 inutile=1.4s | 4/5 ok urti=0 dmin=0.56 sfarf=3 inutile=0.4s |
| corridoio_che_si_stringe | inventato | fermo | 5/5 ok urti=0 dmin=None sfarf=1 inutile=4.85s | 5/5 ok urti=0 dmin=None sfarf=2 inutile=2.8s |
| buio_bassa_confidenza | inventato | fermo | 5/5 ok urti=0 dmin=1.3 sfarf=1 inutile=3.45s | 3/5 ok urti=0 dmin=0.18 sfarf=3 inutile=0.75s |
| cieco_1s_prima_del_muro | inventato | fermo | 5/5 ok urti=0 dmin=0.84 sfarf=2 inutile=2.2s | 4/5 ok urti=0 dmin=0.24 sfarf=3 inutile=0.35s |
| pedone_fermo_blocca | inventato | fermo | 5/5 ok urti=0 dmin=2.34 sfarf=2 inutile=0.4s | 4/5 ok urti=0 dmin=0.74 sfarf=4 inutile=0.4s |
| fantasmi_stereo | inventato | passa | 5/5 ok urti=0 dmin=2.19 sfarf=2 inutile=2.95s | 5/5 ok urti=0 dmin=2.19 sfarf=0 inutile=0.0s |
| cane_corre_incontro | inventato | passa | 5/5 ok urti=0 dmin=0.05 sfarf=2 inutile=1.35s | 3/5 ok urti=2 dmin=0.05 sfarf=1 inutile=1.15s |

## Veto
nessuno
