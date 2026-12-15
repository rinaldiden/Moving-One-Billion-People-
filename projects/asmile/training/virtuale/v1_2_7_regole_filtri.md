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
