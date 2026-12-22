# Errori della guida v1.2.12 — primo giro in strada (#001, 22/12/2026 16:00, session_20261222_160043)

Analisi del maestro (solo Mac, niente SAM 3): video della camera di Asmile guardato tutto (1 fotogramma al secondo, ogni 0,2-0,3 s attorno
agli eventi), registro delle decisioni di bordo, registro dello sterzo, sensori (velocità **solo dall'encoder ruota**, `velocita_ruota.py`;
manubrio dall'AMT22 con il centro dell'epoca 21/12; giroscopio; freno). Per lo STOP: rete di segmentazione di bordo rifatta sul Mac su
148-163 s. Secondi = secondi del video. Pagina per rivederlo insieme: `errori_giro_1222.py` (8 momenti, risposte che si salvano da sole).

Parole di Daniele: «sterza troppi e invece che tenermi lontano dai muri mi sbatte contro i muri … una certa hai tenuto troppo il manubrio e
mi hai mandato contro un muretto. poi non è più andato sterzo» (D074); «lascia angoli e tutto come la 12 … c'è da correggere la durata»
(D074.1); «ha mancato ancora la linea di stop».

## Il giro in breve
- 0-28 s esce dal parcheggio davanti a un muro (manovra lenta); 29-50 s primo vicolo; 53-79 s vie in pietra e piazzetta con le scale;
  80-112 s secondo vicolo; 113-139 s cortili e strada verso la siepe; 139-151 s parcheggio; **152-154 s linea di STOP all'uscita del
  parcheggio**; 156-188 s strada lunga col muro a destra; **188 s muretto con l'auto**; 189-262 s strada, cortile col furgone, vicoli
  (sterzo spento); 262-280 s officina.
- Sterzo: 40 episodi (27 S8, 5 CC, 3 B4, 2 B1, 2 E4, 1 O2), 37 con corsa, 19 cambi di lato entro 3 s fra corse vere. 185 cicli con
  correzione chiesta, 56 «centro fra i muri».
- Confermato quello che Daniele aveva già trovato, con due precisazioni: il 45° a 164 s viene dopo un falso STOP; dopo 188 s gli episodi
  con 0 corse sono 2 (216,8 e 261,4 s, E4) più ~90 richieste di sterzo scartate a bordo («sterzo non disponibile»).

## Elenco degli errori

### Sterzo
| s | Asmile | Doveva | Causa |
|---|---|---|---|
| 29-50 | ping-pong nel primo vicolo: 31,7 dx 18,6°; 34,6 sx; 36,2 sx; 38,0 dx; 40,3 sx (B4 21°); 41,8 sx (35 A); 44,5 dx **45° chiesti** «centro fra i muri»; 46,4 sx 29,5° | dritto, al massimo una correzione piccola | `_margine` ramo «muri da entrambi i lati»: centra se il lato più stretto è < 0,36 m e la bici è fuori centro > 0,10 m; «via stretta = niente sterzo» solo sotto 0,52 m liberi in tutto (2 x `margine_duro`). Liberi veri 0,7-1,1 m → centra sempre; stereo dei muri che salta 0,3-0,8 m + lato ricordato 2 s (`MEM_S`) → il centro cambia lato ogni 1-2 s |
| 80-112 | 13 correzioni nel secondo vicolo, 9 cambi di lato (87,2 dx 19°; 91,6 sx 2,7 s; 95,9 dx 22,6° a 35 A; 98,1 sx 19,5°; 102,2 dx 19°…) mentre Daniele va dritto | dritto (D074) | come sopra; in più la soglia di intervento (0,35-0,39 m) è più larga di come guida Daniele: dopo 188 s, sterzo spento, Daniele passa a 0,10-0,25 m dal muro a 10 km/h senza problemi |
| 57,3 / 64,1 / 69,3 | dx 25° per 2,1 s; sx 11° per 2,6 s; dx fino a 28° per 2,3 s (bersaglio alzato da E1/B4 a 70,3 s) | correzione di ~0,5-1 s e poi dritto | durata (vedi sotto) |
| 119,7-128,5 | 4 correzioni alternate in 9 s all'uscita dei cortili: CC dx, B1 sx «gradino 6,7 m» (35 A), B4 dx per muri a 8,5-12,5 m «al centro» a 11 km/h, S8 sx | niente: la strada girava, il muro lontano esce dalla traiettoria | B4/B1 di `regole_asmile` su muri lontani; la v1.2.12 non le limita col D060 se il lato non è ricordato |
| 166-178 | S8 sx 7° tenuti 2,6 s (168,4) e 7,6° tenuti 3,2 s (172,5) a 9 km/h per 0,14 e 0,28 m; il margine scritto resta identico 2 s (ricordato); la bici gira ~16° ogni volta | ~1 s e raddrizzare (D074.1) | `MEM_S` = 2 s tiene la misura vecchia + tenuta D058 (`mem["ten"]`) fino a margine sopra l'obiettivo, tetto `TENUTA_MAX_S` 4 s; nessun conto di quanto la bici si è già spostata |
| 163,9 | dopo il falso STOP chiede **45° sx a 4 km/h** (margine dx -0,17): motore a 35 A, molla; la bici va a sinistra | partenza dritta, correzione piccola | `gradi_cinematica` con muro vicino e bici lenta arriva al tetto 45 (D055); angoli lasciati come da D074.1, ma qui la richiesta nasce da una fermata sbagliata contro il muro |
| **184-188** | **il muretto**: S8 sx 12° (184,3) poi 5,5° tenuti 185,3-187,2 a 11-12 km/h con «margine dx 0,21» uguale per 2 s (ricordato); in 4 s la bici gira ~55-60° a sinistra e punta il muretto con l'auto. 187,7: muro sinistro a 0,12 m ma «via stretta (sx 0,12 dx 0,13): centro, niente sterzo (D060)»; 188,0 «sx -0,39 dx 0,13 via stretta»; 188,2 B3 «sterza piano dx» tolta: «lato dx libero solo 0,13 m (D060)» | correggere 0,2-0,3 m in < 1 s e raddrizzare; col muretto sinistro in arrivo tornare indietro | (1) `MEM_S` + tenuta D058; (2) il «muro» di ogni lato è il più stretto visto nell'ultimo 1,5 s fino a 8 m avanti (`MURO_S`, `D_MURO`): una strada di 4-5 m diventa «via stretta» e la regola D060/D074 toglie lo sterzo di ritorno; anche `OPPOSTO_S` (3 s) blocca il lato opposto al «lato appena protetto» |
| 17,9 / 53,0 / 127,8 | 3 stop «VERSO SBAGLIATO» in 13-30 ms, episodio perso («non insisto») | — | Asmile chiede dx mentre il manubrio sta già rientrando da una curva a destra (Daniele raddrizza): il motore, trascinato, va 1,5-2,2° contro il comando e il controllo del verso sul motore (soglia 1,5°, servizio sterzo v1.2.12) ferma tutto. Non è un filo invertito: il manubrio misurato era 1,1-1,5°, sotto il gioco di 4° di D059. Le richieste stesse (CC 5-14 cm in uscita di curva, B4 per muri a 12 m) erano inutili |
| 41,8 / 95,9 / 121,9 / 163,9 | 4 volte TETTO 35 A | — | angoli grandi chiesti a bassa velocità o Daniele che tiene il manubrio contro |

**Durata, misurata su 38 corse**: tempo che basterebbe per spostarsi dei metri chiesti con l'angolo chiesto (cinematica, passo 1,15 m,
rapporto 0,55) contro il tempo tenuto: mediana 1,2 volte, **14 corse oltre 1,5 volte**, le peggiori 69,3 s (4,2x), 168,4 (2,9x),
172,5 (2,8x), 41,8 (2,6x), 57,3 e 64,1 (2,5x), 185,5 (2,3x), 91,6 (2,3x). Lo sterzo molla 0,3 s dopo che Asmile smette di chiedere:
la durata è tutta della guida (`_aggiorna_lati` + tenuta in `_margine`), non del servizio sterzo.

### Freno
| s | Asmile | Doveva | Causa |
|---|---|---|---|
| **152-154** | **STOP mancato** (vedi sotto) | fermarsi appena prima della linea | — |
| **157-162** | **falso STOP**: L1 «STOP a 7,3 m» a 157,1 s, frena e ferma la bici in strada a 161,9 s lungo il muro, dove non c'è linea | niente | il «cartello stop» a 7,7 m è il tondo sul palo (sembra lo specchio stradale) accettato perché nei 3 s prima c'era una «riga»: la linea bianca di bordo strada alla base del muro, vista di traverso mentre si girava a destra. Poi `_punto_fermata` fissa il punto e lo porta avanti con l'encoder ruota fino a fermi, senza chiedere che una linea si veda davvero da vicino. Fermarsi in strada è pericoloso come D069 |
| **188,0-188,2** | **freno mancato**: «muri 2,3 m davanti in curva» = solo allerta a 11 km/h; poi C1 rallenta a 188,45 | frenare | B3 giudica che il muro esca dal corridoio perché la bici curva (curvatura dal giroscopio), ma curva per lo sterzo di Asmile. Ha frenato Daniele |
| 142-144 | O1 «veicolo 10,5-12,7 m fermo al centro», freno fino a 42°, da 11,3 a 8,3 km/h fra le auto parcheggiate | probabilmente niente (D064.2) — chiesto a Daniele | O1 non guarda la traiettoria che gira; `guida_v1212` non tocca mai le frenate per veicoli (`MOBILI`) |
| 70,3 | E1 emergenza «collisione con muri 3,7 m + sterzo dx 0,50 m» a 9 km/h verso l'arco del vicolo (freno 27°) | dubbio: il vicolo passava | E1 con la correzione B4/S8 sommata |
| 198 / 205-207 | B3/V1 «muri 6,9 m davanti in curva, niente passaggio», «varco -0,08 m a 6,1 m»; B3V «ringhiera 2,3 m» (freno 34-38° a 10 km/h) | probabilmente niente: strada che curva lungo il muro | stesse regole B3/V1 su muri che escono dalla traiettoria |
| giuste | 99 s Persona che viene incontro nel vicolo (P4); 215-223 s furgone fermo nel cortile (O1); 260-274 s officina | — | — |

### STOP — la linea mancata (152-154 s)
- **Dove**: uscita dal parcheggio sulla strada lungo il muro, linea bianca trasversale con lo specchio stradale sul palo. La bici la passa a
  11 km/h fra 152 e 153,5 s; **Daniele si ferma da solo a 154,6 s**, appena oltre la linea.
- **Asmile l'ha vista? No.** Nessuna regola STOP (L1) fra 148 e 157 s, freno a zero. La rete di bordo (rifatta sul Mac sugli stessi
  fotogrammi) la legge come **«segnaletica orizzontale»** (vernice qualsiasi) e **mai come «linea di stop a terra»** (0 pixel su tutto
  148-163 s). Quindi:
  - la strada della linea di stop a terra (`linea_stop_terra`, vale da sola) non parte;
  - la «riga trasversale» sulla segnaletica vale solo con incrocio o cartello e va confermata ferma nel mondo in 3 viste su 5-8: la bici usciva
    in curva (raggio 5-6 m) e la linea è passata in ~1,5 s, cioè 4-5 analisi della rete a 3 Hz: non arriva alla conferma;
  - il tondo sul palo è letto «cartello stop» già da 151 s, ma da solo non basta (ci vuole incrocio o riga confermata);
  - il punto di fermata D072 parte solo da una L1: non è mai partito; nessuna testa STOP dedicata a bordo; semaforo (D069): non c'era.
- **Poi l'errore opposto**: 3 s dopo quel tondo + la linea di bordo strada fanno una L1 falsa e Asmile ferma la bici in strada (157-162 s).
- **Causa precisa**: la segmentazione di bordo non ha la linea di stop come classe giusta su questa linea (esempi veri pochi, D062/§7) e la
  regola sulla segnaletica generica chiede troppe conferme per una linea passata in curva in 1,5 s. Per il maestro: questa linea è un
  positivo da mettere nel set stop (152,0-153,4 s), il falso di 157-162 s un negativo difficile (linea di bordo strada + specchio).

### Sterzo fermo dopo 188 s
- 188,0-188,9 s Daniele frena forte davanti al muretto: la bici gira di colpo a sinistra (imbardata fino a 100 gradi/s, accelerazione
  laterale ~1 g) mentre il manubrio va a destra (-2 / -11°): è una sbandata, il giroscopio non misura lo sterzo.
- 188,5 s il controllo che confronta manubrio e giroscopio (`pi/autonomous/controllo_sterzo.py`, «non segue» su 4 s) trova guadagno -0,29
  (soglia 0,35) e la camera lo conferma (anche lei vede la sbandata) → «encoder saltato» → lo sterzo di Asmile va in ombra.
- **Resta in ombra fino al riavvio**: `config/controllo_sterzo_001.json`, «chiusura: latch, resta SALTATO fino al riavvio». A 203,5 s lo stesso
  controllo scrive «segue di nuovo» (guadagno 0,76) ma nessuno riattiva lo sterzo. Dopo: 216,8 s e 261,4 s episodi E4 con 0 corse («ombra:
  encoder sterzo saltato») e ~90 richieste S8/B1 scartate a bordo.
- **L'encoder era a posto**: centro misurato sui tratti dritti (ruota > 2,5 m/s, giroscopio < 2 gradi/s) -2,0° prima e -2,5° dopo (D057:
  entro 5°).
- **Causa precisa**: falso allarme del controllo (nessun filtro per sbandata, frenata forte o imbardata che lo sterzo non può dare) + chiusura
  senza ritorno. Proposta (non fatta, da decidere, pagina momento 7): scartare dalla finestra i campioni con accelerazione laterale o
  frenata forte o con angolo atteso oltre il tetto; riattivare quando «segue di nuovo» e lo zero dei dritti è giusto.

## Per la correzione in corso (D074.1, non toccata da qui)
1. **Durata**: finire la correzione quando la cinematica dice che la bici si è spostata dei metri chiesti; mai tenere su una misura ricordata
   (con `MEM_S` 2 s il margine resta uguale e la tenuta non finisce).
2. **Stretto**: «via stretta» deve guardare i muri **di lato adesso** (non il più stretto fino a 8 m avanti per 1,5 s); se si va dritti fra
   due muri nessuna correzione; se ci si avvicina a uno, poco (Daniele: «può sterzare e allontanarmi, ma poco se mi avvicino»).
3. **Ritorno**: se la correzione sta portando verso l'altro muro, D060/`OPPOSTO_S` non deve impedire di tornare.
4. **Freno**: un muro davanti verso cui la bici curva per lo sterzo di Asmile non «esce dalla curva»: frenare.
5. Prova a giro chiuso su 29-50, 80-112, 166-178 e 181-190 s di questo giro prima della firma.

## Rivederlo insieme
`python3.14 training/virtuale/v1_2_12_guida/errori_giro_1222.py` → pagina `/casi/session_20261222_160043/` su `pagina_risposte.py`
(porta 8765). 8 momenti: primo vicolo, secondo vicolo, correzioni lunghe col muro, STOP mancato, falso STOP + 45°, muretto, sterzo spento,
frenata per le auto parcheggiate. Clip con la striscia dei dati (secondo, km/h dalla ruota, manubrio, freno, cosa chiedeva Asmile).
Risposte in `training/set_manovre/risposte_daniele_session_20261222_160043.jsonl`.
