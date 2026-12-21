# Testa cordoli (D056) — rapporto del 21/12/2026, primo giro

Daniele 21/12: «fai già partire una testa che prende quei cordoli, marciapiedi e simili per evitarli in marcia. è superimportante».
Lavoro del comparto 1 (segmentazione). Solo Mac, niente Pi, niente deploy.

## In breve
- **Set fatto**: 5 843 fotogrammi di #001 (17 sessioni dal 02/12, calib `calib_asmile-001.json`), con etichetta per pixel.
  **3 086 fotogrammi hanno un cordolo confermato** dalle due camere (2,77 milioni di pixel). 1 329 senza piano sotto la bici (bici
  ferma, curva stretta, buio): niente etichetta.
- **Testa allenata** (Asmile in uso congelato, 61 classi identiche, controllato su ogni fotogramma): rispetto ad Asmile in uso vede
  **più pezzi di cordolo** e inventa **meno cordoli** nel corridoio, sui due gruppi tenuti fuori. I pixel sono un po' meno precisi:
  la fascia è più larga o più stretta del cordolo vero.
- **Costo**: +0,9 ms sul Mac (22,8 → 23,7 ms p50, 1 thread; p99 23,4 → 24,5). Sul Pi la stima è circa +4% della segmentazione,
  NON VERIFICATA.
- **Stato: IN PROVA, non ancora candidata.** Per ora c'è un solo seme. La soglia 0,6 l'ho scelta guardando i gruppi tenuti fuori
  (vedi "Cosa manca").

## Come nascono le etichette (non copiate dal maestro)
`cordoli_estrai.py` → `cordoli_geo.py` → `cordoli_testa.py`, nell'ingresso di Asmile (rif 288x512, come a bordo).
1. **Candidati sottili**: Asmile in uso "cordolo" (46), maestro "cordolo" (sfondo Mask2Former, portato dalla camera *left* alla
   rif con la rettifica e la disparità), confine fra strada e marciapiede/prato/fioriera di Asmile, piede del rialzo visto dalla stereo.
2. **Conferma dalle due camere**: il piano è quello su cui sta la bici, non il più grande (nel parchetto vincerebbe il prato
   rialzato). Il gradino si misura con le medie di due riquadri di ~30 cm, uno per lato della linea. Il lato basso deve stare sul
   piano della bici. Il lato alto deve stare 6-40 cm più su (la soglia cresce con la distanza), entro 8 m; oltre 40 cm è una parete
   (muro, auto, gamba) e non conta. Pezzo continuo >= 1 m.
   Se il candidato viene da una fonte sola debole (solo il confine, o solo la stereo), il gradino deve essere >= 10 cm.
3. **Negativi difficili**: dove Asmile in uso o il maestro dicono cordolo ma la stereo dice piatto (< 2,5 cm). Il resto incerto è
   ignorato (255).
4. Due errori trovati e corretti guardando le immagini. Coi minimi e massimi locali, sul porfido dei vicoli le rotaie di granito
   passavano per cordoli: ora si usano medie a due lati. E il confine di Asmile sul porfido disegnava cordoli inventati: ora una
   fonte sola deve dare almeno 10 cm.

## Numeri (pixel etichettati; "pezzi" = pezzi di cordolo confermati di cui almeno il 30% è visto; "fantasmi" = fotogrammi con >= 150 px di cordolo nel corridoio davanti a più di ~0,5 m da ogni cordolo vero)

Split per sessione/tratto. **Banco fisso parchetto** = 21/12 10:03, t 430-660 s, 189 fotogrammi, con 20 s di stacco dal resto
della sessione. **Fuori** = 16/12 17:00 (giorno, città) + 19/12 18:04 (notte), 632 fotogrammi. Mai in allenamento.

| chi | parchetto: recall / IoU / pezzi / fantasmi | fuori: recall / IoU / pezzi / fantasmi |
|---|---|---|
| maestro grezzo (SAM 3 + sfondo) | 0,80 / 0,61 / 0,53 / 48 | 0,26 / 0,23 / 0,09 / 15 |
| Asmile in uso (classe 46) | 0,58 / 0,49 / 0,49 / 34 | 0,50 / 0,40 / 0,31 / 31 |
| testa 1x1 (come la testa stop), p>0,9 | 0,08 / 0,08 / – / – | 0,09 / 0,09 / – / – |
| testa con contesto, 2 200 fotogrammi, p>0,5 | 0,44 / 0,39 / 0,40 / 16 | 0,32 / 0,28 / 0,27 / 11 |
| **testa con contesto, tutti (3 565), p>0,6** | **0,57 / 0,45 / 0,50 / 29** | **0,53 / 0,39 / 0,37 / 26** |
| stessa, p>0,5 | 0,61 / 0,46 / 0,54 / 34 | 0,60 / 0,40 / 0,41 / 35 |
| Asmile in uso OPPURE testa, p>0,5 | 0,67 / 0,48 / 0,56 / 48 | 0,70 / 0,42 / 0,44 / 52 |

Come si leggono:
- Nel parchetto il maestro vede il cordolo meglio di Asmile in uso (IoU 0,61). Lo 0,7-1,2% dell'immagine è semplicemente quanto
  è sottile un cordolino. Il maestro sbaglia il FONDO (chiama "marciapiede" il viale del parco), non la linea. Fuori dal parco,
  invece, il maestro trova pochissimi pezzi (0,09).
- Testa a p>0,6 al posto della classe 46: pezzi visti 0,49 → 0,50 nel parchetto e **0,31 → 0,37 fuori** (+21%); fantasmi 34 → 29
  e 31 → 26. L'IoU dei pixel scende di poco (0,49 → 0,45; 0,40 → 0,39).
- Mettere insieme Asmile in uso OPPURE la testa prende più cordoli ma aggiunge fantasmi (34 → 48, 31 → 52): **scartato**.
- La testa 1x1 della ricetta stop non basta per una linea sottile: **scartata**. Ci vuole un intorno (conv3x3) e la perdita
  calcolata sul 288x512 come a bordo.

Risultati completi: `~/.asmile_seg_models/pi/bordo_snello/testa_cordoli/valuta_conv_tutti.json` e `valuta_conv_tutti_alte.json`.

## Immagini del parchetto (cordolo vero / maestro / Asmile in uso / testa p>0,6)
`immagini/parco_t433.jpg`, `parco_t477.jpg`, `parco_t500.jpg`, `parco_t538.jpg`, `parco_t566.jpg`, `parco_t639.jpg`
(rifare: `cordoli_immagini.py <onnx> 0.6 6495 7155 7500 8070 8490 9585`).
Si vede che spesso Asmile e la testa colorano solo la parte bassa del cordolo, mentre la stereo conferma tutta la fascia.

## ms sul Pi
Testa: conv1x1 93→32, conv3x3 32→16, conv3x3 16→1 sulle feature a 1/4 (72x128) già calcolate, poi ingrandimento a 288x512.
Sono circa 70 M MAC. Sul Mac (1 thread, 200 giri) costa +0,9 ms (+4%). Sul Pi la stima è circa +4% della segmentazione, quindi
1-2 ms, ma è NON VERIFICATA: va misurata sul Pi a pieno carico (stereo e regole accese), p50 e p99.
Il grafo di Asmile non cambia: si aggiunge solo l'uscita `cordolo_p`.

## Trovato strada facendo (da passare ad altri)
- **Coppie stereo sbagliate dopo un fotogramma perso** (per il maestro). In `session_20261221_100308_right.h264` mancano 12
  fotogrammi a k=6287 (i pts hanno un buco di 800 ms), mentre `frames_right.csv` ha tutte le righe. Chi abbina le due camere con
  l'indice della riga del csv (`stop_maestro.coppie_001`, `seg_teacher_student.read_pts`) dopo quel punto sbaglia di 0,8 s:
  tutto il parchetto. La stereo in quel caso dava spazzatura (6-9% dei punti sul piano invece di 43-98%).
  `cordoli_estrai.tempi()` usa i pts + lo scarto iniziale.
- **Comparto 6-7 (informativo)**: le regole leggono già "cordolo"/"marciapiede" come bordo (`asmile_nuovo.id_bordo`). Per
  "evitarli in marcia" serve che la classe 46, o `cordolo_p`, diventi un punto ostacolo del margine: quella lista va all'agente
  delle regole, non qui.

## Cosa manca per la v1.2.12 (riga 3 di `training/virtuale/V1_2_12_DA_FARE.md`)
1. **Secondo seme** e soglia scelta su una parte di validazione dentro l'allenamento: oggi 0,6 è scelta guardando i tenuti fuori,
   quindi i numeri sono un po' ottimisti.
2. **Fascia piena**: la testa vede la parte bassa del cordolo. Prossima prova: peso maggiore sui pixel alti della fascia, oppure
   feature a 1/2 o 1/8 in più (costo da misurare).
3. **Rigioco** (comparto 6-7, informativo): `cordolo_p > 0,6` messo al posto della classe 46 nel rigioco del giro 21/12 e dei giri
   16/12 e 19/12: frenate e sterzate cambiate. La lista va all'agente delle regole.
4. **ms sul Pi** a pieno carico, p50 e p99 (con Daniele, modello di prova lanciato a mano).
5. Il passo contro-agente (asmile-bordo-misura), poi la firma di Daniele. Niente va a bordo da solo.

## Comandi pronti (CPU, nice 10, 3-4 thread; non serve la GPU)
```
P=~/.asmile_depth_venv/bin/python; D=training/segmentation/testa_cordoli
$P $D/cordoli_estrai.py <sessione>            # cache nuove sessioni #001 (dopo SAM 3)
$P $D/cordoli_testa.py set                    # etichette + indice.jsonl (~10 min)
$P -c "import sys; sys.path.insert(0,'$D'); import cordoli_testa as T; T.feat_mappe(3700); \
 T.allena_conv(12, pw=3.0, out=T.OUT+'testa_cordoli_conv_tutti.pt'); \
 p=T.onnx_conv(T.OUT+'testa_cordoli_conv_tutti.pt', T.OUT+'asmile_seg_s4m_s0_int8_nhwc_rs_testacordoli_conv_tutti.onnx'); \
 T.valuta(p, soglie=(0.5,0.6,0.65), salva=T.OUT+'valuta_conv_tutti.json')"
```
File locali (mai su git): set in `~/.asmile_seg_models/pi/bordo_snello/set_cordoli/` (cache/, lab/, indice.jsonl con la
provenienza); copia candidata `~/.asmile_seg_models/pi/bordo_snello/testa_cordoli/asmile_seg_s4m_s0_int8_nhwc_rs_testacordoli_conv_tutti.onnx`.
