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
