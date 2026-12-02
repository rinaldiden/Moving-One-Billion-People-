# Rapporto del mattino — notte 01→02/12 (sessione 1d, tutto sul Mac)

Scaletta: `agents/piani/notte_20261201_scaletta.md` · decisioni: `agents/decisioni/asmile-capo.md` · push a ogni step.

## Per il giro di stamattina (la cosa che conta)
- **Modello: round2** (`asmile_seg_ddrnet23slim_512x288_61cl_round2_int8.onnx`), congelato. Già sul Pi in `/data/seg`. Sul Pi: 90 ms da solo, 150 ms con avoid accanto.
- **Chi comanda il freno: nessun modello.** Limiter in OMBRA (`/data/limiter_ombra`), freno = VALIDA 25/11 + fix PWM della ventola (provato dopo il riavvio: 0→50°, 0,86 A, arretro 48°, rilascio 0°). avoid e modello: `comanda=false`.
- **Da fare appena #001 è acceso (lo faccio io, ~5 min):**
  1. `HOST=<ip> bash deploy/deploy_giro_001_20261202.sh` — controlla da solo le 8 condizioni di asmile-sicurezza e si ferma se una manca (autoupdate, flag camere dirette, venv, niente file del freno, niente `--comanda`), poi installa in modo persistente: avoid in ombra, seg_ombra (modello piccolino in ombra, 2 Hz, zona corridoio con distanza sul piano strada), supervisore `ombra_giro`, registratore `--inline --flush`, health_logger corretto.
  2. **Tu: un giro dell'interruttore 1→0→1**. Il registratore nuovo parte, il supervisore lancia avoid + seg_ombra da soli sulla sessione.
  3. Prova a banco 10 min con tutto acceso (temp, 5V min, fps, ritardo avoid), poi giro.
- **Dopo il giro:** `HOST=<ip> bash training/virtuale/dopo_il_giro.sh` → scarica i registri (sola lettura), rigioca la policy, riassume il modello in ombra, scrive il rapporto.
- **Rischio da guardare: 5V.** Ieri sera 4,85 V min con 8,6 W (riavvii del 30/11 a 4,69 V). seg_ombra rallenta a 1 Hz sotto 4,80 V e si ferma sotto 4,75 V (regola testata). Il servo in movimento non è ancora stato misurato sotto carico.

## Cosa è stato fatto stanotte
| step | esito | dove |
|---|---|---|
| 0 | sessione capo fermata (ordine Daniele), suoi step 0-1 ripresi e su git; round2 congelato per il giro | `agents/decisioni/asmile-capo.md` |
| A | **#001 pronto per il giro in ombra, preparato sul Mac**: `seg_ombra` (modello sulle camere vere, zona corridoio + distanza sul piano strada, regola 5V testata), supervisore `ombra_giro` (avoid + seg_ombra a ogni registrazione, robusto all'orologio finto del Pi), deploy persistente con le 8 condizioni di asmile-sicurezza | `pi/autonomous/seg_ombra/`, `deploy/giro_001/`, `deploy/deploy_giro_001_20261202.sh` |
| B | **policy deterministica NON pronta**: rigioco sul giro vero 30/11 → copre tutte le 30 emergenze di avoid ma vuole fermarsi il **50% del tempo in moto** (avoid 21%); banco virtuale con la nuova misura "freno inutile" → più nervosa di avoid quasi ovunque (fantasmi stereo 3,2 s vs 0), però 0 urti (avoid urta bambino/corridoio che si stringe/cane). `dopo_il_giro.sh` pronto | `agents/rapporti/rigioco_policy_*.md`, `training/virtuale/` |
| C | **avoid dentro il piccolino: candidato B4 pronto** (testa distanza sulla stessa rete). A (rete congelata): no. B: distanza buona ma seg peggiore. B2: NaN. B3: seg uguale, regressione "PASSA solo ombra" con 4 note → **B4** le corregge: **segmentazione uguale al round2** (0,4208 vs 0,4208 sul test fisso; **INT8 contro le etichette 0,2145 vs 0,2150**), distanza **err. rel. mediano 16% in INT8**, sugli **ostacoli veri nel corridoio errore 0,49 m, pericolosi 4,8%**, **+0,2 ms sul Mac**. Copiato sul Pi dal deploy ma **NON in uso**: va prima misurato col prova_pi.sh e poi, se vuoi, in ombra accanto ad avoid | `training/segmentation/modello_pi/{etichetta,estrai,train,esporta}_distanza.py` |
| D | camere #001 simulate (calib vera): 200 fotogrammi sintetici con classi e distanza vere; la stereo di avoid ci ridà la distanza con 0,2-1,1% di errore (metro reale ≤1,2%). Scene a scatole: **da guardare prima di qualsiasi uso nel training** | `training/virtuale/camera_001.py`, `~/.asmile_seg_models/pi/sintetico/` |

## Controlli dei contro-agenti
- asmile-capo-critico: VETO correggibile sull'ordine della scaletta → rivista (giro prima di tutto, round2 congelato).
- asmile-sicurezza: PASSA CON CONDIZIONI sul deploy → tutte e 8 dentro lo script (si ferma da solo se una manca).
- asmile-rollback-guardian: 2 VETO (rollback, root-ro in scrittura, tetto riavvii che non scattava) → corretti e **provati sul Mac** → **PASSA**. Rollback sul Pi senza rete: `sudo bash /home/asmile/rollback_giro.sh`.
- asmile-regressione su B3: PASSA solo ombra con 4 note → corrette in B4.

## Per decidere (Daniele)
1. Mettere **B4 in ombra** al posto del round2 (registra anche la distanza del modello nel corridoio, accanto alla stereo di avoid): una riga dopo `prova_pi.sh`. Proposta: sì al secondo giro, dopo aver visto i ms sul Pi.
2. I **200 fotogrammi sintetici** (`~/.asmile_seg_models/pi/sintetico/img`): guardarli prima di qualsiasi uso nel training (oggi sono scene a scatole).
3. **Policy deterministica**: si tara sui giri in ombra di oggi (dopo_il_giro.sh), non prima.

## Mac
- Maestro: ancora sulla sessione lunga del 30/11 15:59 (i miei allenamenti si dividevano la GPU); dalle 02:30 niente altro allenamento, il Mac è suo. Le 5 sessioni di #001 di ieri restano in coda; l'aggiornamento automatico del piccolino (aggiorna_modello.sh) parte dopo, da solo.
- Disco 35 GB liberi, RAM ok.

## Scoperte della notte
- **Un pezzo della bici entra a destra nell'inquadratura** (manubrio/fanale): la stereo lo vede sempre a <2 m. Va mascherato in avoid, nel modello e nel corridoio (`~/.asmile_seg_models/pi/maschera_ego_256x144.npy`).
- **Il banco virtuale contava solo gli urti**: senza la misura delle fermate inutili una policy che sta sempre ferma sembra perfetta.
- **La distanza in un modello solo costa ~3 ms sul Pi**: la strada "avoid dentro il piccolino" è giusta; manca tenere ferma la segmentazione mentre si allena.
