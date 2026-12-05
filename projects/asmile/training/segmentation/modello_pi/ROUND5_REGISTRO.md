# Round5 segmentazione Asmile — registro (04/12 sera)

Daniele 04/12: "vediamo come va davvero, poi alleniamo il nuovo Asmile e vediamo in confronto se ha migliorato".
Punto di partenza = rigioco della catena di bordo (commit 1a876b23, `training/virtuale/rigioca_corridoio_v5.py`) sulle sessioni
di PROVA 03/12 17:13 (171330) e 17:34 (173452), round4 c1 int8. Buchi: cartello stop quasi invisibile, linea di stop cosi' cosi',
~1/4 delle frenate per "oggetti" a meno di 1,5 m, un veicolo fuori corridoio a 12 m.
Le due sessioni di prova NON sono mai entrate nei dati ne' nella scelta: il candidato e' stato scelto PRIMA del rigioco, solo col
test fisso (prova pulita di round4) e la seconda prova (giro 03/12 11:42).

## Dati (etichetta_round5.py, prepara_round5.py)
- SAM 3 (etichetta_sam3.py, stesse frasi e regole, lucchetto comune) sui fotogrammi gia' ritagliati ma senza etichette dei giri
  02/12 14:43, 15:42, 15:44: prima i 193 vicini (+-1,5 s) a un cartello/linea di stop trovato dal maestro a 1 Hz
  (_seg_auto/objects_left.csv), poi 656 altri (1 su 3). 849 immagini nuove, 92 col cartello stop, 34 con la linea di stop
  (il train di round4 aveva 169 immagini col cartello, 48 700 pixel: le nuove ne aggiungono ~43 000).
  _seg_auto da solo NON basta: ha 18 classi di sfondo e una maschera unica delle cose, senza la classe per pixel.
- correggi_daniele.py (risposte di Daniele) + regola guaina sulle nuove; prova e val IDENTICHE a dati_round4.
- Seconda prova (prova_giro0312): +43 fotogrammi vicini agli stop -> 128 immagini, 14 con linea di stop, 0 col cartello.
- SAM 3: 14 + 45 + 3 min. Allenamenti: 3 x ~23 min (MPS, uno alla volta). Misure/export/rigiochi: ~40 min CPU.

## Cicli (round5.sh: da c1, 20 epoche, lr 0,003, + 'cose:stop sign=6' nel sovracampionamento)
Test fisso = prova pulita round4 (5 immagini con la linea di stop = UNA sola linea, 100852 f2831-2845; 3 col cartello).
| ciclo | macro | persona | linea stop (fisso) | cartello stop (fisso) | linea stop (2a prova) | paletti | richiamo pericolo | stop Daniele visti | falsi allarmi | confronta.py |
|---|---|---|---|---|---|---|---|---|---|---|
| c1 (round4) | 0,468 | 0,247 | 0,316 | 0,014 | 0,662 | 0,381 | 0,713 | 0,590 | 0,181 | - |
| r5c1 | 0,473 | 0,259 | 0,237 | 0,108 | 0,741 | 0,396 | 0,741 | 0,564 | 0,142 | PEGGIO (linea stop) |
| r5c2_inetstop | 0,468 | 0,230 | 0,251 | 0,173 | 0,679 | 0,358 | 0,787 | 0,538 | 0,187 | PEGGIO (persona, linea, stop Daniele) |
| r5c3_linea12 | 0,472 | 0,259 | 0,270 | 0,196 | 0,694 | 0,325 | 0,732 | 0,564 | 0,153 | PEGGIO (linea stop) |
(fp32; int8 r5c1: accordo 0,953 fisso / 0,967 seconda prova, 11,3 ms 4 thread; c1 int8 0,939.)
- r5c2: internet SOLO stop (694 Mapillary con linea di stop, etichette solo a terra, il resto 'ignora'): peggiora -> SCARTATO
  (regola "internet solo dove migliora").
- Bootstrap c1 -> r5c1 sul fisso: linea di stop -0,079 [-0,226, -0,019] "vero", ma e' una sola linea (lontana: r5c1 non la vede
  a f2831/2832); sulla seconda prova la linea SALE +0,08. Cartello stop +0,094 [0,000, +0,159].
- Nessun ciclo passa il cancello scritto prima (linea di stop non deve peggiorare). Il migliore resta r5c1 (scelto prima del
  rigioco: unico debole giu' e' la linea del fisso, sale sulla seconda prova, sicurezza meglio). In seconda prova r5 mette pixel
  'cartello stop' dove SAM 3 non ne ha (IoU 0 con zero veri): possibili falsi cartelli.

## Rigioco (stesso script, stessa catena, solo la segmentazione cambia) — risultati_corridoio_v5_regole_<tag>.json
| | prese /23 | episodi | emergenze | in piu'/min |
|---|---|---|---|---|
| c1, corridoio bordo | 19 | 66 | 59 | 5,65 |
| r5c1, corridoio bordo | 18 | 59 | 50 | 4,67 |
| c1, corridoio v5 | 18 | 65 | 62 | 5,65 |
| r5c1, corridoio v5 | 18 | 60 | 58 | 5,00 |
Perse col corridoio di bordo: 171330 07:57.9 (stop; prima presa per una bici a 13 m), 173452 00:21.7 (stop; prima presa
'tengo STOP'). Guadagnata: 173452 03:17.3. Col v5 stesse 18. Gli stop 171330 09:51 e 173452 05:14 restano NON visti; la linea a
8,6 m del 171330 08:47 c1 la vedeva, r5c1 no. Maestro (SAM 3) sulle due sessioni, solo per il rapporto: cartello stop trovato
0/7 -> 4/7, linea 3/15 -> 2/15, persona 176 -> 188 su 258, auto 715 -> 683 su 864, paletti 39 -> 63 su 103.

## Falsi oggetti vicini (diagnosi_vicini.py)
335 fotogrammi in moto con un oggetto 'dentro' < 1,5 m (c1). Maschera bici: 0% (non sono pezzi di bici). Il 55% parte dalla
riga 0-5 delle celle (sopra l'orizzonte), disparita' 86-153 px (= 0,9-1,6 m): sono LUCI di notte (lampioni, vetrine,
fari) e cose lontane abbinate male dalla SGBM; il controllo destra-sinistra rifatto a mano regge nel 15% dei pixel (mediana).
Variante `--lr` (seconda SGBM con la destra come riferimento, |d_sx - d_dx| <= 1 px):
c1 bordo 19 -> 15 prese, v5 18 -> 17, in piu' v5 5,65 -> 4,89/min, emergenze v5 62 -> 50; r5c1 bordo 18 -> 17, v5 18 -> 16.
Alcune frenate "prese" erano fortuna (173452 03:38.5: preso per un falso veicolo a 0,57 m, l'auto vera a 6,5 m Asmile non la vede).
Da portare a bordo SOLO con firma: controllo L-R in percezione.disparita_ridotta (costa una seconda SGBM, ~2x il tempo stereo).

## Regola linea di stop (variante `--linea`, valori da firmare)
STOP se una linea/cartello di stop e' nel corridoio e d - 0,3 m <= spazio di frenata dolce (profilo 'frenata': latenza 1,2 s,
1,1 m/s2, cuscinetto 1 m; a 15 km/h ~15 m) con v > 1 m/s; fermi 2 s -> la stessa zona si ignora 10 s (segnaletica di
policy_001.json). c1: bordo 19 -> 21, v5 18 -> 20, in piu' +0,44/min; r5c1: bordo 18 -> 20, v5 18 -> 18, in piu' 4,67 -> 4,89.

## 05/12 — round5 TOLTO dal training (Daniele: "elimina la parte di training che è andata peggio")
- Tutti e tre i cicli (r5c1, r5c2_inetstop, r5c3_linea12) PEGGIO al cancello (linea di stop). In uso resta round4 c1 (c1_guaina).
- Spostati (non cancellati) in ~/.asmile_seg_models/pi/scartati_round5_20261205/: pesi dei run, ONNX r5c*, dati_round5, internet_stop,
  le 849 etichette SAM 3 dei giri 02/12 (144304, 154400, 154213) tolte da _dataset_corridoio/sam3_index.jsonl e lab/.
  Il dataset condiviso torna come al round4 (8697 righe). Per rimetterle: copia indietro sam3_index_prima.jsonl e dataset_lab/.
