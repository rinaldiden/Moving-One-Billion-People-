# Messa a fuoco delle camere OV9281 prima del montaggio (Daniele 07/12)

Obiettivo: tutto nitido da ~1 m all'infinito, cioè quello che serve alla depth (ostacoli vicini, Persone, strada a 20 m).
Lente M12 ~3,3 mm (campo 60° su 1280 px da 3 µm): a f/2 l'iperfocale è circa 0,9 m. Mettendo a fuoco un bersaglio a
**2,0 m** si è nitidi da circa 0,6 m all'infinito. Quindi: fuoco a 2 m, controllo su una scena lontana.

## Banco (5 minuti per camera)
1. Scheda con la camera alimentata, sul tavolo, camera ferma (morsetto o nastro). Niente case.
2. Bersaglio: il tabellone ChArUco stampato, dritto davanti alla camera a **2,0 m dalla lente** (metro), ben
   illuminato, che riempia il centro dell'immagine.
3. Sul Mac: `python3 logger02/controllo_fuoco.py giro A` (o `B`): ogni 3 s una foto, il numero del centro e
   "meglio / PEGGIO". Gira la ghiera **piano**, un ottavo di giro alla volta, aspettando il numero.
4. Quando il numero non scende più e torna su, torna indietro al minimo. A fuoco: **centro ≤ 2,2 px**.
5. Blocca la ghiera (vite di fermo o una goccia di frenafiletti/colla a caldo sul filetto) **senza muovere la lente**.
6. Esame: `python3 logger02/controllo_fuoco.py esame A`: PASSA se il centro è ≤ 2,2 px e ogni zona con bordi è ≤ 2,8 px
   (tre foto). Se non passa: sblocca e rifai dal punto 3.
7. Controllo lontano: gira la camera verso una scena con bordi netti a 10-20 m (casa, pali, segnali) e rifai `esame`:
   deve passare uguale. Se il vicino passa e il lontano no, il fuoco è troppo vicino: un filo di ghiera verso
   l'infinito e ripeti dal punto 3 col bersaglio a 2,5 m.

## Le due camere di un logger
- Fuoco uguale per A e B: dopo l'esame di tutte e due, una volta montate, `python3 logger02/fuoco_ab.py` (rapporto
  A/B sullo stesso contenuto, 1,00 = uguale; sotto 0,9 una delle due è più morbida: rifarla).
- Solo dopo il fuoco si monta nel case e si calibra (calibrazione per unità, registro con la data).

## Perché così
- Una foto per volta, mai streaming lungo: lo streaming lungo faceva cadere le schede (24/11).
- Le soglie valgono per le foto dirette della camera; i fotogrammi dei video registrati a 2 Mbps hanno bordi più larghi
  per la compressione e non si confrontano con queste soglie.
- I numeri iperfocali sono stimati (focale e diaframma della lente non misurati): il controllo lontano al punto 7 è la
  prova vera.
