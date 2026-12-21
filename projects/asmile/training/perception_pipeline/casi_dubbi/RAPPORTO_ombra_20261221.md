# Casi dell'ombra del freno del 21/12: "Asmile frena, Daniele no" (D065)

Daniele 21/12 sera: «riguardali bene. se non ho frenato confronta con Asmile ma se non ho frenato c'era un motivo».
Lavoro del maestro sul Mac. Niente reti pesanti, niente SAM 3, niente Pi. Il registro di bordo, i sensori e la
segmentazione erano già fatti. Ho guardato io i fotogrammi chiave di tutti i 127 casi.

## In breve
- **127 casi** "Asmile frena, Daniele no": 75 nel giro delle 11:34, 43 in quello delle 16:55 e 9 in quello delle 17:01.
- **124 li ho decisi io** come maestro. 121 sono NEGATIVI del freno: lì Asmile frena e non deve. Gli altri 3 non sono
  negativi: 2 erano già decisi da Daniele in D064 (lì frenare era giusto) e 1 è un caso in cui Daniele si ferma da solo
  subito dopo.
- **3 casi restano aperti per Daniele.** Sono 2 scene: un'auto che viene contro nel vicolo e una Persona che cammina
  verso la bici.
- **Restano a Daniele anche** i 3 casi "Daniele frena, Asmile no" e i 3 stop di oggi: non li ho toccati.
- Sulla pagina http://localhost:8766 i casi aperti dei giri del 21/12 sono **9**: 3 miei dubbi, 3 "Daniele frena" e
  3 stop. Ho contato con curl dopo la registrazione.

## Motivi (tutti i giri)
| motivo del maestro | casi | 11:34 | 16:55 | 17:01 | decisione |
|---|---|---|---|---|---|
| curva: il muro esce dal corridoio vero (D020) | 57 | 43 | 11 | 3 | non frenare |
| bici quasi ferma, in manovra (parcheggio, tornante) | 17 | 6 | 8 | 3 | non frenare |
| l'ostacolo non c'era (pavé, "vetro" a terra, riflesso) | 16 | 6 | 9 | 1 | non frenare |
| oggetto basso, ci passa sopra (D048) | 10 | 5 | 5 | 0 | non frenare |
| ostacolo vero ma fuori dalla traiettoria vera | 8 | 8 | 0 | 0 | non frenare |
| passaggio stretto, Daniele ci passa vicino | 6 | 4 | 2 | 0 | non frenare (tenere il centro: D058, D060) |
| Persona o veicolo di lato, o che si allontana | 4 | 1 | 3 | 0 | non frenare (rallentare se è davanti: D064.4) |
| tornante: Daniele si ferma da solo | 3 | 0 | 2 | 1 | rallentare, niente emergenza |
| frenata giusta, già decisa in D064.4 (muro a 86,9 s, la signora) | 2 | 0 | 2 | 0 | frenare |
| Daniele si ferma subito dopo, vicino alle bici parcheggiate | 1 | 0 | 0 | 1 | frenata di Asmile accettabile |
| **dubbio vero, a Daniele** | 3 | 2 | 1 | 0 | aperti |

Fiducia media delle decisioni: 0,74. Quando la bici l'ha fermata il freno di Asmile (servo sopra 21 gradi) la fiducia
scende al massimo a 0,65.

## Come ho trovato il perché (prove per ogni caso)
- **Registro di bordo della sessione giusta.** Il vecchio `spiega_casi_ombra.py` prendeva il primo registro che conteneva
  gli stessi tempi. Era quello del 30/10, perché il contatore del Pi riparte da zero a ogni accensione. Per questo in
  118 casi su 130 diceva "non trovo la frenata". Corretto: ora sceglie il registro che ha la riga `sessione` del caso.
- **Percorso vero di Daniele.** L'ho ricostruito dall'encoder ruota (velocità solo da `velocita_ruota.py`) e dal
  giroscopio. Lo sterzo l'ho letto in gradi con l'epoca del 21/12 (centro 9223). Sul percorso vero ho messo la
  posizione dell'oggetto per cui Asmile ha frenato: questo dice quanto ci passava lontano Daniele.
- **Segmentazione del maestro.** `_seg_auto/<sessione>`, cioè oggetti e sfondo al fotogramma segmentato più vicino.
- **Fotogrammi.** Il video di confronto mostra il corridoio di Asmile e il percorso vero in azzurro. Ho guardato un
  fotogramma per ogni caso, più strisce da -1 a +3,5 s sui casi con Persone, veicoli, dubbi e frenate di Daniele subito dopo.
- Tutto è scritto caso per caso in `decisioni_maestro.jsonl`. Le misure sono in `d065_misure_20261221.json`; le regole e
  le correzioni fatte guardando i fotogrammi sono in `d065_costruisci_decisioni.py`.

Cosa si vede quasi sempre: i giri delle 11:34 e delle 16:55 passano nei vicoli del centro storico, con angoli a 90
gradi. Il corridoio di Asmile segue lo sterzo del momento, quindi va dritto (o curva poco) contro la casa all'esterno
della curva o in fondo alla via. Daniele intanto gira e il muro esce dal suo percorso. È esattamente la D020. Di sera
si aggiungono gli ostacoli finti sul pavé bagnato: "vetro" a terra e muri messi a 4-6 m in mezzo alla via vuota.

## Un fatto importante: in 60 casi su 121 il freno si è mosso davvero
Nei giri di oggi il servo del freno ha frenato davvero (sopra 21 gradi; 19,5-20 è solo la precarica) in 60 negativi su
121, per le regole O1, O2, O3, B3, V1 e SG. In 31 negativi la bici si è fermata (sotto 1,5 km/h) mentre frenava il servo di Asmile. Lì "Daniele non
frena" vuol dire che non ha frenato prima di Asmile: segue D065, ma con fiducia più bassa.

## I dubbi rimasti a Daniele (3 casi, 2 scene)
1. **11:34, 544-548 s: auto che viene contro nel vicolo stretto.** Sono due casi, 544,2 s e 546,3 s. Asmile frena a
   10 m, poi la bici si ferma col freno di Asmile (32 gradi). Daniele non ha frenato lui, ma la bici l'ha fermata Asmile:
   non posso sapere se avrebbe accostato a passo d'uomo o se fermarsi era giusto. Nessuna regola copre un'auto che viene
   contro in un vicolo largo quanto lei: D064.2 parla di un veicolo fermo o di lato.
2. **16:55, 287-290 s: una Persona cammina verso la bici in mezzo al vicolo**, poi passa a destra. Asmile frena e ferma
   la bici (44 gradi). D065 dice "non hai frenato, quindi non frenare". D064.4 dice "fermati se la Persona non si
   allontana". Le due regole qui si contraddicono, quindi non trovo un motivo credibile per dire che la frenata era inutile.

## Casi che ho deciso io, segnati perché sono al limite
- 16:55, 77,8 s (caso 87): in mezzo alla strada c'è una sagoma trasparente, come un bambino. È un riflesso o un effetto
  della compressione di sera, con le luci di Natale. Daniele ci passa attraverso a 12,9 km/h, quindi non c'era:
  "ostacolo che non c'era".
- 16:55, 86,9 s e 93,2 s: già coperti da D064.4 (il muro dritto davanti e poi la signora). Li ho registrati come
  **frenare**, non come negativi.

## I 3 casi "Daniele frena, Asmile no" (non registrati: cosa vedo io, da confrontare con la risposta di Daniele)
- **11:34, 447,9 s.** Rallenti da 10 a 8,7 km/h in un vicolo, poi giri a sinistra dove il vicolo si divide. Asmile è
  su "stretto" e non frena. Secondo me hai rallentato per la svolta.
- **11:34, 318,8 s.** Vai verso un pick-up parcheggiato e rallenti da 5,7 a 2,9 km/h per passargli accanto. Asmile lo
  vede a 7,3 m ma resta su "libero" e poi su "pronto". Secondo me hai rallentato per un veicolo fermo nel passaggio;
  Asmile non ha capito che il corridoio stava finendo.
- **16:55, 51,4 s.** Freni da 11 km/h fino a fermarti all'uscita di un vicolo, su una strada con auto parcheggiate.
  Asmile è su "libero". Secondo me era un incrocio (precedenza o stop) e Asmile non l'ha visto.
- Il testo "maestro propone" di questi 3 casi sulla pagina viene dal registro sbagliato (per esempio "veicolo a 0,8 m").
  Non l'ho cambiato perché sono casi di Daniele. Si può rigenerare con `spiega_casi_ombra.py` corretto, quando lo vuole lui.

## Cosa impara il freno (negativi) e cosa cambierebbe nella v1.2.12 (solo proposta, codice non toccato)
L'elenco dei negativi è in `training/freno/negativi_ombra_20261221.csv`: 121 righe con sessione, tempi, motivo, oggetto,
velocità e servo. La colonna `v1212_frena_ancora` dice quale regola della v1.2.12 frena ancora in quel momento.

**Il rigioco della v1.2.12 frena ancora in 62 dei 121 negativi.** Le regole sono O1 ×20, B3 ×19, O2 ×14, V1 ×9, SG ×4,
O3 ×3, E1 ×2, P3 ×2 e L1 ×1 (in qualche negativo frena più di una regola). Il suo giudice segna 58 di quelle frenate
come "giuste". Le proposte:
1. **I test della v1.2.12** (`test_guida_v1212.py`, "0 giuste perse") devono leggere `decisioni_maestro.jsonl`: una
   frenata in un negativo D065 non può contare come giusta. Va aggiunto un test che fallisce se la guida frena in più
   del N% dei 121 negativi.
2. **B3 in curva (D020), 32 negativi su 57 frenano ancora.** Il muro "resta nel corridoio curvo" perché il corridoio usa
   la curvatura del momento, mentre Daniele sta ancora entrando nella curva. Proposta: niente freno se l'imbardata va
   nella stessa direzione e cresce (la bici sta girando via dal muro) e se, dalla segmentazione, la strada continua da
   quel lato. Il freno resta se il muro copre il centro anche sul corridoio con la curvatura che sta crescendo.
3. **O1 e O2 su oggetti "sfondo" all'altezza massima di 2,0 m.** Nei negativi gli oggetti di questo tipo sono 34. Con
   l'altezza al massimo, in pratica è la casa in fondo alla via o il muro di lato. Proposta: niente freno se l'oggetto è sfondo all'altezza massima e il percorso
   (sterzo e giroscopio) lo fa uscire dal corridoio entro 1 s.
4. **Ostacoli finti sul pavé e "vetro" a terra** (16 casi). Proposta: un ostacolo conta solo se le due camere lo vedono
   sopra il piano della strada in 3 fotogrammi di fila. "Vetro" che tocca terra non è un ostacolo.
5. **Sotto i 5 km/h in manovra** (17 casi) **e nei tornanti** (3): niente emergenza. Al massimo rallentare a passo d'uomo
   (D050: rallenta o frena solo dove serve).
6. **Oggetti bassi sotto 25 cm** (10 casi): applicare D048 come è scritta. Si frena solo se Daniele arriva veloce e
   dritto senza rallentare, mai per pavé e tombini.
7. **Passaggi stretti** (6 casi): li risolve lo sterzo (D058 e D060, centro del varco), non il freno.

## Cosa ho cambiato nel codice
- `casi_dubbi/maestro_ombra_d065.py` (nuovo): `misura` raccoglie le prove, `registra` scrive nel registro e chiude in coda.
- `casi_dubbi/d065_costruisci_decisioni.py` (nuovo), `d065_misure_20261221.json`, `d065_decisioni_20261221.json`.
- `casi_dubbi/decisioni_maestro.jsonl` (nuovo registro: si aggiunge soltanto, l'ultima riga per caso vince). Ha 132
  righe: 124 decisioni più 8 correzioni, dove mancava la nota "bici fermata dal freno di Asmile".
- `virtuale/spiega_casi_ombra.py`: sceglie il registro di bordo della sessione giusta (era quello del 30/10).
- `set_manovre/casi.py`: non riapre più un caso già deciso, cioè uno con status diverso da `open`, quando si rigenera la
  coda. Provato su una coda finta: risponde "gia_deciso".
- Skill maestro §0: spiega il registro delle decisioni del maestro e lo status `deciso_maestro`.

## Bilancio
- Giusto: tutti i casi hanno un perché con prove; i dubbi a Daniele sono 3; ho trovato e corretto l'errore del registro.
- Da migliorare: la geometria del percorso vero non basta da sola nelle curve strette (a volte dice "ci passa
  attraverso" quando invece è la curva). Ho corretto guardando i fotogrammi. Sui casi in cui la bici l'ha fermata Asmile,
  la verità "Daniele non frena" è più debole.

---

# Giro delle 10:03: le 31 frenate che la v1.2.12 toglie "per cause fisse" (D065)
La v1.2.12 toglie 31 frenate della v1.2.11 per cause che non cambiano: manovra sotto 5 km/h, attesa di conferma, muri o
paletti lontani, passaggio stretto. Nessuno le aveva giudicate una per una. Le ho prese dall'uscita del rigioco
(`_maestro_v1_2_12/rigioco_guida.json`, episodi con `resta` falso) e per ognuna ho guardato:
- **Daniele frena?** Sì quando la ruota rallenta più di 0,8 m/s2 mentre il servo di Asmile è sotto 21 gradi (19,5-20 è
  solo la precarica).
- **Velocità e curva.** Velocità solo dall'encoder ruota, curva dal giroscopio.
- **L'oggetto della regola.** Ho preso la riga `asmile_v1` del registro di bordo con la stessa classe e la stessa
  distanza, e l'ho messo sul percorso vero. Lo sterzo l'ho letto con l'epoca del mattino (centro 6072).
- **Segmentazione e fotogrammi** (`cn_left`) a -0,5, +1 e +2,5 s.
- **Le risposte che Daniele ha già dato** su questo giro: 3000014 «fioriera!», 3000016 «perché ha frenato che la
  macchina era già passata», D064.2.

Script e dati: `maestro_tolte_v1212_d065.py`, misure in `d065_tolte_v1212_1003_misure.json`, decisioni in
`d065_tolte_v1212_1003.json`. Ho scritto 28 righe in `decisioni_maestro.jsonl` (`tipo: v1212_frenata_tolta`).

| esito | episodi | dettaglio |
|---|---|---|
| **toglierla è giusto** | 24 | curva con il muro che esce dal corridoio vero 7, ostacolo vero fuori dalla traiettoria vera 8, passaggio stretto 3, bici quasi ferma in manovra 3, ostacolo che non c'era 1, veicolo che si allontana 1, frenata spostata ma non persa 1 |
| ...di cui "spostata, non persa" | (1) | 937,9 s: fioriera vera; la v1.2.12 frena comunque con O1 a 939,3 s |
| **frenata giusta persa** | 4 | vedi sotto: la guida va corretta |
| **dubbio a Daniele** (pagina 8766) | 3 episodi, 1 caso | auto in retromarcia verso la bici quasi ferma |

## Frenate giuste perse (la guida v1.2.12 va corretta)
1. **103,4 s (10:04:52), angolo a 90 gradi con il muro davanti.** Daniele frena lui da 103,7 s (0,85 m/s2) e passa da
   9,1 a 3 km/h. La v1.2.12 toglie il V1 e frena solo con B3 da 105,3 s, cioè 1,6 s dopo Daniele. Da correggere: in
   un angolo stretto con il muro davanti e la bici sopra i 7 km/h si rallenta subito, non "tenere il centro".
2. **1038,8 s (10:20:27), strisce pedonali.** La regola frenava per un palo, che era il motivo sbagliato. A 1040 s
   però un'auto passa sulle strisce davanti: Daniele frena da 1040,9 s (1,35 m/s2) e passa da 9,5 a 1,3 km/h. La
   v1.2.12 non frena per niente fra 1038,8 e 1043 s.
3. **1041,9 s (10:20:30), furgone bianco che entra da destra sulle strisce a 1,6 m.** Il furgone si muove, ma la
   guida lo legge "fermo". Daniele frena (1,32 m/s2). La v1.2.12 lo toglie come "bici quasi ferma in manovra". Da
   correggere: un veicolo che entra nel corridoio non è mai una "causa fissa". Il "fermo" del tracciamento va
   verificato con la distanza che cala più veloce della bici.
4. **1340,5 s (10:25:29), vicolo che si stringe e gira** (varco 0,05 m a 2,3 m). Daniele frena lui da 1340,0 s
   (1,06 m/s2) fino a fermarsi. La v1.2.12 lo toglie come passaggio stretto che "tiene il centro". Da correggere:
   quando il varco è più stretto della bici di oltre 0,5 m, il passaggio stretto non basta e si frena.

## Dubbio rimasto (sulla pagina, con video da 978 a 1004 s)
**10:19:20-10:19:45, l'auto scura fa retromarcia verso la bici quasi ferma.** La v1.2.12 toglie tre frenate (984,1 s,
989,4 s e 994,8 s) perché le legge come "veicolo fermo, bici in manovra: allerta".
- L'auto non è ferma: ha le luci di retromarcia accese e la distanza cala di 0,7-0,8 m/s a 3,4-3,9 m. Poi si
  allontana, verso 989 s.
- La bici era tenuta ferma dal servo di Asmile (40-48 gradi), quindi non posso sapere cosa avrebbe fatto Daniele.

## Dove le misure da sole non bastavano
- Nelle frenate perse, la decelerazione è di Daniele perché il servo di Asmile in quel momento era sotto 21 gradi.
- Nelle frenate tolte con il servo di Asmile già oltre 30 gradi (la maggior parte), il "Daniele non frena" è più
  debole: lì ho deciso con fotogrammi, percorso vero e risposte già date.

---

# Risposte di Daniele ai gruppi (D067, 21/12 ~21:40) e cosa cambia
| gruppo | risposta di Daniele | cosa ho fatto nel registro |
|---|---|---|
| 11:34 curva, il muro esce dal corridoio vero (12 probabili) | 3000101 «sì, il motivo è giusto» | confermati: prova = risposta di Daniele, fiducia 0,9 |
| 16:55 l'ostacolo non c'era (9) | 3000103 «sì, il motivo è giusto» | confermati, come sopra |
| 16:55 bici quasi ferma in manovra (8) | 3000102 «no: lì andava frenato» | **ribaltati**: decisione `frenare`, motivo `bici_quasi_ferma_ma_andava_frenato`; non sono più negativi |
| 11:34 bici quasi ferma in manovra (6) | 3000104 «no: lì andava frenato» | **ribaltati**, come sopra |
| 17:01 bici quasi ferma (3) e 10:03 tolte "manovra" (3) | (non chieste) | per analogia: `frenare` / `frenata_giusta_persa`, fiducia 0,7, restano da confermare (gruppo 5 sulla pagina) |
| 11:34 l'ostacolo non c'era (6) | 3000105 «non capisco cosa intendi» | rispiegati con il fotogramma e l'ostacolo evidenziato (sotto) |

I gruppi mostrati a Daniele erano più grandi del vero: 11 invece di 8 alle 16:55 e 8 invece di 6 alle 11:34.
`valida_decisioni_maestro.py` contava anche le righe di correzione. Ora `valida_decisioni_maestro.py` e `dubbi_gruppi.py`
contano solo l'ultima riga per caso. Dopo `valida_decisioni_maestro.py --scrivi` le decisioni sono 100 confermate e 52
probabili.

## La lezione: "bici quasi ferma" non vuol dire "freno inutile"
Il maestro aveva sbagliato motivo. Dalla velocità bassa (sotto 5 km/h) ho dedotto che il freno non servisse, ma la
velocità bassa dice solo che la frenata è dolce, non che è inutile. Davanti a un muro, a un'auto o a uno spigolo dentro
la strada si frena anche a passo d'uomo. Le conseguenze:
- La regola della v1.2.12 "sotto 5 km/h niente emergenza, al massimo rallenta" va tolta (D067).
- Nel giro delle 10:03, le 3 frenate tolte "per manovra" diventano frenate giuste perse (per analogia, da confermare):
  162,0 s sotto l'arco, 196,1 s accanto all'auto parcheggiata e 923,0 s nella piazza con le bici.
- Il maestro non usa più la velocità come motivo da sola. Un "non frenare" a passo d'uomo deve avere anche un motivo
  di posto: ostacolo fuori dalla strada vera, ostacolo che non c'era, oppure Daniele che si ferma da solo.

## 11:34 "l'ostacolo non c'era": rispiegato (e 3 su 6 corretti)
Ho preparato i fotogrammi del video di confronto con evidenziato in giallo quello per cui Asmile ha frenato, più una
frase semplice. Le immagini sono in `asmile-loggers/_clip_casi_001/session_20261221_100308/rispiega_*.jpg`, fuori da git.
- **160,1 s, 411,1 s, 424,3 s: l'ostacolo davvero non c'era.** Asmile mette un punto sul pavé o sulla terra vuota e
  Daniele ci passa sopra.
- **535,7 s: mi correggo.** L'ostacolo c'era: è l'auto bianca parcheggiata a sinistra, che Daniele passa a destra.
  Motivo: ostacolo vero ma fuori dalla sua strada.
- **596,1 s: mi correggo.** È il muro dell'angolo e Daniele gira a sinistra: motivo curva.
- **665,4 s: mi correggo.** Asmile chiama "vetro" a 1,2 m lo spigolo del muro, che però è di lato: ostacolo vero fuori
  dalla strada.

Tutti e 6 restano probabili finché Daniele non risponde. Le righe nuove hanno il campo `immagine` e i vecchi motivi
sono in `motivo_prima`.

## 3000012 (10:03 a 37 s, "cosa alta nel corridoio")
L'immagine del cercatore aveva il riquadro solo nelle due viste segmentate in basso, su una parte del pezzo, e niente
sul fotogramma vero. Ne ho fatta una nuova, `rispiega_3000012_37s.jpg`:
- sul fotogramma vero il pezzo è riempito di rosso e indicato da una freccia;
- a destra c'è lo stesso pezzo ingrandito.

È la parte bassa del cartellone appoggiato al muro, che Asmile chiama "edifici".

## Pagina
Pagina: http://localhost:8765/casi/session_20261221_100308/gruppi.html, rigenerata da `dubbi_gruppi.py`. Le risposte già
date (3000101-3000105) restano valide. La pagina contiene:
- i 5 gruppi probabili più grandi, con id nuovi da 3000111;
- la sezione "Rispiegato" con le 6 immagini (3000121);
- la domanda 3000012 con l'immagine nuova (stesso id: la risposta nuova supera «non so cosa intendi»).

---

# Frenate nuove della regola P5 nella v1.2.12 (42ac0396): «persona che entra nel corridoio: frena»
Nel rigioco le frenate nuove P5 sono **15** sui 4 giri: 13 per una Persona, 1 per un "animale" e 1 per una "bici".
Per ognuna ho controllato quattro cose:
- **La Persona nel tempo.** Ho seguito la Persona nelle righe del registro di bordo e, a ogni lettura, ho misurato la
  distanza e lo scarto dal percorso vero di Daniele (ruota e giroscopio).
- **Daniele frena?** Conta solo quando il servo di Asmile è sotto 21 gradi.
- **La segmentazione** del maestro al fotogramma più vicino.
- **I fotogrammi** a -0,3, +1 e +2,5 s, guardati da me.

Script: `maestro_p5_d065.py`. Misure: `d065_p5_v1212_misure.json`. Decisioni: `decisioni_maestro.jsonl` (`tipo:
v1212_frenata_nuova_P5`).

| | frenate | dove |
|---|---|---|
| **giusta** (la Persona è sul percorso vero e ci si avvicina) | 1 | 10:03 1071,3 s: Persona in mezzo alla strada nella stessa direzione, scarto 0, distanza che cala di 1,8 m/s da 8 m (D064.4) |
| **accettabile** (Daniele si ferma da solo) | 1 | 17:01 88,1 s: le bici sono parcheggiate e non entrano, ma Daniele frena 2 s dopo e si ferma accanto |
| **inutile, da togliere** | 13 | Persone ferme ai lati 4 (10:03 177,9 e 930,5 s; 16:55 122,7 e 158,1 s); Persona di lato che viene incontro o è già passata 3 (10:03 1069,1 e 1088,8 s; 16:55 102,3 s); Persona che va nella stessa direzione e si allontana, quindi rallentare e non frenare (D064.4), 2 (10:03 203,1 e 904,9 s); Persona o animale che nei fotogrammi non c'è 4 (11:34 69,5, 77,3 e 272,1 s; 17:01 86,9 s) |

Contando solo le 13 frenate per una Persona: **1 giusta, 12 inutili**.

Le inutili restano "probabili" (fiducia 0,6-0,7). In quasi tutte il servo della v1.2.11 frenava già, quindi "Daniele
non frena" pesa poco. La giusta del 1071,3 s è "confermata".

**Cosa cambierebbe nella P5** (solo proposta, il codice della guida non l'ho toccato): la P5 frena solo se la Persona
entra davvero sul percorso, cioè se lo scarto dal centro bici scende sotto la mezza bici più 0,3 m e la distanza cala più
veloce di come va la Persona. Altrimenti:
- se la Persona cammina nella stessa direzione: SG, cioè seguire rallentando (D064.4);
- se la Persona è ferma o di lato: niente;
- se la Persona non c'è in 3 fotogrammi di fila: niente.

## Dubbio a Daniele: curva lenta in manovra col muro che esce dal percorso
Due sue risposte qui si toccano:
- 3000101: in curva il muro esce dal corridoio vero, quindi non frenare;
- 3000102 e 3000104: bici quasi ferma in manovra, «lì andava frenato».

Ho scelto 3 casi tipici:
- 11:34 a 96 s, 4 km/h, curva di 45 gradi;
- 11:34 a 509 s, 3,6 km/h, tornante di 115 gradi;
- 16:55 a 188 s, 3,5 km/h, angolo di 56 gradi.

Sono **un solo dubbio** sulla pagina dei gruppi (id 3000122): «Curva lenta in manovra col muro che esce dal percorso:
frenare o no?».

---

# Daniele 22:13 sul 596 s («qui sembra che il muro ci sono andato dritto») e verifica di tutte le "curve"
**Il caso.** 11:34 a 596 s: il giroscopio dice 2,3 gradi in 3 s, quindi la bici va dritta.
- **Prima della fermata.** La bici va dritta contro il muro e si ferma a circa 0,8 m (597-599 s, il freno di Asmile a
  37 gradi più la ruota).
- **Dopo la fermata.** Gira a sinistra solo da ferma, dopo 600 s.
- **Decisione.** Ora è **frenare** (prova: la risposta di Daniele, fiducia 0,9).
- **Confermati da Daniele** («le altre ok»): 160, 411 e 424 s ("non c'era"); 536 e 665 s ("ostacolo vero fuori strada").

**L'errore (mio e del video).** Il "percorso vero" integrava ruota e giroscopio per distanza:
- fino a 15 m o 30 s nel video di confronto, che per questo mostrava "err 5m -2,04";
- fino a 8 s nel mio script.

Se la bici si ferma davanti al muro e poi gira, il percorso disegnato "gira via" dal muro, e io l'avevo letto come
curva. Corretto: in `video_confronto.py` e in `maestro_ombra_d065.py` (`percorso_vero`) il percorso vero finisce quando
la bici resta 0,5 s sotto 1 km/h.

**Verifica di tutte le 64 decisioni "curva"** (`verifica_curve_d065.py`, uscita in `d065_verifica_curve.json`). Per
ognuna ho misurato:
- se la bici si ferma prima di arrivare all'ostacolo;
- quanti gradi gira prima di arrivarci;
- se nei 4 s dopo un oggetto al centro arriva sotto 0,8 m;
- lo scarto a 5 m, calcolato col percorso vero limitato nel tempo.

Il controllo l'ho tarato sul 596 s: lo prende, perché l'oggetto al centro arriva a 0,60 m e la bici gira solo 6 gradi.

| | casi |
|---|---|
| **la curva regge**: la bici arriva all'ostacolo senza fermarsi e gira 10-115 gradi prima di arrivarci | **44** |
| **non regge** | **20** |
| ...si ferma prima dell'ostacolo: la svolta è fatta da ferma (spesso il freno di Asmile l'ha fermata) | 10 |
| ...va contro il muro (oggetto al centro sotto 0,8 m) | 2 (16:55 188,5 e 213,1 s) |
| ...gira meno di 10 gradi fino all'ostacolo: non è una curva, il motivo è da cambiare | 7 |
| ...in 6 s non arriva all'ostacolo | 1 |

I 20 che non reggono sono passati a "probabili" (fiducia 0,6, campo `da_rivedere`), anche quelli del gruppo che
Daniele aveva confermato (3000101). Nelle curve vere uno scarto grande a 5 m (oltre 1 m) è normale: è proprio il
corridoio di Asmile che va dritto mentre Daniele gira. Quindi non l'ho usato da solo per bocciare una curva, ma solo
insieme alla fermata o al "gira meno di 10 gradi".

Stesso controllo sugli altri negativi: in 4 la bici si ferma prima dell'ostacolo (11:34 172,1, 185,5 e 231,1 s; 17:01
35,9 s). Erano già probabili e ora hanno il campo `da_rivedere`. Le decisioni ora sono 90 confermate e 77 probabili;
le curve sono 40 confermate e 24 probabili.

**Cosa cambia per la guida.**
1. Il 596 s ora è un caso "frenare" protetto. La v1.2.12 lì frena già (E1 da 595,9 s, 3,5 s), quindi non si perde.
2. I negativi "curva" confermati scendono. I test della v1.2.12 (`test_guida_v1212.py`, solo `confermata`) ora ne usano
   meno.
3. La regola (c) della v1.2.12 ("entrando in curva il muro esce dal corridoio vero: rallenta") deve controllare che la
   bici stia davvero girando verso il lato libero prima dell'ostacolo, e non dopo una fermata. In curva lenta, se il
   muro resta davanti e la bici non gira, si frena: è il caso del 596 s.
4. I video di confronto già fatti hanno ancora il percorso azzurro e "err 5m" sbagliati dopo le fermate. Si
   correggono rigenerandoli con `video_confronto.py` corretto (non l'ho fatto: lavoro pesante).
5. Hanno la stessa integrazione per distanza, da controllare: `traiettoria/traiettoria_vera.py`,
   `traiettoria/corridoio_curva.py` e i vecchi `virtuale/confronto_giro_*.py`.
