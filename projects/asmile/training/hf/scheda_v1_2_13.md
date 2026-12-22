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
- accessibility
pipeline_tag: image-segmentation
---

# Asmile v1.2.13

**Asmile** è la guida autonoma che democratizza la libertà di movimento: una bici a trazione umana che vede la strada con due
camere, **frena** e **corregge lo sterzo** mentre una Persona la guida. Progetto Moving One Billion People.

> **Stato vero, 22 dicembre 2026 sera.**
>
> **Sulla bici #001 gira la v1.2.12** (installata il 22/12, un giro alle 16:00). Il giro è andato male sullo sterzo: correzioni dai
> muri tenute troppo a lungo, ping-pong nei vicoli, un muretto, uno STOP mancato e uno falso. Gli errori sono in
> [`EVOLUZIONE.md`](EVOLUZIONE.md) e in `codice/errori_v1_2_12/`.
>
> **La v1.2.13 è pronta** (corregge quegli errori, provata al computer e per la prima volta con la bici che si muove nel rigioco):
> la firma e il giro sono previsti per il 23/12.
> - Il **freno** è comandato da Asmile.
> - Lo **sterzo** corregge dai muri (fino a 20 gradi sopra 8 km/h, fino a 45 sotto, sempre al massimo 20 gradi al secondo).
> - Daniele è sempre in sella con le mani sul manubrio e la leva del freno.
>
> **Asmile non guida da sola.** Aiuta chi guida, e ogni giro serve a vedere dove sbaglia.
>
> La storia completa, versione per versione, è in [`EVOLUZIONE.md`](EVOLUZIONE.md).

## A che punto siamo

| livello | cosa vuol dire | stato |
|---|---|---|
| L0 registra | camere e sensori allo stesso ms | **fatto** |
| L1 ombra | Asmile decide e registra, non comanda | **fatto** (dal 03/12) |
| L2 freno | Asmile comanda il freno | **in prova su strada** (dall'11/12), Daniele in sella |
| L3 sterzo | Asmile comanda lo sterzo | **correzioni dai muri in prova** (dal 19/12; v1.2.12 sbagliava la durata, v1.2.13 la corregge); curve ampie solo in ombra, dalla strada vista (D053) |
| L4 autonomia | va da A a B da sola | **no** |

## Cosa vede (i modelli in `modelli/`)

Asmile è fatto di 7 comparti. Ognuno si misura per conto suo: segmentazione, distanza dalle due camere, oggetti, tracce,
filtri, corridoio, regole.

| file | cosa | dalla versione |
|---|---|---|
| `asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx` | segmentazione, 61 classi, grigio 512x288, INT8, imparata dal maestro | v1.2 (in uso) |
| `asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8.onnx` | segmentazione della v1 | v1 (riserva) |
| `asmile_piccolino_stereo_fine4_v3d_veloce.onnx` | distanza dalle due camere | **v1.2.7** (in uso) |
| `asmile_piccolino_stereo_fine4_v3d.onnx` | distanza, versione di prima | v1.1-v1.2.6 |

Sulla distanza:
- La versione veloce ha la stessa rete e gli stessi pesi della v3d, con il 47% di calcolo in meno sul Mac.
- Su 5656 decisioni le scelte sono identiche, e l'esame del metro non cambia.
- La distanza viene sempre dalle **due camere**, mai da una sola.

Tempi misurati su #001 in moto (giro del 16/12 16:42, 808 campioni):
- dal fotogramma alla decisione: **111 ms** a metà dei casi, 157 ms nel 95% dei casi, massimo 212 ms;
- catena di bordo: 84 ms, 110 ms nel 95% dei casi.

## Cosa comanda (attuazione)

### Freno

1. **Il percorso del comando.** Asmile manda la richiesta a un servizio, che la esegue 50 volte al secondo su un servo. Il
   servo spinge un freno idraulico da bici e non va **mai oltre 50 gradi**.
2. **La riserva.** Un secondo calcolo indipendente prende il comando se il primo tace. Se nessuno comanda, il freno si rilascia
   e il buzzer suona.
3. **La pre-carica.** Quando Asmile vede un pericolo che si avvicina, porta subito il freno a **20 gradi** (dalla v1.2.11; prima 24), con le pastiglie a
   contatto ma senza frenare. Così il morso arriva prima.
4. **La frenata.** È proporzionale al pericolo e viene **tenuta finché la causa c'è**.
5. **Il limite di velocità.** 20 km/h.
6. **Quanto si frena.** Si frena per evitare una collisione **da 0,1 km/h**. A bici ferma non si aziona niente.

Prova della catena intera sul Mac (codice vero, servo finto):
- 19 frenate chieste, 19 hanno mosso il servo;
- dalla richiesta al primo comando: massimo 23 ms.

Su strada (giro del 16/12 16:42):
- 18 frenate chieste in moto, 18 ricevute;
- 6 frenate oltre 35 gradi.

### Sterzo

1. **La meccanica.** Un motore Flipsky 6354 con un VESC muove il manubrio attraverso un riduttore 1:5 e una cinghia 20:45.
2. **I sensori (D041).** Un encoder AS5048A sull'albero del motore pilota il motore (FOC a encoder, controllo in velocità). Un
   encoder assoluto AMT22 sotto il piantone, 1:1 col manubrio, segna centro e finecorsa. I due sensori si controllano a vicenda.
3. **I limiti.** Al massimo **20 gradi** di manubrio e **20 gradi al secondo** (D047, D051). Dalla v1.2.11 Asmile sceglie la
   velocità della sterzata fra 6 e 20 gradi/s e tiene la corsa finché il manubrio arriva.
4. **Il bip.** Suona a ogni sterzata comandata: 1600 Hz, 90 ms acceso e 30 ms spento.
5. **I margini dai lati.** Mai una sterzata verso un lato sotto il margine minimo. Dalla v1.2.11 la correzione parte prima
   (0,36 m dal bordo della bici a 2 m/s).
6. **Sul giro del 19/12 18:05 (v1.2.10, notte).** 78 sterzate, 63 finite bene, **mai dalla parte sbagliata**; le corse erano
   corte (3 gradi fatti su 12 chiesti), corrette nella v1.2.11.

### Sensori e suoni (v1.2.11)

- Il cicalino disturbava il bus dei sensori e il registro si fermava per 1 s a ogni suono. Ora i sensori si leggono a parte:
  la riga esce sempre ogni 20 ms e un blocco dura al massimo ~0,1 s (D052).
- Suono nuovo all'inizio di ogni frenata d'emergenza (scala che sale 1000-2000-3000 Hz).

## Cosa gira in ombra (registra, non comanda)

Le cose in ombra servono a confrontare Asmile con quello che fa Daniele, prima di dargli il comando.

- **Sterzo ampio fino a 40 gradi dalla strada vista (D053, dalla v1.2.11).** L'angolo viene solo dalle camere, prima che
  Daniele giri. Stesso verso del manubrio: 61 % di notte, 77 % di giorno; anticipo fino a 0,5 s. Non basta ancora per comandare.
  L'ombra di prima, calcolata dalla curva che Daniele sta già facendo, coincideva al 97 % ma arrivava in ritardo.
- **Riconoscere gli stop.** Una testa della rete apposta per la linea di stop a terra è stata provata e **non è entrata**: dava
  troppi stop falsi. Gli stop li conferma il maestro con prove indipendenti (geometria dalle due camere, scritta, mappa).
- **Decisore v2 (D043).** È una rete piccola che proporrà freno e sterzo partendo dalle regole. Resterà in ombra, con un
  registro "perché X / perché non Y" per ogni scelta. Oggi esiste solo lo schema.

## Come impara

- **Il maestro.** Sono i modelli grandi sul Mac: SAM 3 e DINOv2 per le classi, la stereo tarata col metro, i perché delle
  frenate di Daniele. Guarda ogni giro e decide da solo dove Asmile ha fatto bene. A Daniele porta al massimo ~5 dubbi per
  giro, con il video.
- **La verità su come guidare viene solo da #001** (D042). I logger, cioè le altre bici con le camere, portano situazioni nuove.
  Non insegnano a guidare.
- **Le regole sono scritte e deterministiche.** Vengono dalle correzioni di Daniele sui video: stop a terra, persone sulle
  strisce, muri in curva, chi ti precede, margini dai lati. Ogni regola nuova viene rigiocata sui giri veri prima di entrare.

## Cosa non va ancora (onesto)

- **Il giro del 22/12 16:00 (v1.2.12).** Cosa è andato storto e perché (confronto con la v1.2.11 sullo stesso giro):
  - lo strato nuovo della v1.2.12 ricordava un muro per 2 s e teneva la correzione su quella misura vecchia: sterzate tenute 2-3 s
    invece di ~1 s, bici girata verso un muretto, ping-pong nei vicoli; poi una «via stretta» fatta col muro ricordato ha tolto la
    correzione di ritorno. Era un errore già corretto il 16/12 (v1.2.8b) e tornato senza che una prova se ne accorgesse;
  - una linea di STOP all'uscita di un parcheggio, in curva, non riconosciuta; poco dopo uno STOP falso da uno specchio stradale;
  - lo sterzo spento dopo una sbandata (falso allarme del controllo encoder-giroscopio) e mai più riacceso fino alla fine.
- **Cosa corregge la v1.2.13** (rigioco + prova a giro chiuso, non ancora su strada): durata della correzione = spostamento che serve
  (muso al massimo 6 gradi), il ritorno via da un muro vicino non si toglie più, al muretto frena e sterza, auto ferme lontane solo
  rallenta, linea di stop presa in curva, niente STOP dallo specchio, lo sterzo non si spegne per una sbandata e torna da solo.
  Sul giro del 22/12: momenti con un muro oltre il bordo della bici 28 → 9 (Daniele 9); correzioni 48 → 29.
- **Ancora aperto:** la rete non riconosce la linea di stop come classe (la regola la prende dalla geometria); il ritorno al muretto
  arriva 0,5 s dopo la v1.2.11; angoli grandi a bassa velocità; persone molto vicine viste come muro fino a ~1 m; ~200 ms dalla
  camera al freno.
- **I limiti della prova.** Una sola bici, in città (Tirano), di giorno e di sera. Pioggia forte e neve non sono provate.
- **Non è un sistema di sicurezza certificato.** È un progetto di ricerca.

## Prossimi passi

1. **v1.2.13 su strada** (23/12), poi il maestro sul video e il confronto con la v1.2.12 sullo stesso tipo di strade.
2. **Testa della linea di stop** riallenata con gli esempi nuovi.
3. **Ombra dello sterzo dalla strada vista** (D053) contro le sterzate di Daniele.
4. **Il decisore v2** in ombra (D043).
5. **Una scheda nostra al posto del Pi 5** (D045).

## File

- `modelli/`: ONNX, vedi la tabella sopra.
- `codice/`: allenamento, esami, rigioco, regole, corridoio.
- `codice/errori_v1_2_12/`: gli errori della v1.2.12 sul giro del 22/12, il confronto con la v1.2.11, i pattern e gli antipattern di guida.
- `codice/bordo_v1_2_13/`: il codice di bordo della v1.2.13 (pronta, non ancora su strada), cioè la visione di Asmile, le regole, il corridoio, il controllo
  dell'encoder dello sterzo, il servizio dello sterzo e l'ombra dalla strada vista. C'è anche la configurazione di #001: calibrazioni, periodi dello sterzo,
  soglie.
- `dati/`: esame del metro e coppie stereo con le distanze. Le immagini con licenza non commerciale non sono incluse.
- `risultati/`: i risultati di ogni allenamento.
- `v1/`: le versioni fissate (v1, v1.1, v1.2).
- `EVOLUZIONE.md`: tutte le versioni, cosa è cambiato e cosa è successo su strada.

**La parte di sicurezza non è pubblica.** Sono la firma dei pacchetti, l'aggiornamento A/B con il ritorno alla versione buona,
la riserva del freno, i controlli all'accensione e il deploy. Restano fuori di proposito.

## Uso

```python
import onnxruntime as ort, numpy as np
s = ort.InferenceSession("asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx", providers=["CPUExecutionProvider"])
grigio = np.zeros((288, 512), np.uint8)              # immagine in grigio 512x288, valori 0-255
classi = s.run(None, {"gray": grigio[None, None].astype(np.float32)})[0][0]   # 288x512, indice della classe (0-60) per pixel
```

## Chi

Daniele Rinaldi e le Persone del progetto Moving One Billion People. Con profonda gratitudine 🙏
