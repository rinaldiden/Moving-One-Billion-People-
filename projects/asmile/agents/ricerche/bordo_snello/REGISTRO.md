# Bordo snello — REGISTRO delle prove (asmile-bordo-snello)

Ogni prova, riuscita o no, con i numeri. Mac = M4 Pro CPU onnxruntime 1.31.1, con un altro allenamento MPS in corso (numeri
assoluti rumorosi; rapporti a blocchi alterni). Pi = NON VERIFICATO finché `banco_pi.sh` non gira (#001 offline il 09/12).
File grandi (ONNX, JSON di misura) in `~/.asmile_seg_models/pi/bordo_snello/`.

## 09/12 — P1. ms delle reti candidate a 512x288 (pesi casuali) — `misura_ms_candidati.py` → `risultati_ms_mac.json`, `gmac_candidati.json`
Ingresso grigio 1x1x288x512, 61 classi, coda come in uso (bilineare a 512x288 + argmax), int8 QDQ per canale U8S8 MinMax.
| rete | GMAC | par M | fp32 2t | int8 2t | int8 4t |
|---|---|---|---|---|---|
| ddrnet23slim_r4 (= c1) | 2,70 | 5,7 | 20,7 | 25,1 | 18,0 |
| c1 vero esclusi int8 | | | | 23,0 | 14,7 |
| round2 int8 (Pi: 90,5 ms 2t) | | | | 22,0 | 13,8 |
| ddrnet r4 p24 | 1,57 | 3,2 | 18,9 | 20,9 | 14,4 |
| ddrnet r4 p40 | 4,15 | 8,9 | 25,6 | 29,8 | 21,6 |
| pidnet_s | 3,34 | 7,6 | 22,6 | 28,5 | 21,3 |
| lraspp_mnv3l | 1,13 | 3,2 | 25,4 | 27,9 | 18,4 |
| segformer_b0 | 3,92 | 3,7 | 51,1 | 64,1 | 47,9 |
| fpn_mobilenetv4_conv_small | 0,91 | 1,45 | 17,2 | 19,8 | 13,0 |
| fpn_mobileone_s0 (riparam.) | (3,5 non fuso) | 1,3 | 18,4 | 21,2 | 13,8 |
| fpn_efficientvit_b0 | 0,57 | 0,8 | 19,7 | 22,2 | 15,3 |
| fpn_efficientvit_b1 | 1,80 | 4,8 | 32,7 | 36,8 | 27,0 |
| fpn_regnetx_004 | 1,54 | 3,1 | 23,1 | 27,2 | 18,6 |
| fpn_repvit_m0_9 | 2,82 | 3,1 | 27,5 | 37,9 | 26,6 |
| fpn_fastvit_t8 | 1,97 | 3,3 | 33,6 | 52,7 | 36,6 |
| fpn_resnet18 | 5,81 | 8,2 | 26,0 | 58,7 | 52,9 |
| c1 ritaglio 512x224 / 512x192 int8 | | | | 20,0 / 17,4 | 13,9 / 12,5 |
Lettura: (a) sul Mac l'int8 è più LENTO del fp32 per tutte: il Mac non rappresenta il Pi per l'int8 (letteratura Pi 5: int8
1,8-2,4x più veloce). (b) Le reti diverse non si stimano dal Mac. (c) Il costo fisso della coda (61 logit a 512x288) pesa su
tutte: vedi P2. Candidate per il Pi: mobilenetv4_small, p24, efficientvit_b0, mobileone_s0.

## 09/12 — P2. Coda dell'uscita, stessa rete c1 — `varianti_uscita.py` → `risultati_varianti_uscita_mac.json`
Ricostruita da migliore.pt + quantizzazione 'esclusi' (calibrata su 31 fotogrammi di prova). Accordo con l'esclusi int8 di round4.
| variante | accordo | ms 2t int8 | ms 4t int8 | BF3 tutte |
|---|---|---|---|---|
| A come oggi | 0,949 | 22,6 | 14,0 | 0,453 |
| B argmax 1/4 + nearest | 0,930 | 11,7 | 7,5 | 0,439 |
| C bilineare 1/2 + argmax + nearest x2 | 0,943 | 14,1 | 9,0 | 0,452 |
| C calibrato come l'esclusi in uso (quantizza.py) | 0,982 | | | 0,454 |
Lettura: il ricampionamento dei 61 logit a piena risoluzione è ~1/3 del tempo; farlo a metà non cambia i bordi.
Errore mio scoperto qui: Asmile v1.1 a bordo usa `c1_guaina_int8.onnx` (quantizzato da esporta.py), NON l'esclusi
(controllo del rigioco: A esclusi 0,956 con la catena). Ri-quantizzare con quantizza.py 'base' dà solo 0,92 di accordo →
la strada giusta è operare sull'ONNX in uso (P3).

## 09/12 — P3. Chirurgia della coda sull'ONNX IN USO (bit per bit) — `chirurgia_uscita.py` → `risultati_chirurgia_ms_mac.json`
| | in uso | q2 | q4 |
|---|---|---|---|
| accordo pixel (200 fotogrammi) | 1 | 0,982 | 0,961 |
| accordo con la catena di bordo nel rigioco (4 giri) | 1,000 (controllo) | 0,975-0,981 | 0,948-0,960 |
| ms 1 thread p50/p95/p99 | 40,2/43,4/43,8 | 25,4/27,4/28,2 | 20,7/22,6/23,2 |
| ms 2 thread p50/p95/p99 | 23,1/25,1/25,6 | 15,2/16,7/17,0 | 12,8/14,0/14,7 |
| catena (stereo fine4_v3d 2t + seg 1t, banco_pi.py sul Mac) p50/p99 | 48,4/57,4 | 32,2/34,4 | |
| BF3 tutte / persona / veicolo / palo (532 fotogrammi) | 0,456/0,307/0,401/0,281 | 0,452/0,309/0,400/0,278 | 0,437/0,294/0,378/0,269 |
| IoU persona / veicolo / palo / marciapiede | 0,543/0,779/0,380/0,205 | 0,542/0,779/0,379/0,204 | 0,537/0,775/0,371/0,200 |
Rigioco con le regole come sono (`asmile_nuovo.py`, ASMILE_RICCA, giri 114254, 171330, 173452, 151327; 41 frenate di Daniele),
DOPO = prese / in più / emergenze:
| giro | in uso (snIU) | q2 (snq2) | q4 (snq4) |
|---|---|---|---|
| 114254 | 4 / 11 / 1 | 4 / 12 / 1 | 4 / 12 / 1 |
| 171330 | 5 / 23 / 0 | 5 / 23 / 0 | 6 / 20 / 0 |
| 173452 | 6 / 12 / 2 | 5 / 12 / 2 | 6 / 12 / 3 |
| 151327 | 6 / 26 / 1 | 6 / 23 / 1 | 7 / 24 / 2 |
| totale | 21 / 72 / 4 | 20 / 70 / 4 | 23 / 68 / 6 |
(155957 non rigiocato: il video v11 della colonna non si apre, `ffprobe` senza stream.)
Lettura: q2 = stessa vista, -37% ms Mac a 1 thread. q4 = bordi -0,02 ma +2 frenate prese e +2 emergenze: misto, tenuto da parte.
Risultati: `training/virtuale/risultati_asmile_nuovo_bordo_snello_{snIU,snq2,snq4}.json`.

## 09/12 — P4. Visione fusa: quanto pesa la stereo
Stereo `fine4` (train_stereo.AsmileStereoFine) MAC di conv per blocco (M): f4 74, f8 120, agg 167, rit 147, p4 11, r4 66, p2 19,
r2 92 → 0,70 GMAC; estrattore sulle due immagini (f4+f8) 0,195 GMAC. Mac 2 thread: stereo 8,9 ms, seg in uso 22,7, q2 15,0.
Condividere il tronco: al massimo ~0,1 GMAC risparmiati (~3% della catena). Conclusione in PIANO.md §5.

## Fonti primarie lette (09/12)
KD per segmentazione: SKD 1903.04197; CWD 2011.13256; DIST 2205.10536 (Apache-2.0); CIRKD 2204.06986; Af-DCD 2312.04168
(Apache-2.0); BPKD 2306.08075 (BSD-2 solo accademico: si reimplementa l'idea); logit standardization 2403.01427; Ali/Brox 2026
2604.25530 (KD semplice + lungo batte le varianti). Da modelli grandi: Depth Anything V2 2406.09414; Naive-Student 2005.10266;
NAVER task-specific KD 2402.11305; B2D/ATGC 2509.00509 (maestro a sole maschere); AM-RADIO 2312.06709 (C-RADIO commerciale ok).
Bordi: STDC 2104.13188 (MIT), PIDNet 2206.02066 (MIT), label relaxation 1812.01593, PointRend 1912.08193, DySample 2308.15085.
Reti: SCTNet 2312.17071 (MIT), RDRNet 2406.12496, PP-LiteSeg 2204.02681 (Apache), PP-MobileSeg 2304.05152, SeaFormer
2301.13156 (nessuna licenza), TopFormer (Apache), EfficientViT-Seg (Apache, non più mantenuto), SegFormer (NVIDIA non commerciale).
Runtime Pi: ORT quantizzazione (QDQ S8S8 default, nessun problema di saturazione U8S8 su ARM), ORT XNNPACK EP (prebuilt solo
Android/iOS; wheel aarch64 1.32 senza simboli xnn_*), int8 su Pi 5 (zenn.dev/ux_xu/articles/ort-int8-ptq-cnn; arXiv 2609.16085),
ncnn su Pi 5 (openbenchmarking 2404281-NE-TESTNCNNC38).

## Script pronti
- `banco_pi.sh` / `banco_pi.py` — ms sul Pi in sola lettura (vedi PIANO).
- `allena_snella.py` — prova corta dello studente snello con bordi_train.py; si rifiuta se il Mac ha un altro lavoro pesante.
