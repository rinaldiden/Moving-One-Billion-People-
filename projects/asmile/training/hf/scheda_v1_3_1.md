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

# Asmile v1.3.1

**Asmile** è la guida autonoma che democratizza la libertà di movimento: una bici a trazione umana che vede la strada con due
camere, **frena** e **corregge lo sterzo** mentre una Persona la guida. Progetto Moving One Billion People.

> **Stato vero, 27 dicembre 2026.**
>
> **Sulla bici #001 è installata la v1.3.1** (27/12 mattina), attiva dalla prossima accensione. Il primo giro con la v1.3.1 non c'è
> ancora. L'ultimo giro su strada è del 26/12 15:42, con la v1.3.0.
>
> **Perché la v1.3.1.** Nel giro del 26/12 il giroscopio era muto da più di un giorno e nessuno se n'era accorto. Senza giroscopio
> il corridoio restava dritto anche in curva, e i muri della curva finivano "davanti": **66 sterzate e 70 frenate** in pochi minuti
> (Daniele: «troppe sterzate, un po' troppe frenate»). In una frenata allo stop della piazza il freno è restato a zero per 3,5 s
> mentre Asmile chiedeva di fermarsi.
>
> **Cosa porta la v1.3.1.** È la v1.3.0 con sei correzioni. **La rete S3n, il ciclo a due stadi e le regole di freno e sterzo sono
> gli stessi della v1.3.0. Nessun modello nuovo.**
> - **Corridoio senza giroscopio (D099, D091).** La curva si calcola dall'encoder dello sterzo e dalla velocità della ruota, anche
>   quando il giroscopio tace. Col giroscopio tutto resta identico alla v1.3.0. Se il giroscopio manca, Asmile lo scrive e suona.
> - **Freno con la ruota come primario (D094).** Velocità e decelerazione vengono sempre dall'encoder della ruota. Se GPS e IMU non
>   sono d'accordo con la ruota lo si segnala, ma il freno non si abbassa mai per loro. Provato coi sensori veri dello stop della
>   piazza: con la v1.3.1 il freno resta disponibile, con la v1.3.0 restava a zero.
> - **Guardia dell'IMU.** Chi legge i sensori scarta i valori impossibili di un'IMU guasta (mai un numero falso a chi guida o al
>   registro), avvisa con un suono e prova da solo a sbloccare il bus dei sensori, solo via software.
> - **Sentinella dello stadio 2 (D090.1).** Se la parte che decide si blocca o si ferma mentre le camere continuano a mandare
>   fotogrammi, Asmile se ne accorge in pochi decimi di secondo, suona e chiede il freno, dolce o d'emergenza secondo lo spazio
>   che resta, dallo stesso canale di sempre.
> - **Riga `st` per la v2.0 (D089).** A ogni decisione Asmile scrive tutto quello che le regole hanno visto. Ogni giro si potrà
>   rietichettare e usare per allenare il decisore v2. Le decisioni sono identiche con e senza; costa circa 1 ms per decisione.
> - **Anello di registrazione.** Non perde più fotogrammi per un contatore letto a metà scrittura: sotto carico, 117 e 71
>   fotogrammi persi diventano 0.
>
> **Rigioco sui giri veri** (al computer, sensori veri):
>
> | giro | versione | frenate | sterzate | emergenze | curva non valida |
> |---|---|---|---|---|---|
> | 26/12 15:42, giroscopio muto | v1.3.0 | 70 | 66 | 11 | 53 |
> | 26/12 15:42, giroscopio muto | **v1.3.1** | **55** | 72 | 13 | **0** |
> | 24/12 17:26, col giroscopio | v1.3.0 / v1.3.1 | 51 / 51 | 9 / 9 | 11 / 11 | 3 284 decisioni: 1 diversa, di 1 cm |
>
> Senza giroscopio ora il corridoio segue la strada vera. Le sterzate in più vengono dalle regole che lavorano solo col corridoio
> curvo (seguire la curva), che con il corridoio dritto non partivano mai. Le due emergenze in più vengono dalla vista (posizione
> laterale dei muri, un veicolo fermo al centro della curva), non dal corridoio: si correggono nella v1.3.2.
>
> **Banco sul Pi, a bici ferma:** corridoio senza giroscopio giusto; la sentinella si accorge dello stadio 2 bloccato in 0,35 s e
> fermo in 0,06 s; la riga `st` non ritarda la richiesta al freno (16 corse alternate, 99% dei casi 108 contro 143 ms); tempi e
> carico come la v1.3.0.
>
> **Cosa NON è ancora provato:**
> - la **frenata vera fino al servo** con la v1.3.1, e la catena sentinella → servo (provata al computer fino al servizio del freno vero);
> - la guardia dell'IMU sul bus vero della bici;
> - i **suoni nuovi** (IMU muta, stadio 2 fermo) sul cicalino vero;
> - il **gesto** all'interruttore arrivato con questa versione;
> - la **prima uscita** su strada con la v1.3.1.
>
> **Asmile non guida da sola.** Aiuta chi guida, e Daniele è sempre in sella con le mani sul manubrio e la leva del freno.
>
> La storia completa, versione per versione, è in [`EVOLUZIONE.md`](EVOLUZIONE.md).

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
| `asmile_piccolino_stereo_d084_S3n.onnx` | distanza dalle due camere, rete piccola distillata dal maestro | **v1.3.0** (in uso anche nella v1.3.1) |
| `asmile_piccolino_stereo_fine4_v3d_veloce.onnx` | distanza dalle due camere | v1.2.7-v1.2.22 (resta sul Pi per il ritorno) |
| `asmile_piccolino_stereo_fine4_v3d.onnx` | distanza, versione di prima | v1.1-v1.2.6 |

Sulla distanza:
- Dalla v1.3.0 la distanza viene dalla rete piccola S3n, allenata a copiare la rete grande (fine4_v3d) e controllata col metro e con
  la ruota.
- La versione veloce ha la stessa rete e gli stessi pesi della v3d, con il 47% di calcolo in meno sul Mac.
- Su 5656 decisioni le scelte sono identiche, e l'esame del metro non cambia.
- La distanza viene sempre dalle **due camere**, mai da una sola.

Tempi misurati su #001 in moto con la v1.2.8b (giro del 16/12 16:42, 808 campioni; la v1.3.0 e la v1.3.1 hanno al banco gli stessi tempi):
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
5. **Il limite di velocità.** 20 km/h. Dalla v1.3.1 velocità e decelerazione vengono sempre dall'encoder della ruota (D094).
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

- **Muri nel corridoio curvo.** Nel rigioco del 24/12, con la v1.3.0 e con la v1.3.1, 5 delle 14 emergenze sono false (muri visti
  dentro il corridoio in curva). Non le introduce la v1.3.1; le regole di distanza dai muri arrivano nella v1.3.2 (D093, D101).
- **Cancello visto troppo lontano** (D092.2): non ancora corretto.
- **Tempi sul Pi.** L'obiettivo resta sotto 150 ms nel 99% dallo scatto della camera all'attuatore: al banco la v1.3.0 era a
  150-227 ms e la v1.3.1 ha gli stessi tempi. I ms veri in strada si leggono dal primo giro.
- **Rete piccola da vicino:** sotto 2 m sbaglia un po' più spesso verso "più lontano" (come nella v1.3.0).
- **Gli errori della v1.2.12** (giro del 22/12) e come sono stati corretti sono in `EVOLUZIONE.md` e in `codice/errori_v1_2_12/`.
- **Ancora aperto:** la rete non riconosce la linea di stop come classe (la regola la prende dalla geometria); angoli grandi a bassa
  velocità; persone molto vicine viste come muro fino a ~1 m.
- **I limiti della prova.** Una sola bici, in città (Tirano), di giorno e di sera. Pioggia forte e neve non sono provate.
- **Non è un sistema di sicurezza certificato.** È un progetto di ricerca.

## Prossimi passi

1. **Primo giro con la v1.3.1**: corridoio, freno e suoni veri, e i ms sul Pi.
2. **v1.3.2**: regole di distanza dai muri (D093, D101) e il comparto 8 «verifica delle attuazioni» (D095, D096): controllo del
   freno dalla decelerazione misurata e controllo dello sterzo dalla visione.
3. **Decisore v2** (D043, D089): allenato sulle righe `st` dei giri.
4. **Ombra dello sterzo dalla strada vista** (D053) contro le sterzate di Daniele.
5. **Una scheda nostra al posto del Pi 5** (D045).

## File

- `modelli/`: ONNX in uso e quelli delle versioni di prima, vedi la tabella sopra. La v1.3.1 usa gli stessi della v1.3.0.
- `codice/`: allenamento, esami, rigioco, regole, corridoio.
- `codice/errori_v1_2_12/`: gli errori della v1.2.12 sul giro del 22/12, il confronto con la v1.2.11, i pattern e gli antipattern di guida.
- `codice/bordo_v1_3_1/`: il codice di bordo della v1.3.1 (visione, distanza, regole, corridoio, sterzo, riga `st`) con la configurazione di #001. Le versioni di prima restano in `codice/bordo_v1_3_0/` e `codice/bordo_v1_2_*`.
- `dati/`: esame del metro e coppie stereo con le distanze. Le immagini con licenza non commerciale non sono incluse.
- `risultati/`: i risultati di ogni allenamento.
- `v1/`: le versioni fissate (v1, v1.1, v1.2).
- `EVOLUZIONE.md`: tutte le versioni, cosa è cambiato e cosa è successo su strada, fino alla v1.3.1.

**La parte di sicurezza non è pubblica.** Sono la firma dei pacchetti, l'aggiornamento A/B con il ritorno alla versione buona,
la riserva del freno, i controlli all'accensione, le comunicazioni con la bici e il deploy. Restano fuori di proposito.

## Uso

```python
import onnxruntime as ort, numpy as np
s = ort.InferenceSession("asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx", providers=["CPUExecutionProvider"])
grigio = np.zeros((288, 512), np.uint8)              # immagine in grigio 512x288, valori 0-255
classi = s.run(None, {"gray": grigio[None, None].astype(np.float32)})[0][0]   # 288x512, indice della classe (0-60) per pixel
```

## Chi

Daniele Rinaldi e le Persone del progetto Moving One Billion People. Con profonda gratitudine 🙏
