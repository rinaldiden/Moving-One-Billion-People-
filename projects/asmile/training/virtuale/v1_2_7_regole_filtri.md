# Aggiornamento 15/12 sera (dopo le tue decisioni e il video delle 18:13)

**Sterzate:** come hai chiesto, nella v1.2.7 **tutte le sterzate delle regole sono attive**, CC compresa. Restano dentro i limiti di sterzo.py: 8 gradi e 35 A. L'ombra larga fino a 40 gradi resta ombra (D029).

**Una correzione dopo il rigioco delle 18:13:** con il solo moto nel mondo, le persone delle 18:19:06 non facevano più emergenza.
Per una **persona entro 2 m** vale di nuovo anche il moto in camera della traccia giovane, come stamattina. Le bici ferme (9952) restano fuori.

**Giro 18:13 rigiocato** (video arrivato alle 14:49), v1.2.6 → v1.2.7 com'è nel deploy:
- episodi di frenata 58 → 76;
- emergenze 3 → **10**; 7 senza una tua frenata vicina (prima 1);
- secondi di freno in moto 60,2 → 37,2;
- tue frenate coperte 6/9 → 7/9.

| ora | cosa volevi | v1.2.6 | v1.2.7 (deploy) |
|---|---|---|---|
| 18:14:57 | muro dritto: frenare | frena dolce (P3) | **non frena** (allerta S8): resta da sistemare |
| 18:18:00 | sterzo a sx tenuto troppo | rallenta, sterzo dx | rallenta, sterzo dx/sx |
| 18:18:07 | al massimo rallentare | emergenza (E1) | **emergenza (E4)**: resta da sistemare |
| 18:19:06 | persone vicine: emergenza | niente | **emergenza E4** |
| 18:19:16 | muro in curva: tenerlo d'occhio | frena dolce (V1) | frena dolce (V1), uguale |
| 18:19:57 | sterzo su strada dritta: niente | niente | niente |
| 18:21:06 | auto che entra: emergenza | niente | rallenta (V1), **non emergenza** |
| 18:21:34 | fermato senza motivo | allerta | sterzo dx (CC), non frena |
| 18:21:50 | signora: frenare prima | emergenza +1,0 s | **emergenza 2,6 s prima** |
| 18:22:19 | muro e grata: frenare | frena dolce | frena dolce (SG) |
| 18:22:33 | cestino: frena? | emergenza | emergenza, uguale |
| 18:22:49 | dritti contro il muro | frena dolce | frena dolce (B3), più tardi (-1,3 s invece di -3,9 s) |
| 18:25:25 | auto parcheggiate: non fermare | frena dolce | **emergenza E4**: peggio, resta da sistemare |
| 18:25:34 | niente C6 | sterzo S8 | sterzo S8, niente C6 |
| 18:25:51 | paletti un po' prima | frena dolce -0,9 s | uguale |

**Direzione delle sterzate CC sui fotogrammi.** Ho guardato io i fotogrammi delle clip, con la linea verde = dove sei andato davvero.
- 11/12, 10 casi: **7 giuste, 2 sbagliate** (14:46:07 e 14:46:27, tutte e due "sx" mentre tu andavi a dx), 1 non giudicabile.
- 18:13, 10 casi: **2 giuste, 3 sbagliate** (18:17:43, 18:21:33, 18:25:05), 5 non giudicabili (buio, linea verde fuori o curva stretta).
- In tutto: **9 giuste, 5 sbagliate, 6 non giudicabili.**
- La linea verde dice dove sei andato tu, non per forza il corridoio giusto.
- **La prova su strada dirà il resto:** le sterzate CC si possono rimettere in ombra con una riga, se vanno storte.

**Non provato:**
- niente sul Pi;
- le 7 emergenze senza conferma delle 18:13;
- le note 18:14:57, 18:18:07 e 18:25:25.

---

# Asmile v1.2.7 — regole e filtri dopo le tue risposte 9950-9954 (D031, 15/12 pomeriggio)

## Per Daniele, in breve
Ho fatto le 4 cose che hai deciso (o che ha deciso il capo dopo «smetti di chiedere e fai»). Tutto nella cartella privata, non su git.

| cosa | cosa fa adesso Asmile | provato su |
|---|---|---|
| **9952 bici FERMA (14/12 14:35:06)** | E4 guarda il moto VERO dell'oggetto nel mondo (tolti la velocità della ruota e la rotazione del giroscopio, con lo sterzo come controllo), su almeno 3 misure, con una pendenza robusta; deve entrare anche il bordo verso di noi; una traccia che "salta" da una bici parcheggiata all'altra non conta. Ferma = non converge mai | 14:35:06: **niente emergenza** (prima 2) |
| **9951 persone che entrano (11/12 14:48:48)** | resta emergenza entro 2 m | 14:48:48: **E4 resta** (1 volta su 2 di prima) |
| **9953 bici all'arrivo a casa (11/12 14:57:59)** | E4 frena **proporzionale 0,8-1,5 m/s²** quando il tempo c'è; emergenza solo se la frenata normale non basta più o entro 2 m | 14:57:59: **niente emergenza**, frenata dolce (SG) |
| **9950 curva con muri e auto accanto (11/12 14:46:27)** | regola nuova **CC**: se la bici ci passa, niente frenata per chi è accanto; lo sterzo chiede di stare al centro del passaggio (al massimo 0,5 m; gli 8 gradi li tiene sterzo.py) | 14:46:27: nessuna frenata, sterzo **a sinistra** (via dal lato destro, a 0,2-0,3 m) |
| **pre-carica (a)** | contatto delle pastiglie imparato dai giri: **24 gradi** → il freno aspetta a **21 gradi** invece di 15 (mai oltre 50) | 5 giri, 44 frenate; prova a tavolino |
| **pre-carica (b)** | pre-carica anche con un ostacolo nel corridoio entro spazio di frenata + 1 m, senza frenare | rigiochi: frenate che partono con la pre-carica 142/157 (prima 128/164) |

La rampa del servo non l'ho toccata (c = NO, la tua regola).

**Rigioco della catena di bordo, v1.2.6 → v1.2.7 di stamattina → v1.2.7 con D031** (fra parentesi: senza una tua frenata entro 2,5 s):

| giro | episodi di frenata | emergenze | secondi di freno in moto | tue frenate coperte | moto con pre-carica |
|---|---|---|---|---|---|
| 11/12 | 134 → 164 → 157 | 6 (3) → 17 (9) → **6 (4)** | 120,4 → 79,0 → 74,4 | 35/45 → 35/45 → 35/45 | 43% → 43% → 53% |
| 14/12 14:26 | 16 → 21 → 19 | 3 (2) → 3 (2) → **1 (0)** | 14,2 → 8,4 → 7,8 | 3/4 → 3/4 → 3/4 | 31% → 35% → 42% |
| 14/12 16:38 | 28 → 39 → 40 | 1 (0) → 3 (2) → **2 (1)** | 33,2 → 21,0 → 19,6 | 4/7 → 3/7 → 3/7 | 46% → 46% → 53% |
| 14/12 18:13 | video destro ancora non completo sul Mac (512 MB scaricati, scarico fermo): **rigioco non fatto** | | | | |

Per tratto con D031 (curva / vicolo / rettilineo): 11/12 25/66/66, 14:26 8/2/9, 16:38 10/10/20 (stamattina 26/65/73, 9/2/10, 11/10/18).
Emergenze senza una tua frenata che restano: 11/12 14:32:03 (E1, persona a 0,6 m), 14:35:29 (E4, veicolo al centro a 1,8 m che si muove),
14:48:48 (E4, le persone del 9951: tu hai detto giusta), 14:56:50 (E4, veicolo che entra a 1,5 m); 16:38 16:42:10 (E4, persona a 3,3 m).

**Cosa NON è provato**
- Niente sul Pi (spento); niente prova su strada.
- Il giro delle 18:13: il video destro non è arrivato intero, quindi né rigioco né tabella nota per nota.
- La frenata proporzionale E4P non è mai scattata nei 3 giri (solo nelle prove a tavolino): nei giri chi converge era già entro 2 m o non convergeva.
- La regola CC (sterzo in curva) chiede sterzo spesso (11/12: 107 decisioni): la direzione giusta del 14:46:27 non l'ho confrontata col video.
- Il contatto a 24 gradi viene soprattutto dal giro delle 18:13 (gli altri dicono 32-34): scelto il più basso apposta, la pre-carica a 21 non frena in nessun giro (+0,06 m/s² al massimo). Scade il 21/12: va rifatto dopo ogni giro (`prove/contatto_dai_giri.py --scrivi`).
- La catena intera "vera" (Asmile del Pi + limiter in processo a parte, `catena_mac_v127.py`) non l'ho rifatta: c'è la prova a tavolino regole → richiesta → limiter → servo finto con la bici simulata.
- Una bici che entra veloce (traccia oltre 1,8 m/s fra due misure) non fa più E4: restano C6, E1 e SG.

## Dettagli D031 (per chi lavora sul codice)
- **Tracce** (`tracce_asmile.py`): posa della bici nel mondo (ruota + giroscopio; disaccordo con lo sterzo v·k = più incertezza di lato); per ogni traccia moto nel mondo di centro e bordi (pendenza Theil-Sen su 1,5 s, incertezza dai minimi quadrati, mai sotto l'errore della stereo), `vm_n`, `vm_salto` (passo più veloce fra due misure).
- **E4** (`regole_asmile.py`, `ASMILE_REGOLE=v127a` = la v1.2.7 di stamattina): servono ≥ 3 misure (veicolo 4), passo ≤ 1,8 m/s (veicolo 12), moto proprio ≥ 0,3 m/s tolta 1 sigma; di lato vale la più lenta fra centro e bordo verso di noi. Il raggio di E4 arriva allo spazio della frenata normale (0,9 s + v²/1,6 + 1 m); oltre 2 m, se bastano ≤ 1,5 m/s² per fermarsi 1 m prima → **E4P** frena_dolce 0,8-1,5, se no emergenza.
- **C6 e P4**: moto vero nel mondo, 2 sigma.
- **CC**: oggetti fermi accanto all'arco a curvatura costante (0,8-4,5 m). Bici che ci passa → una frena_dolce per loro diventa "rallenta", niente frenata D020 nel tempo, la tenuta si molla, lo sterzo CC non lo toglie la D025.
- **PC**: `dec["precarica"]`, e `guida.richiesta_v1` la manda al limiter.
- **Limiter** (`speed_limiter_v3/controllo.py`): legge `config/contatto_freno_001.json` (limiti 18-32, mai oltre 50, scadenza 7 giorni, reset per cambio pastiglie); vince la stima del Pi se è più recente e confermata. `hw.py` non l'ho toccato (lo sta cambiando un altro agente per D030).
- Ritardo comando → decelerazione misurata: 0,25 s (prima, senza dati: 0,6 nel config).
- Prove: `test_regole_v127.py` 31/31 (18 di prima + 13 D031); `prove/test_contatto_precarica.py` 5/5 (catena a tavolino: servo già a 21 gradi quando arriva la frenata invece di 15, morso dopo 0,40 s invece di 0,52); test di avoid_collision 21/21; test_velocita_asmile 19/19.
- Confronto: `prove/confronta_d031.py` (risultati in `prove/risultati_v127_pausa_ritardi/confronto_d031.json`), rigiochi `asmile-loggers/_maestro_v1_2_7/rigioco_<giro>_{v127a,v127d031}.json`.

---

# Asmile v1.2.7 — regole e filtri dopo le tue note del giro 14/12 18:13 (D028, cause 1-2-3)

## Per Daniele, nota per nota: cosa farebbe adesso la v1.2.7

**Attenzione, prima di tutto.** Il video delle 18:13 non è più sul Mac: è stato tolto alle 07:10 dopo il caricamento su TeraBox. Da TeraBox
ne ho riscaricato il 38% (408 MB su 1058). Dalle 09:20 TeraBox non risponde più, neanche la pagina web.
Quindi per le 18:13 il rigioco vero della catena di bordo **non c'è ancora**. Le righe qui sotto vengono da tre fonti:
- il registro di bordo del giro (oggetti tenuti e scartati, perché, regole);
- le 18 prove a tavolino che rifanno le tue note con numeri finti (`test_regole_v127.py`, 18 su 18 passate);
- il rigioco vero sugli altri tre giri (11/12, 14/12 14:26, 14/12 16:38), più sotto.

Uno script riprova da solo a scaricare il video. Appena arriva, fa il rigioco v1.2.6 contro v1.2.7 delle 18:13 e la tabella nota per nota.
I comandi sono nel §5.

| nota | cosa volevi | v1.2.6 (bordo) | v1.2.7 (atteso) | perché |
|---|---|---|---|---|
| 18:14:57 muro | frenare | "muro non ancora contro (S2)", pezzi del muro scartati da F10/F4 | **frena subito (O3)** col muro a ≤ 2 m davanti | entro 2 m nel corridoio F3/F4/F7/F8 non scartano e a F10 bastano 2 misure. O3: muro/ostacolo fermo dritto nella sagoma entro 2 m, senza aspettare 1 s |
| 18:18:00 sterzo a sx | non tenerlo | B3 + B1 | regole uguali | la durata dello sterzo la decide l'agente sterzo (D029). Le regole sterzo non le ho toccate |
| 18:18:07 fermato | al massimo rallentare | B3 "frena fino a fermi", tenuta 1,3 s con la causa sparita | **rallenta**; frena solo se il percorso curvo porta contro il muro, o se il muro resta nel corridoio curvo e si avvicina (D020) | B3 guarda l'arco della curva. La tenuta si molla appena la causa sparisce |
| 18:19:06 persone vicine | emergenza | tutte scartate (F3/F4/F8/F10) | **emergenza E4** appena entrano nella sagoma, da 1,4 km/h in su | F8 non scarta più chi è tagliato in alto o vicino. E4 = chi converge vicino |
| 18:19:16 muro in curva | tenerlo d'occhio | V1 "varco 0,81 m", frenata tenuta con la causa sparita | **rallenta (V1 in curva)**, niente tenuta | il "varco" in curva è il muro della curva: lo giudica B3 nel tempo |
| 18:19:57 sterzo dx | niente | S8 | regole uguali | sterzo: lavoro di un altro agente |
| 18:21:06 auto che entra | emergenza coi tempi | auto scartata F3 | E4 se si muove davvero (3 misure, ≥ 0,4 m/s di lato) entro l'arresto vero; tu eri già fermo | arresto vero = 0,9 s di reazione misurata + v²/2×1,3 + 0,5 m |
| 18:21:34 fermato | niente | O1 "muro 4,0 m al centro", tenuta 1,5 s con la causa sparita | **rallenta / niente** (AC o B3), nessuna tenuta | in curva tenuta un ostacolo fuori dal percorso a curvatura costante è "accanto" |
| 18:21:50 signora | frenare prima | SG a 2,4 m, poi Asmile muto 1,2 s (sensor_hub) | entro 2 m tenuta da subito, E4 quando entra | **resta in parte**: a 3-4 m F10/F8 valgono ancora. Il buco di 1,2 s è del sensor_hub, non delle regole |
| 18:22:19 grata | frenare | frenava già (B3 → V1 → SG) | come prima o un attimo prima (O3 ≤ 2 m) | la retromarcia letta come marcia avanti non è nelle regole |
| 18:22:33 cestino | Asmile frena? | sì, E1 | uguale | — |
| 18:22:49 dritti contro il muro | frenare | B3 "in curva" fino a 3,9 m | **muro dritto: O1/E1** appena il manubrio si raddrizza | "sto raddrizzando" = curvatura sotto il 60% del massimo dell'ultimo secondo |
| 18:25:25 auto parcheggiate | non fermare | V1 + SG + E1 fino a 0,8 km/h | **rallenta**, niente stop | V1 in curva rallenta. Le auto fuori dal percorso curvo sono "accanto" (AC). Niente tenuta |
| 18:25:34 C6 | niente | C6 frena fino a 44° | **niente C6 frena** | deve spostarsi tutto l'auto, non solo il bordo che vedi. Un'auto senza moto confermato è al massimo "da tenere d'occhio" |
| 18:25:51 paletti | un po' prima | O2 dopo l'attesa di F10 a 7 m | **uguale** | oltre 2 m F10 c'è ancora. "Un po' prima" non l'ho risolto |
| 9901 persona lontana al centro | rallentare e passare a lato | non vista | P1: **rallenta** a 8-12 m sopra 10 km/h | serve che la segmentazione la veda di notte |

## 1. Cosa è cambiato (solo regole, filtri, oggetti; nella proposta privata `pi/autonomous/proposte/asmile_v1_2_7/`)
- `ASMILE_REGOLE=v126` rifà esattamente la v1.2.6. Sul giro 16:38 ho controllato 1113 decisioni su 1113 identiche al pacchetto v1.2.6 vero.
- **Filtri, causa 3:** entro 2 m, nel corridoio o a ≤ 0,30 m dal bordo:
  - F3, F4, F7 e F8 non scartano;
  - F10 si accontenta di 2 misure;
  - un "animale" attaccato al muro vicino diventa muro;
  - F8 non vale per una persona tagliata in alto (campo nuovo `tocca_cima` negli oggetti).
- **E4, emergenza per chi converge (D028.1):**
  - per persona, bici o veicolo che converge, entro max(2 m, arresto vero + 0,5 m);
  - arresto vero = v×0,9 s + v²/(2×1,3) + 0,5 m;
  - da 1,4 km/h in su;
  - serve una storia credibile: l'oggetto arriva da più lontano o da un lato;
  - un veicolo ha sempre bisogno della conferma d'emergenza e del moto misurato;
  - al centro conta solo entro 2 m (oltre decide E1 come sempre).
- **O3, muro dritto (D028.2):**
  - ostacolo fermo al centro della sagoma entro 2 m;
  - non sto curvando, oppure sto raddrizzando;
  - frenata dolce subito; l'emergenza resta a E1 ed E3.
- **Curve (D020/D028.3):**
  - B3 frena "fino a fermi" solo se il percorso a curvatura costante porta contro l'ostacolo, altrimenti rallenta e decide il giudizio nel tempo;
  - V1 in curva rallenta;
  - in curva ogni ostacolo fermo si giudica nel tempo;
  - **AC:** in curva tenuta da 0,5 s, un ostacolo fuori dall'arco è "accanto", al massimo rallenta.
- **Tenuta (D028.4):** la frenata resta solo finché la causa è nel corridoio. Prima c'era un minimo di 1,5 s più 0,5 s di rilascio.
- **C6 (D028.4):** deve spostarsi il centro dell'oggetto (tolti 2 sigma). Un veicolo senza moto confermato è solo "allerta".
- **P1 (D028.6):** persona al centro a ≤ 12 m sopra 10 km/h → rallenta.
- Nella catena (`asmile_nuovo.py`) ho aggiunto `k_max_1s`, `k_stabile` e i bordi rispetto all'arco (`xa0/xa1`). Non ho toccato `sterzo_asmile.py`, `sensor_hub.py`, `velocita.py` e `__main__.py`.

## 2. Prova: rigioco della catena di bordo (visione di bordo rifatta sui video, sensori del giro) v1.2.6 → v1.2.7
"Frenate tue coperte" = Asmile chiede almeno una frenata dolce nei 2,5 s prima che freni tu.

| giro | tue frenate | coperte v1.2.6 → v1.2.7 | episodi di frenata in moto | tolti / nuovi | emergenze (nuove / tolte) | secondi di freno in moto | righe "tenuta, causa sparita" |
|---|---|---|---|---|---|---|---|
| 11/12 | 45 | 35 → 35 | 134 → 164 | 16 / 13 | 6 → 17 (13 / 2) | 120,4 → 79,0 | 236 → 0 |
| 14/12 14:26 | 4 | 3 → 3 | 16 → 21 | 1* / 4 | 3 → 3 (2 / 2*) | 14,2 → 8,4 | 37 → 0 |
| 14/12 16:38 | 7 | 4** → 3 | 28 → 39 | 0 / 2 | 1 → 3 (2 / 0) | 33,2 → 21,0 | 79 → 0 |
| 14/12 18:13 | — | rigioco in attesa del video | | | | | |

\* episodi solo spezzati diversamente (stessa frenata).
\*\* a 16:39:58 la v1.2.6 "copriva" solo con un resto di tenuta di 2,5 s prima, con la causa già sparita. **Nessuna delle due frenava davvero lì.**

Gli episodi aumentano perché, senza la tenuta finta, una frenata lunga diventa più frenate corte, ognuna con la sua causa.

**Per tratto** (episodi v1.2.6 → v1.2.7):
- 11/12: curva 26 → 26, vicolo 43 → 65, rettilineo 65 → 73;
- 14:26: curva 6 → 9, vicolo 1 → 2, rettilineo 9 → 10;
- 16:38: curva 8 → 11, vicolo 4 → 10, rettilineo 16 → 18.

**Frenate tolte** (11/12: V1 3, B3 6, O1 5, SG 1, C6 1). Sono tutte varchi o muri in curva lasciati dalla curva, o tenute senza causa.
Confrontate con le tue risposte del 11/12: 9038 «non c'era motivo», 9042 «niente da fare», 14:58 «arrivato a casa».
**Nessuna coincide con una tua frenata, tranne una che si indebolisce:** 11/12 14:46:27, dove la v1.2.7 rallenta invece di frenare (dubbio 9950).
**Una arriva più tardi:** 14:26 14:33:16, muro in curva. La v1.2.7 frena 0,3 s prima di te invece di 1,2 s, per il giudizio nel tempo di D020 (dubbio 9954).

**Frenate nuove:**
- 11/12: E4 4, V1 3, B3 2, SG 2, O1 1, O3 1;
- 14:26: B3 nel tempo 1, O3 fioriera a 2 m subito dopo la tua frenata 1, E4 bici 2;
- 16:38: B3 nel tempo per un muro a 1,2 m, O1 per un muro a 1,9 m subito dopo la tua frenata.

**Emergenze nuove E4 che coincidono con una tua frenata o risposta:**
- 11/12 14:42:44, auto che viene contro (9009/9043);
- 11/12 14:46:11, veicolo, tu a 3,2 m/s²;
- 11/12 14:50:15, fermata con la tua frenata;
- 11/12 14:56:50, auto che occlude (9062);
- 16:38 (t 10256), persona a 2,6 → 1,0 m a 7 km/h, poi fermata;
- 16:38 (t 10335), persona che ci viene contro.

**Emergenze nuove senza conferma, da decidere con te:**
- 11/12: 14:35:29, 14:40:41, 14:40:57, 14:43:26, 14:48:48, 14:49:43, 14:57:58;
- 14/12: 14:35:06.

Le più chiare sono nei dubbi 9951-9953. Se le dici "troppo", alzo le soglie di E4 (moto di lato, conferme).

## 3. Dubbi (5, numeri 9950-9954)
http://localhost:8765/casi/session_20261214_181315/dubbi_v127.html. Le clip sono quelle già fatte dal maestro per 11/12 e 14:26. Le risposte si salvano nel registro della sessione 18:13.

## 4. Cosa resta fuori (altri comparti)
- il sensor_hub fermo ogni 31 s (18:21:50);
- le persone di notte oltre 7 m (18:18:17, 18:20:44): è la segmentazione;
- la retromarcia letta come marcia avanti (velocita.py);
- la rampa del servo;
- lo sterzo (18:18:00, 18:19:57, D029);
- "paletti un po' prima" (F10 oltre 2 m).

## 5. File e comandi
- regole e catena (privati, non committati):
  - `pi/autonomous/proposte/asmile_v1_2_7/training/virtuale/regole_asmile.py`
  - `pi/autonomous/proposte/asmile_v1_2_7/training/virtuale/asmile_nuovo.py`
  - prove a tavolino: `pi/autonomous/proposte/asmile_v1_2_7/training/virtuale/test_regole_v127.py` (18/18)
- rigioco e confronto: `training/virtuale/rigioca_v1_2_7.py`, `confronta_v1_2_7.py`, `note_1813_v1_2_7.py`, `dubbi_v1_2_7.py`. Risultati in `asmile-loggers/_maestro_v1_2_7/`.
- 18:13 quando il video torna:
  1. `terabox`: rimette `asmile-001/session_20261214_181315_{left,right}.h264` (pacco p01);
  2. link `video_{left,right}.h264` nella cartella della sessione;
  3. `rigioca_giro_1412c.py bordo`;
  4. `ASMILE_REGOLE=v126 rigioca_v1_2_7.py g1412c --albero pi/autonomous/proposte/asmile_v1_2_7 --tag v126`, poi lo stesso con `--tag v127`;
  5. `confronta_v1_2_7.py g1412c --elenco` e `note_1813_v1_2_7.py`.
