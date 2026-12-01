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
| C | **avoid dentro il piccolino** (testa distanza): fase A (rete congelata) insufficiente (AbsRel 0,41, 12% pericolosi). Fase B (rete sbloccata): **AbsRel 0,23, errore nel corridoio 0,20 m, pericolosi 2,1%**, distanza INT8 = FP32, **+0,7 ms sul Mac (~+3 ms sul Pi)** — ma segmentazione PEGGIO (persona, linea di stop) → non va sul Pi. Fase B2 (distillazione x20 + maschera della sagoma della bici) in corso | `training/segmentation/modello_pi/{etichetta,estrai,train,esporta}_distanza.py` |
| D | camere #001 simulate (calib vera): 200 fotogrammi sintetici con classi e distanza vere; la stereo di avoid ci ridà la distanza con 0,2-1,1% di errore (metro reale ≤1,2%). Scene a scatole: **da guardare prima di qualsiasi uso nel training** | `training/virtuale/camera_001.py`, `~/.asmile_seg_models/pi/sintetico/` |

## Scoperte della notte
- **Un pezzo della bici entra a destra nell'inquadratura** (manubrio/fanale): la stereo lo vede sempre a <2 m. Va mascherato in avoid, nel modello e nel corridoio (`~/.asmile_seg_models/pi/maschera_ego_256x144.npy`).
- **Il banco virtuale contava solo gli urti**: senza la misura delle fermate inutili una policy che sta sempre ferma sembra perfetta.
- **La distanza in un modello solo costa ~3 ms sul Pi**: la strada "avoid dentro il piccolino" è giusta; manca tenere ferma la segmentazione mentre si allena.
