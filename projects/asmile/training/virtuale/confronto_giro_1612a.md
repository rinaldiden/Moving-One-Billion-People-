# Giro del 16/12 10:29 (Asmile v1.2.7 su #001): cosa dice il maestro a Daniele

## In breve, per Daniele

- **La causa più grande del giro: dalle 10:34:02 lo sterzo è rimasto in OMBRA fino alla fine** (286 s sui 490 in moto, il 58%). Dopo lo spigolo
  ti sei fermato e hai girato il manubrio da fermo (fino a -36 gradi). Alla ripartenza, a 5-7 km/h, il controllo dello sterzo ha confrontato
  encoder e giroscopio su una finestra che univa il prima e il dopo la fermata. Ha deciso "encoder saltato" e da lì ha bloccato lo sterzo di Asmile
  per tutto il giro. **Era un falso allarme**: lo zero misurato col giroscopio è 1,2-2,4 gradi prima e 1,4-1,6 gradi dopo, quindi l'encoder non è saltato.
  Per questo **hai sentito poco le sterzate**. Nella prima parte (10:30-10:34) le sterzate c'erano, ma brevi e piccole (vedi Sterzo).
- **STOP mancato, 10:35:51** (comparti segmentazione + regole stop): la scritta STOP e la linea erano nella tua corsia, ben visibili
  (fotogrammi f5705-f5742), con un incrocio OpenStreetMap a 2 m e tu fermo alla linea. Asmile non ha mai fatto L1: ha visto solo la signora che
  attraversava (SG/P1 "rallenta"). Nella v1.2.7 lo stop viene solo dalla classe "linea di stop a terra" con controlli di forma; la testa stop
  separata (D021) non è ancora a bordo. Il motivo esatto per cui lo stop è stato scartato (forma, fuori corridoio, scritta senza riga) era nel
  rigioco delle regole, che ho fermato perché troppo lungo: **resta da fare**. Lo STOP delle 10:37:20 invece è stato preso (L1, servo a 49 gradi).
- **Persona da vicino, 10:33:12** (comparti segmentazione + filtri F10): una signora entra da destra a circa 1 m e Asmile dice "libero" per 1,5 s.
  Nessun oggetto "persona". I pezzi vicini a destra sono stati scartati come "traccia giovane" (F10) o letti come muri ed edifici (F4).
  Hai frenato tu a 2,35 m/s². Un ostacolo che compare all'improvviso vicino è proprio il caso in cui il filtro F10 non deve scartare.
- **Spigolo del muro, 10:33:56-58** (comparti filtri/tracce + regole + freno; il corridoio era giusto): curva a sinistra attorno alla fine
  di un muro. Asmile ha visto il muro (B3 "davanti in curva, frena fino a fermi" alle 10:33:56,2), ma il muro arrivava a pezzi che nascono e
  muoiono (F10). Così la decisione cambiava ogni 0,2 s (frena → sterza → rallenta → allerta → frena) e la frenata non è mai stata tenuta: il servo
  è arrivato al massimo a ~32 gradi, sotto il morso. Lo sterzo B1 "via dal muro" è stato fermato in 0,06 s ("VERSO SBAGLIATO"). Il paletto
  accanto allo spigolo è stato letto come "persona 1,2 m". Hai frenato tu a 2,6 m/s². Per D020 il muro che resta nel corridoio curvo e si
  avvicina andava frenato in modo tenuto.
- **Anche: paletto al centro, 10:38:12**. Asmile ha scelto di passargli a lato sterzando (B4), ma lo sterzo era in ombra e non ha frenato.
  Hai frenato tu a 2,3 m/s².
- **Freno**: 63 frenate chieste in moto, tutte ricevute dal limiter. Il servo è arrivato al morso ≥ 30 gradi in 43 frenate e ≥ 35 gradi in 25.
  Ci arriva in 0,5 s (≥ 30) e 0,8 s (≥ 35) in mediana, al massimo 1,7 s. Le altre sono richieste di un solo ciclo (40 su 63 durano meno di 0,3 s).
  **La pre-carica a 24 gradi c'era**: 45 frenate su 63 sono partite da lì, con 11.387 righe "precarica" nel limiter.
  **Errori: zero** ("ERRORE nel ciclo" 0, "Traceback" 0 in tutti i registri scaricati e nel journal del Pi 10:29-10:40).
  Latenza: dalla foto alla decisione 101 ms (p50) / 157 ms (p95); dalla decisione alla lettura 10 / 19 ms; dal comando al morso 540 / 972 ms.
  Il freno resta lento a mordere: sopra 25 gradi la rampa sale a 16,7 gradi/s.
- **Sterzo (D027/D029/D037)**: 51 corse in moto, tutte prima delle 10:34:02. Dalle 10:34:02 tutte le richieste di sterzo sono andate in ombra:
  168 per l'encoder "saltato", più 45 per "non torno indietro", "già eseguito" e "episodio mollato".
  Chiesti 8 gradi in mediana, **fatti 3,1** (encoder). Corrente 6,4 A in mediana (massimo 22,8 A, mai il tetto di 35 A). **Durata 0,43 s in mediana.**
  Chi ha smesso: Asmile smette di chiedere (FINE_RICHIESTA) 21 volte; arrivato o superato 16; "VERSO SBAGLIATO" al primo scatto 8;
  "manubrio fermo, lo tieni tu" 4; bici piano 2.
  **Perché lo senti poco**: (1) in ombra per il 58% del giro; (2) quando c'è, la correzione dura ~0,4 s e sposta la bici di circa 1 cm
  (stima cinematica, mediana). Il motivo: la regola S8 smette di chiedere appena il margine misurato torna appena sopra il minimo
  (0,30 + 0,05 × v). Così lo sterzo molla prima che la bici si sia spostata davvero.
- **Proposta per la distanza dai lati (D037.1)**: (a) la richiesta resta attiva finché il margine dal bordo bici torna a minimo + 0,15 m
  (isteresi) per 0,4 s, o al massimo 3 s; (b) gradi proporzionali al margine che manca + 0,15 m (cinematica di asmile/sterzo.py, da 3 a 8 gradi);
  (c) niente nuovo lato finché quello vecchio non è chiuso; (d) dopo una fermata il controllo encoder-giroscopio riparte da capo e non blocca lo sterzo
  fino a fine giro (dubbio 9962). Rigioco su questo giro e su 14/12 18:13: **NON FATTO**. Lo script è pronto
  (`attuatori_giro_1612a.py`, parte "proposta"), ma gli mancano le serie dei margini dal rigioco delle regole
  (`rigioca_giro_1612a.py regole`, ~1,5 h per giro sul Mac), che ho fermato per chiudere.

**Dubbi per te: 4** → http://localhost:8765/casi/session_20261216_102929/dubbi.html · **Video completo con note**:
http://localhost:8765/casi/session_20261216_102929/rivedi.html

---

## Dati
- Sessione `session_20261216_102929` (video 366+367 MB, frames, pts) e registri in `asmile-loggers/asmile-001/giro_20261216_1029_registri/`
  (19 file), con sha256 uguale a quello calcolato sul Pi (SHA256SUMS.txt). Lo scarico automatico non l'aveva presa. Pi solo letto.
- Durante il giro ha girato la v1.2.7 (pacchetto `asmile-v1.2.7_corretta_non_firmata_20261216`): stessi processi dall'ON all'OFF.
  L'on-check delle 10:31:10 ha detto KO per D030, a causa della cache di onnxruntime nell'overlay (falso allarme), e la v1.2.6 è tornata dopo l'OFF.
- In moto 8,2 minuti su 9,7 (10:30:41-10:35:57 e 10:36:02-10:38:57).
- Il maestro ha guardato a occhio ~200 fotogrammi: fogli ogni 3 s più tutti gli episodi. I giudizi sono in `_maestro_giro_1612a/giudizi_maestro.json`
  e nella riga MAESTRO di rivedi.html. Niente SAM 3. La visione di bordo è stata rigiocata (`rigioca_giro_1612a.py bordo`, 35 s);
  il rigioco delle regole è stato interrotto.

## Frenate di Daniele (decelerazione oltre quella del freno di Asmile)
| ora | v | Asmile | cosa c'era |
|---|---|---|---|
| 10:32:05 | 13,5→6 | libero | rallentamento prima della curva (nessun ostacolo) |
| 10:33:12 | 7→2,6 | libero | signora da destra a ~1 m: PERSA |
| 10:33:57 | 10,2→2,7 | B3/SG a pezzi, servo 32 | spigolo del muro: PERSA (non tenuta) |
| 10:35:03 | 5,2→3,4 | allerta A1 | incrocio con la scritta STOP dell'altra direzione e un ciclista che passa: fermata tua |
| 10:35:54 | 5,6→2,6 | rallenta SG/P1 | STOP nostro + signora: STOP PERSO |
| 10:38:13 | 8→2,3 | B4 sterzo (in ombra) | paletto al centro: PERSA |

## Cosa resta da fare
1. Rigioco delle regole (serie dei margini e scarto dello stop) per questo giro e per 14/12 18:13, poi `attuatori_giro_1612a.py`
   per contare i margini tenuti dalla v1.2.7 contro quelli tenuti dalla proposta.
2. Correzione del falso "encoder saltato" (controllo_sterzo: finestra azzerata dopo una fermata), dopo la risposta al dubbio 9962.
3. F10 (traccia giovane) da non applicare agli oggetti vicini nel corridoio; frenata B3 tenuta (D020) sui muri a pezzi.

Script: `confronto_giro_1612a.py tratti|analisi|pagina`, `rivedi_giro_1612a.py`, `dubbi_giro_1612a.py`, `rigioca_giro_1612a.py bordo|regole`
(GIRO=1412c per il 14/12), `attuatori_giro_1612a.py` → `_maestro_giro_1612a/attuatori.json`.
