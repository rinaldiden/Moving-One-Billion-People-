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

### 1. "Coda a metà" con le classi di sicurezza a piena risoluzione (q2pv) — FATTA sul Mac, senza allenare. Manca il Pi.
Stessa rete, stessi pesi, STESSA quantizzazione dell'ONNX in uso (chirurgia del grafo, `chirurgia_uscita.py`). Oggi le 61 classi
si ingrandiscono tutte a 512x288 prima di scegliere; in q2 si sceglie a 256x144 e poi si raddoppia. Il PASSA parziale di
asmile-bordo-misura ha trovato il buco di q2: a 173452 01:23.4 una persona larga 0,23 m a 8,4 m (~9 px) diventava 'veicolo' e
la regola X1 (persona sulle strisce) non scattava; a 171444 01:35.5 la traccia di un veicolo lontano (19 m) si spezzava e V3 non
scattava. Correzione nella VISIONE (regole non toccate): q2pv = come q2, ma persone, bici, animali, pali, paletti, cartelli, sbarre,
catene, coni, strisce, linea di stop e veicoli (24 classi) si decidono a piena risoluzione contro il massimo delle altre.
| misura (Mac M4, stessi fotogrammi) | in uso | q2 | q2p (senza veicoli) | **q2pv** |
|---|---|---|---|---|
| ms 1 thread p50 / p99 | 39,2 / 76,7* | 25,3 / 29,2 | 32,1 / 36,6 | **33,3 / 40,1 (-15%)** |
| ms 2 thread p50 | 23,5 | 15,7 | 19,7 | 20,9 (-11%) |
| richiamo pixel delle classi di sicurezza / della persona (vs in uso) | 1 / 1 | 0,976 / 0,984 | 0,996 / 0,997 | 0,996 / 0,998 |
| BF3 tutte / persona / veicolo | 0,456 / 0,307 / 0,401 | 0,452 / 0,309 / 0,400 | 0,451 / 0,304 / 0,400 | 0,451 / 0,304 / 0,394 |
| rigioco 7 giri, 74 frenate: prese | 42 | 40 (2 perse) | 42 (1 persa, 1 nuova) | **44 (0 perse, 2 nuove)** |
| falsi allarmi / emergenze | 105 / 9 | 102 / 9 | 101 / 9 | 101 / 9 |
| test persona sulle strisce a 8 m (X1) | passa | NON passa | passa | passa |
(*p99 dell'in uso disturbato da un picco del Mac; nelle misure precedenti 43,8.) Rigioco: 4 giri del banco (tarati) + 3 giri
non usati per tarare le regole del banco (155957, 165941, 171444; vedi REGISTRO per i limiti). Regole e asmile_nuovo.py COSI' COME
SONO nel disco: hanno modifiche non committate di un altro agente (linea di stop), non toccate, stesso md5 per tutte le varianti.
- Lettura: q2pv vede uguale (bordi -0,005, sotto il rumore) e nel rigioco non perde nessuna frenata (+2 prese, -4 falsi), con il
  15% di ms in meno sul Mac a 1 thread. q2 da solo costa meno (-36%) ma perde la persona piccola: SCARTATO.
- Pi 5 stimato (stessi operatori): ~-15% della segmentazione. **NON VERIFICATO**: `banco_pi.sh` appena #001 è online e fermo.
- Criterio di uscita: sul Pi p50 E p99 di q2pv < in uso (stereo e segmentazione misurate separate) → mattone tenuto.
- Ore di Mac: 0. Rischio: il guadagno sul Pi diverso dal Mac.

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
- Prova corta FATTA (09/12, `attendi_e_allena.sh`, partita da sola alle 11:16 a Mac libero): MobileNetV4-small da ImageNet,
  3 000 passi, 12 min. Cancello **PEGGIO**: media macro 0,370 contro 0,468, persona 0,110 contro 0,247, linea di stop 0,178
  contro 0,316, BF3 0,363 contro 0,457. La perdita scende ancora (2,26 contro 1,36 della copia da c1 allo stesso passo): c1 ha
  dietro ore di allenamento a round. In coda (parte da sola): 12 000 passi (~50 min). Se resta sotto macro 0,44 o persona 0,22,
  lo studente da ImageNet si ferma qui e lo si allena solo con le pseudo-etichette del maestro (strada 3).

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

### 5. Visione fusa segmentazione + stereo (chiesta da Daniele) — ms misurati sul Mac, in coda dopo lo studente
Numeri: stereo fine4 = 0,70 GMAC di conv, di cui l'estrattore sulle DUE immagini 0,195 (28%); segmentazione 2,70 GMAC.
Mac: stereo 8,9 ms, segmentazione 22,7 (q2: 15,0). Condividere il tronco fa risparmiare al massimo ~0,1 GMAC (~3% della
catena): l'estrattore stereo è già minuscolo e per condividere di più il tronco della segmentazione dovrebbe girare anche
sulla seconda immagine (costa di più). La distanza da una camera sola sul tronco seg è già stata provata e scartata (B4:
15% di errore contro 1,9% della stereo, regola "due camere sempre").
- MISURATO (`fusa_ms.py`, pesi casuali, fp32, Mac): separate seg+stereo 53,6 ms a 1 thread, fusa 51,7 (**-3,5%**); a 2 thread
  34,0 → 32,9. La stima si conferma: i ms non sono il motivo per farla.
- Prova minima in coda (dopo lo studente, Daniele la vuole): fase A stereo fine4 CONGELATA (esame del metro identico per
  costruzione), si allena solo il tronco seg che parte dalle feature stereo 1/4 + disparità, sui fotogrammi #001 che hanno sia
  SAM 3 sia la coppia (dataset_distanza_v2); fase B si sblocca anche la stereo con la perdita seg piccola e si guarda se la
  disparità ha bordi più netti sugli oggetti (errore di disparità sulla fascia di bordo SAM 3, esame del metro). Tenuta se
  migliora la distanza o la seg senza peggiorare l'altra.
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
`H=asmile-001 projects/asmile/agents/ricerche/bordo_snello/banco_pi.sh 20` (v2, dopo asmile-bordo-misura): ssh BatchMode,
copia i modelli in /tmp/bordo_snello, usa il venv già presente, nice 19 sui core 2-3. Prima di partire (`controllo_pi.sh`, sul Pi)
si rifiuta se: registra (`[d]ual_cam_recorder`), sono attivi ombra_giro / avoid_collision / asmile-main o processi della visione
(asmile, seg_ombra, avoid: usano i core 2-3), carico > 2,5, temperatura > 70 °C, throttled != 0x0. Durante, a OGNI blocco, si
ferma se comincia a registrare, se supera 75 °C o se throttled != 0x0, e salva quello che ha. Misura p50/p95/p99 a 1 e 2 thread,
spinning sì/no, per: in uso, q2, q2p, q2pl, q2pv, q4, esclusi, fp32, 4 reti snelle (int8 e fp32), e la catena con stereo
(2 thread) e segmentazione (1 thread) riportate SEPARATE (a bordo girano su core diversi). Il carico vero "con regole accese"
resta da misurare sul giro in ombra: il banco dà il limite inferiore, non il p99 in strada.

## DECISIONI (prese da me, con numeri e perché)
1. **Il mattone dei ms è q2pv, non q2**: q2 risparmiava di più (-36%) ma perdeva una persona di 9 px sulle strisce. q2pv tiene le
   classi di sicurezza a piena risoluzione: rigioco 44/42 prese, 0 perse, falsi 101/105, test persona sulle strisce passa,
   -15% di ms sul Mac. Va sul Pi solo dopo `banco_pi.sh` e PASSA di asmile-bordo-misura; il deploy lo fa asmile-deploy col via di Daniele.
2. **Lo studente da ImageNet non basta in 3 000 passi** (macro 0,370): un solo allungamento a 12 000 passi per vedere la pendenza,
   già in coda; poi o si ferma, o diventa lo studente della strada 3.
3. **La strada forte per "vedere meglio" resta la 3** (maestro intermedio + pseudo-etichette su tutto il video).
4. **Visione fusa: -3,5% di ms misurato**: la provo per la QUALITÀ (fase A con stereo congelata, poi fase B), dopo lo studente.
5. **Niente stime di ms del Pi per reti diverse dal Mac**: per l'int8 il Mac va al contrario del Pi. Finché #001 non è
   online e fermo, tutto è NON VERIFICATO sul Pi.
Rischi che restano: il Pi può dare rapporti diversi dal Mac; i giri "non tarati" sono solo 3 (gli altri video sono su TeraBox);
la strada 3 costa notti di Mac e può non battere SAM 3 sui bordi.
