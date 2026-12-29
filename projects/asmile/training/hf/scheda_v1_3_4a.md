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

# Asmile v1.3.4a

**Asmile** è la guida autonoma che democratizza la libertà di movimento: una bici a trazione umana che vede la strada con due
camere, **frena** e **corregge lo sterzo** mentre una Persona la guida. Progetto Moving One Billion People.

> **Stato vero, 29 dicembre 2026.**
>
> **Sulla bici #001 è installata la v1.3.4a** (29/12, ore 17:39), attiva dalla prossima accensione. Con la v1.3.4a non c'è ancora
> nessun giro su strada. Gli ultimi giri su strada sono del 27 e 28/12 (v1.3.2).
>
> **Perché tre versioni insieme.** Questa scheda copre quello che è arrivato su #001 dopo la v1.3.1: la **v1.3.2** (27/12), la
> **v1.3.3** (29/12 mattina) e la **v1.3.4a** (29/12 sera). La v1.3.2 e la v1.3.3 non avevano ancora la loro scheda.
>
> ### v1.3.2 (27/12): verificare davvero cosa fanno freno e sterzo
> - **Comparto 8, verifica delle attuazioni (D095, D096).** Ogni frenata riceve un voto (ok, poca, niente) dalla decelerazione
>   misurata; lo sterzo si controlla confrontando comando, encoder del manubrio e motore. Il voto scrive una riga e un avviso; **non
>   abbassa mai il freno** (D094).
> - **Smorzatore dello sterzo dalla visione (D100.7).** Può solo far mollare prima una correzione già decisa quando la stereo vede
>   il margine tornato giusto. Mai inizia, inverte o aumenta una correzione. Sui giri veri rigiocati: 0 smorzi.
> - **Vista e muri (D091, D101, D103).** Veicoli profondi misurati per cella, «fine strada» confermata, regole dei muri del
>   maestro (si corregge dal margine misurato e si molla quando la distanza è giusta). Rigioco 26/12: emergenze 13 → 11, sterzate
>   71 → 69, gradi massimi 45 → 12,9; 0 emergenze vere e 0 frenate vere perse su 4 giri.
> - **Suoni come la v1.2 (D107).** Daniele: «i suoni devono essere quelli della 1.2». Spenti i quattro suoni nati dopo la v1.2;
>   l'avviso resta nel registro e nell'app.
> - **Bluetooth** di sola lettura, più chiuso. App 0.10.
>
> ### v1.3.3 (29/12 mattina): correzioni ai giri del 27 e 28/12
> - **Sterzo, richiesta scartata (E242).** Una richiesta scartata nella pausa di 0,5 s ora lascia una riga nel registro. La bici non
>   cambia. La pausa a 0,3 s (D123) **non** è entrata.
> - **Sterzo, giudizio del motore (E244).** Non resta «non disponibile» per un motore che gira; se è guasto davvero per più di 2 s
>   suona un bip per episodio. Giro del 28/12: 28 decisioni tornano disponibili.
> - **Muro o ostacolo fermo fuori dal corridoio (E236).** Frena dolce invece dell'emergenza. Rigioco: tolte 2 emergenze false di
>   Daniele (porta di lato, muro a 6,6 m), emergenze vere perse 0. Veicoli, Persone e fine strada non cambiano.
> - **Paletto fermo tenuto 1,2 s (E256)**, invece di 0,6 s, con ruota e giroscopio.
> - **Varco fra due paletti (D119) e frenare un po' prima (D120, Daniele 28/12).** Il varco si forma da 10,5 m; sotto 12,6 km/h
>   rallenta e centra col manubrio (mai se chi guida sta girando); un varco sotto 1,16 m = non ci si passa = frena. Gli ostacoli fermi
>   sono contati con il ritardo vero del freno (0,7 s). Sul giro del 28/12: 51 righe diverse, 2 frenate nuove, 0 emergenze perse.
> - **Sirena (E381) e cicalino (D128).** Durante l'emergenza il bip dello sterzo sta zitto; il bip dello sterzo passa da volume 10 a 50.
> - **Semaforo confermato.** Un semaforo zittisce la linea di STOP solo con almeno 3 fotogrammi di traccia (prima bastava 1: il
>   28/12 aveva fatto perdere 20 cicli di STOP vero).
> - **La camera conferma lo sterzo (E382).** Lo sfasamento dell'imbardata della camera passa da 0,48 s a 0,01 s (misurato sui giri
>   21-28/12, correlazione 0,98). Rigioco su 12 giri: «camera non segue» col giroscopio 54 → 1; ombre false senza giroscopio 55 → 2.
> - **Fermata corta e pendenza (E375).** Con la pendenza letta dall'IMU a bici ferma, la fermata alla linea di STOP è onorata e
>   non c'è la seconda frenata alla ripartenza, solo se l'IMU è sana e la pendenza è almeno -1%. Con IMU assente, muta o in discesa
>   si comporta come la v1.3.2. Anello di prova (10 692 casi per modo): 0 casi peggio della v1.3.2.
> - **Stop mancati recuperati (E374 v5): rete di segmentazione nuova.** `asmile_seg_s4m_e374_v5_stopmask09.onnx` ha le stesse classi
>   della s4m di prima (0 pixel diversi) e in più un'uscita per la linea di stop, che legge solo la regola dello stop. Sul giro
>   del 28/12 scatta solo sugli stop veri (827, 897, 1031, 1212, 1613, 1698, 1707 s); cartello debole o falso: niente. Sul Pi #001
>   il tempo mediano sale del 2-3%.
>
> ### v1.3.4a (29/12 sera): PILOTA dal telefono, batteria e camere a bici spenta
> - **PILOTA (D104, D111, D112, D135-D137).** Comandi e video dal telefono, **un solo telefono abbinato**, solo le frecce e il tasto
>   FRENA. Il video si apre solo con la scheda PILOTA in primo piano e si chiude da solo se esci dalla scheda, metti l'app in
>   background o spegni lo schermo. Con il telefono in tasca (sensore di prossimità coperto) i comandi sono ignorati. La prima
>   attivazione chiede un tocco tenuto 0,6 s. **In marcia il video resta vietato** finché non si fa un banco a bici ferma.
> - **Collegamento che cade (E566, E585, E610).** Se il collegamento col telefono cade con la bici in moto, il freno è dolce.
> - **Tensione della batteria a bici spenta (R176, E558).** Il sensor_hub legge la batteria 1 volta al secondo quando la bici è
>   ferma e lascia la linea allo sterzo appena si accende.
> - **Camere a bici spenta, solo per il video della PILOTA (R177, E554).** Si accendono solo se la scheda PILOTA le chiede, senza
>   scrivere sulla scheda SD, e si spengono all'accensione della bici.
> - **App 0.13.** Aggiornamento dell'app dal Bluetooth, a bici spenta.
> - **Correzioni fatte a mano su #001 il 29/12 rese ufficiali** (E542, E608, E609): configurazione del Bluetooth e della PILOTA
>   uguale in tutte le parti, e il telefono abbinato che ora resta dopo ogni accensione.
>
> **Freno, sterzo, regole, corridoio e percezione della v1.3.4a sono quelli della v1.3.3.** La rete S3n e il ciclo a due stadi sono
> quelli della v1.3.0.
>
> **Cosa NON è ancora provato:**
> - il **video con una camera vera sul telefono** e il suo costo sul tempo della catena (p99 sul Pi con tutto acceso);
> - la **lettura della batteria a bici spenta** sul Pi vero: provata solo su un Pi finto;
> - il **sensore di prossimità** (telefono in tasca) e l'aggiornamento dell'app via Bluetooth su un telefono vero;
> - la **prova della PILOTA a ruota alzata** con Daniele;
> - **E375, E382, E374 v5 e il semaforo** sulla strada vera (E374: tempi p99 sul Pi non verificati; semaforo: la traccia deve
>   arrivare a 3 fotogrammi prima di 8 m);
> - i **suoni** del cicalino vero con il volume nuovo;
> - il **primo giro** con la v1.3.4a.
>
> **Residui noti.** Restano 9 emergenze false nei muri in curva (E236, E258); la correzione a destra chiesta da Daniele a 286,8 s
> del giro 162139 non partirebbe neanche ora; 34 fermate corte su 79 senza pendenza in tempo si comportano come la v1.3.2.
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
| `asmile_seg_s4m_e374_v5_stopmask09.onnx` | segmentazione s4m con in più l'uscita per la linea di stop (stesse 61 classi) | **v1.3.3** (in uso nella v1.3.4a) |
| `asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx` | segmentazione, 61 classi, grigio 512x288, INT8, imparata dal maestro | v1.2 (versione di prima) |
| `asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8.onnx` | segmentazione della v1 | v1 (riserva) |
| `asmile_piccolino_stereo_d084_S3n.onnx` | distanza dalle due camere, rete piccola distillata dal maestro | **v1.3.0** (in uso fino alla v1.3.4a) |
| `asmile_piccolino_stereo_fine4_v3d_veloce.onnx` | distanza dalle due camere | v1.2.7-v1.2.22 (resta sul Pi per il ritorno) |
| `asmile_piccolino_stereo_fine4_v3d.onnx` | distanza, versione di prima | v1.1-v1.2.6 |

Sulla distanza:
- Dalla v1.3.0 la distanza viene dalla rete piccola S3n, allenata a copiare la rete grande (fine4_v3d) e controllata col metro e con
  la ruota.
- La versione veloce ha la stessa rete e gli stessi pesi della v3d, con il 47% di calcolo in meno sul Mac.
- Su 5656 decisioni le scelte sono identiche, e l'esame del metro non cambia.
- La distanza viene sempre dalle **due camere**, mai da una sola.

Tempi misurati su #001 in moto con la v1.2.8b (giro del 16/12 16:42, 808 campioni; le versioni dalla v1.3.0 hanno al banco gli stessi tempi, il p99 con la v1.3.4a sul Pi non è ancora misurato):
- dal fotogramma alla decisione: **111 ms** a metà dei casi, 157 ms nel 95% dei casi, massimo 212 ms;
- catena di bordo: 84 ms, 110 ms nel 95% dei casi.

## Cosa comanda (attuazione)

### Freno

1. **Il percorso del comando.** Asmile manda la richiesta a un servizio, che la esegue 50 volte al secondo su un servo. Il
   servo spinge un freno idraulico da bici e non va **mai oltre 50 gradi**.
2. **La pre-carica.** Quando Asmile vede un pericolo che si avvicina, porta subito il freno a **20 gradi** (dalla v1.2.11; prima 24), con le pastiglie a
   contatto ma senza frenare. Così il morso arriva prima.
3. **La frenata.** È proporzionale al pericolo e viene **tenuta finché la causa c'è**.
4. **Il limite di velocità.** 20 km/h. Dalla v1.3.1 velocità e decelerazione vengono sempre dall'encoder della ruota (D094).
5. **Quanto si frena.** Si frena per evitare una collisione **da 0,1 km/h**. A bici ferma non si aziona niente.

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
  dentro il corridoio in curva). Le regole di distanza dai muri della v1.3.2 ne tolgono parte (emergenze 13 → 11 nel rigioco del 26/12); ne restano 9 (E236, E258).
- **Cancello visto troppo lontano** (D092.2): non ancora corretto.
- **Tempi sul Pi.** L'obiettivo resta sotto 150 ms nel 99% dallo scatto della camera all'attuatore: al banco la v1.3.0 era a
  150-227 ms. Con la v1.3.4a il p99 sul Pi con tutto acceso (video della PILOTA, rete nuova per gli stop) non è ancora misurato.
- **Rete piccola da vicino:** sotto 2 m sbaglia un po' più spesso verso "più lontano" (come nella v1.3.0).
- **Gli errori della v1.2.12** (giro del 22/12) e come sono stati corretti sono in `EVOLUZIONE.md` e in `codice/errori_v1_2_12/`.
- **Ancora aperto:** la linea di stop ha ora un'uscita apposta (v1.3.3), provata solo sul giro del 28/12; angoli grandi a bassa
  velocità; persone molto vicine viste come muro fino a ~1 m.
- **I limiti della prova.** Una sola bici, in città (Tirano), di giorno e di sera. Pioggia forte e neve non sono provate.
- **Non è un sistema di sicurezza certificato.** È un progetto di ricerca.

## Prossimi passi

1. **Primo giro con la v1.3.4a**: stop, semaforo, fermate corte, suoni veri, e i ms sul Pi.
2. **PILOTA**: banco del video a bici ferma e prova a ruota alzata con Daniele.
3. **Decisore v2** (D043, D089): allenato sulle righe `st` dei giri.
4. **Ombra dello sterzo dalla strada vista** (D053) contro le sterzate di Daniele.
5. **Una scheda nostra al posto del Pi 5** (D045).

## File

- `modelli/`: ONNX in uso e quelli delle versioni di prima, vedi la tabella sopra. La v1.3.4a usa la rete stereo S3n della v1.3.0 e la segmentazione `e374_v5` della v1.3.3.
- `codice/`: allenamento, esami, rigioco, regole, corridoio.
- `codice/errori_v1_2_12/`: gli errori della v1.2.12 sul giro del 22/12, il confronto con la v1.2.11, i pattern e gli antipattern di guida.
- `codice/bordo_v1_3_4a/`: il codice di bordo della v1.3.4a (visione, distanza, regole, corridoio, sterzo, riga `st`) con la configurazione di #001. Il file dello sterzo (`sterzo_asmile.py`) resta quello della v1.3.1: la v1.3.4a ci aggiunge il canale della PILOTA, che non è pubblico. Le versioni di prima restano in `codice/bordo_v1_3_1/`, `codice/bordo_v1_3_0/` e `codice/bordo_v1_2_*`.
- `dati/`: esame del metro e coppie stereo con le distanze. Le immagini con licenza non commerciale non sono incluse.
- `risultati/`: i risultati di ogni allenamento.
- `v1/`: le versioni fissate (v1, v1.1, v1.2).
- `EVOLUZIONE.md`: tutte le versioni, cosa è cambiato e cosa è successo su strada, fino alla v1.3.4a.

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
