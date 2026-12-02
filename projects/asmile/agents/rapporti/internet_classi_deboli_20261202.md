# Immagini da internet per le classi deboli del piccolino — 02/12/2026

Richiesta di Daniele (02/12): "servono più immagini: le prendi da internet e le metti nella nostra condizione di visuale e da
quelle impari, nelle classi con meno precisione [...] falle a parte ma arriva a vederle e valutarle bene come quelle del giro,
poi le fai entrare tutte nel piccolino".

**Stato: FERMO PER DISCO.** Lo spazio libero è sceso sotto i 6 GB (5,1 GB alle 15:10) e, come da regola, ho fermato tutto.
Il dataset a parte c'è (1745 immagini) ed è stato misurato. **L'esperimento di allenamento NON è partito** (il controllo è
stato fermato all'epoca 3): **confronta.py non ha ancora un verdetto.**
Chi ha consumato il disco: io occupo 128 MB in tutto (immagini convertite; i json panottici Mapillary li ho cancellati su richiesta del coordinatore quando il Mac era a 5 GB). Il grosso è venuto dallo
swap (+1 GB alle 14:52, con SAM 3 del giro + mio allenamento + scaricatore insieme in RAM) e dai video `_seg_auto` del
maestro (300 MB l'uno). Ho pulito i 125 MB della cache `uv` di pyarrow (li avevo creati io).

## 1. Sorgenti e licenze

| sorgente | cosa | licenza | uso commerciale | fonte primaria |
|---|---|---|---|---|
| Mapillary Vistas v2.0 | 20 000 foto di strada da tutto il mondo, 124 classi a mano: linea di stop, strisce, linee, tombini, buche, cordoli | Mapillary Vistas Research Use License, CC BY-NC-SA 4.0 | **NO** (licenza commerciale a pagamento da Mapillary/Meta) | https://www.mapillary.com/dataset/vistas, zip ufficiale v2.0 dalla copia HF `candylion/mapillary-vistas-v2` (gated, accesso preso col nostro account HF) |
| sidewalk-semantic | 1000 foto da marciapiede (Belgio 2021), punto di vista basso | CC BY-NC 4.0 | **NO** | https://huggingface.co/datasets/segments/sidewalk-semantic |
| COCO panoptic val2017 | 5000 foto varie: cani, gatti, cavalli, persone, bici | annotazioni CC BY 4.0, immagini Flickr con licenze miste | annotazioni sì, immagini da verificare una per una | https://cocodataset.org/#panoptic-2017 (copia HF `nielsr/coco-panoptic-val2017`) |

Scartate: Cityscapes, BDD100K, ADE20K, KITTI, ApolloScape (solo ricerca, e niente linea di stop separata); lo zip intero
di Mapillary (29 GB). **Il nodo da decidere:** se il piccolino va sulle bici vendute, Mapillary e sidewalk non si possono
usare senza licenza commerciale. Alternativa commerciale da verificare: A2D2 di Audi (CC BY-ND 4.0, ha strisce, linee,
cordoli, marciapiedi), però pesa più di 100 GB in blocco unico.

Come ho scaricato: lo zip Mapillary l'ho letto **a distanza** (indice dello zip e json panottico, poi solo i file scelti).
I parquet li ho letti a pezzi. Gli originali non hanno mai toccato il disco: in memoria, convertiti, salvati solo a 512x288.

## 2. Tabella delle classi

`training/segmentation/internet/fai_mappa.py` contiene la tabella leggibile e genera `mappa_classi.json`.
Mapillary: 124 classi, di cui 87 mappate. sidewalk: 35 classi, 26 mappate. COCO: 27 categorie mappate, le altre ignorate.
Dove non è certo, il pixel va a 255. Le scelte che contano:
- "wheeled slow" di Mapillary va a 255: dentro ci sono carrozzine e passeggini, ma anche carrelli.
- "ground animal" va ad animale (altro).
- "pedestrian area" va a strada (regola tua del 02/12 su porfido e pavé).
- Ciclisti e motociclisti vanno a persona.
- Per le classi doppie ho usato quella che SAM 3 usa davvero da noi: road marking e non linee_stradali, pothole e non buca.
- Limite noto: gli edifici di Mapillary hanno dentro porte e vetrine. Lì restano "edifici", mentre da noi sono classi a parte.

## 3. Conversione nella nostra visuale (`converti_visuale.py`)

1. **Grigio**: pesi R 0,40, G 0,42, B 0,18. Il product brief OV9281 non dà la curva spettrale: solo che è forte nel vicino
   infrarosso (13000 mV/µW·cm²·s a 850 nm, metà a 940 nm). Il filtro IR del modulo Inno-Maker non è scritto da nessuna parte.
2. **Campo visivo** come il nostro (45° in orizzontale, f 613 px su 512).
3. **Posizione verticale**: la riga della strada più lontana cade dove cade nei nostri fotogrammi (riga campionata dalla
   distribuzione vera di #001). L'altezza 0,83 m contro 1,2-1,6 m dell'auto non si compensa senza profondità: è un limite.
4. **Ottica e video**: a 1152x648 sfocatura, rumore e JPEG a blocchi 8x8 di bassa qualità (come l'h264), poi riduzione a
   512x288.
5. **Luce**: l'istogramma viene portato su quello di un nostro fotogramma vero preso a caso.

Scarto anche i ritagli con più del 35% da ignorare, o con il cofano o il supporto della camera in basso.

**Scoperta da verificare (non toccato niente sul Pi):** nei nostri fotogrammi la strada arriva fino alla riga ~127 (5% dei
casi) e in un vicolo dritto fino alla ~100. Quindi l'orizzonte vero sta verso la riga 95-120, cioè la camera è inclinata in
giù di circa 0-2°. Con un pitch di 7,4° l'orizzonte sarebbe a riga 34 e la strada visibile finirebbe a ~5-8 m.
Nella memoria della selfcalib (07/11), 7,4° è il pitch **relativo fra le due camere**, non l'inclinazione verso terra.
`pi/autonomous/seg_ombra/servizio.py` (Geometria: distanza per riga e corridoio) e `training/virtuale/reale_aumentato.py`
lo usano invece come inclinazione verso terra. Da far verificare ad asmile-calib con le foto col metro (riga del bersaglio a
10-15 m).

## 4. Il dataset a parte

Cartella: `~/.asmile_seg_models/pi/internet/{img,lab}/<sorgente>/<id>.png` più `indice.jsonl`, nello stesso formato del
reale aumentato. 1745 immagini: Mapillary 1113 (fermato a 1113 su 4000 scelte), sidewalk 449 su 1000 (le altre senza suolo
centrale o troppo da ignorare), COCO 183.

Immagini che contengono la macro (almeno 20 pixel):

| macro | Mapillary | sidewalk | COCO | totale |
|---|---|---|---|---|
| persona | 1021 | 131 | 154 | **1306** |
| animale | 44 | 0 | 19 | **63** (cani 4, gatti 5, cavalli 8: troppo pochi) |
| strisce | 862 | 53 | 0 | **915** |
| linee | 1020 | 0 | 0 | **1020** |
| linea_stop | 668 | 0 | 0 | **668** (da noi 125 immagini in tutto) |
| marciapiede_cordolo | 1097 | 445 | 137 | 1679 (cordolo 1407, tombino 561) |
| strada | 1110 | 408 | 117 | 1635 |
| bici | 576 | 77 | 57 | 710 |
| vetro | 0 | 61 | 4 | 65 |
| buca / gradino | 21 / 0 | 0 / 37 | 0 | pochi |

## 5. Sembrano nostre? I numeri

400 fotogrammi veri di #001 con strada contro le convertite. Valori p10 / mediana / p90.

| misura | nostri #001 | Mapillary | sidewalk | COCO |
|---|---|---|---|---|
| luminosità media | 81 / 96 / 106 | 84 / 97 / 108 | 86 / 100 / 111 | 84 / 98 / 109 |
| contrasto (dev.) | 27 / 35 / 49 | 29 / 37 / 49 | 29 / 36 / 49 | 29 / 36 / 52 |
| nitidezza (var. Laplaciano) | 19 / **54** / 143 | 11 / **29** / 84 | 10 / 29 / 85 | 12 / 31 / 96 |
| rumore | 0,9 / 1,6 / 2,8 | 0,7 / 1,3 / 2,3 | 0,7 / 1,3 / 2,3 | 0,8 / 1,3 / 2,3 |
| blocchi 8x8 (1 = nessuno) | 0,99 / 1,06 / 1,15 | 0,98 / 1,02 / 1,08 | 0,98 / 1,02 / 1,06 | 0,98 / 1,03 / 1,08 |
| riga della strada più alta | 131 / 155 / 227 | 136 / 159 / 231 | 3 / 142 / 173 | 132 / 163 / 237 |
| frazione di suolo | 0,15 / 0,28 / 0,42 | 0,14 / 0,35 / 0,46 | 0,23 / 0,39 / 0,77 | 0,10 / 0,30 / 0,50 |
| vegetazione / strada | 0,57 / **0,94** / 1,21 | 0,56 / **0,78** / 1,13 | 0,44 / 0,62 / 0,83 | 0,50 / 0,73 / 1,18 |

Istogramma (16 fasce): quasi identico, scarto massimo per fascia 0,014.

Cosa va bene: luce, contrasto e posizione della strada coincidono.
Cosa resta da sistemare nella v2 del convertitore:
- Le convertite sono **troppo morbide**: nitidezza mediana 29 contro 54. Togliere la sfocatura finale, JPEG meno pesante.
- Hanno un po' meno rumore e meno blocchi dei nostri.
- La **vegetazione da noi è più chiara** (0,94 contro 0,78). Probabilmente il modulo lascia passare un po' di vicino
  infrarosso: provare un peso più alto sul rosso (R 0,5 G 0,4 B 0,1).
- sidewalk ha foto che guardano solo per terra (riga p10 = 3).

Mosaici:
- righe alterne nostre/convertite: `/private/tmp/claude-501/-Users-danielerinaldi-progetti-Moving-One-Billion-People-/512ca91f-6696-4ad2-8c56-37d13d9b5acb/scratchpad/valuta/mosaico_nostri_vs_internet.png`
- etichette sovrapposte: `/private/tmp/claude-501/-Users-danielerinaldi-progetti-Moving-One-Billion-People-/512ca91f-6696-4ad2-8c56-37d13d9b5acb/scratchpad/valuta/mosaico_etichette_internet.png`

A occhio sembrano fotogrammi nostri: grigie, morbide, vicoli e incroci. Le etichette combaciano con le immagini.

## 6. Esperimento (preparato, NON eseguito)

`train.py` ha tre opzioni nuove, con i default invariati: il giro in corso non cambia comportamento.
- `--solo-internet`: pre-allenamento solo sulle internet, con val e prova sempre sulle nostre sessioni.
- `--mix-internet F` e `--dir-internet`: aggiungono le internet al train.
- `--indice-righe N`: congela l'indice SAM 3. Serve perché il giro agg_20261202_1333 sta aggiungendo fotogrammi.
  Lo stato all'inizio del giro è N = 5690.

Attenzione: il test fisso oggi ha 594 immagini, quando round2 è stato misurato ne aveva 561. Il confronto onesto è quindi
contro un **controllo rifatto adesso** con la stessa ricetta, oltre al confronta.py contro round2.

Comandi, da lanciare uno alla volta quando il disco torna sopra 6 GB (il coordinatore: sotto 4 GB fermi tutti) (meglio a giro finito, senza SAM 3 in RAM):
```
P=~/.asmile_depth_venv/bin/python; T=training/segmentation/modello_pi/train.py; R=~/.asmile_seg_models/pi/runs
$P -u $T --epoche 40 --batch 8 --workers 2 --indice-righe 5690 --tag inet_controllo
$P -u $T --epoche 15 --batch 8 --workers 2 --indice-righe 5690 --solo-internet --tag inet_pre
$P -u $T --epoche 40 --batch 8 --workers 2 --indice-righe 5690 --da $R/ddrnet23slim_512x288_inet_pre/migliore.pt --mix-internet 0.1 --tag inet_fine
$P training/segmentation/modello_pi/confronta.py $R/ddrnet23slim_512x288_round2 $R/ddrnet23slim_512x288_inet_fine
$P training/segmentation/modello_pi/confronta.py $R/ddrnet23slim_512x288_inet_controllo $R/ddrnet23slim_512x288_inet_fine
```
Lezione già pagata con l'aumentato: se il modello impara il finto, peggiorano persona e linea di stop. Per questo la
rifinitura è sul reale, con le internet al 10% al massimo, e il giudice è il test fisso nostro (persona -0,01 = PEGGIO).

## 7. Cosa propongo per farle entrare nel piccolino

1. Prima la v2 del convertitore (nitidezza, rumore, peso del rosso) e di nuovo le misure: è veloce.
2. Poi l'esperimento qui sopra. Entra solo se confronta.py dice MEGLIO o UGUALE **contro il controllo** e contro round2.
3. Se passa, si aggiunge il passo a `aggiorna_modello.sh`: pre-allenamento internet una volta sola, poi ogni giro riparte da
   quei pesi.
4. Animali: servono altre sorgenti. Ci sono solo 63 immagini, e cani 4. Prossima candidata COCO train2017 panoptic
   (118 000 foto, ~4000 con cani), letta a distanza come Mapillary. Passeggini e carrozzine: LVIS ha "baby buggy" e
   "wheelchair" sulle foto COCO (annotazioni CC BY 4.0).
5. **Decisione tua:** licenze NC. Per l'esperimento vanno bene. Per un modello sulle bici di altri serve una licenza
   commerciale Mapillary oppure sorgenti commerciali (A2D2, COCO verificando le immagini una per una).

## File

- `training/segmentation/internet/fai_mappa.py`, `mappa_classi.json`: tabella delle classi
- `training/segmentation/internet/converti_visuale.py`: conversione nella nostra visuale; cache delle misure dei nostri in
  `~/.asmile_seg_models/pi/internet/riferimento.json`
- `training/segmentation/internet/scarica_converti.py`: scarica, sceglie, converte, con guardia del disco a 6 GB
- `training/segmentation/internet/valuta_visuale.py`: misure e mosaici
- `training/segmentation/modello_pi/train.py`: opzioni `--solo-internet`, `--mix-internet`, `--dir-internet`, `--indice-righe`
- dati scaricati (non fidati) in `~/.asmile_seg_models/pi/internet/_scaricati/`: restano solo README e config Mapillary.
  I json panottici (167 MB) sono CANCELLATI: per riprendere Mapillary vanno riletti dallo zip a distanza (28 MB compressi),
  `scarica_converti.py` li cerca in `_scaricati/mapillary/`
