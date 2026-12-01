# Modello di segmentazione nostro per il Pi 5 — maestro, 01/12/2026

Stato: **ROUND 1 fatto (11:00), round 2 in corso** (etichette SAM 3 su tutto il dataset, poi training completo).
Niente toccato sul Pi: tutto sul Mac.

## Round 1 (1.504 etichette, ben distribuite fra le sessioni)
Train 932 immagini (con strada visibile), val 73, prova 228 (#001) + logger. 40 epoche, 512x288, ~13-16 minuti l'una.

| | DDRNet-23-slim (ImageNet) | PIDNet-S (da zero) |
|---|---|---|
| mIoU #001 prova, 61 classi (presenti) | **0,157** | 0,128 |
| mIoU 12 macro avoid | **0,351** | 0,331 |
| ostacolo (macro) | **0,894** | 0,862 |
| strada | **0,570** | 0,550 |
| marciapiede | 0,501 | 0,539 |
| cordolo | **0,362** | 0,258 |
| linea di stop | 0,000 | 0,000 |
| muri | 0,770 | 0,748 |
| auto | **0,858** | 0,609 |

Primo modello esportato (provvisorio): `~/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_512x288_61cl_{fp32,int8,hailo_fp32_opset13}.onnx`.
Le cifre complete arrivano col round 2 (sotto, a fine giornata).
