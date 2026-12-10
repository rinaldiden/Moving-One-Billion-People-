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

# Asmile v1.2

**Asmile** è la guida autonoma che democratizza la libertà di movimento: una bici a trazione umana che vede la strada con due
camere e aiuta chi la guida a frenare e a tenere la traiettoria. Questa è la versione **1.2** (10 dicembre 2026).

> Stato: **in prova in ombra**. Asmile registra cosa farebbe, ma **non comanda né freno né sterzo**. I numeri qui sotto vengono
> da giri registrati e rigiocati al computer, non da una guida autonoma vera.

## Come è fatto: i 7 comparti

Asmile è fatto di 7 comparti. Ognuno si migliora e si misura per conto suo.

1. **Segmentazione**: rete DDRNet-23-slim, 512x288 in grigio, 61 classi, ONNX INT8 per CPU.
2. **Distanza dalle due camere**: stereo, mai da una camera sola.
3. **Oggetti**: macchie dentro o accanto al corridoio diventano oggetti con misure vere.
4. **Tracce**: ogni oggetto è seguito nel tempo (velocità propria, chi entra di lato).
5. **Filtri**: tolgono quello che non è un ostacolo (cose a terra, riflessi, distanze impossibili, manubrio).
6. **Corridoio**: dove va la bici, da sterzo e ruota. Largo 1,30 m.
7. **Regole**: le regole di Daniele, deterministiche.

## Cosa cambia rispetto alla v1

**Comparto 1, segmentazione: rete nuova, insegnata dal maestro.** Il maestro (DINOv2 grande, sul computer) vede meglio di
Asmile; ha etichettato 23 691 fotogrammi, e Asmile ha imparato da lui. Stessa rete e stesso calcolo della v1. L'uscita della
rete è riscritta per costare meno sul computer di bordo (sul Mac -37% di tempo a parità di pixel).

| segmentazione | v1 | **v1.2** |
|---|---|---|
| linea di stop a terra (test fisso) | 0,43 | **0,53** |
| stop a terra visti entro 10 m sui giri di prova | 4 su 8 | **6 su 8** |
| riflessi di notte scambiati per strisce (un caso difficile) | 293 pixel | **14 pixel** |
| persone (test fisso) | 0,20 | **0,27** |
| strisce pedonali (test fisso) | 0,083 | 0,013 (il maestro le disegna diversamente: da guardare in strada) |

**Comparto 7, regole: dalle correzioni di Daniele sui video.**
- **Linea di stop a terra**: la regola prende insieme le lettere della scritta STOP e la riga di arresto perpendicolare oltre la
  scritta («c'è scritto e linea perpendicolare»). Sul caso più chiaro Asmile comincia a frenare 0,1 s prima di Daniele, a
  10,4 m (con la v1: 1,5 s dopo). La scritta da sola non basta.
- **Persone sulle strisce**: si decide in base a distanza e tempo alla velocità di quel momento. A 12 m a 11 km/h non si frena;
  si tiene d'occhio chi è nel corridoio o di lato e va verso il corridoio. Di notte, in un passaggio stretto con persone, prima
  si rallenta dolce.
- **Veicoli con i fari**, **emergenza solo su un oggetto confermato**, **bici ferma = nessun azionamento**.

**Sterzo**: il sensore ora sta sulla trasmissione 1:5; il centro e i finecorsa si segnano per periodo, letti da un'unica fonte.

**A bordo**: la v1.1 non partiva sul computer di bordo per un file mancante. Dalla v1.2 il pacchetto si prova da una cartella
vuota prima di installarlo.

## Numeri di prova (onesti)

Rigioco al computer di 5 giri in città (Tirano, 30/11-03/12), 58 frenate di Daniele. Le soste volute (un caffè) e i pedoni
fuori dal corridoio non contano.

| | v1 / v1.1 | v1.2 regole, visione v1 | **v1.2** |
|---|---|---|---|
| frenate di Daniele anticipate o accompagnate | 31 / 58 | 31 / 58 | 29 / 58 |
| frenate in più (senza una frenata di Daniele vicina) | 91 | 75 | 84 |
| episodi con emergenza | 9 | 6 | 7 |

In parole semplici:
- le **regole** nuove tolgono frenate e emergenze inutili (91 → 75, 9 → 6) senza perdere frenate di Daniele;
- la **visione** nuova vede meglio stop a terra, persone e riflessi. Vedendo più giusto, alcune regole scattano in modo diverso
  (un muretto ora è visto come muro, non come camion): sono lavoro per le regole, il prossimo passo;
- 4 dei 5 giri sono serviti a tarare le regole: non sono una prova pulita. Il giudizio vero è la prova su strada di Daniele.

## Limiti

- Stop a terra: 2 su 8 ancora non visti in tempo; la riga di arresto a volte è dipinta come "freccia a terra".
- Strisce pedonali più deboli della v1 nella segmentazione.
- Lo sterzo è solo una proposta nel registro, non viene azionato.
- Una sola bici, città, giorno e sera. Notte piena, pioggia, neve: non provate.
- Non è un sistema di sicurezza certificato. È un progetto di ricerca.

## Uso

```python
import onnxruntime as ort, numpy as np
s = ort.InferenceSession("asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx", providers=["CPUExecutionProvider"])
grigio = np.zeros((288, 512), np.uint8)              # immagine in grigio 512x288, valori 0-255
classi = s.run(None, {"gray": grigio[None, None].astype(np.float32)})[0][0]   # 288x512, indice della classe (0-60) per pixel
```

La rete della v1 (`asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8.onnx`) resta nel repository.

## Chi

Daniele Rinaldi e le Persone del progetto Moving One Billion People. Con profonda gratitudine 🙏
