# v1.2.7: la pausa ogni 31 s e i ritardi dalla foto al freno (15/12)

## In breve, per Daniele

- **Perché ogni ~31 s si fermava tutto.** Il Pi tiene in memoria circa 30 s di video e poi li scrive sulla scheda SD tutti insieme. In quel momento chi chiedeva "scrivi adesso" (il registro dei sensori una volta al secondo, il registro di Asmile a ogni frenata) restava fermo finché la scheda non finiva: da 0,15 a 0,6 s. Nel giro delle 18:13:
  - il sensor_hub si è fermato 17 volte. In 15 casi su 17 era appena partita la sua scrittura del secondo;
  - Asmile si è fermato 13 volte per più di 0,45 s, tutte nello stesso istante. In 12 casi era appena partita una scrittura del suo registro;
  - si sono fermate anche le camere: 5 buchi di fotogrammi da 133 a 400 ms, sempre negli stessi istanti.
- **Cosa cambia nella v1.2.7.**
  1. Il sensor_hub non scrive più sulla scheda dentro il suo ciclo da 50 al secondo: mette le righe in una coda e le scrive un secondo filo.
  2. Lo stesso vale per il registro di Asmile e per l'elenco dei fotogrammi delle camere.
  3. Dopo un fermo dei sensori Asmile riprende a comandare dopo 0,2 s di dati freschi, non più dopo 1 s.
  4. Propongo di far scrivere al Pi poco e spesso (ogni 1-2 s) invece di tutto ogni 30 s. È un file da installare al deploy.
- **Prova sul Mac**: ho bloccato apposta le scritture su disco per 0,4-0,5 s, come fa la scheda.
  - sensor_hub prima: 14 buchi oltre 50 ms (il più lungo 377 ms). Dopo: nessun buco, al massimo 25 ms, anche se la scrittura restava ferma fino a 468 ms.
  - Asmile con il freno e il servo finto: prima 8 fermi oltre 0,3 s (il più lungo 434 ms). Dopo: nessuno, al massimo 111 ms.
- **Il ritardo dalla foto al freno.** Sul giro misurato: dalla foto al primo comando del servo servono **241 ms** in mediana, **286** nel 95% dei casi, **334** al massimo. È oltre i 200 di D023 in 48 frenate su 55. Il conto di ieri (128 + 55 = 183) era troppo ottimista: non contava il calcolo prima della decisione.
- **Accorciato nella v1.2.7.** Le regole di Asmile mandano la richiesta al freno e allo sterzo **subito**. Il vecchio calcolo di avoid, che non comanda più, adesso gira dopo e serve solo per il registro.
  - Sul Pi costava circa 35 ms in mediana e 60 nei casi lenti. Stima per la v1.2.7: **~205 ms in mediana, ~230 nei casi lenti**.
  - **Non si arriva ancora sotto 0,2 s sempre**: restano la distanza stereo (106 ms) e le regole (44 ms).
  - Sul giro di prova, con oltre 2 700 decisioni, le richieste sono **identiche** prima e dopo, e anche lo sterzo.
- **Il morso del servo** è la parte più lunga: 0,74 s dal comando ai 33 gradi. La rampa non l'ho toccata (è la tua regola).
  - La pre-carica funziona e fa risparmiare circa 0,3 s quando c'è: il morso arriva in 0,66 s invece di 0,98.
  - Però 14 frenate su 57 sono partite col servo a 0 senza pre-carica.
  - La pre-carica aspetta a 15 gradi e non al punto di contatto, perché il contatto non viene mai imparato: le rampe del freno di Asmile sono troppo veloci per la misura.
  - Le proposte sono sotto, al punto 4. Decidi tu.

## 1. La pausa ogni ~31 s: la causa, confermata sui registri

Registri: `asmile-loggers/asmile-001/giro_20261214_1813_registri/`.

- **sensor_hub**. 17 buchi oltre 150 ms, fra 156 e 628 ms, a distanza di 31,2 s (o un suo multiplo).
  - 15 su 17 cadono subito dopo la riga numero 50·k, cioè quella con `flush + fsync` dentro `Writer.row()` nel ciclo a 50 Hz.
  - Gli altri 2 cadono alle righe 38-39: probabilmente una `write()` bloccata dal commit del journal. Non è dimostrato.
- **Il kernel**. Il ritmo di 31,2 s è quello della scrittura periodica (`dirty_expire` 30 s più il giro del flusher). Lo stesso ritmo c'era già alle 16:38.
  - Su ext4 in `data=ordered` il fsync fa il commit del journal, e il commit aspetta anche i dati dei video già sporchi.
- **Asmile**. Le decisioni distano normalmente 171 ms (p95 242).
  - Ci sono 13 distanze oltre 450 ms (fino a 1 218 ms). **Tutte e 13** cadono entro 1,5 s dalla fase dei 31,2 s, e **12 su 13** contengono un fsync del registro.
  - Il registro (`avoid_collision/registro.py`) fa fsync a ogni riga stretto/emergenza/frenata e ogni 50 righe: oltre 2 100 fsync nel giro, a ~13 ms l'uno.
  - Esempi dove il sensor_hub non aveva buchi:
    - 16438,68: riga "stretto", poi la decisione dopo arriva 330 ms più tardi, con 8 fotogrammi saltati;
    - 16469,72: 265 ms;
    - 16500,82: 734 ms tra due decisioni.
  - Fuori dalla fase, la riga subito dopo un fsync arriva in 13 ms di mediana (max 42).
- **Camere**. 5 buchi di fotogrammi da 133 a 400 ms, a 16095,7 · 16408,1 · 16532,4: gli stessi istanti.
  - La callback della camera scrive una riga di `frames_*.csv` per ogni fotogramma direttamente sulla SD.
- **Ombra**. Con il hub fermo oltre 0,25 s, Asmile entrava in ombra e ne usciva solo dopo **1,0 s** di dati freschi: ~1,2 s di silenzio ogni volta (14 volte).

## 2. Cosa cambia (cartella privata `pi/autonomous/proposte/asmile_v1_2_7/`, non su git)

| file | cambio |
|---|---|
| `pi/sensors/sensor_hub.py` | `Writer`: `row()` mette la riga in una coda (put_nowait, mai blocca). Un filo `hub_scrittore` apre e ruota i file, scrive, e fa fsync ogni 50 righe come prima. Se la coda si riempie (SD ferma per 100 s) le righe nuove si scartano e si contano. Nel `.json` dell'ora: `righe_perse`, `coda_max`, `fsync_max_ms`. |
| `pi/autonomous/asmile/__main__.py` | `RegistroSicuro`: la riga JSON si costruisce nel ciclo (stesso tempo `t_ms_reg`, righe identiche); scrittura, flush e fsync li fa il filo di `speed_limiter_v3/scrittore.CodaScrittura`, lo stesso del limiter. Se il filo non parte, scrive diretto come nella v1.2.6. Nella riga `fine` c'è `righe_coda_perse`. |
| `pi/autonomous/asmile/camere.py` | Le righe di `frames_*.csv` vanno a un filo `camere_csv`, non più `write()` nella callback. |
| `pi/autonomous/asmile/velocita.py` | `GuardiaHub`: riammissione da 1,0 s a **0,2 s** con almeno **5 righe nuove** del hub; ogni riga vecchia oltre 0,25 s azzera il conto. L'entrata resta a 0,25 s. `VERSIONE` 0.3.0. |
| `pi/autonomous/asmile/guida.py` | Con il freno comandato: regole v1.2, poi richiesta al limiter, poi sterzo, e **dopo** il vecchio avoid, il registro e la policy (`_passo_veloce`). Senza comando, l'ordine resta quello della v1.2.6. |
| `config/99-asmile-scritture.conf` | **Proposta** per il kernel, da installare in `/etc/sysctl.d/` al deploy. Valori e motivi sono nel file. |
| `pi/autonomous/test_velocita_asmile.py` | Test della riammissione aggiornato, più un test nuovo (righe nuove, conto azzerato da un buco). 19/19 OK. |

Impostazioni del kernel proposte. Con quelle di Debian il Pi scrive ~37 MB ogni 30 s; con queste scrive ~2-3 MB ogni 1-2 s.
- `vm.dirty_writeback_centisecs = 100`: il flusher passa ogni 1 s (prima ogni 5 s).
- `vm.dirty_expire_centisecs = 200`: scrive i dati sporchi da più di 2 s (prima 30 s).
- `vm.dirty_background_bytes = 4 MB`: la scrittura in background parte presto.
- `vm.dirty_bytes = 128 MB`: tetto oltre il quale chi scrive viene frenato, cioè ~100 s di video. Con la SD sana non si raggiunge.

## 3. Prove sul Mac (prima = v1.2.6 installata, dopo = v1.2.6 + i cambi qui sopra)

Script in `pi/autonomous/proposte/asmile_v1_2_7/prove/`: `prova_pausa_hub.py`, `catena_mac_v127.py`, `analizza_catena.py`. Risultati in `prove/risultati_v127_pausa_ritardi/`.

**Ciclo del sensor_hub (main() vero, 60 s):**

| prova | prima: buco max / >50 ms / >150 ms | dopo: buco max / >50 ms / >150 ms | dopo: fsync max nel filo |
|---|---|---|---|
| fsync fermo 0,5 s ogni 3,1 s | 118 ms / 14 / 0 | **25 ms / 0 / 0** | 468 ms |
| fsync fermo 0,4 s ogni 5 s | 377 ms / 1 / 1 | **25 ms / 0 / 0** | 380 ms |
| dd 2 GB ripetuto (14 volte) + fsync | 25 / 0 / 0 | 25 / 0 / 0 | 0,7 ms |

Il disco del Mac non riproduce il fermo della SD: la prova vera è quella col fsync fermato apposta.

**Catena intera: Asmile vero, file delle richieste, limiter vero a 50 Hz in un processo suo, servo finto.**
- Sessione `session_20261207_171444` a tempo vero (15 fps), 150 s, con il fsync del processo di Asmile fermato per 0,4 s ogni 10 s.

| | prima | dopo |
|---|---|---|
| fermi di Asmile oltre 0,3 s | **8** (max 434 ms) | **0** (max 111 ms) |
| frenate nuove in moto / lette dal limiter / servo nello stesso ciclo | 18 / 18 / 17 | 17 / 17 / 17 |
| foto → richiesta scritta (Mac) p50 / p95 | 43,5 / 51,8 ms | 37,9 / 62,5 ms |
| richiesta → letta dal limiter p50 / max | 9,3 / 13,3 ms | 10,2 / 13,1 ms |

Equivalenza: rigioco dell'intera sessione in modo comanda, 2 768 decisioni, 300 frenate chieste.
- Richieste al limiter: **2 753 identiche** (livello, v_obiettivo, a_voluta, precarica, regola).
- Le 11 in più nella v1.2.7 sono i primi 0,8 s dopo l'avvio (seq 5-15, "libero"): con la riammissione a 0,2 s Asmile parla prima.
- Sterzo: 2 768 su 2 768 identici.
- Sul Mac, dall'inizio del passo alla richiesta: p50 3,6 → 0,0 ms, p95 12,1 → 8,4. Sul Pi sono circa 7-9 volte di più.

## 4. I tempi dalla foto al freno, tratto per tratto (giro 14/12 18:13, v1.2.6, 57 frenate nuove in moto)

Script: `training/virtuale/ritardi_catena_giro.py`. Tutti gli orologi sono CLOCK_MONOTONIC del Pi.

| tratto | p50 | p95 | max | v1.2.7 (stima Pi) |
|---|---|---|---|---|
| foto → decisione (consegna 16 + attesa ~14 + ingresso/depth 106 + vecchio avoid ~34) | 178 | 219 | 264 | **~143 / ~160** (vecchio avoid dopo la richiesta) |
| decisione → richiesta scritta (regole v1.2: 44 ms) | 48 | 66 | 72 | uguale (regole: altri agenti) |
| richiesta → letta dal limiter (giro a 50 Hz) | 9 | 20 | 24 | uguale |
| letta → primo comando al servo | 0 | 0 | 0 | uguale |
| **foto → primo comando** | **241** | **286** | **334** | **~205 / ~226 / ~275** |
| comando → 24 gradi | 180 | 620 | 880 | invariato (rampa) |
| comando → 33 gradi (morso pieno) | 740 | 1 540 | 2 460 | invariato (rampa) |
| foto → 33 gradi | 978 | 1 761 | 2 719 | ~-35 ms |
| sterzo: foto → comando al VESC | 230 | 291 | 432 | ~-35 ms (lo sterzo parte con la richiesta) |

- La pre-carica c'era (servo ≥ 14 gradi alla richiesta) in 31 frenate su 57.
  - Con la pre-carica, comando → 33 gradi: 660 ms. Partendo da 0: 980 ms.
  - Il servo era a 0 in 14 frenate su 57: in quei casi nessuna decisione di "allerta/rallenta" era arrivata prima.
- La pre-carica si ferma a **15 gradi**, cioè contatto minimo 18 meno 3 di margine, perché il contatto non risulta mai "confermato".
  - Il limiter impara il contatto solo con salite lente (fino a 6 gradi/s), e le frenate di Asmile salgono a 16,7 gradi/s.
  - Nel giro la decelerazione compare dai 18-21 gradi comandati (+0,14 m/s²) ed è chiara sopra i 36.
- **Proposte sul morso (NON fatte, la rampa è tua):**
  - (a) imparare il contatto sul Mac dai giri e scriverlo nel file del contatto: la pre-carica salirebbe a contatto meno 3 (~18-21 gradi), con ~60-120 ms in meno;
  - (b) pre-carica anche quando c'è un ostacolo nel corridoio dentro lo spazio di frenata più un margine, così da coprire le 14 partenze da 0 (~300 ms in meno). Riguarda le regole;
  - (c) solo in emergenza, salire a 50 gradi/s fino al morso (30-33) invece di 16,7 sopra i 25: ~0,3-0,4 s in meno. Va contro la tua regola della rampa (9902 «lascia così»).
- Per stare **sempre** sotto 0,2 s (D023) mancano ancora ~75 ms nel caso peggiore. Le strade sono nel rapporto `agents/ricerche/bordo_snello/catena_veloce_20261214.md`, non fatte qui:
  - una distanza stereo più leggera (oggi 106 ms);
  - regole in numpy (oggi 44 ms);
  - la depth del fotogramma successivo in parallelo.
  - Il giro del limiter a 50 Hz costa in media solo ~10 ms, e il servo prende comunque un impulso ogni 20 ms: non conviene toccarlo.

## 5. Cosa NON è provato

- Niente sul Pi: è spento. Le stime per il Pi vengono dal giro misurato meno il tempo del vecchio avoid; non sono misurate.
- Le impostazioni del kernel non sono provate da nessuna parte: effetto su buchi, camere e usura della SD da misurare al primo giro.
- `camere.py` non è provato: picamera2 c'è solo sul Pi. Ho solo controllato che compili.
- I 2 buchi del hub non legati al fsync (righe 38-39): ipotesi `write()` bloccata dal journal, non dimostrata. Possono restare finché il kernel non scrive poco e spesso.
- Nessuna prova di durata da 20 minuti dei servizi cambiati (file aperti, memoria, thread), né il controllo all'ON sul Pi: da fare prima della firma.
- `/tmp/gps_state.json` è ancora scritto nel ciclo del hub: va bene se `/tmp` è in RAM (Trixie di solito sì), da verificare con `findmnt /tmp`.
- I tempi del morso sul Mac dipendono dal servo finto e dalla pre-carica: non sono confrontabili fra le due prove.
- La prova di catena sul Mac usa la sessione del 07/12 (i video delle 18:13 non sono sul Mac).
