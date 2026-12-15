# Geometria e calibrazione: allargare il campo visivo (15/12/2026)
Base: calib_asmile-001.20261202.json (fx 1123 px grezza, HFOV 59,6°; rettificata f 1312, HFOV 52°; B 196,6 mm; camere 828 mm). Calcoli numpy: dZ = Z²·Δd/(f·B). Tutti NON VERIFICATI su ottiche vere (solo geometria). Pixel 1280x800.

## A) Obiettivi più larghi sulla stessa coppia (stesso sensore 1280 px)
| HFOV | f centro | px/grado | dZ a 5/10/15 m (Δd 0,25 px) | (Δd 0,5) | vs oggi |
|---|---|---|---|---|---|
| oggi 52° rett. | 1312 | 22,9 | 2,4 / 9,7 / 21,8 cm | 4,8 / 19 / 44 | 1x |
| 90° pinhole | 640 | 11,2 | 5 / 20 / 45 cm | 10 / 40 / 89 | 2,05x peggio |
| 120° (fisheye eq.) | 10,7 px/° | 10,7 | 5 / 21 / 47 cm | 10 / 42 / 94 | 2,15x |
| 160° fisheye | 8,0 | 8,0 | 7 / 28 / 62 cm | 14 / 55 / 125 | 2,9x |
| 180° fisheye | 7,1 | 7,1 | 8 / 31 / 70 cm | 16 / 62 / 140 | 3,2x |
- Errore % a 15 m: oggi 0,15% (Δd .25) ... 180°: 0,47%; 0,93% con Δd 0,5. Sul solo errore di disparità resta ENTRO i gate (±10% a 10-20 m) anche a 180°. Il problema vero non è questo ma: calibrazione (distorsione fisheye, lezione 08/12 ROSSO), disparità a 15 m = 17 px oggi, 5 px a 180° (matching SGBM peggiora), e SGBM a 640x400 dimezza f ancora (Δd 0,25 a piena = 0,125 a 640: contare 2x).
- Oggetto piccolo: persona 0,5 m a 10 m = 2,9°: oggi 66 px (a 512 di seg: 25 px); 180° = 21 px (a 512: 8 px). Risoluzione di segmentazione persa 3,2x a parità di sensore: ECCO il costo vero.
- Stereo ai lati: errore ∝ 1/cosθ (B efficace = B·cosθ): θ=30° x1,15 | 45° x1,41 | 60° x2 (B 98 mm) | 70° x2,9 | 75° x3,9 | 80° x5,8 | 85° x11. Regge (errore <2x quello centrale) fino a ~±60°; oltre ±70° la stereo è inutile. Quindi a 210° (±105°) la stereo da una coppia frontale non esiste ai lati: è fisica, non ottica.
- Rettifica: pinhole oltre ~100° impossibile (bordo stirato 1/cos²θ: a 60° 4x, a 90° infinito). Fisheye 120-180° = rettifica cilindrica/equirettangolare (disparità in angolo, righe epipolari restano orizzontali); costo: una remap per fotogramma per camera (LUT precalcolata, cv2.remap su 1280x800 mono ~2-4 ms/camera su Pi 5, già oggi c'è la remap pinhole: costo extra ~0), ma SGBM, regole a pixel e corridoio vanno rifatti in coordinate angolari; segmentazione allenata su pinhole 59° va riallenata (distorsione diversa).

## B) Due camere divergenti (HFOV 60° ciascuna, assi a 2δ)
Totale = 60+2δ, overlap stereo = 60-2δ: assi 20° -> tot 80°, stereo 40° | 30° -> 90°/30° | 40° -> 100°/20° | 60° -> 120°/0 (niente stereo). Per 180° totali servirebbero lenti 90°+ con assi a 90° (overlap 0). La divergenza compra pochi gradi e distrugge la zona stereo centrale (proprio il corridoio 1,3 m a 15 m): 1,3 m a 15 m = ±2,5°, ma con assi divergenti ogni camera ha il centro lontano dall'asse e la rettifica richiede rotazioni grandi (dy e B efficace peggiori). Sconsigliata.

## C) Frontale stereo invariata + 2 laterali mono a ±65°
- Lente laterale 90° HFOV (f 640, 64° vert.): copre 20°..110° per parte. Totale ±110° = 220° (>=210). Sovrapposizione con la frontale (±26° rett., ±29,8° grezza): ~10° (6° sul rettificato). Con 80° basterebbe a ±105. Con 120° a ±65: 5..125° (sovrapp. 25°).
- Distanza laterali dal piano strada (h 0,828 m, f 640, pitch errato di 0,5°): Z=2 m +5 cm (2,5%); 4 m +18 cm (4,6%); 8 m +75 cm (9,3%). Contatto a terra sbagliato di 2 px: 0,4% / 0,8% / 1,6%. Dunque il pitch domina: serve pitch noto a <0,1° (allora 2 m 0,5%, 4 m 0,9%, 8 m 1,9%). Attenzione: per camera orientata a 65°, rollio della bici (inclinazione) entra al sin65=0,9 nel pitch della laterale: con IMU va compensato per fotogramma, e strada non piana/oggetto non a terra rompono la stima. Il metodo regge solo come "tenere d'occhio", non per frenare.
- Mini coppia stereo per lato (B 100 mm fore-aft, B_eff 0,9B, f 640, Δd .25-.5): 2 m 1,7-3,4 cm; 4 m 6,9-13,8 cm (1,7-3,5%); 8 m 28-55 cm (3,5-6,9%). Meglio del piano strada oltre 4 m (e senza ipotesi sul terreno), ma raddoppia camere (4 laterali) e carico depth. Pi 5 ha solo 2 CSI: le laterali vanno su USB3/altra scheda o Camarray.
Conviene: laterali mono + piano strada (basta per segmenti che entrano nel corridoio 0-5 m) con velocità dal tracciamento in immagine; mini stereo solo se serve distanza precisa >4 m.

## D) Tre camere (centrale + 2)
Coppie: C-L e C-R (baseline B1 ~0,1 m ciascuna se L, R a ±0,1 m dal centro) e L-R (0,2 m, la attuale). Tre coppie dallo stesso rig frontale = stesso campo (non allarga); allargano solo se L e R sono lenti larghe/ruotate: allora la stereo C-L copre la zona sovrapposta laterale con B 0,1-0,2 m (fino ~±45° usabile). Costo: 3a camera (3a porta, il Pi 5 ha 2 CSI), 3 sync, +depth per ogni coppia (+50-100% tempo). Peggiora i tempi (vincolo D023) e non porta ±105°.

## Sincronizzazione (OV9281 global shutter 30 fps, v = 25 km/h = 6,94 m/s)
| sfasamento | avanzamento | dx (X 2 m, Z 10 m) | dy (suolo, Z 10 m) | rotazione 10°/s / 30°/s |
|---|---|---|---|---|
| ±16,7 ms (peggio, nearest frame) | 116 mm | 3,0 px (12% disp. 25,8) | 1,26 px | 3,8 / 11,5 px |
| 8,3 ms (medio) | 58 mm | 1,5 px | 0,63 px | 1,9 / 5,7 px |
| 1 ms | 7 mm | 0,18 | 0,08 | 0,23 / 0,69 |
| 0,045 ms (rpicam --sync, misurato #001) | <0,4 mm | 0,01 | 0 | 0,01 / 0,03 |
- Solo timestamp senza controllo di fase = 0..33 ms di sfasamento: INSUFFICIENTE (rompe dy<1 px e Δd 0,25). Serve fase agganciata <~1 ms: rpicam --sync (CSI su Pi 5) lo dà (≤0,045 ms misurato). Camarray/SBS (una scheda, un CSI): sincro hardware, ~0. Camere USB (UVC): clock separati, timestamp d'arrivo con jitter ms, nessuna fase: tipico 8-16 ms medio -> inaccettabile per stereo; per le laterali mono (nessuna stereo) invece va bene (116 mm a 25 km/h su oggetto vicino, trascurabile) purché il fotogramma sia datato con t_ms comune.

## Calibrazione laterali (per unità)
Serve: intrinseche + distorsione (fisheye: modello Kannala/equidistante, scacchiera a varie inclinazioni, 20+ pose, RMS<0,5 px, hold-out) = da banco, una volta per esemplare di lente; posa rispetto alla coppia: yaw/pitch/roll (R) + traslazione (nota da CAD ±5 mm; per la mono basta). Per mono-piano-strada la posa deve avere pitch/roll <0,1° rispetto alla strada: si può stimare IN CORSA (orizzonte/piano suolo, punto di fuga laterale, flusso ottico vs ruota/IMU) e la sovrapposizione 6-10° con la frontale fa da vincolo di scala/yaw (matching punti con la stereo di cui si conosce la profondità). La lente: lezione 08/12 (set nuovo senza scacchiera = ROSSO): intrinseche fisheye NON si stimano in corsa in modo affidabile, quindi scacchiera una volta per ogni unità/lente.

## Raccomandazione
1. Il costo meno caro per migliorare di più: frontale invariata (non si tocca profondità né tempi) + 2 laterali MONO 90-100° a ±65° (copertura 220°, sovrapposizione ~10°), segmentazione sul laterale a bassa frequenza e ridotta (es. 320x200, ~1/3 costo). Niente 180° fisheye sulla coppia: risoluzione e profondità /3, stereo morta oltre ±70°, riallenare tutto.
2. Laterali su USB/altra scheda (il Pi 5 ha 2 CSI occupati): sync non critica per mono, ma serve t_ms comune; la frontale resta su rpicam --sync.
3. Distanza laterale col piano strada solo con pitch <0,1° e compensazione rollio IMU; usare come allarme, non per frenare. Mini stereo laterale solo se serve >4 m.
4. Prima di comprare: verificare porta PCIe/USB3 libere e tempo CPU (budget D023); calibrazione per unità, scacchiera.
