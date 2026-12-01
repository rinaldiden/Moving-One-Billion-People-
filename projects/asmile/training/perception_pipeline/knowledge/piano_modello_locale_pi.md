# Piano tecnico per spingere il modello locale di Asmile: segmentazione, data engine, sintetico

<!-- voce di Daniele, 2026-12-01 — integrata com'è. Riguarda il modello del Pi (training/segmentation/modello_pi/: train.py, reti.py, aggiorna_modello.sh) e il dataset corridoio. -->

Ecco il piano tecnico concreto per spingere il modello locale di Asmile.
Siamo già a un punto buono: abbiamo shadow mode, dataset corridoio, DDRNet-23-slim in training, avoid_collision funzionante e pipeline di aggiornamento (aggiorna_modello.sh). Ora bisogna scalare qualità e quantità in modo intelligente, non solo "più giri".

## 1. Priorità assolute sul training attuale (segmentazione)
Il DDRNet-23-slim a 512×288 @ 2 Hz è la scelta giusta per Pi 5. mIoU 0.157 sul round 1 è basso ma normale all'inizio (soprattutto con 61 classi e dataset piccolo/sbilanciato).
Miglioramenti immediati:
- Class imbalance pesante → usare OHEM (Online Hard Example Mining) + pesi di classe. Le classi rare (ostacolo, pericolo, cordolo, persona) devono avere peso alto. Ostacolo già a 0.89 è buono, ma strada e pericolo devono salire.
- Crop e risoluzione: allenare sempre a 512×288 (o multipli), ma fare random crop più aggressivi sul corridoio (1.30 m) per forzare il modello a vedere i bordi.
- Augmentation specifica bici: motion blur leggero (velocità bassa ma telecamera fissa); variazioni di esposizione forti (sole/ombra sotto alberi); synthetic rain / wet road (facile da generare); random horizontal flip solo se non rovina la geometria del corridoio.
- Pretraining: partire sempre da ImageNet pretrained di DDRNet-23-slim, non da zero.
- Loss: combinazione di CrossEntropy + Dice (o Lovász) sulle classi critiche (ostacolo, pericolo, strada, ego).
- Curriculum: prima allenare solo sulle classi safety-critical (ostacolo + pericolo + strada + ego), poi sbloccare le altre.
Target realistico a breve: mIoU macro > 0.45–0.50 e ostacolo/pericolo > 0.85 entro 2-3 round di training.

## 2. Data Engine – come generare molti più dati buoni
Non basta "più uscite maestre". Serve un sistema chiuso.

### A. Reali (maestri + logger)
- Continuare shadow mode mirato: non giri casuali, ma scenari prioritari (muri stretti, cordoli, persone, ostacoli statici, buche, stop, curve strette, sole basso).
- Ogni volta che l'avoid scatta o interviene l'umano → salvare automaticamente quei 5-10 secondi come "hard example" con priorità alta.
- Logger02: sistemare il cablaggio B il prima possibile. Due logger = quasi doppio throughput di dati.

### B. Pseudo-labeling intelligente (il nostro vantaggio)
Abbiamo già SAM 3 + correzioni umane. Spingerlo:
1) inferenza del modello attuale su tutti i frame nuovi;
2) SAM 3 solo sui frame dove il modello ha bassa confidenza o conflitto;
3) correggere solo i casi dubbi (come già facciamo);
4) retrain.
Questo ciclo è oro. Automatizzarlo di più in aggiorna_modello.sh.

### C. Sintetico / Virtuale (sim-to-real)
Qui possiamo fare un salto grosso.
Approccio più semplice e veloce (consigliato ora): Unity o Godot con un modello di bici semplice + telecamera stereo simulata. Generare corridoi di 1.30 m con texture reali (foto delle nostre strade). Aggiungere ostacoli, persone, cordoli, buche. Domain randomization forte: luce, texture, rumore camera, leggera distorsione. Renderizzare a 512×288 e generare automaticamente le maschere di segmentazione perfette. Mixare 30-50% sintetico + 50-70% reale nel training.
CARLA / Isaac Sim (più pesante ma potente): CARLA è overkill per bici a bassa velocità, ma si può usare per generare scene urbane e poi ritagliare il corridoio. Isaac Sim (NVIDIA) ha domain randomization eccellente e supporta meglio la fisica a bassa velocità.
MicroDuck / vtest che abbiamo già: esiste già sim2real e microduck_vtest_banco_virtuale.md. Spingerlo: usare il banco virtuale per generare migliaia di frame di "almost collision" e "recovery" che nella realtà sono rari e pericolosi.
Regola d'oro: ogni frame sintetico deve passare attraverso lo stesso preprocessing del reale (stessa risoluzione, stessa distorsione se possibile, stesso timestamp style).

<!-- voce di Daniele, 2026-12-01 (seguito) — integrata com'è: training loop a ciclo chiuso, priorità della settimana, extra tecnici, e le regole deterministiche di sicurezza/comportamento che girano col modello piccolo del Pi. -->

## 3. Architettura e training loop consigliato
Pipeline ideale a ciclo chiuso:
Giri reali / Logger → Keyframe extractor (smart + brute)
↓
Pseudo-label (modello attuale + SAM 3)
↓
Correzioni umane solo sui casi critici
↓
Mix reale + sintetico
↓
Train DDRNet (o fine-tune)
↓
Eval su test set fisso + video di prova
↓
Deploy su Pi → Shadow / Autonomous test
↓
Raccogli failure → torna all'inizio

Aggiungete:
- Test set fisso (mai usato per training) con metriche separate: mIoU, precision/recall su ostacolo e pericolo, false positive rate sul corridoio.
- Closed-loop evaluation: non solo mIoU, ma "quante volte l'avoid sarebbe scattato correttamente" su video reali.

## 4. Cosa fare questa settimana (priorità)
- Sistemare logger02 B (cablaggio) → raddoppia i dati.
- Aumentare pesi sulle classi critiche + OHEM + Dice loss.
- Generare 5-10k frame sintetici di corridoio (anche grezzi) e mescolarli.
- Fare un secondo round di training e confrontare con confronta.py.
- Registrare 3-4 giri "hard" dedicati solo a situazioni al limite dell'avoid.

## 5. Extra tecnici utili
- Quantizzazione INT8 il prima possibile (Hailo o XNNPACK sul Pi). DDRNet-23-slim quantizza bene.
- Multi-frame: invece di singolo frame a 2 Hz, considerate uno stack temporale leggero (3 frame) per stabilizzare le decisioni.
- Behavioral cloning end-to-end (sterzo + freno) può partire in parallelo non appena avete un buon modello di percezione: usate la segmentazione come input o come auxiliary task.

## Regole deterministiche sul Pi (servizi del modello piccolino)
Questi sono punti per i servizi che devono girare nel modello piccolino del Pi.
Queste regole sono più sottili e importanti dei semplici "frena" / "sterza". Sono il vero cervello di sicurezza e comportamento, e devono essere deterministiche, leggibili e testabili (non neurali).

1. Corridor / Free-space Management (il più importante)
- Larghezza corridoio effettiva: calcola continuamente la larghezza libera a 1.5–4 m davanti (usando segmentazione + depth).
- Margine di sicurezza laterale: se il margine sinistro o destro scende sotto una soglia (es. 0.25–0.35 m), genera un bias di sterzo proporzionale.
- Centering vs Preferred side: regola che decide se stare al centro del corridoio o preferire un lato (es. destra in presenza di ostacoli intermittenti a sinistra).
- Corridor collapse prediction: se il corridoio si stringe troppo rapidamente nel tempo → pre-frenata o stop.

2. Risk & Threat Assessment (oltre il semplice "ostacolo")
- Time-to-collision (TTC) e Time-to-closest-approach per ogni ostacolo dinamico e statico.
- Closing rate (si sta avvicinando o allontanando?).
- Risk score multi-fattore: distanza + TTC + classe (persona > bici > auto > statico) + velocità relativa.
- Hard vs Soft obstacle: muro/cordolo vs persona/animale vs vegetazione.

3. Speed Policy (molto sottile e critica)
- Velocità massima consentita in funzione della larghezza del corridoio libero.
- Velocità massima in funzione del rischio massimo nel campo visivo.
- Decelerazione preventiva quando il corridoio si restringe o appare un ostacolo lontano.
- "Comfort speed" vs "Emergency speed".
- Stop completo se il corridoio libero davanti scende sotto una distanza minima (es. 1.8–2.2 m a seconda della velocità).

4. Lateral Behavior Rules
- Lane centering (o corridor centering) con guadagno variabile.
- Obstacle sidestep: se un ostacolo è su un lato e c'è spazio sull'altro → spostamento laterale controllato invece di sola frenata.
- Wall following leggero quando si è molto vicini a un muro (tipico in passaggi stretti).
- Recovery da scostamento: se si è fuori dal corridoio ideale, torna dentro con rampa di sterzo limitata.

5. Class-specific Behaviors (deterministici)
- Persona / bambino / animale: margini di sicurezza più alti + decelerazione più aggressiva + preferenza a fermarsi piuttosto che passare vicino.
- Veicolo in movimento: yield / stop se taglia la traiettoria.
- Ostacolo statico alto (muro, cancello, auto parcheggiata): comportamento diverso da ostacolo basso (cordolo, buca, sasso).
- Segnaletica / stop line / attraversamento: regole dedicate (anche se ancora semplici).

<!-- voce di Daniele, 2026-12-01 notte (seguito, "Ad Asmile/capo") — integrata com'è. Implementazione: pi/autonomous/policy/ + training/virtuale/, piano della notte in agents/piani/notte_20261201.md -->

6. State Machine di alto livello
Dovete avere stati chiari e transizioni deterministiche:
- NORMAL_CRUISE
- CAUTIOUS (corridoio stretto o rischio medio)
- AVOIDING (manovra laterale in corso)
- YIELDING / STOPPING
- EMERGENCY_BRAKE
- RECOVERY (dopo un intervento o perdita di corridoio)
- BLOCKED (impossibile proseguire → stop + eventuale segnalazione)
Ogni stato ha i suoi limiti di velocità, guadagni di sterzo e soglie di rischio.

7. Altre regole sottili ma potenti
- Hysteresis su tutte le soglie (per evitare oscillazioni: entrata e uscita da uno stato con soglie diverse).
- Rate limiting su sterzo e freno (non solo limiti assoluti).
- Prediction horizon: proietta la posizione della bici e degli ostacoli 1–2 secondi avanti e valuta la collisione futura.
- Blind spot / low confidence handling: se la segmentazione o la depth ha confidenza bassa in una zona critica → comportamento più conservativo.
- Minimum progress rule: se dopo X secondi non si è avanzati abbastanza (es. bloccati da ostacolo mobile), cambia strategia o si ferma in sicurezza.

Come organizzarli nel codice
Perception (DDRNet + Depth + Tracking)
        ↓
World Model / Scene Representation (corridoio, oggetti, TTC, risk map)
        ↓
Deterministic Policy Layer  ← qui vivono le regole
        ↓
Low-level Controllers (steering PID / VESC + brake servo)
Le regole devono essere pure funzioni o una piccola state machine, con parametri facilmente tunabili e loggabili.

Mandato a capo (stessa voce): automatizzare ancora meglio i giri e le richieste del maestro; alzare il livello di percezione;
pipeline virtuale di training con mock delle camere calibrate di #001 e situazioni simili a quelle viste o inventate;
scegliere quello che serve davvero al target, log di ogni decisione, scaletta prima di partire, step dopo step.
"Domani mattina esco a provare il modello piccolino sul Pi."
