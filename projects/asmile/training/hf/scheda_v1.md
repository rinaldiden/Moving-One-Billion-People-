---
language:
- it
- en
license: other
tags:
- autonomous-driving
- bicycle
- semantic-segmentation
- stereo
- onnx
- raspberry-pi
pipeline_tag: image-segmentation
---

<!-- SCHEDA PRONTA, NON CARICATA (1.1, 07/12). Si carica dopo il test su un giro nuovo, quando lo dice Daniele. -->

# Asmile v1.1

**Asmile** è la guida autonoma che democratizza la libertà di movimento: una bici a trazione umana che vede la strada con due
camere e aiuta chi la guida a frenare e a tenere la traiettoria. Questa è la versione **1.1** (7 dicembre 2026) della prima versione reale (1.0, 6 dicembre),
fissata con tutti i suoi pezzi: rete che vede, distanza dalle due camere, regole che decidono.

## Cosa cambia nella 1.1

Il sensore dello sterzo è stato smontato e rimontato (4 dicembre) e il manubrio ha una trasmissione nuova. Ora c'è **una sola
fonte** che dice, per ogni periodo, dov'è il centro dello sterzo, dove sono i finecorsa e da che parte cresce la lettura: la usano
il corridoio di bordo, il rigioco al computer e il programma che muove lo sterzo. Ogni giro registrato viene letto con lo sterzo
del **suo** periodo.

La rete, le regole e i parametri sono **gli stessi della 1.0**. Rigiocata sugli stessi 5 giri, la 1.1 prende **le stesse identiche
decisioni** della 1.0, fotogramma per fotogramma: i giri sono tutti di prima del rimontaggio, e con lo sterzo del loro periodo
vengono letti esattamente come prima.

> Stato: **in prova in ombra**. Asmile v1.1 registra cosa farebbe, ma **non comanda né freno né sterzo**. Il freno e lo sterzo
> restano a chi guida. I numeri qui sotto vengono da giri registrati e rigiocati al computer, non da una guida autonoma vera.

## Le regole, prima di tutto

La rete **vede**; le **regole decidono**. Sono regole scritte, poche righe di confronti, che vengono dalle guide e dalle
correzioni di Daniele. Le più importanti:

| | regola | cosa fa Asmile |
|---|---|---|
| Z0 | la bici è **ferma** (ruota, IMU, GPS e camere d'accordo) | **nessun azionamento** |
| F1-F8 | cosa a terra (tombino, porfido, riflesso), vetro piccolo, distanza impossibile, manubrio | non è un ostacolo |
| E1-E2 | ostacolo confermato davanti, che non si può scansare, e la frenata dolce non basta | emergenza |
| L1 | linea o cartello di **STOP** a un incrocio, vista e confermata da lontano | ferma la bici pochi cm prima della linea |
| P1 | persona nel corridoio | se c'è posto la sorpassa rallentando (in strada mai a destra), altrimenti frena dolce in tempo |
| P2-P4, C6 | veicolo davanti, chi ci precede, chi **entra di lato** nel corridoio | frena dolce / rallenta / tiene d'occhio |
| V1-V2 | passaggio stretto (sotto 1,10 m non si passa) | frena prima / rallenta e si centra |
| C1, S7 | curva troppo veloce, oltre 15 km/h | rallenta |
| B1-B4, S8 | ostacolo sul bordo o fermo al centro con un passaggio a lato, muro troppo vicino | correzione di sterzo (oggi solo registrata) |

Corridoio della bici: **1,30 m** di larghezza (sagoma della bici 1,10 m + margini). La tabella completa, con l'origine di ogni
numero, è in `regole_asmile.py` (`TABELLA`).

## Come è fatto (i comparti)

1. **Segmentazione** — rete DDRNet-23-slim, ingresso 512x288 in grigio, 61 classi (persone, bici, veicoli, animali, pali,
   muri, strada, marciapiede, strisce, linea di stop, cartello stop...), ONNX INT8 per CPU. Allenata con etichette di un modello
   grande (SAM 3) sulle guide di Daniele e corretta con le sue regole.
2. **Distanza dalle due camere** — due camere global shutter affiancate: la distanza di ogni cella (griglia 36x64) viene dalla
   coppia stereo, mai da una camera sola.
3. **Oggetti** — ogni macchia della segmentazione dentro o accanto al corridoio diventa un oggetto con distanza, larghezza e
   altezza fisiche, quanto sta sopra la strada, se tocca un muro.
4. **Tracce** — ogni oggetto è seguito nel tempo con un modello di moto: la distanza non salta, una macchia nuova non eredita
   la traccia di un'altra; da qui velocità propria e velocità laterale (chi entra nel corridoio).
5. **Filtri** — tolgono quello che non è un ostacolo (cose a terra, riflessi, distanze impossibili, il manubrio).
6. **Corridoio** — dove andrà la bici nei prossimi metri, dallo sterzo e dalla ruota (linea Tesla con curva che si mantiene).
7. **Regole** — la tabella sopra, deterministica: stessi ingressi, stessa decisione, decine di microsecondi.

## Numeri di prova (onesti)

Rigioco al computer di 5 giri registrati in città (Tirano, 30/11-03/12), **20 minuti in moto**, **60 frenate di Daniele**
(tolte 5 frenate che Daniele ha indicato come prove o come frenate del modello vecchio). Confronto con la versione di bordo
precedente.

| | versione di bordo precedente | **Asmile v1.0 e v1.1** |
|---|---|---|
| frenate di Daniele anticipate o accompagnate | 44 / 60 | **33 / 60** |
| episodi con emergenza | 146 | **9** |
| frenate in più (senza una frenata di Daniele vicina) | 116 (5,9 al minuto) | **89 (4,5 al minuto)** |
| emergenze con la bici ferma | 23 | **9** |

Cosa dicono, in parole semplici:
- le **emergenze inutili** quasi spariscono (146 → 9);
- le frenate in più calano poco, e in due giri crescono (v1 rallenta di più vicino a persone e varchi stretti);
- v1 **accompagna meno frenate** di Daniele di prima (33 contro 44): frena meno spesso, ma qualche frenata vera la perde.
  Per questo resta in ombra;
- 4 dei 5 giri sono serviti a tarare le regole: **non sono una prova pulita**. Il quinto (30/11) è solo semi-pulito.

## Limiti

- **Segmentazione a macchie**: i bordi sono a blocchi e alcune classi cambiano da un fotogramma all'altro; le regole e le
  tracce lo compensano, ma non del tutto.
- **Stop debole**: le linee di stop a terra si vedono tardi o non si vedono; il cartello aiuta quando c'è.
- **Giro nuovo da fare**: serve un giro mai visto, guidato normalmente, per misurare v1 in modo pulito.
- Lo **sterzo** è solo una proposta nel registro, non viene azionato. Con il sensore rimontato non c'è ancora nessun giro
  registrato: il primo giro nuovo serve anche a rimisurare dove sta il "dritto vero" del manubrio.
- Provata in città, di giorno e a fine giornata, su una sola bici. Notte, pioggia, neve: non provate.
- Non è un sistema di sicurezza certificato. È un progetto di ricerca.

## Uso

Asmile v1.1 gira sul computer di bordo della bici (CPU, ONNX Runtime). La rete da sola si può provare così:

```python
import onnxruntime as ort, numpy as np
s = ort.InferenceSession("asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8.onnx", providers=["CPUExecutionProvider"])
grigio = np.zeros((288, 512), np.uint8)              # immagine in grigio 512x288, valori 0-255 (la rete normalizza da sola)
classi = s.run(None, {"gray": grigio[None, None].astype(np.float32)})[0][0]   # 288x512, indice della classe (0-60) per pixel
```

## Chi

Daniele Rinaldi e le Persone del progetto Moving One Billion People. Con profonda gratitudine 🙏
