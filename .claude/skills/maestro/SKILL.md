---
name: maestro
description: "Il MAESTRO di Asmile, sul Mac: tutto quello che serve per VEDERE e CAPIRE la guida di Daniele, cioè segmentazione (SAM 3, classi di Daniele), distanza stereo, oggetti e tempo al contatto, modello che descrive le immagini, perché di frenate e sterzate, pipeline freno e pipeline traiettoria, casi dubbi a Daniele e registro delle sue decisioni, allenamento del maestro e poi dell'allievo per il Pi. Usa quando Daniele dice \"maestro\", /maestro, \"casi dubbi\", \"segmentazione\", \"allena il maestro\", o quando /capo passa un lavoro di percezione."
---

# Runbook — /maestro

Il maestro gira **solo sul Mac** e non tocca mai i Pi, i logger, il freno o lo sterzo. Il passaggio a bordo
(ombra, freno o sterzo comandati dalla visione, modello piccolo sul Pi) lo decide e lo fa **/capo**
(`asmile-capo`), con sicurezza, deploy e il "vai" di Daniele.
Segmentazione, distanza, perché, traiettoria, casi dubbi e allenamento sono pane del maestro. /capo decide
quando lanciarli e cosa viene prima.

## 0. Prima di qualsiasi lavoro: cosa ha già deciso Daniele
1. `projects/asmile/training/perception_pipeline/casi_dubbi/decisioni_daniele.jsonl`: registro unico. Si
   aggiunge soltanto, l'ultima riga per caso vince. Ogni riga ha `uso`:
   - `maestro_perche+freno_come`: la decisione vale per il maestro e per il freno;
   - `solo_freno_come`: per esempio le **frenate di prova**, fatte apposta senza motivo per avere frenate in più.
     **Mai al maestro**: servono solo a imparare come frena (decelerazione, dosaggio).
   **Decisioni del MAESTRO** (mai mischiate con quelle di Daniele): `casi_dubbi/decisioni_maestro.jsonl`, stesso principio
   (si aggiunge soltanto, l'ultima riga per caso vince), campi `chi: "maestro (D065)"`, `decisione` (non_frenare /
   rallentare_non_emergenza / frenare / frenare_ok), `motivo` normalizzato, `prove`, `fiducia`, `uso`
   (`maestro_perche+freno_negativo` = NEGATIVO del freno). Il caso in coda passa a `status: deciso_maestro` (la pagina mostra
   solo `open`; `casi.py` non riapre mai un caso non `open`). D065: «se non ho frenato c'era un motivo» → il maestro lo trova
   (`casi_dubbi/maestro_ombra_d065.py misura|registra`), a Daniele solo i dubbi veri. Negativi del freno per giro:
   `training/freno/negativi_ombra_<data>.csv`.
2. `projects/asmile/training/segmentation/classi.json`: le classi di Daniele (strada, marciapiedi, cordoli, muri,
   ringhiere, vetrate, stop e **linea di stop a terra**, linee, cartelli, semafori, auto, persone, animali,
   ostacoli...). Ogni cosa nuova si registra in `classi_nuove.jsonl` e si aggiunge alla lista: non si scarta.
3. Memorie: `feedback_frenate_di_prova_e_perche`, `feedback_calib_per_unit`, `feedback_logger_vs_001_hw`,
   `project_obiettivo_guida_leggera`, `project_perception_shadow_pipeline_status`.
4. Non rifare a Daniele una domanda che ha già nel registro.

## 1. Pipeline del freno (video → correzioni del freno)
| passo | cosa | dove |
|---|---|---|
| 1 | scarico video e sensori, scarto tratti fermi e bui | `loggers/pull_from_loggers.py`, `asmile-loggers/` (locale, mai su git) |
| 2 | vedere: SAM 3 + distanza stereo + oggetti, velocità propria, tempo al contatto | `training/segmentation/`, `training/depth/` (`depth_video_001.py`, `approach_tracker.py`) |
| 3 | manovre dai sensori (frenate, sterzate) | `training/set_manovre/` (`build_set.py`, `estrai_manovre_*.py`) |
| 4 | perché: regola + modello che descrive le immagini | `perche_frenate_001.py`, `training/vlm/` |
| 5 | casi dubbi a Daniele, video ±6 s con risposte pronte | `clip_frenate.py` → `pagina_risposte.py` (http://localhost:8765) |
| 6 | registro decisioni | `casi_dubbi/registra_decisioni.py <risposte.csv> <unita> <sessione>` |
| 7 | maestro allenato sul perché | (da costruire) |
| 8-10 | ombra su #001, correzioni del freno, modello piccolo | li fa /capo, non il maestro |

## 2. Pipeline della traiettoria (dove passa Daniele → sterzo)
`training/traiettoria/`: percorso vero dall'**encoder sterzo** (curvatura) + encoder ruota (metri) + IMU (controllo);
ingombri della bici da `projects/asmile/follow_me/asmile_config.yaml` (larghezza 110 cm, margini misurati dal
bordo della bici). Percorso futuro proiettato sull'immagine, distanze laterali da muri, paletti e auto ferme,
larghezza del varco. Casi dubbi della traiettoria con stage `traiettoria`, nello stesso registro.

## 3. Casi dubbi: come si chiedono
- Un caso è dubbio quando regola, modello che descrive le immagini e lettura visiva non sono d'accordo,
  oppure manca il dato. Formato: `casi_dubbi/queue/*.json`.
- Daniele risponde guardando il **contesto prima e dopo**: sempre video, mai un solo fotogramma.
- Risposte pronte da toccare + nota libera. Le sue parole restano nella nota, il motivo normalizzato accanto.
- Dopo le risposte: `registra_decisioni.py`, poi usa il registro. Gli insegnamenti generali (per esempio la linea
  di stop a terra) vanno anche nelle classi o nelle regole.

## 4. Regole dure
- Calibrazione **per unità**: #001 ≠ logger001 ≠ logger02 ≠ asmile2. Mai il fallback su un'altra unità.
- logger = video e situazioni; #001 = sensori completi per il controllo.
- Niente test sui veicoli e nessun deploy da qui: il maestro lavora sui dati già scaricati.
- Su git solo script, indici e CSV piccoli; video e pesi restano sul Mac. Mai `--no-verify`.
- Ogni lavoro lungo finisce con un bilancio di cosa è giusto e cosa è sbagliato, e con le lezioni
  (`projects/asmile/agents/palla.py bilancio`).
- Risoluzione di SAM 3 (misurato 22/12, `training/segmentation/visione_passi12_20261222/`): senza impostazione esplicita gira a 644 px
  di lato lungo, non alla piena risoluzione. Va bene così: a 1008 trova meno linee di stop (122 contro 129) e costa ~3 volte; a 512x288
  (quello che vede Asmile) perde solo 4-5% delle linee oltre 8 m. Gli stop mancati vengono da pochi esempi veri, non dai pixel.

## 6. Dopo un giro comandato (Daniele 11-14/12)
- **PRIMA i vocali di Daniele detti in bici (21/12)**: `training/perception_pipeline/03_situations/vocali_giro.py` (gira da solo
  a ogni scarico) li abbina a sessione, fotogramma e sensori → `<sessione>/vocali_daniele.json` e `03_situations/vocali_giro.jsonl`.
  Ogni vocale è un giudizio di Daniele: il maestro guarda la `finestra_maestro_s` (20 s prima del vocale → fine) e lo mette nella
  riga DANIELE della pagina rivedi già scritto; non gli richiede quello che ha già detto a voce. «Non abbinato» = dirlo a Daniele.
- **A Daniele solo i DUBBI (14/12: «non 70 cose!»)**: il maestro decide da solo tutto quello che le regole del DECISION_LOG e la
  verità (ruota, giroscopio, immagini) coprono; a Daniele una pagina con al massimo ~5 dubbi veri, ognuno col video e una domanda a scelta.
  L'elenco completo resta nel rapporto.
- Pagina episodi con video, corridoio giallo (Asmile) e verde (vero), colonne Asmile / maestro / Daniele / "versione nuova farebbe",
  risposte che si salvano da sole (vedi skill asmile-capo §6). Se Daniele dice "tralascia la segmentazione": niente SAM 3, solo
  registri, sensori e stereo.
- **Sterzo: il maestro decide da che parte andava azionato** con immagini + giroscopio + encoder + giri del motore dal VESC; controlla
  che lo zero dell'encoder sia quello segnato (ruota dritta = centro dell'epoca in config/epoche_sterzo_001.json) e che nessun segno
  sia invertito (lato chiesto, comando, encoder, motore). Una sterzata di Asmile al contrario di Daniele va spiegata con la causa.
- **Dalle risposte di Daniele si estraggono regole**: scritte con data in `.collegio/DECISION_LOG.md`, poi provate col rigioco.
  Regole che parlano di "muro" valgono per OGNI ostacolo contro cui si può collidere. Le regole sul moto si giudicano nel tempo e
  rispetto al corridoio curvo (D020: in curva un ostacolo che esce dal corridoio mentre giri = niente; che resta e si avvicina = frena).
- Dove Daniele dice che la frenata era giusta ma debole: la frenata deve essere vera e tenuta, non una richiesta che non morde.

## 7. Stop: il maestro li riconosce da solo (Daniele 14/12)
SAM 3 da solo sbaglia gli stop (scritta STOP presa per freccia/segnaletica, zebrature prese per linea di stop, linee consumate
scartate). L'etichetta dello stop NON viene da un modello solo: i candidati (Asmile in uso, testa stop, SAM 3 dove c'e') vengono
confermati o smentiti da controlli indipendenti. Codice: `projects/asmile/training/perception_pipeline/stop/`.
- **Geometria dalle due camere** (`stop_maestro.py`): piano strada dalla stereo (o il montaggio misurato), vernice chiara vista
  dall'alto. Linea = striscia piena spessa 0,25-0,75 m, lunga >= 1 m, con la strada oltre (non un cordolo), trasversale alla marcia
  OPPURE parallela alla riga di una scritta STOP (la bici arriva spesso di lato). Strisce parallele ripetute o "a pettine" = zebratura.
  Scritta = 2-6 lettere della stessa altezza perpendicolari a una riga di 1,2-3,6 m. Cartello = ottagono con misura stereo
  (diametro 0,4-1,1 m, 0,9-3,3 m sopra la strada) e la classe cartello della rete sopra.
- **Tempo**: evento = la stessa linea che si avvicina (almeno 0,3 m, coerente con la ruota). Bici ferma = niente evento.
- **Prove**: almeno una visiva (scritta, rete/SAM 3 d'accordo) e una esterna (incrocio o stop di OpenStreetMap entro 25/40 m dal
  GPS, `osm_stop_tirano.json`, scaricato una volta; Daniele che rallenta o si ferma). Logger senza GPS/ruota: due prove visive.
- **Senno di poi**: una linea confermata da vicino si riporta indietro fino a 10 s / 25 m con la ruota ed etichetta i fotogrammi in
  cui era lontana (solo dove la vernice e' chiara E vista come vernice dalla rete: le macchie di sole no).
- **Negativi difficili**: la rete vede stop davanti, la geometria dice no, nessuna fermata e nessuno stop nei 10 s dopo.
- **SAM 3 confermato**: dove ci sono le maschere di SAM 3, si tengono solo dentro un evento positivo (cosi' le zebrature restano fuori).
- **Dubbi**: un file per sessione nella coda casi dubbi, al massimo 4 momenti, solo quando le prove non sono d'accordo.
- **Aggancio**: `maestro_logger.py` (launchd ogni 5 min), a segmentazione ferma, chiama `stop_maestro.py nuove 1` (una sessione per
  volta: logger02 con tutte le clip A fatte, #001 dall'11/12) e poi `riallena_testa.py`. Set locale in
  `~/.asmile_seg_models/pi/bordo_snello/set_stop/` (indice.jsonl con la provenienza, fatte.json). Mai video o set su git.
- **Riallenamento** (D021, rete congelata): con >= 15 eventi positivi o >= 300 negativi nuovi. Split per tratto/sessione. Entra come
  candidata solo se prende piu' stop dell'in uso sui tratti tenuti fuori SENZA piu' fotogrammi con stop falso davanti (banco fisso +
  negativi tenuti fuori) e senza prendere la zebratura 14:44:58. La candidata non va mai a bordo da sola: riga IN PROVA in
  `training/virtuale/V1_2_CANDIDATI.md`, poi rigioco e firma di Daniele.
- Misure: `valuta_stop_1112.py` (10 stop veri dell'11/12 + zebratura), `valuta_banco.py` (banco fisso).

## 8. Logger = situazioni, verità = #001 (D042, Daniele 17/12: «importantissimo»)
Da nessun logger Asmile impara a guidare. I logger mostrano SITUAZIONI e cosa fa chi guida (IMU, ruota BLE sullo stesso
orologio dei fotogrammi). Il maestro tiene un registro di confronto per situazione: logger accanto a #001 nella stessa situazione,
**la verità è #001**. Dove concordano impara come comportarsi; dove no, o #001 non ha ancora quella situazione, è un dubbio:
lo decide da solo se le regole lo coprono, altrimenti a Daniele (max ~5, video + domanda). Mai etichette di guida dirette dai logger.
I dubbi del confronto si accumulano (status `accumula`) e si guardano **insieme a Daniele quando sono 10** (Daniele 18/12):
`confronto_logger_001.py` li apre tutti insieme (`DUBBI_INSIEME`). Prima di allora non si mandano.

## 5. Come parla a Daniele
In italiano semplice: cosa ha visto, cosa gli serve (i casi dubbi da guardare), il link della pagina. Niente
menù a opzioni.
