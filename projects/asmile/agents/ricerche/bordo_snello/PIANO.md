# Bordo snello — PIANO (asmile-bordo-snello, 09/12/2026)

Domanda di Daniele: "c'è modo di allenare una rete piccola sulle nostre specifiche per essere al pari di una rete grande?"
Obiettivo corretto da Daniele: la copia deve **vedere meglio E costare meno ms sul Pi** (p50 e p99, con stereo e regole
accese) rispetto ad Asmile in uso. Perimetro: la VISIONE (segmentazione + distanza). Regole, soglie, freno, sterzo e
corridoio non si toccano: le frenate si confrontano col rigioco e le regole così come sono.

Riferimento in uso (v1.1, `deploy/rilascio_v1/crea_sorgente_v1_1.py`): segmentazione `c1_guaina_int8.onnx` (DDRNet-23-slim
r4, 2,70 GMAC, 5,7 M parametri, 61 classi) a **1 thread sul core 1, 3 Hz**; stereo `fine4_v3d` a 2 thread sui core 2-3
(`config/asmile_001.json`). Unica misura sul Pi che abbiamo: round2 int8, 2 thread, **90,5 ms p50** (01/12). Stereo sul Pi
76 ms (commit 0115170a). #001 oggi è offline su Tailscale (visto 1 giorno fa): **niente è VERIFICATO sul Pi**.

## Cosa dice la letteratura (fonti primarie, dettagli in REGISTRO.md)
- La distillazione "di sola perdita" (CWD, DIST, SKD, IFVD, MasKD, Af-DCD, BPKD) dà +1..+3 mIoU sui benchmark; con
  calcolo pari la KD semplice batte le varianti specializzate e conta allenare a lungo (Ali/Brox 2026, arXiv 2604.25530).
  È quello che abbiamo visto noi: l'unico guadagno vero (BF3 0,457 -> 0,497) è venuto da 10 000 passi su SAM 3 pieno.
- Il guadagno grosso per le reti piccole viene dai DATI: un maestro grande etichetta molte immagini non etichettate e lo
  studente impara da quelle (Depth Anything V2 2406.09414: ViT-S 89,8 -> 95,3; NAVER task-specific KD 2402.11305: +1,4..+6,4
  mIoU solo quando si aggiungono 5x immagini; KD senza dati in più ~0). Noi abbiamo 5 012 fotogrammi SAM 3 e ore di video.
- Il maestro che dà solo maschere (niente logit) è proprio il nostro caso SAM 3: B2D/ATGC 2509.00509 (+1,3..+3,6).
- Sul Pi: l'int8 QDQ per canale batte il fp32 di 1,8-2,4x (Pi 5, ORT; arXiv 2609.16085), il pip `onnxruntime` aarch64 NON ha
  XNNPACK compilato; il ricampionamento finale di tutte le classi è il pezzo caro a bordo (PP-MobileSeg 2304.05152).

## Le strade, in ordine (prima quelle che danno qualità a costo uguale o MINORE)

### 1. "Coda a metà" (q2) — FATTA sul Mac, senza allenare. Manca il Pi.
Stessa rete, stessi pesi, STESSA quantizzazione dell'ONNX in uso (chirurgia del grafo, `chirurgia_uscita.py`): i 61 logit si
ricampionano a 256x144 invece che a 512x288, argmax, poi nearest x2. Uscita identica per forma (1x288x512 uint8).
| misura (Mac M4, stessi 200 fotogrammi / stesso test) | in uso | q2 | q4 (argmax a 1/4) |
|---|---|---|---|
| ms 1 thread p50 / p99 | 40,2 / 43,8 | **25,4 / 28,2 (-37%)** | 20,7 / 23,2 (-49%) |
| ms 2 thread p50 | 23,1 | 15,2 | 12,8 |
| catena visione (stereo 2 thr + seg 1 thr) p50 / p99 | 48,4 / 57,4 | **32,2 / 34,4 (-33%)** | - |
| accordo pixel con l'in uso | 1 | 0,982 | 0,961 |
| BF3 tutte (532 fotogrammi, SAM 3 1152) | 0,456 | 0,452 | 0,437 |
| IoU persona / veicolo / palo | 0,543 / 0,779 / 0,380 | 0,542 / 0,779 / 0,379 | 0,537 / 0,775 / 0,371 |
| rigioco 4 giri, 41 frenate: prese / in più / emergenze | 21 / 72 / 4 | 20 / 70 / 4 | 23 / 68 / 6 |
- Lettura: q2 vede UGUALE (differenze sotto il rumore, -1 presa su 41) e costa ~1/3 in meno. Non "vede meglio": è un
  mattone che vale per OGNI rete futura (la stessa coda si mette su qualunque studente).
- Pi 5 stimato (stessi operatori, rapporto Mac): seg 1 thread da ~170 a ~105 ms, cioè ~60 ms in meno a fotogramma.
  **NON VERIFICATO**: si misura con `banco_pi.sh` appena #001 è online e fermo.
- Criterio di uscita: sul Pi p50 E p99 di q2 < in uso (catena stereo+seg) e accordo >= 0,98 → mattone tenuto; altrimenti scartato.
- Ore di Mac: 0. Rischio: il rapporto sul Pi diverso dal Mac (memoria più lenta: probabilmente il guadagno è maggiore, non minore).

### 2. Rete più piccola allenata con la ricetta che funziona (studente snello)
Dorsale più efficiente + testa leggera + rifinitura 1/4 come c1, allenata con `bordi_train.py` (perdita a 1152x648 sulle
maschere SAM 3 piene, kd da c1 lontano dai bordi, 10 000 passi), coda q2.
| candidata (pesi casuali, Mac 2 thread) | GMAC | fp32 ms | int8 ms | licenza | pesi ImageNet |
|---|---|---|---|---|---|
| c1 in uso (ddrnet23slim r4) | 2,70 | 20,7 | 25,1 | MIT | sì |
| **MobileNetV4-conv-small + FPN** | **0,91** | **17,2** | 19,8 | Apache-2.0 (timm) | sì |
| DDRNet r4 a 24 canali | 1,57 | 18,9 | 20,9 | MIT | no (da c1 quasi niente) |
| EfficientViT-B0 + FPN | 0,57 | 19,7 | 22,2 | Apache-2.0 | sì |
| MobileOne-s0 + FPN (riparam.) | (3,5 prima della fusione) | 18,4 | 21,2 | licenza Apple da leggere | sì |
| scartate: PIDNet-S (+25%), LRASPP-MNv3 (+11%, hardswish), RepViT/FastViT (int8 1,6-2,3x più lente), ResNet18-FPN (2,4x), SegFormer-B0 (2,6x, licenza NVIDIA non commerciale), SeaFormer (nessuna licenza) |
- Attenzione: sul Mac l'int8 è più LENTO del fp32 (sul Pi il contrario): le reti diverse si giudicano SOLO sul Pi.
- Prova minima: `allena_snella.py --rete snella_mnv4s --tag s1_mnv4s_corta --passi 3000 ...` (~15 min MPS); se entro 0,02 di
  BF3 e del cancello di c1 → 10 000 passi x 2 semi (~1,6 h). Criterio di uscita: cancello MEGLIO/UGUALE, rigioco non peggio,
  ms Pi (banco_pi) almeno -30% contro c1+q2. Ore Mac: 0,3 → 2. Rischio: classi rare (persona, linea di stop) cadono.

### 3. Maestro intermedio + pseudo-etichette su tutto il video (la strada forte per "vedere meglio")
Ricetta Depth Anything / Naive-Student / NAVER: un maestro GRANDE (DINOv2 ViT-B o L congelato, Apache-2.0, + testa DPT) allenato
sulle 5 012 maschere SAM 3 a 1152x648; poi etichetta (logit morbidi, top-4 per pixel per stare nel disco) 50-100 k fotogrammi
dei giri che oggi non hanno etichetta; lo studente (strada 2) impara a lungo da quelli (KL + CE a risoluzione piena + perdita sui
bordi stile BPKD + rami di dettaglio STDC solo in allenamento). Tutto questo NON costa niente a bordo.
- Atteso dalla letteratura: +1,4..+6 mIoU per studenti piccoli quando i dati crescono 5-20x. Da noi non provato.
- Prova minima: maestro ViT-B su 1 000 fotogrammi, 2 h: se non batte c1 di almeno +0,05 IoU sul test fisso, stop.
- Ore Mac: maestro 6-10 h, etichettatura ~8-15 h, studente 3-5 h (1-2 notti, un lavoro pesante alla volta). Rischio: il
  maestro non ha bordi migliori di SAM 3 (li impara da lui); disco (100 k x top-4 a 1/4 ≈ 15 GB).

### 4. QAT int8 (togliere le isole in float)
Oggi l'int8 in uso ha accordo 0,939 col suo fp32; la variante 'esclusi' (strati in float) arriva a 0,959 ma aggiunge
conversioni. QAT (PT2E, `prepare_qat_pt2e`) sulla rete scelta: accordo >= 0,96 senza isole in float. Guadagno: qualità
(+0,02 di accordo) e forse ms; banco_pi misura già il costo delle isole (40_c1_esclusi contro 00_in_uso). Ore Mac: 1. Rischio basso.

### 5. Visione fusa segmentazione + stereo (chiesta da Daniele) — provata sulla carta, da misurare sul Pi
Numeri: stereo fine4 = 0,70 GMAC di conv, di cui l'estrattore sulle DUE immagini 0,195 (28%); segmentazione 2,70 GMAC.
Mac: stereo 8,9 ms, segmentazione 22,7 (q2: 15,0). Condividere il tronco fa risparmiare al massimo ~0,1 GMAC (~3% della
catena): l'estrattore stereo è già minuscolo e per condividere di più il tronco della segmentazione dovrebbe girare anche
sulla seconda immagine (costa di più). La distanza da una camera sola sul tronco seg è già stata provata e scartata (B4:
15% di errore contro 1,9% della stereo, regola "due camere sempre").
- Dove può servire davvero: QUALITÀ, non ms. La segmentazione che riceve anche la disparità (ostacolo che sporge vs piatto,
  tombini a filo strada) e un solo grafo/una sola sessione sul Pi. Prova minima: grafo fuso a pesi casuali → ms sul Pi
  (banco_pi, modo catena) contro stereo+seg separati; se non scende, la si tiene solo se la qualità sale.
- Ore Mac: 2-4 h + esame del metro. Rischio: peggiorare la stereo (1,7-1,9% all'esame del metro), che oggi funziona.

### Scartate o rimandate (con il perché)
- Ritaglio del corridoio 512x224 (-13..-20% ms): toglie il cielo ma anche la fascia 0-2 m dove stanno sbarre, rami e
  cartelli (regola 12/11 "da terra a 2 m è ostacolo"). Rimandata.
- Testa r2 a 1/2: +16% ms per +0,04 BF3 (08/12): non va nella direzione "meno ms".
- Ricompilare ORT con XNNPACK / passare a ncnn: possibile in futuro (ncnn fp16 sul Pi 5 è competitivo), ma è un cambio di
  runtime a bordo: dopo le strade 1-2.

## Cosa serve misurare sul Pi (banco_pi.sh, sola lettura, #001 fermo e online)
`H=asmile-001 projects/asmile/agents/ricerche/bordo_snello/banco_pi.sh 20` copia i modelli in /tmp/bordo_snello, usa il venv
già presente, nice 19 sui core 2-3, si rifiuta se `dual_cam_recorder` è attivo o il carico è alto. Misura p50/p95/p99 a 1 e 2
thread, spinning sì/no, temperatura/throttling per: in uso, q2, q4, esclusi, fp32, 4 reti snelle (int8 e fp32), e la CATENA
stereo fine4_v3d + segmentazione (in uso contro q2). Il carico vero "con regole accese" resta da misurare sul giro in ombra
(lo dice asmile-bordo-misura): il banco dà il limite inferiore, non il p99 in strada.

## DECISIONI (prese da me, con numeri e perché)
1. **Prima la coda q2**, già pronta: stessa vista (BF3 0,452 contro 0,456, IoU uguali, rigioco 20/21 prese, falsi 70/72,
   emergenze 4/4), -37% ms sul Mac a 1 thread. Non è una copia "che vede meglio": è il mattone dei ms, si somma a tutto il resto.
   Va sul Pi solo dopo `banco_pi.sh` e PASSA di asmile-bordo-misura; il deploy lo fa asmile-deploy col via di Daniele.
2. **Poi lo studente snello MobileNetV4-small** (prova corta 3 000 passi appena il Mac è libero dall'altro allenamento:
   `pgrep -f "bordi_train|etichetta"` vuoto; `allena_snella.py` si rifiuta da solo se il Mac è occupato). Budget ms che
   mi do: catena visione sul Pi almeno -30% contro oggi, p99 compreso.
3. **La strada forte per "vedere meglio" è la 3** (maestro intermedio + pseudo-etichette): la avvio dopo la 2, perché lo
   studente che riceve le pseudo-etichette deve essere già quello snello. 1-2 notti di Mac.
4. **Visione fusa: non in cima**. I numeri dicono ~3% di ms al massimo; la provo come qualità (seg che usa la disparità)
   dopo la 2, misurando i ms del grafo fuso sul Pi prima di allenarla.
5. **Niente stime di ms del Pi per reti diverse dal Mac**: per l'int8 il Mac va al contrario del Pi. Finché #001 non è
   online e fermo, tutto è NON VERIFICATO sul Pi.
Rischi che restano: il Pi può dare rapporti diversi dal Mac; lo studente snello può perdere classi rare; la strada 3 costa
notti di Mac e può non battere SAM 3 sui bordi (il maestro li impara da lui).
