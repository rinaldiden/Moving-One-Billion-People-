# Decisioni di asmile-regressione

Scritte con `palla.py decido` mentre lavora. Append-only: una decisione sbagliata non si cancella, se ne scrive una nuova che la corregge.

- 2026-12-02 01:47 **Verdetto B3 distanza-nel-modello per uso in ombra** → PASSA parziale, solo ombra. Perché: numeri riprodotti, no leakage, seg FP32 uguale; ma metrica pericolosi non discrimina ostacoli (98% frame <5m), seg INT8 non misurata vs GT, maschera ego copre parte del corridoio. Evidenza: `/Users/danielerinaldi/.asmile_seg_models/pi/runs/ddrnet23slim_512x288_distanza_B3/risultati.json`.
