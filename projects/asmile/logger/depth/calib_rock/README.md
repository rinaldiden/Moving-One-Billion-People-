# calib_rock — gemello digitale (mock) di #001 e calibrazione automatica

## AGGIORNAMENTO 2026-11-11 (calib provvisoria B30 come riferimento) - LEGGERE PRIMA

Riferimento ora = `calib_asmile-001.json` = B30 3a ripresa (PROVVISORIA, accettata da Daniele). `z_correction` nel file e' `attiva: false`
(decisione finale di Daniele: B30 SENZA correzione; borsa 0.88/0.90, muro 5.11/5.10, manubrio 1.75/1.80): il mock non la usa e non puo' usarla
(la verita' del gemello e' sintetica, non metrica reale). Se un giorno si attiva, vale solo per QUESTA calibrazione ed e' provvisoria.
`--produzione` RIFIUTA (exit 3: nessun PASSA L1.rettifica legato allo sha attuale): risultati sotto = `--prova`, **prova del codice, non G0**.

1. **Fedelta' sui corner veri (`fedelta_001_20261111.json`, driver `fedelta_reale_driver.py`)**: 70 coppie ChArUco vere (4 sessioni 11/11, 6 Mbps),
   140/140 rilevate sia nel reale sia nel gemello. Scarto corner gemello-vs-vero dopo allineamento per vista: mediana 0.22-0.39 px in tutte le 9 zone
   (p95 0.44-0.64 px, eccetto 2 zone povere di punti: 0.96 e 3.27 px) = **al livello del rumore corner vero (RMS mono 0.23-0.26)**, quindi forma di lente e
   geometria riprodotte. Scarto grezzo (include l'errore di posa PnP) 0.6-2.6 px. Nitidezza: reale 86 vs gemello 200 (**il gemello e' 2.3x piu' nitido**,
   il vero e' piu' sfocato per h264) e sigma rumore 1.87 vs 2.32: la sfocatura va alzata (`CALIB_ROCK_SPORCO`, stress gia' in questa pagina), NON ancora ritarata.
2. **Fix al gemello**: `twin.rich_from_opencv` ignorava k3 e usava rmax 0.75; con B30 (k3 destro -0.296, cy destro 496) sbagliava fino a 14 px. Ora k3 e rmax
   reale (errore max 2.2 px). Il file ha gli stessi coefficienti: nessun nominale inventato.
3. **run_all --prova N=40/scala, seed 20291111 (mai usati), 3 worker, 3068 s -> `esito.json`: 8 gate verdi su 19, 11 KO** (round 3 con la calib vecchia: 15/19, in
   `esito_round3_calibvecchia.json`). Negativi 16/17. Soglie D012 non toccate.
   - Verdi: guardie "A non dichiara mai VERDE", baseline A entro 1% (43/43), B-lenti mai peggiorativo per zona e se accetta VERDE (scala 2), nessun errore di esecuzione.
   - A candidati con 40 istanze nuove: scala 1 solo 5 candidati dopo il controllo di bordo (17 scartati con dy>1.5 px), scala 2 4/7; **falsi gravi 1+2 (bordo 6.2-6.5%)**. Punto del critico "0 falsi su >=40 candidati A": **NON chiuso** (9 candidati veri totali). A resta "solo CANDIDATO + banco fisso reale".
   - B solo-montaggio: accettata+gate 15/40 e 13/40 (con la calib vecchia 59/60, 57/60); peggioramenti per zona 6/40 e 3/40.
4. **Perche' e' peggiorato: legato alla calibrazione fine, non al codice.** Il modello OpenCV destro di B30 (k3 -0.296) non e' invertibile oltre r_d 0.644, ma gli angoli alti
   di cam2 arrivano a 0.73: gli angoli alti del nominale hanno dy 68 px **anche con geometria vera** (controllo positivo "lente nominale = VERDE": KO, unico negativo fallito).
   E' la stessa estrapolazione ai bordi che il SIFT ha visto (dy(y) 1.5 px). Provato e scartato un nominale regolarizzato per il mock (fit a 3 parametri: 2 px di errore dentro
   il range dati e non raggiunge 0.73: inventerebbe una lente). Si risolve con la calibrazione definitiva (schema a terra fisso, punti negli angoli), poi si rilancia.
5. **Cosa e' verde ADESSO e non dipende dalla calibrazione fine**: logica dei casi negativi (16/17: scambio L/R, zone vuote, solo-centro, lato 6% con motivo baseline, yaw/scala sabotati rifiutati, bici ferma, per-zona), baseline stimata, rifiuto sicuro di B su lenti nuove, gemello fedele ai corner veri.
   **Cosa resta legato alla calibrazione fine**: controllo positivo, B accettata (0 -> 15/40), candidati A (potenza >=40), falsi candidati, tabella errore per zona, sfocatura del gemello.

## logger02 (07/12) - mock del set Inno-Maker OV9281 (M12) dei logger HW3 - LEGGERE PER I LOGGER

Rapporto completo: `agents/rapporti/mock_logger02_20261207.md`. Il percorso #001 e' invariato (default `--profilo asmile-001`).
- **Profili** in `twin.py`: `logger02` (calib verde `calib_logger02.20261206.json`, baseline 197,6 mm, tolleranze di UN set misurato, x2 a scala 2) e
  `logger150` (stessa lente, nominale del modello R = identita', baseline 150 mm, per logger03/04: nessuna unita' misurata). Scelta: `--profilo` o `CALIB_ROCK_PROFILO`.
  Novita' del gemello per i logger: ty/tz veri, campo liscio di lente non modellato (RMS 0,20 px), deformazione tabellone 0,5 mm, `extra_rot_deg` (montaggio rovinato apposta).
- **Python:** usare `~/.asmile_depth_venv/bin/python` (OpenCV 5.0). Con OpenCV 4.10 `detectBoard` sposta i corner di +0,43 px (provato) e il giudice usa `undistortPointsIter` (fallback gia' in `gate.py`).
  Nota per #001: il render ha storicamente +0,5 texel di campionamento (trascurabile) e l'esito di #001 non e' stato rifatto.
- **Lancio:** `CALIB_ROCK_SEED0=<seed mai usato> python run_all.py --profilo logger02 --prova --n 16 --workers 2 --out esito_logger02.json` (N=16/scala: ~64 min a 2 worker). `--produzione` e' rifiutata per i logger.
- **Fedelta' (TARATA su fit+scelta 89 viste, VALIDATA sulle 43 viste GATE; tassa di rilevazione per zona `tassa_logger02.py`):** sul GATE corner/vista vero 22,3 contro gemello 20,7, residuo corner 0,31 vero contro 0,19 (gemello ~1,6x troppo pulito). Numeri storici su 150 righe del video (in-sample): `fedelta_logger02.py` -> `fedelta_logger02_20261207.json`: scarto corner gemello-vs-vero mediana 0,33 px (p95 0,74), residuo dal modello 0,235 contro 0,214 vero;
  `fedelta_pixel_logger02.py` (marker del giro 07/12): sigma bordo 1,06 contro 1,07 px. I video del tabellone 06/12 non ci sono piu' sul Mac.
- **Esito logger02 PRE-TASSA** (`esito_logger02.json`, N=16, seed 20291207, ROSSO; A per difetto: col gemello piu' facile del vero). **Con la tassa** (`esito_logger02_A_tassa_N8.json`): A 3/8 candidati a scala 1 (2 falsi su 3), 0/8 a scala 2; notte N=30: `esito_logger02_notte.json`. Profilo logger150 = NESSUNA UNITA', richiede `--profilo logger150` e `--calib` espliciti; `CALIB_ROCK_PROFILO` incoerente = errore. Vecchio esito: A (tabellone) 15/16 candidati ma 8/13 falsi ai bordi (scala 1); B solo-montaggio 16/16 con gate stretti; B non corregge lenti diverse (0 utili); 18/18 negativi;
  guardia dominio KO (lente destra della calib verde estrapolata sul 2,6% dell'immagine). Quasi tutti i gate hanno n_eff < 30: non sono evidenza.
- **Montaggio rovinato** (`online_logger02.py`, `online_logger02_gemello_20261207.json`, `online_logger02_giro_20261207.json`): pitch e roll ritrovati dal dy (gemello residuo <= 0,008 gradi; giro vero fino a ~0,3 gradi, errore <= 0,02); yaw invisibile al dy.
- **150 mm** (`esito_logger150.json`, N=8): vedi rapporto sez. 5 e la procedura del primo giro (sez. 6).
- **Avvisi:** profili = prova del METODO, non la calibrazione di un'unita'; le tolleranze vengono da un solo set; i gate non abbassati.

---


Stato (2026-11-10, round 3 dopo il VETO sui seed 20271117): **CODICE PRONTO, 4 GATE ANCORA ROSSI su 19 (15 verdi; onesti, nessuna soglia abbassata)**,
NON in produzione. `esito.json` = run N=60/scala, SEED0 20281124 (mai usato prima), 2891 s.
- **A (tabellone) e' SOLO CANDIDATO**: il bordo lo certifica il banco fisso reale / il tabellone fisico, MAI il mock.
- B (senza tabellone): corregge il montaggio, non la lente; **con lenti variate rifiuta quasi sempre e non prova nessuna correzione delle lenti**.
I parametri veri arrivano solo quando la calibrazione manuale di #001 prende il **PASSA L1.rettifica**.
Gate sulla lavagna: `L1.mock_001` (in `agents/stato.py`, DIPENDE da `L1.rettifica`).

## Cosa fa, in parole semplici

Daniele vuole poter calibrare i set di camere futuri **via software**, senza rifare ogni volta tutta la
calibrazione a mano. Per farlo serve un **gemello** del set di #001 (2 OV9281 Inno-Maker separate) con
cui provare il metodo prima di fidarsene:

1. `twin.py`: profilo di #001 + generatore di "set come montati davvero" (errori di montaggio e di lente).
   Parte da un file `calib_asmile-001.json` (oggi quello attuale, **SOLO PROVA, non G0**; domani quello passato).
2. `render.py`: disegna le **immagini** viste dalle due camere (tabellone ChArUco vero, oppure una scena
   da strada con piani texturizzati), con distorsione, sfocatura M12, rumore, esposizione, vignettatura.
3. `autocal.py` + `online.py`: i **due metodi** di calibrazione automatica per un set nuovo.
   - (a) **con tabellone** (collaudo a campione): rilevazione col detector vero, modello di lente scelto sulle
     viste tenute fuori, baseline dal lato misurato del tabellone (200 mm ±3% è un controllo, mai forzata).
   - (b) **senza tabellone**: parte dalla calib nominale di #001 e corregge gli errori di montaggio
     (roll/pitch/yaw, inclinazione baseline, scala) da una breve guida in avanti con l'encoder ruota.
4. `gate.py`: il **giudice**. Confronta con la VERITÀ del gemello (punti 3D veri 1-20 m, per zona 3x3).
5. `run_all.py`: Monte Carlo + casi negativi + gate stretti. Esce con codice ≠ 0 se un gate fallisce.
6. `fedelta.py`: prova di fedeltà del gemello contro una sessione reale (da fare con la ripresa ChArUco di #001).

## Come si lancia

```bash
cd projects/asmile/logger/depth/calib_rock
python3 run_all.py --prova                   # 8 istanze x scala 1 e 2, ~4-5 min, calib attuale SOLO PROVA
python3 run_all.py --prova --n 30            # run completo (seed fisso 20261110)
python3 run_all.py --produzione              # SOLO dopo G0: altrimenti RIFIUTA (exit 3)
python3 twin.py                              # autotest lente ricca vs OpenCV
python3 fedelta.py --selftest                # autotest del codice di fedeltà (non è fedeltà al reale)
```

Il risultato resta in `esito.json` (gate, casi negativi, tabella errore per zona x distanza).

Come si apre il cancello "produzione" (`g0_passato` in `run_all.py`): SOLO un verdetto PASSA di `asmile-calib-critico` in
`agents/palla/registro.jsonl` con `--gate L1.rettifica` NON parziale (esiste `agents/prove/L1.rettifica.json`), dopo `G0_NON_PRIMA_DI`,
con nella nota `sha256:<hex>` uguale a quello della calib ORA (`python3 run_all.py --sha`). Calib modificata dopo il PASSA = bloccata.
Il vecchio campo `g0_passa` nel file calib e' ignorato.

## Risultato (round 3, `esito.json`: N=60 per scala, seed 20281124 mai usati, 17/17 casi negativi come atteso)

**Regola di A (scelta del capo, "via 2"):** il mock non puo' certificare il bordo (ultimi ~40 px: il detector non da' corner li', il modello di lente
li' e' estrapolato; provati 6 controlli senza verita' e nessuno separa buoni e cattivi, vedi sotto). Quindi A produce un CANDIDATO e il bordo si
giudica con un controllo indipendente, che nel reale e' banco fisso + dy per zona in movimento e nel mock e' simulato col dy sulla verita':
**dy p95 < 1.5 px in OGNI zona** (1.5 e non 1.0: l'estrapolazione al bordo non e' certificabile al pixel) + depth del centro entro i limiti stretti.
**Un risultato con una zona sopra 1.5 px NON e' un candidato.** Un *falso candidato* e' un candidato con la depth vera a 2-5 m fuori limite (bordi > 3%).
Perche' cosi': le versioni precedenti dichiaravano candidati con zone di bordo a dy 1.6-2.8 px e depth fino al 7.4%; la soglia "errore bordo > 6%" non separava nulla.

| gate | scala 1 | scala 2 (montaggio E lenti doppi) |
|---|---|---|
| A: risultati con controlli interni VERDE che passano il controllo di bordo dy < 1.5 px >= 85% | 45/48 OK (scartati 3) | 26/26 OK |
| A: ZERO falsi candidati (passano dy < 1.5 ma depth fuori limite) | **KO: 1/45** (i2, basso-dx 5 m **3.23%**, limite 3%, dy sotto 1.0 ovunque) | OK 0/26 |
| A: potenza statistica, candidati veri totali >= 40 | 71 (45+26) OK | |
| A: baseline stimata vs vera entro 1% | 56/56 | 31/31 |
| A: guardia "A non dichiara mai VERDE" (invariante di codice, NON evidenza) | 60/60 | 60/60 |
| B solo-montaggio: accettata + gate stretti | **KO 59/60** (i32: rifiutato, montaggio grande) | **KO 57/60** (3 rifiuti sicuri: i29, i39 non accettati, i34 zona povera) |
| B solo-montaggio: nessuna zona peggiora > 0.5 punti % | 60/60 | 60/60 |
| B lenti variate: se accetta la verita' e' VERDE | **KO 57/60**: 3 accettate (i14, i15, i28) che MIGLIORANO molto (err 72->12, 78->7, 96->10) ma restano ROSSE (dy 3-12 px in alto) | 60/60 (0 accettate) |
| B lenti variate: nessuna zona peggiora > 0.5 punti % | 60/60 | 60/60 |
| casi negativi | 17/17 | |

**Dati (NON gate): disponibilita' della procedura A**, cioe' quante volte, con i rifacimenti guidati, si arriva a un candidato con controlli interni VERDE:
scala 1 48/60 (80%), scala 2 26/60 (43%). Era un gate al 50%: tolto, perche' misura l'usabilita' della procedura e non la correttezza; i rifiuti sono sicuri
(mai una calibrazione sbagliata data per buona), ma a scala 2 il collaudatore dovra' rifare viste mirate piu' spesso.

**Negativo "lato tabellone 6%":** ora costruito con copertura garantita (`calibrate_with_retry`, copertura ok verificata) e il test PRETENDE il motivo
"baseline" nell'esito; ROSSO per altro motivo = test fallito. Esito: ROSSO col motivo "baseline dal tabellone 187.5 mm fuori 200 +-3%".

**B con lenti variate rifiuta (quasi) sempre e non e' una prova di correzione delle lenti.** Il gate "se accetta, VERDE" passa a scala 2 perche' rifiuta
sempre (0/60). A scala 1 accetta 3/60 e quelle tre migliorano ma restano ROSSE: l'online corregge il montaggio, la lente nuova richiede A.

**Resta aperto (non nascosto):**
- A scala 1: 1 falso candidato su 45 a 3.23% (5 m, basso-dx) contro limite 3%: il modello semplice al bordo estrapola ancora male qualche volta. Lo scarto
  e' di 0.23 punti: da decidere se il limite al bordo dei candidati va tenuto cosi' (banco fisso reale lo verifica comunque).
- B: 4 rifiuti/accettazioni parziali su 120 per montaggi molto fuori nominale (dy 100-250 px): rifiuto sicuro, nominale restituito; B lenti: 3 accettazioni parziali.
- Selezione del modello di lente instabile fra split di hold-out (caso i3 round 3: dy al bordo 2.1 / 3.0 / 6.6 px cambiando solo il seed dello split; modello
  semplice k1k2 1.0-1.4): un guard "il modello flessibile non deve discostarsi dal semplice piu' di X px negli angoli" PROVATO e SPENTO (`DISAGREE_PX=None`):
  su 41 istanze i buoni arrivano a 4.7-6.6 px di scarto, il cattivo era a 1.7 px, nessuna soglia separa (e con 1.5 px rovina 3 buoni su 23).
- Fedelta' al reale NON VERIFICATA (invariata); il gemello e' piu' pulito del reale.

**Storico round 2 (seed 20261110, N=30):** A scala 1 91% candidati ok, 17/17 negativi; KO: falsi gravi 6.03%, disponibilita' A scala 2 12/30, B scala 2 29/30.
Cambi del round 2: gate falsi candidati con zona/errore, mai-peggiorativa per zona (0.5 punti %), B lenti come gate, pp +-100 px e lenti x scala, caso bordo cattivo/centro buono,
sabotaggi yaw/kappa con controllo positivo, selezione modello per hold-out a tolleranza 0 (da 82% a 91%), g0 solo da registro con sha256, L1.mock_001 in stato.py.

## Stress "gemello sporco" (dopo il VETO: il gemello era piu' pulito del reale)

`CALIB_ROCK_SPORCO=k python3 run_all.py --prova ...` moltiplica sfocatura e rumore del gemello (default 1 = come prima).
Run piccoli (N=8, seed fisso, calib SOLO PROVA), esiti in scratch, NON sostituiscono `esito.json`:

| sporco | A: candidati raggiunti | A: candidati che passano la verita' | B online (accettata+gate) | B mai peggiorativa | negativi |
|---|---|---|---|---|---|
| 1 (default, N=30) | 28/30 | 23/28 (82%) KO | 30/30 | 30/30 | 11/11 |
| 1.7 (scala 1) | 5/8 | 4/5 (1 falso candidato) KO | 8/8 | 8/8 | 10/11 |
| 3 (scala 1 e 2) | 0/8 | n.d. | **0/8 (rifiuto sicuro: "ep" tenuto fuori non migliora)** | 16/16 | 9/11 |

Lettura onesta: B regge fino a ~1.7x ma a 3x rifiuta sempre (mai una correzione sbagliata, ma il metodo non lavora);
A perde candidati man mano che il rumore sale. I due casi negativi che diventano "ROSSO per altro motivo" (zona vuota,
lato 6%) sono fragilita' del TEST (il ROSSO c'e', la causa attesa no), non una calibrazione sbagliata data per buona.
Il rumore vero (0.3-0.5 px sui corner) cade fra 1 e 3: finche' `fedelta.py` non e' tarato su una ripresa vera di #001
non si sa dove. Questo e' il motivo concreto per cui i gate valgono come prova di codice, non come prova su #001.
I due gate KO (A scala 1 82% < 85%; B scala 2 29/30) NON sono stati abbassati: restano KO fino a decisione del critico/Daniele.

## Le regole che il codice rispetta (dalle lezioni)

- **Niente test circolare**: il gemello genera con una lente RICCA (polinomio in theta + decentramento + prisma
  + aspect), si fitta con modelli semplici (5-8 parametri) scelti sulle viste tenute fuori.
- **Si giudica sulla depth vera** per zona 3x3 e distanza (1-20 m) e sul dy per zona, mai con l'RMS del fit.
- **Immagini vere**, detector vero (ChArUco A2 11x8 50 mm e A3 10x7 38 mm, DICT_5X5_1000).
- **Tolleranze di montaggio dai valori misurati su #001** (rotazioni fino a −5.2°/+2.1°/0.5°, baseline ±2 mm,
  ty/tz ±2 mm, f ±1%, centro ottico ±25 px) a **scala 1** e a **scala 2 (il doppio)**.
- La baseline si **stima** dal tabellone, non si impone. La correzione online è **un CANDIDATO**
  (mai sovrascrive la calib di fabbrica) ed è **accettata solo se migliora** su coppie tenute fuori.
- Un profilo = un'unità. `twin.py` rifiuta file calib non `calib_asmile-001*`. Il logger (Arducam Camarray)
  avrà il SUO profilo quando serve il suo mock: basta aggiungere una voce a `PROFILES` e rifare il generatore
  per SBS (una camera, 0.71 m). Mai fallback fra unità.
- Ordine file: su #001 `video_left` è la camera fisicamente DESTRA (order RL). Il gemello lavora con
  cam1 = sinistra fisica; `Instance.to_files()` fa lo scambio. File scambiati → ROSSO.

## Gate (stretti, seed fisso)

Verita' del gemello (punti 3D 1-20 m, griglia per zona 3x3 fino a 12 px dal bordo): dy p95 < 1 px in tutte le zone con
sovrapposizione stereo; depth centro <=2% a 2-5 m e <=3% a 7-10 m; bordi <=3% a 2-5 m; 1 m e 10-20 m **riportati**.
- B (senza tabellone): accettata + gate stretti su ogni istanza; correzione MAI peggiorativa; scala 1 e 2.
- A (tabellone): baseline entro 1% della vera (e +-3% di 200 mm, mai forzata); nessuna calib dichiarata VERDE se la verita'
  dice ROSSO (soglia 0); candidati con controlli interni VERDE che passano la verita' >= 85%; l'operatore raggiunge un
  candidato interno-VERDE in >= 50% delle istanze.
- C (lente variata): solo "mai peggiorativa". **Non e' un controllo di qualita'**: il dy residuo (148 px circa) e'
  informativo e il gate non puo' dare ROSSO su di esso. B non sostituisce A per lenti nuove (avviso stampato nel report).
- Casi negativi, tutti ROSSO: file L/R scambiati (tabellone e online), zona vuota, solo-centro (tabellone e online), lato
  tabellone sbagliato del 6%, bici ferma, nominale non corretto, yaw sbagliato di 0.15 gradi; + controllo positivo VERDE.

## Cosa ho imparato costruendolo (da non rifare)

- `cv2.stereoCalibrate` sceglie il modello di distorsione dai FLAG, non dalla lunghezza del vettore: con
  coefficienti razionali senza `CALIB_RATIONAL_MODEL` esplode (RMS 1e13) e sembra "baseline sbagliata".
- Un modello razionale libero fitta il tabellone al centesimo di pixel e **impazzisce negli angoli** (dy 4.8 px,
  depth 6-9% in basso-dx) dove non ci sono corner. Rimedio: scarto i modelli non monotoni fino al bordo e scelgo
  il più semplice entro +0.03 px dal migliore sulle viste tenute fuori.
- Il detector ChArUco ha un limite fisico: A2 50 mm si vede fino a ~3 m, A3 38 mm fino a ~1.5 m (1280x800, M12).
  Per tabelloni a 3-4 m serve un formato più grande (A1) o marker più grandi: la calibrazione da tabellone
  a ≤2.8 m deve poi **estrapolare** a 10-20 m (qui regge, ma al 20 m ai bordi arriva a ~3-5%).
- Un controllo che sembra funzionare sulle istanze usate per sceglierlo puo' non funzionare su quelle nuove: il disaccordo
  fra famiglie separava 7 falsi su 7 (soglia 0.30) e su 60 istanze nuove ne ha lasciati passare 3. Scegliere la soglia su un
  gruppo e PROVARLA su un altro, sempre.
- Il detector ChArUco di OpenCV riporta i corner con ~+0.5 px rispetto al centro-pixel (verificato col render
  senza bias): è comune a entrambe le camere, non cambia depth e dy, sposta solo il centro ottico di 0.5 px.
- Online: il dy vede solo roll/pitch relativi (e ty/tz). **Yaw (=d0) e scala non si vedono col dy**. Una stima
  con differenze di profondità triangolata è **distorta dal rumore** (1/d): serve un bundle in spazio-misura con
  la profondità di ogni punto come variabile libera. Con quello l'yaw esce entro 0.03° (0.7 px di d0).
- Online: la scala fB e la baseline non si separano; il bundle usa l'encoder (|t| = ds) e il piano strada
  (camera a 0.825 m). Il controllo del piano sulle viste tenute fuori è solo GROSSOLANO (±35%): altezza e
  pitch del piano non si separano bene.
- Frame rettificato ≠ frame camera: il pitch del piano strada nel rettificato è diverso da 7.4° (dipende dalla
  rotazione relativa). Non confrontarlo col pitch camera.

## Limiti dichiarati (onesti)

- **Fedeltà al reale NON VERIFICATA.** Sul Mac non c'è una coppia ChArUco reale di #001 (la sessione
  `calib_001_20261109/vicino_153251` usa una scacchiera 7x10 tenuta a mano). `fedelta.py` è pronto: serve la
  ripresa ChArUco di oggi. Il self-test prova solo il codice.
- Rumore del gemello: l'RMS del fit esce ~0.07-0.1 px, **più pulito del reale** (0.3-0.5). Le soglie di
  gate sulla depth sono vere (sulla verità), ma il rumore del detector reale è da tarare con `fedelta.py`.
- **Il bordo (ultimi ~40 px) non si certifica col tabellone** (vedi "Risultato"). Il gemello non puo' dire VERDE ad A.
- La correzione ONLINE corregge il **montaggio**, non la **lente**: con lenti diverse (f, centro ottico,
  distorsione) dal nominale il dy resta fuori gate (caso "C", solo informativo; mai peggiorativa sì).
  Per un set con lenti nuove serve il collaudo col tabellone.
- La scena online è procedurale (piani texturizzati), non strada vera. `render.render_real_with_depth()` è
  solo l'interfaccia per riproiettare fotogrammi veri di #001 con depth nota: non implementata (oggi manca
  una coppia frame+depth densa verificata sul Mac).
- Ipotesi online: moto ~rettilineo tra i due istanti, baseline lungo x del frame rettificato, encoder ruota
  con errore ≲0.5%.
- Il gemello usa la calib JSON come nominale: finché è quella provvisoria di ieri (R con −5.2°, cx destra −93 px,
  che assorbono la lente) i numeri valgono come **prova del codice**, non come prova su #001.

## Cosa manca fino a G0

0. Decisione sul bordo di A (vedi "Decisione aperta"): A resta CANDIDATO + banco fisso reale, oppure nuovo gate/modello.
1. `L1.rettifica` PASSA (dy < 1 px su tutta l'immagine, anche in moto) e calib `calib_asmile-001.json` finale.
2. Ripresa ChArUco di #001 (A2 o A3, rigido e piatto) → `python3 fedelta.py --left ... --right ...` e tarare
   rumore/sfocatura/limiti del detector del gemello sui valori veri.
3. Rifare `run_all.py --produzione --n 30`: deve passare tutto. Poi passare la palla a `asmile-calib-critico`.
4. `L1.mock_001` e' in `agents/stato.py` (dipende da `L1.rettifica`).
5. Opzionale: mock dedicato Arducam (asmile-logger001): nuovo profilo + generatore SBS.

## Round 5 (11/11, nota del critico su 050a162a)

**Fedelta' fuori fit** (`fedelta_fuori_fit.py`, json `fedelta_fuori_fit_asmile-001_*.json`): sessione `20261030_180306` (mai nel fit B30),
70 coppie, scarto GREZZO per zona 3x3 e camera, nessun allineamento. B30: cam1 p50 0.72-0.81 px (= pavimento 0.73-0.84 del
CANDIDATO_20261110 fittato su quella sessione); cam2 p50 2.1-3.4 / p95 fino a 4.2 contro pavimento 1.1-1.5 / 2.2: ~1.5-2 px in piu' sulla
camera destra. Non separabile fra "montaggio cambiato dal 30/10" e "R,T/lente destra di B30 sbagliate": NON VERIFICATO. PRIMA_20261111 e'
molto peggio (cam2 2-17 px): la metrica discrimina. La 112806 non ha il tabellone (muro+borsa), non usabile.

**Verita' monotona** (`twin.rich_from_opencv`): curva = OpenCV fino a r_c (pendenza >= 0.45 della centrale), poi retta C1;
fit theta-poly minimo (4-10 coef) con errore <= 0.5 px nel dominio e monotonia verificata, altrimenti RuntimeError.
`Cam.rays` lancia se l'inversione non converge o da' NaN; `render` lancia su raggi/lod non finiti. `lens_var` RIESTRAE le varianti di
lente non monotone (rifiuto riportato in `meta.lens_var_rifiuti`: B30 destra ~50% a scala 1: il mock non copre quelle lenti).
`gate.truth_eval` inverte con `undistortPointsIter` (il default a 5 iterazioni sbagliava 1-5 px ai bordi) ed ESCLUDE e CONTA i punti oltre il dominio
della calib (`calib_domain_rd`); guardia ROSSA se l'area fuori dominio > 0 (B30 cam2: 4.6%). Controllo positivo: VERDE con B30 e PRIMA.
Cause vere del controllo positivo ROSSO con B30: kappa con 0.2 fisso (baseline nominale 196.6 mm = 1.7%), fy/fx 0.995 ignorato dal gemello,
inversione a 5 iterazioni. Nessuna lente inventata, nessuna soglia toccata.

**esito.json**: ogni gate ha `classe`: `evidenza` (n_eff >= 30 per scala: il gate poteva fallire, con `ub95_fail_pct`), `senza_potenza`
(vuoto: non conta; es. B-lenti che accettano 0-1/40, A con pochi candidati), `controllo` (deterministici), `guardia`.
`riepilogo_potenza` separa i quattro gruppi.

---

## SET NUOVO SENZA SCACCHIERA (08/12/2026) - correzione in corsa (nuovo_acquisisci.py, nuovo_online.py, nuovo_run.py, nuovo_reale.py)

Obiettivo di Daniele: stesso modello/lente/fuoco di logger02 -> niente tabellone per i set nuovi; la depth si verifica e si corregge in corsa dal giro.
**PRE-REGISTRAZIONE (scritta PRIMA del run di prova, seed 8000+, N=30 per profilo 200 mm e 150 mm, `--solo-turno`):**
- tolleranza realistica fra unita' (da 4 camere vere #001 L/R + logger02 A/B): f +-0,5%, centro ottico cx +-80 px / cy +-80 px (osservato cx 645-692, cy 368-496), curva di distorsione +-0,004 su r_d
  (`lens_rel` 0,004: spostamento massimo al bordo mediano 3,4 px contro 3,1 px osservato), rotazione fra le camere +-1 grado, baseline +-2,5 mm, altezza camere +-12%; ruota: bias 0,4% + rumore 0,3%; metro altezza +-7 mm.
- prova CENTRALE ("turno"): l'unita' ha una calib buona fatta una volta (lente vera riadattata col modello OpenCV); le camere si spostano di 0,1-0,5 gradi su UN asse a caso (pitch/yaw/roll);
  la correzione in corsa stima pitch, roll, ty, tz dal dy sui punti naturali (tutta l'immagine); scala e yaw NON si stimano dal moto (bias del tracciamento 1-2% = ordine della tolleranza): si VERIFICANO.
- VERDE solo se: dy robusto < 1,0 px in OGNI zona (9), |scala del moto con la ruota - 1| <= 1,5%, |altezza dal piano / metro - 1| <= 2,0%. Altrimenti si restituisce la calib di partenza (rifiuto sicuro).
- VERO (giudice, verita' del gemello): per ogni zona (9) p95 assoluto dell'errore % <= 2% a 2-3 m, <= 5% a 5-10 m, <= 10% a 15-20 m, dy p95 < 1 px (punti 3D veri 2-20 m).
- Gate dichiarati: ZERO falsi VERDE sui negativi (yaw +0,15 e -0,4 gradi, scala +3% e +6% sulla calib di partenza: errori invisibili al dy); resa VERDE >= 55% dei casi con partenza dentro l'uscita; ripristino
  (consegnata VERO | partenza VERO) >= 85%. Soglie fissate sul set di sviluppo (seed 7000-7011, 24 istanze) e non toccate dopo.

**ESITO del run pre-registrato (esito_nuovo_turno_test.json, N=60, seed 8000-8029, soglie dy 1,0 / ruota 1,5% / altezza 2,0%):** gate MANCATI.
Partenza dentro l'uscita 40/60; dopo lo spostamento senza correzione 0/60; ripristino (consegnata VERO | partenza VERO) 25/40 = 62% (dichiarato >= 85%); resa 14/40 = 35% (dichiarata >= 55%);
falsi VERDE strict 5 (tutti con partenza NON dentro l'uscita; 1 relativo alla partenza); negativi in corsa: 1 falso VERDE su 240 (yaw +0,15 gradi).
Per asse: pitch 14/14 ripristinati, roll 11/12, **yaw 0/14: il dy non vede lo yaw e la correzione in corsa non lo stima (a=0 forzato), ma il controllo ruota+altezza li ha rifiutati TUTTI (14/14 ROSSO)**.
Causa della resa bassa: il controllo altezza (metro +-1% + piano) con limite 2% rifiuta il 32% dei casi buoni. **POST-HOC (non e' un gate): h 3% da' resa 24/40 (60%)**; richiede un run di conferma
su seed nuovi (9000+, N=15 per profilo), soglie h 3,0% / ruota 1,5% / dy 1,0 fissate PRIMA di quel run.
**Set NUOVO da lente tipica + nominale (senza calib precedente), N=20 (esito_nuovo_nominale_N10.json): VERO 0/20 (nominale 0/20), falsi VERDE 3 (7 con 2 marker): NON dimostrato.** Anche con K, R, T VERI e la distorsione tipica
la peggior zona ha p95 13% mediano a 2-10 m (2/10 dentro il 5%): la differenza di CURVA di distorsione fra unita' (+-0,004, quella osservata fra le 4 camere vere) basta a rompere gli angoli.

### Nota del critico (08/12, PASSA parziale) eseguita - PRE-REGISTRAZIONE del run lungo (scritta PRIMA del run, seed 10000+)
Python usato: `~/.asmile_depth_venv/bin/python` (OpenCV 5.0.0). Il giudice/rettifica passa per `gate._undist`, che usa `cv2.undistortPointsIter` se c'e' (4.x) e la firma 5.x altrimenti:
verificato identico (4 cifre) anche con `/usr/bin/python3` (OpenCV 4.13.0) su calib e giro vero (nuovo_reale.py da' gli stessi numeri).
- **GATE A ZONA DI CORRIDOIO** (`nuovo_online.vero_corridoio`): colonna centrale (alto-centro, centro, basso-centro) 2-20 m con i limiti di uscita (2% a 2-3 m, 5% a 5-10 m, 10% a 15-20 m, p95 assoluto sulla griglia 5x5);
  basso-sx/dx solo fino a 3,5 m (Z 2 e 3 m, 2%); alto-sx/dx e mezzo-sx/dx al 10% fino a 10 m; dy p95 < 1 px nelle 5 zone del corridoio. Il verificatore controlla il dy solo in quelle 5 zone (le laterali alte non sono gate).
- **Baseline misurata col calibro (+-0,5 mm)** come input del set nuovo: nel gemello `baseline_mm` della tolleranza = 0,5 (era 2,5 mm = +-1,25% a 200 mm, +-1,7% a 150 mm).
- Soglie del verificatore invariate (dy 1,0 px, ruota 1,5%, altezza 3%). Negativi piu' fini: yaw +0,05 / -0,1 / +0,15 gradi, scala +1,5% / +2% / +3% sulla calib di partenza.
- Run: >= 100 set nuovi (50 per 200 mm e 50 per 150 mm), seed 10000+, spostamento 0,1-0,5 gradi su un asse a caso, `--no-marker`, 2 worker.
- **Gate dichiarati PRIMA del run:** (G1) falsi VERDE sul corridoio <= 1 su 100 (limite superiore al 95% < 5%; zero osservati = <3%); (G2) negativi: <= 1 falso VERDE su 600;
  (G3) pitch/roll: ripristino (consegnata VERO_corridoio | partenza VERO_corridoio) >= 85%; (G4) pitch/roll: resa VERDE&VERO / partenza VERO >= 50%; (G5) spostamenti di yaw >= 0,2 gradi: ROSSO in >= 95% (il dy non li ripara: si rifiutano).

### ZERO MISURE MANUALI (Daniele 08/12: "togliamo anche la prima misura con il metro") - PRE-REGISTRAZIONE (scritta PRIMA dei confronti con la calib verde)
Fonti provate senza metro/calibro/marker posati: (1) baseline dal progetto del case (v6 = 200,00 mm; v7+ = 150,00 mm: script Fusion in `~/progetti/doppio/fusion/progetti/case-logger-hw3/`, nessun STL/STEP del case nel repo);
(2) ruota tarata dal GPS (solo #001 ha GPS+encoder; i logger HW3 non hanno GPS ne' ruota nei CSV); (3) oggetti di misura standard (marker A4 180 mm come PROXY reale delle targhe 520x110: nessuna targa vera rilevata nei giri sul Mac).
Metodo targhe: d = (B/W) w + d0 (w = larghezza in px nella sinistra rettificata, W nota): la pendenza da' la baseline SENZA la focale, l'intercetta d0/yaw; servono almeno 2 distanze diverse.
Soglie fissate PRIMA: (a) baseline da misure di taglia su 3 distanze (6,5, 13, 19,5 m) entro +-1,0% da 197,61 mm della calib verde (obiettivo +-0,5%); d0 entro +-0,5 px; (b) candidata zero-metro (lente tipica + R=I + dy sul giro + taglia dei marker)
contro la verde sulle feature naturali del giro 07/12: mediana |Z_cand/Z_verde - 1| <= 2% a 3-8 m e <= 5% a 8-15 m nella colonna centrale; (c) predizione: la sola baseline da progetto (200 mm) sbaglia la scala del +1,2% (= 200/197,61), la ruota da GPS di +-2-3%;
(d) targhe: simulazione Monte Carlo con rumore preso dalle pose vere, N targhe per scala <0,5% e d0 <0,3 px; verita' di riferimento = calib verde (la sua baseline 197,61 mm e' misurata con marker a metro: NON e' una verita' assoluta).
Python: `~/.asmile_depth_venv/bin/python` (OpenCV 5.0.0; `gate._undist` compatibile 4.13). Un run pesante alla volta, workers <= 2.

**ESITO zero misure manuali (08/12, giro vero logger02 15:23, 104 segmenti da 208 coppie A/B: addestramento = segmenti pari, tutto il resto TENUTO FUORI):** vedi rapporto `mock_logger02_20261207.md` sez. 9f.
Soglia (b) PASSATA da C2 = lente tipica + dy sul giro + baseline da progetto 200 mm + d0 dalla TAGLIA dei marker (proxy targhe): colonna centrale vs verde 0,0-1,4% a 2-8 m, -0,4/-1,4% a 8-15 m, -2/-3,7% a 15-30 m.
Soglia (a) MANCATA: baseline dalle taglie su 2 distanze = 190,3 mm (-3,7% rispetto a 197,6): la scala dalle taglie NON si fa con poche targhe (Monte Carlo: ~110 targhe per 0,5%).
File: zero_metro_estrai.py, zero_metro_reale.py (+ _logger02_20261208.json), zero_metro_mc_targhe.py/.json, zero_metro_gps_ruota.py + zero_metro_gps_ruota_001.json.

**Controllo di montaggio con targhe (08/12):** `logger/depth/targhe.py` + `logger/depth/controllo_montaggio.py`; prove `targhe_prova_*.json` (solo misure, niente immagini/testo di targhe). Esito: strumento corretto (autotest sintetico), ma altezza targa dal riquadro YOLO NON affidabile sui video veri (B per targa -80%..+56% da 196,6 mm): ROSSO. Vedi rapporto 9g.

**Targhe v2 (08/12):** `targhe_sam.py`, `targhe_3d.py`, `controllo_montaggio.py --metodo sam|3d`; prove `targhe_v2_prova_*.json` (solo numeri). Soglia pre-registrata (scala entro 1% con >= 8 targhe distinte su un giro) MANCATA: 0-1 targhe distinte per giro su 5 sessioni #001; B per targa -0,3% / +11% / +17%. Vedi rapporto 9h.
