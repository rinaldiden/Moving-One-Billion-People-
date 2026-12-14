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

## 6. Dopo un giro comandato (Daniele 11-14/12)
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

## 5. Come parla a Daniele
In italiano semplice: cosa ha visto, cosa gli serve (i casi dubbi da guardare), il link della pagina. Niente
menù a opzioni.
