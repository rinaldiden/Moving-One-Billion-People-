# v1.2.8 — margini scelti dal maestro e i 4 mancati del 16/12 (D037.1, D038.4/5)

## Per Daniele, in breve

**Margini scelti (dal bordo della bici): minimo 0,20 m + 0,03 × velocità (m/s), cioè 0,26 m a 7 km/h, 0,29 m a 11 km/h, 0,32 m a 14 km/h; comodo = minimo + 0,15 m.**

- **Da dove vengono i numeri.** Ho misurato quanto stai lontano tu da muri, auto e paletti sui giri 16/12 10:29, 14/12 18:13 e 11/12:
  2296 misure in moto, a 1,5-4 m davanti. Tieni 0,12 m (p25) e 0,22 m (p50) a 7-11 km/h, e 0,14 / 0,26 m a 11-14 km/h.
- **Perché il vecchio margine non andava.** Era 0,30 + 0,05 × v, cioè 0,40-0,50 m: sopra quello che tieni tu. Lo sterzo chiedeva sempre
  e mollava dopo 0,2 s.
- **Come ti tiene lontano adesso.**
  - Sotto il minimo sterza via dal lato vicino.
  - Tiene la correzione finché il margine torna al comodo per 0,4 s, al massimo 3 s.
  - Se il margine non si misura più per 0,6 s, molla.
  - Gradi proporzionali a quanto manca al comodo: 3 gradi appena sotto, 8 se mancano 0,30 m o più.
  - Niente cambio di lato a metà correzione.
- **Quando frena invece di sterzare.**
  - Lo sterzo non c'è (ombra, encoder non valido, canale spento) → frena se l'ostacolo è nel corridoio entro lo spazio di frenata,
    rallenta se è più lontano. Frena anche con un muro di lato a meno di 0,10 m dal bordo bici.
  - Ostacolo dentro la sagoma della bici e lo sterzo non lo sposta in tempo → frena e sterza insieme.
  - Paletto al centro dentro lo spazio di frenata → frena e sterza (la tua regola 9501, «frena sempre»).

| mancato del 16/12 | v1.2.7 (rigioco) | v1.2.8 (rigioco) |
|---|---|---|
| **persona 10:33:12** | niente | frena (1,6 m/s², frenata normale, non emergenza) appena la segmentazione la chiama persona (0,95 m). **Prima** la segmentazione la dipingeva muro/edificio: lì le regole non possono fare di più (è il comparto segmentazione) |
| **spigolo 10:33:57** | frenata a pezzi 0,6 s, mai tenuta | **frena 2,0 s tenuta a 1,6 m/s²** da 0,8 s prima della tua frenata, più sterzo 8 gradi via dal muro |
| **STOP 10:35:51** | mai preso | **STOP preso (L1) a 5,5 m alle 10:35:51,2**, frenata fino a 1,6 m/s², ~2,5 s prima di te |
| **paletto 10:38:12** | sterza (B4) in ombra, non frena | con lo sterzo che non c'è → **frena/rallenta (SN)**; paletto al centro entro lo spazio di frenata → frena e sterza (prova a tavolino). Nel rigioco la visione rifatta vede il paletto solo a 2,4 m (a bordo lo vedeva prima): lì frena O1 |

**Quanto costa** (rigioco v1.2.7 → v1.2.8, stessa visione di bordo, giri interi in moto; versione delle 15:11, dopo il controllo sui fotogrammi qui sotto):

| giro | episodi di frenata | emergenze | emergenze senza una tua frenata | secondi di freno | secondi di sterzo | durata mediana di una correzione | tue frenate coperte |
|---|---|---|---|---|---|---|---|
| 16/12 10:29 | 62 → 60 | 5 → 5 | 5 → 5 (le stesse della v1.2.7) | 30,6 → 46,8 | 53 → 81 | 0,2 → 0,67 s | 2/6 → 2/6* |
| 14/12 18:13 | 74 → 71 | 9 → 8 | 6 → 6 | 37,4 → 50,6 | 50 → 74 | 0,2 → 0,8 s | 7/9 → 7/9 |
| 11/12 | 154 → 137 | 9 → 10 | 3 → 3 | 73,8 → 106,8 | 135 → 263 | 0,2 → 0,87 s | 34/45 → 35/45 |

\* Lo spigolo ora è coperto. Lo STOP arriva 2,8 s prima della tua frenata, quindi fuori dalla finestra di 2,5 s del conteggio.

Con lo sterzo in ombra dalle 10:34:02 la v1.2.8 sostituisce 145 decisioni di sterzo con frenate o rallentamenti (SN): 66,4 s di freno invece di 30,6.

## Controllo sui fotogrammi (15:11): emergenze senza una tua frenata e frenate in più più lunghe
Visti a occhio i fotogrammi di 16/12 e 14/12. I video dell'11/12 non sono sul Mac (sono su TeraBox): per l'11/12 ho guardato solo cosa vedeva Asmile.

| caso | cosa c'era | giudizio | causa / cosa ho fatto |
|---|---|---|---|
| 14/12 16341-16344, emergenza E1/E4 «persona 0,6-0,7 m» | muro con inferriata a 0,5 m: la tua OMBRA sul muro | **falsa, nuova** | l'avevo aperta io (persona vicina non scartata da F5/F6 e confermata alla prima misura). **Tolto**: F5/F6 come nella v1.2.7, emergenza con 2 fotogrammi al centro. La persona entro 2 m resta non scartata da F10 (frenata normale) |
| 14/12 16382.8, emergenza E4 «persona 0,6 m» | la tua ombra sul muro, poi un cestino | **falsa, nuova** | stessa causa, tolta |
| 16/12 3046.9, emergenza E2 «dritti contro edifici 6 m» | curva a sinistra davanti al garage | falsa, c'era già nella v1.2.7 | E2/curva: non toccata |
| 16/12 3085.5 e 3114.8, emergenza E4 «veicolo che entra» | auto parcheggiate che passi da vicino | false, c'erano già nella v1.2.7 | moto apparente delle auto ferme (E4): non toccata |
| 16/12 3110.2, emergenza E1 «veicolo 1,3 m» | retro di un'auto ferma dritto davanti a 1,3 m nel parcheggio | giusta (o dubbia) | c'era già |
| 16/12 3214.5, emergenza E1 «porta 2,3 m» | muro con porta accanto, strada dritta | falsa, c'era già nella v1.2.7 | non toccata |
| 16/12 3051.3, 14/12 16584.9, 11/12 1666.7 e 1820.3, nuova frenata O2 «muro nella sagoma» | muri ACCANTO (e un pezzo di «strada») appena dentro la sagoma di 0-0,1 m | **false** | **Corretto**: O2 parte solo se l'ostacolo entra nella sagoma di almeno 0,15 m, sia dritto sia sull'arco. Lo spigolo vero entra di 0,30 m e resta preso |
| 16/12 3198.8, nuova frenata O2 «veicolo al centro, lo sterzo non basta» | auto parcheggiate lungo la via | **falsa** | **Corretto**: al centro O2 vale solo per i paletti |
| 16/12 2997.7 e 3008.1, frenate più lunghe O1 | muro esterno della curva | false (c'erano già nella v1.2.7, la tenuta le allungava) | **Corretto**: la tenuta su «qualunque ostacolo nella sagoma» vale solo per muri e paletti (B3, O2, O3, SN), non per O1 |
| 16/12 3285.4 L1 e 14/12 16137.9 L1 | STOP dipinto a terra | **giuste** | |
| 14/12 16241.8 B3 «muro a 1 m resta nel corridoio curvo» | curva stretta attorno a uno spigolo a 4 km/h | giusta (D020) | |
| 11/12 1602, 2038, 2080, 2131 | senza video | non giudicabili | 3 su 4 con una tua frenata vicina |

**Dopo le correzioni**: in nessuno dei tre giri c'è un'emergenza nuova senza una tua frenata. Lo spigolo (2,0 s di freno tenuta) e lo STOP
delle 10:35:51 restano presi. Restano 5 emergenze false già presenti nella v1.2.7 (curva, auto parcheggiate, muro con porta): non sono
nuove e non le ho toccate.

## Cosa è cambiato
Tutto nel codice privato `pi/autonomous/proposte/asmile_v1_2_8/`. `ASMILE_REGOLE=v127` rifà la v1.2.7.

**regole_asmile.py**
- `margine_min`, `gradi_margine`, parametri `*_V128`.
- S8 e CC col margine nuovo. Danno `sterzo_gradi` e il lato protetto. S8 vale anche con un margine negativo.
- `_tenuta_laterale` in `dopo()`.
- `_senza_sterzo` (regola SN).
- O2 per un paletto al centro (B4 entro lo spazio di frenata) e per un ostacolo che entra nella sagoma di almeno 0,15 m quando lo sterzo non basta.
  Vale solo se confermato (3 misure in 0,4 s, o entro 2 m), alto almeno 0,5 m, entro lo spazio d'arresto vero.
- Per muri e paletti (B3, O2, O3, SN) la frenata resta tenuta finché **un** ostacolo fermo resta nella sagoma entro lo spazio di frenata,
  anche se cambia l'id della traccia. Isteresi 0,3 s. E3 resta sulla causa vera.
- Storia B3: un fotogramma senza il muro non la azzera.
- Una persona entro 2 m non si scarta per F10: basta una misura per la frenata normale. F5/F6 e la conferma dell'emergenza restano come nella v1.2.7.

**asmile_nuovo.py**
- `st["sterzo_ok"]`.
- STOP: scritta + incrocio oltre la scritta (seconda prova, maestro §7) quando la riga non è dipinta.
- Riga cercata anche subito oltre le lettere.
- Conferma 3 viste in 8 fotogrammi (prima 5).

**asmile_v1_ombra.py**
- `sterzo_disponibile(ok, motivo, chi)`.
- Riga `asmile_v1_sterzo` nel registro.
- `sterzo_gradi` e `sterzo_ok` nella riga `asmile_v1`.

**guida.py**
- Sterzo non disponibile se `controllo_sterzo.sterzo_in_ombra`, se il canale sterzo è spento o in ombra dichiarata.
- Gradi da `sterzo_gradi`, dentro il tetto.
- Tolta una variabile non usata.

## Prove (cancelli D035, parte regole)
- `test_regole_v127.py` **41/41**: le 33 di prima (una adattata, «tenuta solo con la causa»: ora un fotogramma senza causa non molla, il
  secondo sì) più 8 nuove (margini, tenuta laterale al comodo e 3 s, sterzo non disponibile → frena, paletto, persona a 1 misura,
  spigolo a pezzi, v127 invariata).
- `test_velocita_asmile.py` OK, `test_controllo_sterzo.py` OK.
- pyflakes **zero** messaggi su regole_asmile, asmile_nuovo, tracce_asmile, asmile_v1_ombra, guida, test_regole_v127.
- Rigiochi senza errori (`asmile_v1_errore` 0).

Niente sul Pi, niente SAM 3. Fotogrammi guardati a occhio per persona, spigolo, STOP e paletto.

## File
- Rigioco veloce: `training/virtuale/rigioca_v1_2_8.py`. Solo i tratti in moto, `--finestre`, `--sterzo-ombra`, `--dump`. Un giro intero
  in 15-35 s invece di 1,5 h: il vecchio script decomprimeva tutto il npz a ogni fotogramma.
- Risultati in `asmile-loggers/_maestro_v1_2_8/rigioco_<giro>_{v127,v128,v127_ombra,v128_ombra}.json`.
