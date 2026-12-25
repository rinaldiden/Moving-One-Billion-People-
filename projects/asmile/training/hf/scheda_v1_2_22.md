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

# Asmile v1.2.22

**Asmile** è la guida autonoma che democratizza la libertà di movimento: una bici a trazione umana che vede la strada con due
camere, **frena** e **corregge lo sterzo** mentre una Persona la guida. Progetto Moving One Billion People.

> **Stato vero, 25 dicembre 2026.**
>
> **Sulla bici #001 è installata la v1.2.22** (25/12 mattina), attiva dalla prossima accensione. L'ultimo giro su strada è del
> 24/12 17:26 (v1.2.18).
>
> **Cosa migliora la v1.2.22.**
> - **Regole circa 4 volte più veloci, a parità di decisioni** (D084.2). Sul Mac un passo della guida va da 11,0 a 2,3 ms a metà
>   dei casi e da 19,5 a 5,3 ms nel 99% dei casi; le sole regole da 7,5/12,3 a 2,3/5,2 ms. Su 4 giri veri di #001 frenate,
>   emergenze e sterzate sono **identiche** alla v1.2.21, con tolleranza zero. Verdetto del controllore **asmile-regressione: PASSA**
>   (al computer). I ms veri sul Pi si leggono dal primo giro.
> - Il vecchio avoid non gira più dentro Asmile a ogni fotogramma (D087).
> - Le regole della v1.2.21 (D082, D085), dalle risposte di Daniele sul giro del 24/12: frenata calcolata sullo spazio di frenata
>   alla velocità del momento, emergenza subito se la frenata dolce non basta, portoni come muri, strada che finisce nel corridoio,
>   correzioni dai muri più piccole sopra 10 km/h.
>
> **Candidati IN PROVA (NON sono a bordo, NON sono in `modelli/`).** Vedi la sezione «Candidati D084».
>
> **Asmile non guida da sola.** Aiuta chi guida, e Daniele è sempre in sella con le mani sul manubrio e la leva del freno.
>
> La storia completa, versione per versione, è in [`EVOLUZIONE.md`](EVOLUZIONE.md).

## Candidati D084 (in prova, non ancora a bordo)

Daniele (D084.3): «sono convinto possiamo fare senza acceleratore un lavoro eccellente». Sono misurati, ma aspettano il PASSA dei
loro critici (asmile-bordo-misura per i tempi, asmile-occhio per le distanze) e un giro vero. Il modello **non** è pubblicato qui
come modello ufficiale.

| candidato | cosa migliora (misurato) | stato |
|---|---|---|
| **Rete stereo piccola S3n** (distillata dal maestro, 143 M MAC contro 490, stesso ingresso e uscita) | esame del metro **1,7% → 1,5%**; esame con la ruota su 6 giri tenuti fuori: meglio in tutte le fasce 0-10 m di giorno e di notte (giorno 6-10 m: 1,11 → 0,71 m); frenate a vuoto 14,8 → 13,0 al minuto; sul Pi uguale al Mac entro 7e-6 | IN PROVA |
| **Ciclo a due stadi** (la distanza in un thread a priorità piena, la guida su un core suo) | al banco sul Pi a pieno carico: distanza **93-111 → 30-40 ms** a metà dei casi (~3 volte più veloce), 158-212 → 61-83 ms nel 99%; dal fotogramma alla decisione 238-295 → 112-142 ms nel 99%; attesa del fotogramma 24-35 → 0-5 ms | IN PROVA |

Provati e scartati: segmentazione con la coda più piccola (nessun guadagno sulla decisione), distanza int8 (p99 +41%), segmentazione
e distanza in serie sullo stesso fotogramma (allunga la decisione).

## A che punto siamo

| livello | cosa vuol dire | stato |
|---|---|---|
| L0 registra | camere e sensori allo stesso ms | **fatto** |
| L1 ombra | Asmile decide e registra, non comanda | **fatto** (dal 03/12) |
| L2 freno | Asmile comanda il freno | **in prova su strada** (dall'11/12), Daniele in sella |
| L3 sterzo | Asmile comanda lo sterzo | **correzioni dai muri in prova** (dal 19/12); curve ampie solo in ombra, dalla strada vista (D053) |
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

Tempi misurati su #001 in moto (giro del 16/12 16:42, 808 campioni; i giri del 23-24/12 a carico pieno sono più lenti, vedi i candidati D084):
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

- **Tempi sul Pi.** Nei giri in moto del 23-24/12 (1 599 decisioni), dal fotogramma al comando passavano 271 ms a metà dei casi e
  465 ms nel 99% (distanza 135/232 ms, regole 58/147 ms). La v1.2.22 accorcia le regole; la distanza la accorciano i candidati D084,
  che non sono ancora a bordo. L'obiettivo è stare sotto 150 ms nel 99% dal fotogramma all'attuatore.
- **Gli errori della v1.2.12** (giro del 22/12) e come sono stati corretti sono in `EVOLUZIONE.md` e in `codice/errori_v1_2_12/`.
- **Ancora aperto:** la rete non riconosce la linea di stop come classe (la regola la prende dalla geometria); il ritorno al muretto
  arriva 0,5 s dopo la v1.2.11; angoli grandi a bassa velocità; persone molto vicine viste come muro fino a ~1 m.
- **I limiti della prova.** Una sola bici, in città (Tirano), di giorno e di sera. Pioggia forte e neve non sono provate.
- **Non è un sistema di sicurezza certificato.** È un progetto di ricerca.

## Prossimi passi

1. **Primo giro con la v1.2.22**: leggere i ms veri sul Pi (registro di bordo) e il maestro sul video.
2. **Candidati D084** (rete stereo S3n e ciclo a due stadi) ai critici, poi in una versione dopo la v1.2.22.
3. **Ombra dello sterzo dalla strada vista** (D053) contro le sterzate di Daniele.
4. **Il decisore v2** in ombra (D043).
5. **Una scheda nostra al posto del Pi 5** (D045).

## File

- `modelli/`: ONNX in uso, vedi la tabella sopra. I candidati D084 non ci sono.
- `codice/`: allenamento, esami, rigioco, regole, corridoio.
- `codice/errori_v1_2_12/`: gli errori della v1.2.12 sul giro del 22/12, il confronto con la v1.2.11, i pattern e gli antipattern di guida.
- `codice/bordo_v1_2_13/`: il codice di bordo della v1.2.13 (visione, regole, corridoio, sterzo) con la configurazione di #001.
- `dati/`: esame del metro e coppie stereo con le distanze. Le immagini con licenza non commerciale non sono incluse.
- `risultati/`: i risultati di ogni allenamento.
- `v1/`: le versioni fissate (v1, v1.1, v1.2).
- `EVOLUZIONE.md`: tutte le versioni, cosa è cambiato e cosa è successo su strada, fino alla v1.2.22 e ai candidati D084.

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
