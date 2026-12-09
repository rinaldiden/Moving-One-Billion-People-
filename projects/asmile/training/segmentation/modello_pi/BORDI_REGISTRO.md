# Bordi netti della segmentazione di Asmile — registro (06/12)

Daniele 06/12: "vai a fondo e miglioriamo piu' possibile i bordi netti dei segmenti, senza perdere ms e senza aumentare i calcoli
nel Raspi di Asmile" e poi (video v3, panchina a nuvola) "alleniamo Asmile a vedere con contorni belli puliti come il SAM 3 del maestro".
Vincolo: stessa rete (ddrnet23slim_r4), stesso ingresso 512x288, stessi parametri e MAC; si allena SOLO una COPIA partendo da
round4 c1 (in uso, mai toccato); niente Pi, niente export in uso. Tutto in `~/.asmile_seg_models/pi/bordi/`.

## Script (tutti in questa cartella)
- `bordi_etichetta_hr.py` — SAM 3 rifatto (stesse frasi e regole di etichetta_sam3.py) e SALVATO a 1152x648: test fisso 1 su 3
  (220), test vero 1 su 4 (312), train di c1 1 su 4 (802 su 5012). 4,4 s/fotogramma, lucchetto comune. Il 512x288 in uso e'
  esattamente il NEAREST di queste etichette (accordo 1,000 dopo `allinea`, che riporta le correzioni di Daniele).
- `bordi_misura.py` — F dei bordi (tolleranza 2/3/6 px a 1152x648), IoU di fascia (Cheng 2021, 3 px), IoU, "BF3 presi" (solo
  oggetti presi, IoU >= 0,5: separa contorno brutto da oggetto mancato), errori grossi (confusioni fra macro, edifici->veicolo,
  IoU panchina...). Varianti: bordo (come sul Pi), logit_hr, oracolo (SAM 3 -> 512 nearest -> su), oracolo_area, hr_in.
- `bordi_train.py` + `bordi_prova.sh` — copia da c1 (o --da), MPS con tetto memoria e lucchetto di SAM 3 tenuto per tutto
  l'allenamento; poi test fisso + test vero + linea a occhio + bordi + cancello confronta.py contro `c1_rif` (c1 rimisurata
  nello stesso ambiente: macro 0,468, persona 0,247, linea 0,316, sicurezza identica a quella salvata).
- `bordi_visivo.py` — i 24 fotogrammi del coordinatore (151327, 114254; mai nel train): SAM 3 in cache, misura e immagini.
- `bordi_tempo.py` (latenza a blocchi alterni + parametri/MAC dal grafo), `bordi_tabella.py` (tabelle qui sotto).

## 1. Misura di partenza (c1, 532 fotogrammi: fisso 220 + vero 312; tutti i numeri a 1152x648)
SCOPERTA: le maschere di SAM 3 NON si toccano. Fra auto e strada, strada e muro resta una FESSURA di 'ignora' larga 2-12 px:
il 94% dei contorni di persone e veicoli tocca una fessura, e a 512x288 l'1,8% dei pixel (tutti sui bordi) e' 'ignora'.
Quindi c1 non ha MAI avuto nella perdita il pixel di bordo, e una misura ingenua (bordi vicini a 'ignora' esclusi) da' numeri
falsi (BF3 veicolo 0,07). La misura qui riempie le fessure (<= 6 px) con la classe piu' vicina (bordo a meta' fessura) e conta
giusto un bordo predetto dentro la fessura; le zone di 'ignora' larghe restano fuori.

| gruppo | Asmile c1 (come a bordo) BF3 / bIoU | logit bilineari a 1152 | ORACOLO 512 nearest BF3 / bIoU | oracolo 512 maggioranza | BF3 solo oggetti presi |
|---|---|---|---|---|---|
| persona | 0,308 / 0,194 | 0,306 | 0,999 / 0,619 | 0,998 / 0,810 | 0,466 |
| veicolo | 0,406 / 0,235 | 0,406 | 0,999 / 0,630 | 0,999 / 0,813 | 0,516 |
| bici | 0,162 / 0,054 | 0,160 | 0,997 / 0,584 | 0,997 / 0,781 | 0,435 |
| palo/ostacolo | 0,282 / 0,144 | 0,281 | 0,999 / 0,587 | 0,998 / 0,796 | 0,502 |
| marciapiede/cordolo | 0,270 / 0,126 | 0,270 | 0,993 / 0,536 | 0,995 / 0,770 | 0,454 |
| strada | 0,300 / 0,205 | 0,301 | 0,994 / 0,543 | 0,995 / 0,770 | 0,352 |
| muro | 0,330 / 0,221 | 0,328 | 0,999 / 0,602 | 0,998 / 0,799 | 0,365 |
| tutte le classi | 0,457 | 0,460 | 0,998 | 0,997 | - |
(BF6 c1 tutte 0,610. BF3 tutte per parte: fisso 0,479, vero giorno 0,488, vero sera 0,411. Dettagli: bordi/misura_c1.json.)
- RISOLUZIONE vs MODELLO: un modello perfetto a 512x288 fa BF3 0,998 -> l'errore di risoluzione e' ~0; e' TUTTO modello
  (coerente col coordinatore: 24 fotogrammi, F 5 px 0,30 contro 1,00 dell'oracolo 512 e 0,72 dell'oracolo 128x72).
- Anche sugli oggetti PRESI il contorno e' a meta' (BF3 0,35-0,52): non sono solo oggetti mancati, sono contorni a onda/nuvola.
- Errori grossi c1: marciapiede/cordolo -> strada 73% dei pixel (anche per la regola "pavimento percorribile"), strisce -> strada
  54%, edifici/muri -> veicolo 0,5% (raro nel test: i "palazzi blu" del video sono casi singoli), panchina IoU 0,35, edifici 0,36.
- c1 con ingresso 1152x648 sul Mac (candidato maestro per la distillazione): PEGGIO (BF3 tutte 0,360, persona IoU 0,21):
  la rete non e' fatta per quella scala -> scartato come maestro, resta solo SAM 3.

## 2. Prove (copia, una alla volta, da c1; 1500-3000 passi x 12, 4-16 min MPS ciascuna)
Ricetta comune = come c1 (CE pesata, testa ausiliaria, augment, campionamento, peso bordi 2 banda 3), lr poly.
| prova | cosa cambia |
|---|---|
| k0_controllo | niente: solo altri 1500 passi (misura il rumore del riallenare) |
| k1_riempi | (a) fessure SAM 3 riempite (<= 3 px a 512) -> il bordo entra nella perdita |
| k2_lovasz | (b) + Lovasz-softmax 0,5 |
| k3_forte_kd | (b) riempi + peso bordi 6 banda 2, lr 0,005, 3000 passi + distillazione da c1 LONTANO dai bordi (kd 1) |
| k5_soft_kd | (a)+(c) come k3 + etichette MORBIDE da SAM 3 1152x648 (area-averaging, 802 fotogrammi del train) |
| k6_rif_testa | corpo congelato, si allena solo testa 1/8 + rifinitura 1/4 (93 k parametri), riempi + morbide + peso bordi 6, AdamW 0,003 |
| k6b_rif_testa_seme1 | k6 ripetuto con un altro seme (rumore) |
| k7_k3_poi_testa | k3 e poi la ricetta k6 |

Bordi (BF3 / bIoU, tutti i 532 fotogrammi, fp32):
| prova | persona | veicolo | bici | palo_ostacolo | marciapiede_cordolo | strada | muro | tutte | BF3 presi persona/veicolo/palo |
|---|---|---|---|---|---|---|---|---|---|
| c1_rif | 0.308 / 0.194 | 0.406 / 0.235 | 0.162 / 0.054 | 0.282 / 0.144 | 0.270 / 0.126 | 0.300 / 0.205 | 0.330 / 0.221 | 0.457 | 0.466/0.516/0.502 |
| k0_controllo | 0.309 / 0.197 | 0.443 / 0.257 | 0.157 / 0.054 | 0.294 / 0.151 | 0.265 / 0.124 | 0.317 / 0.218 | 0.342 / 0.234 | 0.465 | 0.476/0.537/0.527 |
| k1_riempi | 0.309 / 0.196 | 0.437 / 0.253 | 0.151 / 0.054 | 0.290 / 0.150 | 0.254 / 0.122 | 0.316 / 0.217 | 0.340 / 0.234 | 0.465 | 0.476/0.528/0.525 |
| k2_lovasz | 0.311 / 0.198 | 0.433 / 0.251 | 0.174 / 0.056 | 0.292 / 0.150 | 0.254 / 0.122 | 0.310 / 0.212 | 0.342 / 0.232 | 0.464 | 0.476/0.529/0.526 |
| k3_forte_kd | 0.301 / 0.194 | 0.431 / 0.250 | 0.161 / 0.059 | 0.288 / 0.150 | 0.254 / 0.125 | 0.317 / 0.215 | 0.337 / 0.231 | 0.466 | 0.475/0.534/0.521 |
| k5_soft_kd | 0.309 / 0.195 | 0.427 / 0.250 | 0.149 / 0.044 | 0.290 / 0.151 | 0.250 / 0.124 | 0.329 / 0.225 | 0.337 / 0.232 | 0.465 | 0.459/0.526/0.518 |
| k6_rif_testa | 0.322 / 0.196 | 0.437 / 0.245 | 0.169 / 0.053 | 0.296 / 0.152 | 0.247 / 0.122 | 0.320 / 0.217 | 0.341 / 0.228 | 0.477 | 0.488/0.535/0.547 |
| k6b_rif_testa_seme1 | 0.318 / 0.194 | 0.435 / 0.248 | 0.179 / 0.056 | 0.299 / 0.154 | 0.251 / 0.124 | 0.324 / 0.218 | 0.345 / 0.226 | 0.479 | 0.481/0.533/0.549 |
| k7_k3_poi_testa | 0.312 / 0.191 | 0.449 / 0.252 | 0.183 / 0.057 | 0.300 / 0.156 | 0.248 / 0.123 | 0.325 / 0.218 | 0.346 / 0.230 | 0.481 | 0.489/0.550/0.546 |


Cancello (test fisso di confronta.py + sicurezza + test vero + linea a occhio):
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| c1_rif | 0.468 | 0.247 | 0.316 | 0.927 | 0.880 | 0.804 | 0.438 | 0.713 | 0.59 | 0.1811 | 0.672/0.5086 | 7/8 (0.0545) 3/3 (0.1193) | 0.0054 | 0.3527 | riferimento |
| k0_controllo | 0.466 | 0.231 | 0.328 | 0.928 | 0.881 | 0.802 | 0.444 | 0.787 | 0.59 | 0.1496 | 0.6774/0.5303 | 7/8 (0.0673) 3/3 (0.1149) | 0.0033 | 0.3619 | PEGGIO |
| k1_riempi | 0.465 | 0.230 | 0.330 | 0.928 | 0.879 | 0.801 | 0.442 | 0.7963 | 0.59 | 0.1559 | 0.6772/0.5309 | 7/8 (0.0636) 3/3 (0.1106) | 0.0033 | 0.3609 | PEGGIO |
| k2_lovasz | 0.467 | 0.230 | 0.352 | 0.927 | 0.878 | 0.799 | 0.448 | 0.7963 | 0.59 | 0.148 | 0.6769/0.5407 | 7/8 (0.0655) 3/3 (0.102) | 0.0036 | 0.3627 | PEGGIO |
| k3_forte_kd | 0.484 | 0.247 | 0.396 | 0.930 | 0.891 | 0.807 | 0.451 | 0.7315 | 0.564 | 0.115 | 0.6766/0.516 | 7/8 (0.0582) 3/3 (0.1408) | 0.0034 | 0.3837 | MEGLIO |
| k5_soft_kd | 0.469 | 0.231 | 0.307 | 0.931 | 0.890 | 0.808 | 0.433 | 0.7222 | 0.564 | 0.178 | 0.6768/0.4617 | 7/8 (0.04) 3/3 (0.1121) | 0.0045 | 0.3782 | PEGGIO |
| k6_rif_testa | 0.465 | 0.251 | 0.287 | 0.928 | 0.890 | 0.802 | 0.442 | 0.6944 | 0.564 | 0.1276 | 0.673/0.5159 | 7/8 (0.0455) 3/3 (0.1063) | 0.0031 | 0.3588 | UGUALE |
| k6b_rif_testa_seme1 | 0.464 | 0.261 | 0.277 | 0.928 | 0.889 | 0.802 | 0.441 | 0.6667 | 0.59 | 0.1512 | 0.6696/0.5162 | 7/8 (0.0364) 3/3 (0.0977) | 0.0039 | 0.3523 | PEGGIO |
| k7_k3_poi_testa | 0.482 | 0.250 | 0.377 | 0.931 | 0.894 | 0.805 | 0.456 | 0.6759 | 0.538 | 0.0913 | 0.6775/0.5276 | 7/8 (0.0382) 3/3 (0.1164) | 0.0027 | 0.3983 | PEGGIO |

Lettura:
- NESSUNA perdita/etichetta sposta davvero i bordi: BF3 'tutte' 0,457 -> 0,465 (solo riallenare, k0) -> massimo 0,481 (k7).
  Riempire le fessure, Lovasz, peso bordi forte, etichette morbide di SAM 3: differenze entro +-0,01 dal controllo k0.
- L'unica cosa che da' qualcosa e' la testa allenata da sola sui bordi (k6/k6b: +0,02 riproducibile, oggetti presi
  palo +0,045, persona +0,02): la rifinitura a 1/4 ha ancora un po' di margine, il corpo no.
- Ma i bordi piu' stretti tolgono pixel di 'pericolo': k6b e k7 PEGGIO al cancello (pericolo nel corridoio 0,713 -> 0,667/0,676,
  linea di stop 0,316 -> 0,277, stop di Daniele 0,59 -> 0,538 in k7). k6 passa (UGUALE) solo col seme 0: cancello fragile.
- k3 (MEGLIO: media 0,484, linea di stop 0,396, falsi allarmi 0,181 -> 0,115, persona ferma 0,247) e' un buon riallenamento ma
  NON migliora i bordi (+0,009): non e' quello che Daniele ha chiesto qui; resta da valutare come copia "segnaletica".
- Persona sul test fisso cala di 0,016 in quasi tutti i riallenamenti senza kd (k0, k1, k2, k5): la kd da c1 lontano dai bordi la tiene.

## 3. (d) testa di raffinamento ri-parametrizzabile, (e) post-processing
- (e) Il grafo ONNX in uso fa GIA' logit -> bilineare a 512x288 -> argmax (esporta.py ConArgmax): il "nearest" non c'e'.
  Logit bilineari fino a 1152x648 invece del salto 512 -> 1152: BF3 0,457 -> 0,460 (niente) e a bordo la catena usa la
  mappa 512x288. Nessun post-processing quasi gratis da proporre.
- (d) Non fatta: la rete ha gia' la rifinitura 1/4 (rif_feat/rif_out); k6 mostra che allenarla da sola da' +0,02. Rami
  RepVGG da fondere cambierebbero solo l'ottimizzazione di quella stessa testa: guadagno atteso sotto il +0,02 misurato.

## 4. Stessi ms (misurato)
c1 int8 e k6 int8: stessi parametri 5 715 777, stesse MAC delle Conv 2,701 G, 163 nodi, stessi operatori.
Latenza Mac CPU 4 thread, blocchi alterni, 300 corse: c1 p50 11,19 ms (p95 11,37), k6 p50 11,24 ms (p95 11,40) = rumore.
Pi 5: NON VERIFICATO sul Pi (niente ssh per regola); stesso grafo -> stessi ms attesi.
int8 ~ fp32: accordo pixel k3 0,9545, k6 0,9499 (c1 0,9388); BF3 'tutte' int8 c1 0,456, k3 0,462, k6 0,473 (= fp32).
24 fotogrammi del coordinatore (int8): BF3 'tutte' c1 0,475 -> k6 0,493, ma veicolo 0,336 -> 0,297 e persona 0,434 -> 0,430.

## 5. Candidato: NO
Nessuna copia migliora i bordi in modo netto senza peggiorare niente: l'unico guadagno (+0,02 BF3, k6) e' piccolo, a occhio si
vede appena (contorni un po' meno a onde, stesse macchie), e lo stesso allenamento con un altro seme peggiora linea di stop e
pericolo nel corridoio. Asmile in uso resta round4 c1. Confronto visivo per Daniele (SAM 3 | Asmile oggi | copia k6, 8
fotogrammi dei giri 151327 e 114254): `~/Desktop/asmile_bordi_prima_dopo/`. ONNX delle copie (solo prova, mai in uso):
`~/.asmile_seg_models/pi/bordi/onnx/`.

## 6. Cosa resta (perche' i bordi restano a macchie)
- La causa e' la rete, non i dati ne' la risoluzione: semantica a 1/8 (64x36) + una rifinitura 1/4 piccola. Con stessa
  rete e stessi ms il margine dimostrato e' ~+0,02. Per contorni "come SAM 3" serve una testa piu' capace ai bordi (es. la
  r2 a 1/2 gia' scritta in reti.py: +0,3 GFLOP, ~+10% ms) o un'altra rete: e' una scelta di Daniele (costa ms).
- Etichette SAM 3: le fessure fra maschere vanno chiuse alla fonte (in etichetta_sam3.py, prima del NEAREST) per tutti gli
  allenamenti futuri; da sole non spostano i bordi ma tolgono l'1,8% di pixel mai allenati.
- SAM 3 a piena risoluzione su tutto il train (oggi 802/5012; ~5 h di SAM 3) e sui giri non etichettati: con questa rete
  non promette di piu' (k5 = k3), servirebbe con una testa piu' capace.
- k3 come copia per la segnaletica (linea di stop 0,316 -> 0,396, falsi allarmi giu') va guardato a parte: stop di Daniele
  0,59 -> 0,564 (1 evento su 39) e pericolo 0,713 -> 0,731.

## 7. 08/12 — COPIA con la testa r2 a 1/2 (Daniele: VIA, ~+10% di calcolo sul Pi accettato)
Obiettivo: contorni esatti come SAM 3 e insieme i casi visti da Daniele nei video v1.1 (registro_correzioni_video.md). Solo Mac,
c1 in uso e il suo export mai toccati; copie in `~/.asmile_seg_models/pi/bordi/runs/`, ONNX di prova in `bordi/onnx/`.

### Cosa e' cambiato nel codice
- `etichetta_sam3.py`: **fessure chiuse alla fonte** (`chiudi_fessure`, prima del NEAREST): 'ignora' a <= 6 px (a 1152x648) da un
  pixel valido -> classe valida piu' vicina; restano 'ignora' le zone larghe e SEMPRE la bici (ego/guaina). Stesso risultato di
  `bordi_misura.riempi` (accordo 1,000). Vale per tutte le etichette future (e per bordi_etichetta_hr.py che importa dipingi).
- SAM 3 a 1152x648 su **tutto il train**: 5012/5012 (prima 802), 4030 nuovi in 4 h 39 min (4,16 s/fotogramma), lucchetto comune.
  Accordo grezzo col 512 in uso < 0,9 nel 38% dei fotogrammi nuovi come nei vecchi (36%): sono le correzioni di Daniele del
  512 (pavimento percorribile = strada...), che `allinea` riporta (classi dal 512, bordi dal 1152).
- `bordi_extra_0812.py`: 82 fotogrammi delle correzioni di Daniele (165941 stop a terra f1086-1161 e notte f2246-2374; 171444
  STOP dipinti f830-860, fioriera f665-695, tronchi f324-354, persona f755-785) con SAM 3 (+ frase della linea di stop). I .h264
  sono su TeraBox e lo scarico va a ~5,8 MB/min (pacco p02 da 3 GB = ~9 h, vedi 'Cosa resta'): ingresso VERO della rete (512x288) preso dalla colonna
  destra del video v11 (fatto dal grezzo, h264 crf 18), ingrandito a 1152x648 per SAM 3. Controllo a occhio: SAM 3 giusto (auto vere,
  fioriera, pali, linea di stop da f1128).
- `reti.py`: `ddrnet23slim_r2b` (correzione a 1/2 con contesto 1x1-3x3-1x1, stesso costo). `bordi_train.py`: `--rete`, `--lr-nuova`,
  `--loss-hr` (perdita sui bordi a 1152x648 con grid_sample: 4000 punti vicino ai bordi + 1000 a caso), `--extra`; logger02 hr
  (932x524) portato a 1152x648. `bordi_classi.py` (fioriera, linea di stop, cartello stop, persona su prova+val).
  `esporta.py`: ASMILE_ESPORTA_DIR (copie di prova mai accanto all'export in uso).
- Rigioco: `training/virtuale/rigioca_copia_seg.py` (classi della copia sugli stessi fotogrammi e stessa stereo; dal grezzo o, se
  il .h264 manca, dalla colonna del video v11/v4) + `ASMILE_RICCA=<tag>` in asmile_nuovo.py / video_asmile_nuovo.py.
  Controllo: c1 dal grezzo = catena di bordo 1,0000; c1 dal video v11 0,948 (165941), 0,949 (171444), dal v4 0,981 (155957).

### Prove (una alla volta, MPS, ricetta k3: riempi 3, peso bordi 6 banda 2, lr 0,005, kd 1 da c1 lontano dai bordi)
| prova | cosa |
|---|---|
| r2a_k3 | r2 (reti.py), lr nuova x5, 3000 passi, etichette hr solo dove c'erano (982) |
| r2b_k3 | r2b (correzione con contesto), resto come r2a |
| r2c_hr_lungo | r2, 6000 passi, + loss-hr 1 + 82 fotogrammi di Daniele x6 (hr 982 + extra) |
| f1_r2_hrpieno | r2, 10000 passi (47 min), loss-hr 1 + extra, **hr su tutto il train (5094)**, seme 0 |
| f1s1_r2_hrpieno | f1 con seme 1 (rumore) |

| prova | persona | veicolo | bici | palo_ostacolo | marciapiede_cordolo | strada | muro | tutte | BF3 presi persona/veicolo/palo |
|---|---|---|---|---|---|---|---|---|---|
| c1_rif | 0.308 / 0.194 | 0.406 / 0.235 | 0.162 / 0.054 | 0.282 / 0.144 | 0.270 / 0.126 | 0.300 / 0.205 | 0.330 / 0.221 | 0.457 | 0.466/0.516/0.502 |
| r2a_k3 | 0.324 / 0.205 | 0.417 / 0.241 | 0.181 / 0.070 | 0.295 / 0.153 | 0.254 / 0.125 | 0.322 / 0.219 | 0.343 / 0.231 | 0.472 | 0.481/0.534/0.529 |
| r2b_k3 | 0.300 / 0.195 | 0.423 / 0.243 | 0.178 / 0.067 | 0.287 / 0.150 | 0.256 / 0.125 | 0.321 / 0.220 | 0.336 / 0.230 | 0.465 | 0.473/0.534/0.522 |
| r2c_hr_lungo | 0.324 / 0.197 | 0.443 / 0.242 | 0.176 / 0.061 | 0.316 / 0.166 | 0.263 / 0.129 | 0.337 / 0.226 | 0.352 / 0.237 | 0.486 | 0.494/0.573/0.556 |
| f1_r2_hrpieno | 0.352 / 0.215 | 0.474 / 0.262 | 0.200 / 0.076 | 0.324 / 0.168 | 0.271 / 0.132 | 0.348 / 0.229 | 0.365 / 0.238 | 0.497 | 0.523/0.593/0.571 |
| f1s1_r2_hrpieno | 0.335 / 0.203 | 0.468 / 0.261 | 0.202 / 0.075 | 0.317 / 0.165 | 0.276 / 0.133 | 0.351 / 0.234 | 0.364 / 0.240 | 0.495 | 0.505/0.577/0.572 |

| prova | media macro | persona | linea_stop | ostacolo | veicolo | strada | marc/cordolo | pericolo corridoio | stop Daniele | falsi allarmi | persona t.vero g/s | linea a occhio g/s (falsi/img) | edifici->veicolo | panchina IoU | cancello |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| c1_rif | 0.468 | 0.247 | 0.316 | 0.927 | 0.880 | 0.804 | 0.438 | 0.713 | 0.59 | 0.1811 | 0.672/0.5086 | 7/8 (0.0545) 3/3 (0.1193) | 0.0054 | 0.3527 | riferimento |
| r2a_k3 | 0.466 | 0.251 | 0.286 | 0.930 | 0.877 | 0.804 | 0.435 | 0.7407 | 0.564 | 0.1748 | 0.681/0.5482 | 7/8 (0.0418) 3/3 (0.1149) | 0.0071 | 0.3547 | PEGGIO |
| r2b_k3 | 0.475 | 0.249 | 0.351 | 0.930 | 0.884 | 0.808 | 0.430 | 0.713 | 0.59 | 0.178 | 0.6779/0.5083 | 7/8 (0.0509) 3/3 (0.0891) | 0.0054 | 0.3703 | MEGLIO |
| r2c_hr_lungo | 0.487 | 0.269 | 0.377 | 0.930 | 0.894 | 0.808 | 0.455 | 0.75 | 0.59 | 0.1701 | 0.676/0.5055 | 7/8 (0.0473) 3/3 (0.1724) | 0.0062 | 0.3615 | MEGLIO |
| f1_r2_hrpieno | 0.486 | 0.257 | 0.379 | 0.930 | 0.901 | 0.806 | 0.446 | 0.7593 | 0.564 | 0.1449 | 0.6967/0.5669 | 7/8 (0.0473) 3/3 (0.1178) | 0.0055 | 0.4021 | MEGLIO |
| f1s1_r2_hrpieno | 0.476 | 0.252 | 0.328 | 0.930 | 0.902 | 0.812 | 0.444 | 0.713 | 0.59 | 0.1575 | 0.6823/0.5311 | 7/8 (0.0364) 3/3 (0.1006) | 0.0046 | 0.3648 | MEGLIO |

Altre misure (fp32 salvo dove detto):
| | c1 | r2c | f1 | f1s1 |
|---|---|---|---|---|
| fioriera IoU (212 img prova+val con fioriera) / su tutte 1393 | 0,225 / 0,180 | 0,255 / 0,205 | 0,195 / 0,160 | 0,259 / 0,212 |
| linea di stop a terra IoU (5 img) / su tutte | 0,492 / 0,315 | 0,524 / 0,376 | 0,536 / 0,379 | 0,468 / 0,328 |
| cartello stop IoU (4 img) | 0,017 | 0,094 | 0,196 | 0,040 |
| test vero persona giorno / sera | 0,672 / 0,509 | 0,676 / 0,506 | 0,697 / 0,567 | 0,682 / 0,531 |
| 24 fotogrammi del coordinatore (mai nel train, int8) BF3 tutte / veicolo / persona | 0,475 / 0,336 / 0,434 | 0,507 / 0,378 / 0,459 | 0,519 / 0,398 / 0,487 | 0,516 / 0,387 / 0,478 |
| accordo int8 / fp32 | 0,939 | 0,957 | 0,956 | 0,958 |
(lo 0,118 della fioriera nel registro delle correzioni non si rifa': stesso richiamo 0,276 = 26,9%, IoU 0,225 / 0,180.)

Latenza (bordi_tempo.py, Mac CPU 4 thread, int8, blocchi alterni, 300 corse, Mac fermo): c1 p50 12,63 ms (p95 13,33),
r2 f1s1 14,60 (15,88), f1 14,54 (15,71) = **+15,6%** (oltre il +10% accettato). MAC delle Conv 2,701 G -> 2,975 G (+10,1%),
parametri 5 715 777 -> 5 723 307, nodi 163 -> 171, stessi operatori. Il di piu' rispetto alle MAC viene da Resize/Concat a 256x144
(61 canali). Pi 5: NON VERIFICATO (niente ssh).

Rigioco v1.1c (catena di bordo, stesse regole; frenate di Daniele prese / falsi allarmi / emergenze). Banco 5 giri (114254, 171330,
173452, 151327 dal grezzo; 155957 dalla colonna del video v4) e i due giri corretti (dalla colonna del video v11: base = c1 sullo
STESSO ingresso compresso; i fotogrammi di Daniele sono nell'allenamento della copia: su questi giri la copia NON e' tenuta da parte):
| | c1 | r2c | f1 | f1s1 |
|---|---|---|---|---|
| banco 5 giri (60 frenate) | 31 / 78 / 8 | 28 / 78 / 7 | 32 / 78 / 8 | 32 / 82 / 7 |
| 165941 (8 frenate) | 4 / 14 / 1 | 4 / 7 / 0 | 4 / 12 / 2 | 4 / 11 / 2 |
| 171444 (6 frenate) | 5 / 14 / 0 | 4 / 11 / 0 | 5 / 11 / 0 | 4 / 11 / 0 |
Nei punti di Daniele (video v11d = f1s1): la linea di stop a terra di 165941 ora c'e' nella segmentazione da f1116 (149 -> 5055 px,
c1: 0) ma la regola dello stop NON scatta (resta S8); 02:29.7 torna l'emergenza E1 'veicolo 3,4 m' (muretto di notte); tronchi f339
ancora 'veicolo 1,6 m' (B1); fioriera, persona->auto, STOP non nostri: niente come prima.

Lettura:
- La r2 come scritta (correzione 1x1) da' poco in 3000 passi (+0,015); la r2b con contesto quasi non si usa (delta 1%). Conta
  ALLENARE PIU' A LUNGO con la perdita a 1152 e le etichette SAM 3 piene: 0,457 -> 0,486 (6000 passi, hr parziali) -> 0,497 /
  0,495 (10000 passi, hr piene, due semi). Veicolo +0,06-0,07, persona +0,03-0,04, oggetti presi persona/veicolo +0,04-0,08.
- I bordi si ripetono col seme; il CANCELLO no: f1 perde uno stop di Daniele (0,59 -> 0,564, 1 su 39) e guadagna linea di stop
  (0,379) e pericolo (0,759); f1s1 tiene tutto (stop 0,59, pericolo 0,713) con linea di stop solo +0,012.
- A occhio (immagini): contorni un po' meno a onde e meno macchie isolate, ma restano le macchie e i pezzi sbagliati (maniglia/vetrina
  come persona/veicolo, serranda persa): lontanissimi da SAM 3 (BF3 0,50 contro 0,998 dell'oracolo 512).

### Candidato: NO
Bordi meglio ma non "nettamente" (+0,04 BF3, ~8%; a occhio piccolo), cancello fragile col seme (stesso allenamento: seme 0 perde
uno stop di Daniele), rigioco senza guadagno sulle frenate (banco 31 -> 32 prese, falsi 78 -> 78/82; 165941 emergenze 1 -> 2,
171444 prese 5 -> 4 con f1s1), +15,6% di ms sul Mac (MAC +10%). Asmile resta round4 c1. La copia migliore da guardare e' f1s1
(`bordi/runs/f1s1_r2_hrpieno`, `bordi/onnx/asmile_seg_ddrnet23slim_r2_512x288_61cl_f1s1_r2_hrpieno_int8.onnx`, solo prova).
Immagini prima/dopo: `~/Desktop/asmile_bordi_prima_dopo_0812/` (coordinatore_mai_visti: SAM 3 | c1 | f1s1 | f1; correzioni_daniele:
SAM 3 | c1 | f1s1, fotogrammi allenati). Video: `asmile-loggers/_confronti_v11/<giro>_v11d.mp4` (+ .md con le correzioni prima/dopo).

### Cosa resta
- Bordi "come SAM 3": con questa rete + testa a 1/2 il margine misurato e' ~+0,04. Il prossimo passo vero e' un'altra rete o una
  testa a 1/2 con caratteristiche piu' ricche (non solo 16 canali dall'immagine): costa ms, decide Daniele.
- Linea di stop a terra di 165941: la copia la segmenta (sui fotogrammi insegnati) ma la geometria dello stop (>= 1 m sul piano,
  distanza) non la prende: e' la regola/la distanza, da guardare in asmile_nuovo.riga_trasversale, non la segmentazione.
- I .h264 di 165941/171444 restano solo su TeraBox (pacco p02, 3055 MB). Lo scarico (6 connessioni, ~5,8 MB/min in tutto) era
  arrivato a 2718 MB in 7 h 50 min quando l'ho fermato e cancellato il file parziale per ERRORE (stima sbagliata del tempo che
  restava): da rifare da zero (terabox/riscarica.py sessioni asmile-001 20261207 ...). Per questo rigioco e fotogrammi insegnati di
  quei giri vengono dal video v11 compresso.

## 8. 09/12 — COPIA c1-stessa-rete allenata a lungo (g1) + regole v1.1e (linea di stop a terra, forma del veicolo)
Daniele 09/12 "esegui": insegnare la linea di stop a terra alla regola, tronchi e muretto di notte letti come veicolo. Lezione del 08/12:
conta allenare a lungo con SAM 3 pieno a 1152x648, non la testa r2. Quindi: STESSA rete di c1 (ddrnet23slim_r4, niente r2), stessa ricetta
di f1 (riempi 3, peso bordi 6 banda 2, lr 0,005, 10000 passi x 12, kd 1 da c1, loss-hr 1, hr su tutto il train 5094 + 82 fotogrammi di
Daniele x6; la linea di stop del train e' gia' campionata x6 da C1_SOVRA), due semi. Copie in `bordi/runs/g1s0_c1_hrpieno`,
`g1s1_c1_hrpieno` (43,5 min ciascuna), ONNX di prova in `bordi/onnx/..._g1s{0,1}_c1_hrpieno_{fp32,int8}.onnx`. c1 e il suo export mai toccati.
Script: `bordi/g1_due_semi.sh`, `bordi/g1_dopo.sh` (export + classi della copia sui 7 giri con rigioca_copia_seg.py).

### Segmentazione (cancello, bordi, classi; fp32)
| | c1 | f1s1 (r2, 08/12) | g1s0 | g1s1 |
|---|---|---|---|---|
| media 12 macro (test fisso) | 0,468 | 0,476 | 0,484 | 0,489 |
| persona (fisso) / test vero giorno-sera | 0,247 / 0,672-0,509 | 0,252 / 0,682-0,531 | 0,263 / 0,690-0,541 | 0,281 / 0,688-0,539 |
| linea_stop macro (fisso) | 0,316 | 0,328 | 0,312 | 0,375 |
| linea di stop a terra IoU 5 img / su tutte (bordi_classi) | 0,492 / 0,315 | 0,468 / 0,328 | 0,449 / 0,312 | 0,534 / 0,375 |
| fioriera IoU (212 img prova+val) | 0,225 | 0,259 | 0,244 | 0,230 |
| pericolo nel corridoio / falsi allarmi | 0,713 / 0,181 | 0,713 / 0,158 | 0,722 / 0,178 | 0,732 / 0,167 |
| **stop di Daniele visti (39)** | **0,59** | 0,59 | **0,564** | **0,564** |
| BF3 bordi tutte | 0,457 | 0,495 | 0,482 | 0,485 |
| cancello confronta.py | rif | MEGLIO | MEGLIO | MEGLIO |
| ms Mac CPU 4 thread int8 p50 (p95), 300 corse | 11,08 (11,27) | +15,6% | 10,97 (11,09) | 11,06 (11,24) |
Stessi parametri (5 715 777), stesse MAC (2,701 G), 163 nodi, stessi operatori di c1: **stessi ms** (Pi 5 non verificato, niente ssh).
Linea di stop nei fotogrammi di Daniele 165941 f1116-f1152 (insegnati: NON tenuti da parte): c1 0 px, g1s0 244 -> 5035 px, g1s1 383 -> 5324 px.
Muretto di notte f2250: c1 lo dice tutto 'camion/furgone' (68 000 px di veicolo), la copia quasi tutto 'ringhiera' (come SAM 3) con una
macchia 'camion' rimasta (immagini `~/Desktop/asmile_stop_tronchi_0912/`).

### Tronchi e muretto: perche' diventano "veicolo"
- SAM 3 e' GIUSTO (controllato a occhio sui fotogrammi di Daniele): tronchi = alberi/pali, muretto = ringhiera/muri; le auto vere dietro
  sono auto. Non e' l'etichetta ne' una classe mancante (classi_nuove.jsonl non serve).
- E' la segmentazione di bordo: c1 mette pezzetti 'auto' sui tronchi (171444 f339: macchie larghe 0,02-0,17 m) e chiama 'camion' il
  muretto nero di notte; la stereo sul muro nero senza tessitura da' 4-5 m (il muro c'e' davvero davanti, la via curva a destra).
- Correzione alla fonte: la copia allenata (meno 'veicolo' sul muretto); e nella regola la FORMA del veicolo (VF, sotto). Il voto di
  classe di tracce_asmile.py non c'entra (la traccia vota quello che la segmentazione le da').

### Verdetto copia g1: candidato NO
Stessi ms e linea di stop vista, ma: stop di Daniele del cancello 0,59 -> 0,564 con tutti e due i semi (1 evento su 39, come f1 ieri);
nel rigioco perde l'auto lontana che viene contro a 171444 01:35.5 (V3, 19 m: la copia non la chiama veicolo; fotogramma mai insegnato)
con tutti e due i semi; g1s1 perde 1 frenata per persona nel banco (173452 01:23.4 X1, 01:55.9), g1s0 ha piu' falsi allarmi nel banco
(78 -> 81). Numeri del rigioco e regole: `training/virtuale/registro_correzioni_video.md` (09/12). Asmile resta round4 c1.
