# Prove sul corridoio di Asmile: prevedere meglio o sterzare? (04/12)

Daniele 04/12: "dobbiamo stimare meglio il corridoio di guida di asmile con il maestro da insegnare al piccolino - in alternativa
correggere con lo sterzo per evitare di frenare in emergenza, ma vuol dire impostare una traiettoria senza lasciare liberta'
all'autista. ragioniamo e facciamo delle prove."

Script: `training/traiettoria/prove_corridoio.py` (riusabile; `--json` per i numeri completi). Solo Mac, dati gia' registrati,
corridoio 1,30 m (regola), policy di HEAD (moto relativo, seguire, varchi).

## Dati
- Prova (held-out per sessione): sensori #001 del 03/12 pomeriggio (`sensors_20261203_165633.csv`) e registri di bordo dei giri
  17:13 e 17:34 (`_asmile_bordo/asmile_20261203_171331/173452.jsonl`). Il giro 11:42 non ha sensori dello stesso avvio: escluso.
- Allenamento/taratura: 6 file sensori #001 dal 25/11 al 03/12 mattina (dopo il rimontaggio sterzo, centro 4112).
- Verita' = percorso poi fatto da Daniele (ruota + imbardata, bias del giroscopio da fermo), come `training/depth/corridoio_replay_001.py`.
- Gli oggetti del registro hanno xr = X - x_corridoio_di_bordo(z): il corridoio di bordo si ricostruisce dai sensori con
  `pi/autonomous/corridoio.py` (stessi parametri e calib), poi gli oggetti si rimettono rispetto al corridoio in prova.

## 1. Errore del corridoio (metri, mediana / p90, campioni in moto ogni 0,5 s, 03/12 pomeriggio)

| previsore | 3 m | 5 m | 10 m | fra 1 s | fra 2 s | fra 3 s | fra 5 s |
|---|---|---|---|---|---|---|---|
| a attuale (corridoio.py) | 0,04 / 0,20 | 0,11 / 0,61 | 0,35 / 2,34 | 0,04 / 0,14 | 0,15 / 0,67 | 0,28 / 1,60 | 0,46 / 2,73 |
| b curvatura costante | 0,05 / 0,27 | 0,15 / 0,82 | 0,64 / 3,95 | 0,05 / 0,18 | 0,21 / 0,88 | 0,50 / 2,43 | 1,02 / 6,50 |
| c griglia tarata (altre sessioni) | 0,04 / 0,21 | 0,11 / 0,63 | 0,36 / 2,42 | 0,04 / 0,14 | 0,15 / 0,68 | 0,27 / 1,64 | 0,46 / 2,70 |
| d appreso (ridge, 2 s di sterzo/imbardata/v) | 0,05 / 0,18 | 0,13 / 0,63 | 0,37 / 2,29 | 0,04 / 0,13 | 0,16 / 0,65 | 0,31 / 1,50 | 0,47 / 2,48 |
| rettilineo | 0,05 / 0,45 | 0,12 / 1,14 | 0,39 / 3,26 | 0,05 / 0,31 | 0,16 / 1,09 | 0,31 / 2,36 | 0,43 / 3,99 |

- Fino a 3 m / 1 s il corridoio di oggi e' gia' giusto (4 cm di mediana). Da 5 m / 2 s in su l'errore cresce: p90 da 0,6 a 2,7 m.
- Nessun previsore dai SOLI sensori fa molto meglio: la griglia migliore (tau_yaw 0,3) e' uguale all'attuale, il modello appreso
  guadagna solo sul p90 (2,73 -> 2,48 a 5 s). Il "dove andra' Daniele fra 3-5 s" non sta nello sterzo e nel giroscopio di adesso:
  sta nella STRADA davanti (curva, incrocio, dove sta andando). Serve la visione.
- (e) forma della strada dalla segmentazione: NON fatta oggi. `stuff_left.csv` ha solo percentuali per fotogramma; le maschere
  `cn_left/*.npz` ci sono a 1 Hz ma per ricavarne bordi e curva della strada servono proiezione al suolo e un previsore da
  allenare: e' il lavoro del maestro -> piccolino qui sotto.

## 2. Rigioco dell'ombra: quante emergenze spariscono col corridoio giusto

Emergenze / episodi di frenata / secondi in frenata / frenate di Daniele coperte (17:13 su 11, 17:34 su 12):

| corridoio | 17:13 | 17:34 | totale emergenze |
|---|---|---|---|
| registro com'e' (= attuale ricostruito) | 25 / 25 / 106,5 s / 8 | 30 / 36 / 126,3 s / 8 | **55** |
| b curvatura costante | 20 / 21 / 97,7 s / 8 | 30 / 38 / 106,1 s / 8 | 50 |
| c griglia tarata | 24 / 24 / 105,3 s / 8 | 30 / 37 / 126,5 s / 8 | 54 |
| d appreso | 22 / 25 / 107,6 s / 8 | 38 / 44 / 138,7 s / 8 | 60 |
| **ORACOLO (percorso vero)** | 22 / 22 / 100,1 s / 7 | 24 / 36 / 119,5 s / 8 | **46** |

- **Guadagno massimo di un corridoio perfetto: 55 -> 46 emergenze (-16%), secondi in frenata -6%.** Anche sapendo esattamente
  dove passera' Daniele, 46 emergenze su 55 restano.
- Con l'oracolo restano soprattutto "oggetto fermo nel corridoio" (statico alto 15, statico basso 11), poi veicoli (9) e persone
  (6). 39 delle 46 hanno un oggetto entro 15 m SUL PERCORSO VERO di Daniele: lui ci e' passato senza toccarlo, quindi per le cose
  ferme sono oggetti visti male (classe "ostacolo" generica e "vetro", da piccolino e sfondo: distanza o posizione laterale
  sbagliata) - il problema dei muri e vetri falsi gia' noto - non un problema di corridoio.
- In un caso l'oracolo perde una frenata di Daniele (17:13: 8 -> 7 coperte): il corridoio giusto toglie anche qualche frenata vera.

## 3. Sterzo leggero sulle emergenze che restano

Spostamento laterale minimo del corridoio che toglie gli oggetti dentro (entro 15 m) senza farne entrare altri, curvatura entro
p95 di Daniele (0,26 1/m):

| corridoio | emergenze | con oggetto dentro | spostabile <= 60 cm | evitabili <= 20 cm | evitabili <= 30 cm |
|---|---|---|---|---|---|
| attuale | 55 | 46 | 20 | 9 | 11 |
| oracolo | 46 | 39 | 18 | 4 | 9 |

- Lo sterzo leggero (<= 30 cm) toglie 9-11 emergenze in piu': circa quanto il corridoio perfetto. Sterzo alla colonna per
  farlo: fra 0 e 7 gradi (curvatura piccola), cioe' una correzione dolce, non una traiettoria imposta.
- Le altre (~25 su 46) non si evitano spostandosi poco: passaggio chiuso dagli oggetti visti (spesso falsi) o oggetti a 2-3 m.

## Raccomandazione
1. **Prima la percezione, non il corridoio.** Il guadagno piu' grande sta negli oggetti fermi visti male sul percorso (muri,
   vetri, "ostacolo" generico): e' la segmentazione/distanza (round5, esame del metro, regole dalle risposte di Daniele). Un
   corridoio perfetto da solo toglie il 16%.
2. **Corridoio: tenere quello di oggi fino a 3 m / 1 s (gia' giusto) e insegnare al piccolino il percorso a 2-5 s dalla
   strada.** Etichette gratis: il percorso vero di ogni giro (ruota + imbardata) dietro a ogni fotogramma. Ingressi: immagine
   (o maschera strada/marciapiede del piccolino) + sterzo/imbardata/v. Uscita: x laterale a 3/5/7/10 m. Misura: errore p90 a
   5 m e 10 m sotto quello di oggi (0,61 / 2,34 m) su sessioni tenute da parte, e poi questo stesso rigioco dell'ombra.
   Prima di allenarlo servono piu' giri in moto con sensori agganciati (oggi 6 file + 1 di prova).
3. **Sterzo: solo come aiuto leggero dopo il corridoio**, quando la policy vede un passaggio libero vicino (<= 20-30 cm,
   curvatura <= 0,26 1/m): coppia limitata, Daniele vince sempre. Non imporre la traiettoria. Oggi a bordo lo sterzo e' 0.

## Limiti
- Una sola sessione di prova con sensori + registro (03/12 pomeriggio, 2 giri, 55 emergenze): numeri indicativi.
- Il corridoio di bordo e' ricostruito dai sensori (il registro non salva il corridoio vero di bordo, ne' la visione): se a bordo
  era diverso, l'effetto si sposta.
- Registro a ~3 Hz: le tracce degli oggetti sono povere (vedi rigioca_moto_relativo).
- Lo sterzo leggero usa solo gli oggetti registrati (max 6 per campione): il lato "libero" puo' non esserlo.
- Verita' da ruota + giroscopio: deriva a 10 m e oltre (bias stimato da fermo per file).
