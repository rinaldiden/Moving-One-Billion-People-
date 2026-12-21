# Aggiungere o migliorare segmenti senza rifare la rete — ricerca del 21/12/2026

Domanda di Daniele (21/12 sera): «non possiamo fare solo un'aggiunta alla rete per i segmenti nuovi, invece di rifare l'intera rete? cerca su git e hugging face».
Solo ricerca e letture (nessun allenamento, il Mac e' occupato). Stato dei repo letto con `gh api` il 21/12/2026.

## In breve
1. **Il metodo "pronto" non esiste per il nostro caso.** La letteratura "class-incremental segmentation" (MiB, PLOP, SSUL, RCIL, MicroSeg, CoinSeg, IPSeg) risolve un problema DIVERSO: nelle immagini nuove le classi vecchie non sono etichettate (il "background shift"). Noi abbiamo le etichette di TUTTE le 61 classi dal maestro: quel problema non c'e'. Il nostro e' un altro: le feature della rete non contengono abbastanza cordolo (testa su rete congelata: tetto 0,60) e il riallenamento intero ha dimenticato persone/ostacoli (rete intera: 0,54->0,56).
2. **Su Hugging Face non ho trovato pesi** di MiB/PLOP/RCIL/SSUL (ricerca web, NON verificato sul Hub direttamente). I repo sono su GitHub, su VOC/ADE20K con reti grosse (DeepLabV3 ResNet-101): non utilizzabili come pesi, solo come idee e codice di loss.
3. **Cio' che si porta a casa** sono tre ingredienti, tutti a costo zero in ms sul Pi se fatti bene: distillazione dalla rete in uso fuori dalla fascia nuova (LwF/MiB/PLOP), perdita di "dettaglio" a solo allenamento (STDC), ramo parallelo ri-fuso (RCIL). Nessuno e' provato su DDRNet-23-slim int8: sono proposte, non risultati.

## Cosa dice la letteratura (fonti primarie)
| metodo | cosa promette | numeri riportati | codice / licenza / ultima attivita' (GitHub, 21/12/2026) | per noi |
|---|---|---|---|---|
| **MiB** (Cermelli, CVPR 2020) [github.com/fcdl94/MiB](https://github.com/fcdl94/MiB) | distillazione "non distorta" + init del nuovo classificatore: risolve il background shift | VOC 15-1 circa 33 mIoU (tabella in [IPSeg](https://arxiv.org/html/2502.04870v1)) | MIT, ultimo push 08/12/2022, 187 stelle | l'idea di KD sulle classi vecchie c'e' gia' (`--kd` di `studente_ri.py`); il background shift non ci riguarda |
| **PLOP** (Douillard, CVPR 2021) [repo](https://github.com/arthurdouillard/CVPR2021_PLOP) | pseudo-etichette dal vecchio modello + distillazione di feature a piu' scale (POD) | VOC 15-1 circa 33 | MIT, push 09/02/2022 | la POD (distillare le feature del vecchio modello a piu' scale) e' la forma forte di "non dimenticare"; implementabile in 30 righe |
| **SSUL** (Cha, NeurIPS 2021) [repo](https://www.github.com/clovaai/SSUL) | backbone CONGELATO + classe "ignota" + memoria di esempi | stato dell'arte 2021 | licenza NOASSERTION, push 10/03/2023 | e' esattamente la nostra "testa su rete congelata": plasticita' bassa, stesso tetto che abbiamo misurato. Conferma, non soluzione |
| **RCIL** (Zhang, CVPR 2022) [repo](https://github.com/zhangchbin/RCIL) · [paper](https://arxiv.org/pdf/2203.05402.pdf) | ogni conv diventa 2 rami in parallelo (uno congelato, uno allenabile) + distillazione sui canali; si possono fondere a fine corsa (re-parametrizzazione) | VOC 15-1 circa 33 (il migliore della tabella IPSeg) | MIT, push 25/10/2023, 110 stelle | **il piu' adatto a una CNN**: ricorda ACNet/RepVGG; dopo la fusione il grafo e' identico, quindi 0 ms |
| **CoinSeg** (Zhang, ICCV 2023) [paper](https://arxiv.org/abs/2310.06368v1) · [repo](https://github.com/zkzhang98/CoinSeg) | proposte di maschera + contrasto intra/inter classe | meglio nelle sequenze lunghe di passi | **nessuna licenza**, push 24/10/2023, 13 stelle | richiede proposte di maschera (rete a parte): fuori dal budget del Pi. Scartato |
| **MicroSeg** (Zhang 2022) | classi "ignote" nello sfondo | — | repo non trovato (NON VERIFICATO) | scartato |
| **IPSeg** (2025) [repo](https://github.com/YanFangCS/IPSeg) | posteriore d'immagine contro la deriva semantica | confronta con MiB/PLOP/SSUL-M | MIT, push 07/02/2025, 8 stelle | richiede backbone grossi, non nostra scala |
| **Adaptive Prototype Replay** (AAAI 2025) [repo](https://github.com/zhu-gl-ux/Adapter) · [ConSept](https://arxiv.org/html/2402.16674v1) · [DecoupleCSS](https://github.com/euyis1019/Decoupling-Continual-Semantic-Segmentation) | adattatori su ViT/CLIP | — | senza licenza (Adapter) | ViT: non entra in 195 ms su Pi. Scartato |
| **SAILS** (2026) [arXiv 2602.14767](https://arxiv.org/html/2602.14767v1) | senza allenamento: SAM segmenta, poi assegna la classe | — | — | e' il nostro maestro, non una rete di bordo |
| **LoRA / Conv-LoRA** ([ICLR 2024](https://arxiv.org/abs/2401.17868), [ConvLoRA CNN](https://arxiv.org/abs/2402.04964), [Conv-Adapter](https://arxiv.org/pdf/2208.07463), [CoLoRA](https://arxiv.org/html/2505.18315v2)) | aggiornamento a basso rango, fondibile nei pesi | Conv-LoRA e' su SAM (ViT); ConvLoRA CNN e' adattamento di dominio medico U-Net | — | su una conv 3x3 "LoRA fusa" = un peso solo, quindi 0 ms; ma non c'e' prova su segmentazione stradale e rimane il problema delle feature. Equivale a RCIL a basso rango |
| **Task arithmetic / model merging** ([rassegna](https://arxiv.org/pdf/2503.08998)) | somma di "vettori di compito" | studiato su ViT/CLIP; per i densi serve riallineare il decoder | — | nessuna prova su CNN di segmentazione; serve comunque un fine-tuning per ottenere il vettore. NON consigliato |
| **STDC detail guidance** ([CVPR 2021](https://arxiv.org/pdf/2104.13188), [MMSeg](https://www.github.com/open-mmlab/mmsegmentation/blob/main/mmseg/models/decode_heads/stdc_head.py)) | una testa di "dettaglio" (bordi dalle etichette, Laplaciano, BCE+Dice) aiuta le feature a basso livello su bordi/oggetti piccoli; **solo in allenamento**, sparisce all'export | gli ablation dell'articolo mostrano guadagno su bordi e oggetti piccoli | MMSeg Apache 2.0 | **0 ms sul Pi**. Adatto al cordolo (struttura sottile, classe rara) |
| **DDRNet** originale [repo](https://github.com/ydhongHIT/DDRNet) | — | — | MIT, push 19/06/2023 | e' gia' la nostra base; ha gia' una testa ausiliaria in allenamento |

Nota di onesta': "ultimo push" 2022-2023 per quasi tutti i repo CISS = codice di ricerca non mantenuto. Si usano le idee, non i pacchetti.

## Perche' i metodi incrementali non bastano da soli (ragionamento, non misura)
- Il cordolo e' una classe che LA RETE GIA' HA (fa parte delle 61) ma vede male. Non e' "aggiungere un segmento", e' "migliorare una classe debole". I metodi CISS proteggono le classi vecchie quando se ne aggiunge una; il nostro problema e' l'altro verso (capacita'/risoluzione per la struttura sottile).
- L'unico dato nostro: testa su feature congelate = 0,60 anche barando; e il riallenamento intero con lr 0,001, 8 000 passi, set nuovo solo 35% dei campioni NON ha mosso il cordolo (0,56) e ha dimenticato persone (0,66->0,60). Questo e' lo schema classico di "troppa plasticita' senza protezione sufficiente": passo troppo grosso, protezione troppo debole (KD da M3 che porta la "vecchia idea di cordolo").
- Il rapporto rete intera elenca gia' 4 correzioni (quota 0,6-0,7, tolta KD M3 su cordolo/marciapiede, peso cordolo, KD dalla rete in uso fuori fascia). Sono corrette e sono la versione "fatta in casa" di LwF/PLOP. Dopo il tentativo del 21/12 notte (`studente_ri.py` con quota 0,65) il risultato e' NON candidata (commit de0fa045, 50da5fc2): non ripeterlo uguale.

## Le 3 proposte, in ordine
Criterio per tutte (uguale al rapporto rete intera): cordolo parchetto somiglianza al maestro >= 0,75; nessuna classe di sicurezza peggiore oltre il rumore (C3); ostacoli inventati non piu' di in uso (C4); ms Mac p50/p99 entro +-5% (C6). Banco stop (C5) se si toccano le classi stop.

### P1 — Sblocco parziale + protezione vera + detail loss (0 ms) — da provare per primo
- **Cosa**: partire dai pesi in uso; sbloccare SOLO l'ultimo stadio e il ramo ad alta risoluzione; tutto il resto congelato; lr 10 volte piu' basso (1e-4) e meno passi; perdita sul cordolo = pesata + **STDC detail loss** (BCE+Dice sui bordi della fascia, solo in allenamento) sulle feature ad alta risoluzione; protezione delle classi vecchie con **distillazione di feature (POD di PLOP) + logit dalla rete in uso** su tutti i pixel fuori dalla fascia del cordolo (come punto 4 del loro "prossimo passo"); quota set nuovo 0,65.
- **Differenza dal tentativo fallito**: (a) congelare invece di muovere tutto, (b) detail loss che non c'era, (c) distillazione di FEATURE (non solo logit), (d) lr basso.
- **Costo ms**: 0 (stesso grafo, testa di dettaglio tolta all'export). **Mac**: circa 1 h a prova come da loro stima (NON misurato da me), 2 semi.
- **Prova**: stessi esami e giudica.py. **Passa** se C1..C6. **Se non passa** ma il cordolo sale e le classi di sicurezza non scendono: tenere come TENUTO in V1_2_CANDIDATI (regola "tieni il buono").
- **Rischio**: medio. Se il limite e' di capacita' del ramo ad alta risoluzione (1/8) anche lo sblocco non basta: allora P2/P3.

### P2 — Ramo parallelo ri-fuso, stile RCIL (0 ms dopo la fusione)
- **Cosa**: sull'ultimo stadio e sul ramo ad alta risoluzione, ogni conv 3x3 ha una gemella allenabile in parallelo (congelata la vecchia), inizializzata a zero; distillazione di canali come RCIL; a fine corsa si sommano i pesi (e BN) in un solo kernel -> stesso grafo -> stessa quantizzazione int8 (ricalibrare).
- **Perche'**: e' il metodo CISS che regge su CNN, ha 0 ms, e rende il "dimenticare" strutturalmente limitato (la parte vecchia non si muove).
- **Costo Mac**: poco piu' di P1 (circa il doppio di gradienti sui soli stadi sbloccati; stima, NON misurata). **Codice**: da riscrivere (zhangchbin/RCIL e' su DeepLabV3), MIT.
- **Rischio**: medio-alto: nessuna prova su DDRNet-23-slim; la fusione va verificata (stessa uscita float prima e dopo) e poi quantizzata int8 e confrontata. La rete e' piccola, meno rindondanza di una ResNet-101: l'effetto puo' essere minore di quanto riportato su VOC.
- **Prova**: prima di ogni allenamento, test unitario "fusione = uscita identica" su 20 fotogrammi (errore < 1e-5 in float).

### P3 — Secondo passaggio ad alta risoluzione sulla striscia bassa, solo per cordolo/linee (costo in ms)
- **Cosa**: dal fotogramma a risoluzione piena ritagliare la fascia bassa (strada vicina), passarla a una testa/rete piccola (es. 512x144 ritaglio) che dia SOLO cordolo, marciapiede, linea di stop. I cordoli non si muovono: si puo' far girare a 1-2 Hz, fuori dal ciclo di guida (le tracce lo tengono fra un passaggio e l'altro).
- **Costo ms**: i pixel sono circa la meta di 512x288, quindi se fosse alla stessa cadenza sarebbe circa +50% del tempo (195 ms oggi) per scalamento dei pixel, **NON misurato**; a 1 Hz su un core libero non toccherebbe il ciclo di guida, ma questo e' **NON VERIFICATO** sul Pi 5 (serve prova con il carico reale e D030: zero interferenza).
- **Perche' per terzo**: rompe il criterio "stessi ms +-5%" e il rapporto testa_cordoli dice che un ramo a mezza risoluzione sui feature congelati non aiuta; qui pero' sarebbe una rete DIVERSA con ingresso a piu' risoluzione, non un ramo su feature congelate. Va deciso da Daniele perche' cambia il criterio dei ms.
- **Prova**: sul Mac, rete piccola allenata solo sulla fascia (5 028 fotogrammi con cordolo gia' pronti, set `testa_cordoli`), IoU sul parchetto contro 0,75, poi ms in int8 sul Pi (solo quando il Pi e' libero e Daniele da' il via).

### Non provare
SSUL/CoinSeg/MicroSeg/IPSeg (backbone grossi, licenze mancanti, background shift che non abbiamo); adattatori ViT; task arithmetic (nessuna prova su CNN segmentazione); testa su feature congelate (gia' misurata: 0,60).

## Limiti di questa ricerca (dichiarati)
- Ricerca su web + `gh api`; non ho letto per intero ogni articolo, i numeri VOC sono presi dalla tabella di IPSeg.
- Hugging Face: non ho trovato checkpoint CISS, ma la ricerca era web, non una query al Hub: **NON VERIFICATO**.
- Nessun ms misurato su Pi 5: tutti i costi in ms sono ragionamento dai pixel o dal grafo.
- Nessun numero di quanto P1/P2 possano alzare il cordolo: sono ipotesi da provare, non promesse.
