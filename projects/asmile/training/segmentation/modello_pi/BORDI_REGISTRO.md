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
