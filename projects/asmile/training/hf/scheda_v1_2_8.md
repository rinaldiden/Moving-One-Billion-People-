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

# Asmile v1.2.8

**Asmile** è la guida autonoma che democratizza la libertà di movimento: una bici a trazione umana che vede la strada con due
camere, **frena** e **corregge lo sterzo** mentre una Persona la guida. Progetto Moving One Billion People.

> **Stato vero, 18 dicembre 2026.**
>
> **Sulla bici #001 gira la v1.2.8b.**
> - Il **freno** è comandato da Asmile.
> - Lo **sterzo** fa correzioni piccole, fino a 8 gradi di manubrio.
> - Daniele è sempre in sella con le mani sul manubrio e la leva del freno.
>
> **Asmile non guida da sola.** Aiuta chi guida, e ogni giro serve a vedere dove sbaglia.
>
> Dal 17/12 lo sterzo è **in pausa** per il cambio dei sensori (vedi "Sterzo"). Torna con la prossima versione, dopo la prova
> al banco.
>
> La storia completa, versione per versione, è in [`EVOLUZIONE.md`](EVOLUZIONE.md).

## A che punto siamo

| livello | cosa vuol dire | stato |
|---|---|---|
| L0 registra | camere e sensori allo stesso ms | **fatto** |
| L1 ombra | Asmile decide e registra, non comanda | **fatto** (dal 03/12) |
| L2 freno | Asmile comanda il freno | **in prova su strada** (dall'11/12), Daniele in sella |
| L3 sterzo | Asmile comanda lo sterzo | **correzioni fino a 8 gradi in prova** (dall'11/12; 35 A dal 15/12); curve ampie solo in ombra |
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
3. **La pre-carica.** Quando Asmile vede un pericolo che si avvicina, porta subito il freno a **24 gradi**, con le pastiglie a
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
   Servono 11,25 giri di motore per un giro di manubrio.
2. **Il controllo.** Controllo in corrente a 400 Hz. Asmile chiede un angolo e lo sterzo **arriva e lo tiene** finché Asmile lo
   chiede.
3. **I limiti.** Al massimo **8 gradi** di manubrio. Rilascio per forza **solo a 35 A**, con ripresa dopo 0,2 s.
4. **Il buzzer.** Suona per tutta la durata della sterzata: bip a 1600 Hz, 90 ms acceso e 30 ms spento. Il suono l'ha scelto
   Daniele.
5. **I margini dai lati.** Li ha scelti il maestro.
   - Margine minimo dal bordo della bici: **0,20 + 0,03 × velocità** in metri (0,26 m a 7 km/h).
   - Margine comodo: il minimo più 0,15 m.
   - Le correzioni durano poco, come quelle di Daniele (0,3-0,4 s); oltre 1 s solo se il muro resta troppo vicino.
   - **Mai una sterzata verso un lato sotto il margine minimo.**
   - Se lo sterzo non è disponibile, si frena.
6. **Sui giri del 16/12 (16:37 e 16:42).** 44 sterzate, **mai dalla parte sbagliata**. Prima delle correzioni della v1.2.8b ne
   aveva fatte 2 al contrario.

**Sensori nuovi dal 17/12 (D041).**
- Un encoder magnetico AS5048A sull'albero del motore pilota il motore (FOC a encoder, niente più sensori hall). Il moto è più
  fluido.
- L'encoder assoluto AMT22 è stato spostato **sotto il piantone**, 1:1 col manubrio. Segna il centro e i finecorsa (±50 gradi).
  I due sensori si controllano a vicenda.
- Il software della prossima versione legge l'AMT22 nella posizione nuova. La taratura dello sterzo resta quella provata su
  strada.
- Prima di tornare in strada, lo sterzo va provato al banco con Daniele alla bici.

## Cosa gira in ombra (registra, non comanda)

Le cose in ombra servono a confrontare Asmile con quello che fa Daniele, prima di dargli il comando.

- **Sterzo ampio fino a 40 gradi, anche nelle curve lunghe.**
  - Coincide col manubrio vero: scarto mediano 0-1 gradi; nelle curve oltre 8 gradi lo stesso verso 1026 volte su 1035.
  - Però oggi l'angolo viene dalla curva che Daniele sta già facendo. Prossimo passo (D040): l'angolo dalla **strada vista**
    davanti, prima che Daniele giri.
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

- **Il giro del 16/12 16:42.**
  - Dei 6 muri e persone nel corridoio vero, Asmile ne ha **persi 3** e uno l'ha preso tardi.
  - Le cause sono nelle tracce, nei filtri e nelle regole.
- **Il giro del 16/12 10:29** (v1.2.7). Asmile ha mancato uno stop, una persona da vicino e lo spigolo di un muro. Tutti e tre
  sono corretti nel rigioco della v1.2.8; su strada vanno riprovati.
- **Persone molto vicine.** La segmentazione le vede come muro fino a circa 1 m.
- **Frenate in più.** In curva e davanti al muro in fondo alla via frena più del necessario. La v1.2.8c lo riduce:
  - "rallenta" invece di "fermati" oltre 3,2 m;
  - fra 4 e 8 m solo un rallentamento.
- **Il tempo dalla camera al freno.** È ancora intorno ai 200 ms, che deve restare il tetto massimo. L'obiettivo è molto meno
  (D045).
- **I limiti della prova.** Una sola bici, in città (Tirano), di giorno e di sera. Notte piena, pioggia e neve non sono provate.
- **Non è un sistema di sicurezza certificato.** È un progetto di ricerca.

## Prossimi passi

1. **v1.2.8d.**
   - Sterzo con l'encoder sul motore e l'AMT22 sul piantone.
   - Lo zero dello sterzo si ricalcola in marcia sui tratti dritti, invece di mettere lo sterzo in ombra.
   - Dentro anche le correzioni della v1.2.8c.
   - Prima la prova al banco, poi la firma di Daniele, poi il deploy.
2. **Ombra dello sterzo dalla strada vista** (D040). Gli angoli oltre 8 gradi diventeranno attivi solo quando quest'ombra
   coincide con Daniele.
3. **Il decisore v2** in ombra (D043).
4. **Una scheda nostra al posto del Pi 5** (D045). Tempo dalla camera al freno al minimo, e Asmile completa a circa 3.000 €
   (D044).

## File

- `modelli/`: ONNX, vedi la tabella sopra.
- `codice/`: allenamento, esami, rigioco, regole, corridoio.
- `codice/bordo_v1_2_8c/`: il codice di bordo della v1.2.8c, cioè la visione di Asmile, le regole, il corridoio, il controllo
  dell'encoder dello sterzo e il loop dello sterzo. C'è anche la configurazione di #001: calibrazioni, periodi dello sterzo,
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
