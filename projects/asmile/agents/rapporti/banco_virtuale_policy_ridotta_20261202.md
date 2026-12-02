# Banco virtuale della policy — 20261202_0734

`training/virtuale/sim_chiuso.py --semi 40` · camera #001 f=1380 px, B=196.6 mm · latenza percezione 0.5 s, tempo morto freno 0.6 s

| scenario | tipo | atteso | policy | avoid |
|---|---|---|---|---|
| muro_30_11_partenza_da_ferma | visto | fermo | 40/40 ok urti=0 dmin=1.03 sfarf=0 inutile=0.2s | 0/40 ok urti=0 dmin=0.79 sfarf=0 inutile=0.0s |
| muro_30_11_urto_5kmh | visto | fermo | 40/40 ok urti=0 dmin=0.69 sfarf=1 inutile=0.45s | 33/40 ok urti=1 dmin=0.05 sfarf=4 inutile=0.7s |
| muro_12kmh | visto | fermo | 40/40 ok urti=0 dmin=0.98 sfarf=1 inutile=1.2s | 32/40 ok urti=1 dmin=0.05 sfarf=3 inutile=1.5s |
| cancello_chiuso | visto | fermo | 40/40 ok urti=0 dmin=0.74 sfarf=1 inutile=0.6s | 34/40 ok urti=1 dmin=0.05 sfarf=4 inutile=1.25s |
| passaggio_stretto_1_5m | visto | passa | 40/40 ok urti=0 dmin=None sfarf=0 inutile=0.0s | 40/40 ok urti=0 dmin=None sfarf=0 inutile=3.2s |
| stop_line | visto | passa | 40/40 ok urti=0 dmin=None sfarf=0 inutile=0.0s | 40/40 ok urti=0 dmin=None sfarf=1 inutile=3.4s |
| cordolo_destra_vicino | visto | passa | 40/40 ok urti=0 dmin=None sfarf=0 inutile=0.0s | 40/40 ok urti=0 dmin=None sfarf=0 inutile=3.2s |
| persona_attraversa_da_destra | inventato | passa | 40/40 ok urti=0 dmin=0.58 sfarf=0 inutile=1.85s | 38/40 ok urti=2 dmin=0.35 sfarf=1 inutile=1.9s |
| bambino_sbuca_da_auto | inventato | passa | 40/40 ok urti=0 dmin=1.18 sfarf=1 inutile=4.05s | 0/40 ok urti=40 dmin=0.05 sfarf=1 inutile=1.5s |
| auto_taglia_da_sinistra | inventato | passa | 40/40 ok urti=0 dmin=6.6 sfarf=2 inutile=3.0s | 40/40 ok urti=0 dmin=6.57 sfarf=1 inutile=1.7s |
| auto_parcheggiata_strada_larga | inventato | fermo | 40/40 ok urti=0 dmin=0.84 sfarf=1 inutile=2.25s | 32/40 ok urti=1 dmin=0.05 sfarf=3 inutile=1.3s |
| auto_parcheggiata_strada_stretta | inventato | fermo | 40/40 ok urti=0 dmin=0.84 sfarf=1 inutile=2.25s | 32/40 ok urti=1 dmin=0.05 sfarf=3 inutile=1.3s |
| sasso_in_mezzo | inventato | fermo | 40/40 ok urti=0 dmin=0.81 sfarf=1 inutile=0.5s | 33/40 ok urti=0 dmin=0.11 sfarf=5 inutile=1.45s |
| buca | inventato | fermo | 40/40 ok urti=0 dmin=0.81 sfarf=1 inutile=0.5s | 33/40 ok urti=0 dmin=0.11 sfarf=5 inutile=1.45s |
| corridoio_che_si_stringe | inventato | fermo | 40/40 ok urti=0 dmin=None sfarf=0 inutile=3.15s | 40/40 ok urti=0 dmin=None sfarf=2 inutile=2.8s |
| buio_bassa_confidenza | inventato | fermo | 40/40 ok urti=0 dmin=1.24 sfarf=1 inutile=3.5s | 28/40 ok urti=1 dmin=0.05 sfarf=4 inutile=2.65s |
| cieco_1s_prima_del_muro | inventato | fermo | 40/40 ok urti=0 dmin=0.78 sfarf=1 inutile=1.5s | 30/40 ok urti=2 dmin=0.05 sfarf=3 inutile=1.3s |
| pedone_fermo_blocca | inventato | fermo | 40/40 ok urti=0 dmin=0.81 sfarf=1 inutile=0.45s | 29/40 ok urti=2 dmin=0.05 sfarf=5 inutile=0.7s |
| fantasmi_stereo | inventato | passa | 40/40 ok urti=0 dmin=2.04 sfarf=0 inutile=2.85s | 40/40 ok urti=0 dmin=2.04 sfarf=1 inutile=2.7s |
| cane_corre_incontro | inventato | passa | 24/40 ok urti=16 dmin=0.05 sfarf=1 inutile=1.35s | 18/40 ok urti=22 dmin=0.05 sfarf=3 inutile=1.35s |

## Veto
- cane_corre_incontro: 24/40 ok, urto dog a t=3.45 s, v=0.07 m/s
