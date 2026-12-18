# Riduttore sterzo a vite senza fine 1:10 — v9e (18/12/2026)

Scatola chiusa con il motore Flipsky 6354 140KV: la vite gira col motore, la ruota esce sotto con un perno Ø12 a
chiavetta da accoppiare al piantone (pezzo a parte, da fare). Disegno e generatore:
`~/progetti/council/doppio/fusion/progetti/riduttore-vite-reversibile/fusion/riduttore_1a10_v9.py`, Fusion
«Riduttore sterzo v6 6354» → gruppo **V9** (le versioni prima restano spente nei gruppi V6, V7, V8).

![assieme](foto/v9e_assieme.png) ![sezione](foto/v9e_sezione.png)

## Coppia vite-ruota
- Vite integrale z6 m1,25 d1 13,1 (γ 29,8°), ruota globoidale z60 b14 → **1:10**, interasse **44,05**.
- Reversibile: rendimento all'indietro 88 % (μ 0,05) / 77 % (μ 0,10) / 56 % (μ 0,20), solo dalla geometria.
- Gioco sui fianchi 0,063 mm costante su un giro; ruota↔vasca 0,75, vite↔vasca 3,0 (controllato in Fusion).
- Denti: CuSn12 regge 33 Nm di picco (Lewis 147 MPa), 14 Nm continuo (54 MPa).

## Pezzi
| pezzo | materiale | massa | file |
|---|---|---|---|
| vasca (parete 5, fondo 5, raccordi R4) | 6082/6061 | 362 g | `step/case_v9d_vasca_6082.step` |
| coperchio piatto da lastra 8 (sede 6002, 6 M3, 2 spine Ø4) | 6082/6061 | 200 g | `step/case_v9e_coperchio_piatto_6082.step` |
| vite z6 (6002 lato motore incollato, 6900 lato libero, foro Ø10 H7 per l'albero motore + Loctite 638, sede magnete Ø6,1×2) | acciaio legato | 81 g | `step/vite_v9_z6_m1.25_6002_6900_foro10.step` |
| ruota z60 un pezzo, anima alleggerita al tornio, foro Ø18 chiavetta 6×6 | bronzo CuSn12 | 374 g | STEP 69 MB, fuori da git (nel doppio) |
| albero ruota: Ø18 + collare Ø20, perni Ø15, uscita **Ø12×25 chiavetta 4×4** | acciaio | 100 g | `step/albero_ruota_v9e_uscita12.step` |
| carterino encoder | PETG stampato | 8 g | `step/carterino_encoder_AS5048A_v9_PETG.stl` |

Commerciale: 3× 6002-2RS (15×32×9), 1× 6900-2RS (10×22×6), 4× M4×16 (motore, da dentro a coperchio aperto),
6× M3×8 (coperchio), 2× spina Ø4×10 m6, 4× M5 (fissaggio, nelle pareti di testa), magnete diametrale Ø6×2,5 N35SH,
2× M2,5 nylon (scheda), chiavette 6×6×12 e 4×4×20, Loctite 638.

Encoder: lo stesso AS5048A di #001 (`../cablaggio_as5048a_vesc.md`), magnete nella testa della vite (gira col motore),
scheda nel carterino sul lato asciutto. **Misure della scheda da confermare** (assunta 25×25, fori a ±9 dal chip).

## Montaggio
6002 sotto nella vasca → ruota sull'albero (entra dal basso, chiavetta) e giù nel 6002 → vite AVVITATA dal lato motore
col suo 6002 incollato (il perno Ø10 passa sotto i denti) → 6900 dal fianco → motore: albero nella vite con Loctite 638
+ 4 M4 da dentro → 6002 alto → coperchio (spine + 6 M3) → magnete e carterino encoder.

## Preventivi da ospite (18/12/2026, USD, spedizione esclusa, nulla ordinato)
| pezzo | 1 pz | 2 pz | dove |
|---|---|---|---|
| vite, acciaio | ~55 (stima*) | 98,96 | PCBWay (JLC 45#: 77,28 / 133,46) |
| vasca, alluminio | 88,87 | 163,29 | PCBWay (JLC: preventivo manuale) |
| coperchio piatto, alluminio | 23,83 | 39,52 | JLC (PCBWay 40,12 / 72,57) |
| albero, acciaio 45# | 41,38 | 69,16 | JLC |
| **totale** | **~209** | **~371** | |
| ruota bronzo | ? | ? | richiesta a mano (nessun sito la quota in automatico) |

\* PCBWay mostra il prezzo da 1 pezzo solo nel materiale di default: l'acciaio da 1 pz è stimato con lo stesso
rapporto 1/2 dell'alluminio.

## Da decidere per l'integrazione su #001
1. Dove sta la scatola (sotto/davanti al tubo sterzo) e da dove esce il perno Ø12 → giunto sul piantone Ø28,6.
2. Braccio/staffa che tiene la scatola al telaio: 4 M5 sotto.
3. Fine corsa ±45° del manubrio: meccanici (sul giunto) o solo software dall'encoder.
4. Cavo encoder ≤ 30 cm fino al VESC.
