# PROPOSTA: Asmile v1 a bordo di #001 — SOLO OMBRA, da firmare da Daniele

Aggiornata 06/12 (prima versione 05/12). **Niente è stato toccato in `pi/` del repo e niente è andato sul Pi** (#001 spento).
La v1 entra a bordo come pacchetto firmato, in ombra (`comanda=False`): registra cosa farebbe, non muove freno né sterzo.

## Cosa entra (pacchetto `asmile-v1.0`, 170 file, 8,0 MB, commit `e6993dd0`)

Il pacchetto lo fa `deploy/firma/prepara_versione.py` da una SORGENTE fuori dal repo (`deploy/rilascio_v1/crea_sorgente_v1.py`):
tutto quello che va già a bordo + la catena della v1 con gli STESSI percorsi del repo (così i percorsi relativi nel codice tornano):

1. **Catena v1 = quella del rigioco, stessi file, stesso sha256** (`training/virtuale/asmile_v1.json`):
   `asmile_nuovo.py` (classe `CatenaV1`: oggetti ricchi, tracce, linea di stop, varco, margini, fondo, regole), `regole_asmile.py`
   (32 regole, Z0 compresa), `tracce_asmile.py`, `ferma_asmile.py` (bici ferma), `corridoio_curva.py` + `corridoio_due_letture.py`,
   `maestro_video.py` (OggettiStereo), `stereo_common.py`, parametri congelati, `classi_pi.json`, `macro_avoid.json`.
2. **Aggancio** `training/virtuale/asmile_v1_ombra.py` (`AsmileV1Ombra`): riceve ogni riga del sensor_hub (corridoio, ruota, IMU,
   GPS solo se nuovo) e a 5 Hz il fotogramma (classi 288x512 + griglia di distanza 36x64); scrive nel registro di Asmile righe
   `cosa="asmile_v1"` (azione, regola, motivo, decel, sterzo, ferma e voti delle fonti, oggetti, ms) sempre con `comanda=False`.
   Errori -> `asmile_v1_errore`; dopo 20 si spegne da solo (`asmile_v1_spento`) e la guida continua come prima.
3. **Patch nella copia** (`deploy/rilascio_v1/guida_v1_ombra.patch`, 4 punti in `pi/autonomous/asmile/guida.py` + 2 in
   `__main__.py`): Guida crea `AsmileV1Ombra` in un try (se manca o si rompe: riga nel registro e via) e lo chiama DOPO avoid,
   dopo la richiesta al limiter e dopo la policy; Veicolo gli passa le righe del hub. Nessuna uscita nuova verso limiter/servo/VESC.
4. **Manifesto dell'unità** (`config/asmile_001.json` nella copia): segmentazione = `asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8.onnx`
   (oggi round2), voce `asmile_v1` con `ombra: true, comanda: false`.

## Prove a banco (Mac, 06/12)

| prova | esito |
|---|---|
| rigioco v1 sui 5 giri (asmile_nuovo, 5 Hz) | 60 frenate di Daniele: prese 44 -> 33, emergenze 146 -> 9, in più 116 -> 89 (5,9 -> 4,5 al minuto in moto) |
| refactor `CatenaV1` contro il rigioco di prima | identico byte per byte (serie e viste) sui 5 giri |
| `prova_banco_v1_ombra.py` (righe grezze del hub + fotogrammi, come a bordo) | 96-99% stessa azione del rigioco, 0 errori, `comanda` sempre false, ~6 ms per passo sul Mac |
| catena di bordo intera DAL PACCHETTO (`python -m asmile --replay`, 114254, 150 coppie) | 150 decisioni, 50 passi v1 (5 Hz), 0 errori, v1 4,7 ms mediana, Z0 attiva da fermi |
| test di bordo esistenti (`pi/autonomous` test_corridoio, perception_scheduler, route_replay, policy, avoid ×3) | 103/103 (3 file di speed_limiter_v3 richiedono pytest, non installato: non girati) |
| `test_banco_firma.sh` (chiavi usa-e-getta) | 64 ok, 0 falliti |
| firma di PROVA del pacchetto v1 (chiave usa-e-getta, poi tolta) + `verifica_versione.py` | OK; con un file cambiato: RIFIUTO (11) |

Trovati e corretti con il replay dal pacchetto (valgono per OGNI pacchetto, non solo la v1): mancavano
`logger/depth/calib_asmile-001.json` (se la sorgente non lo contiene) e `training/segmentation/modello_pi/macro_avoid.json`
(letto da `piccolino/oggetti.py`): senza, la visione di bordo non parte.

## Cosa NON fa ancora / rischi

- **Distanza diversa**: a bordo la griglia di distanza viene dal modello depth (`fine4-v3d`); i numeri della v1 sono misurati con
  lo stereo SGBM. In ombra va confrontato (NON VERIFICATO).
- **Tempo sul Pi 5**: NON VERIFICATO. Sul Mac ~5-6 ms per passo v1 a 5 Hz, dentro il ciclo della guida (dopo la richiesta al limiter).
- Velocità, decelerazione e imbardata a bordo le calcola il modulo dai sensori (nel rigioco venivano da maestro_video): 1-4% di azioni diverse.
- Sterzo: `sterzo_correzione` resta un numero nel registro (zeri sterzo da rifare, motore solo con Daniele alla bici).
- Oggi i servizi partono dalla cartella git sul Pi, non da `/data/asmile/attiva`: perché giri la versione firmata serve la patch
  `pi/sicurezza/patch/master_switch_modo.patch` (proposta a parte, non applicata). Fino ad allora l'installazione A/B prova chiave
  e controllo, ma la v1 non gira.

## Comandi per firmare (li lancia Daniele sul Mac)

```
cd ~/progetti/Moving-One-Billion-People-/projects/asmile
python3 deploy/firma/prepara_versione.py --controlla ~/asmile_rilasci/asmile-v1.0     # deve dire: controllo ok: 170 file
deploy/firma/crea_chiave.sh            # SOLO la prima volta (passphrase lunga, non si recupera; annota l'impronta)
deploy/firma/firma_versione.sh ~/asmile_rilasci/asmile-v1.0                         # scrivi FIRMO, poi la passphrase
python3 pi/sicurezza/verifica_versione.py ~/asmile_rilasci/asmile-v1.0 --pub config/chiave_pubblica_rilascio.pub --no-stato
```
Sha256 del manifest da firmare: `240a4f6726755f8db8f722768fa338ada9606417efd377743ddbfac04fc5ca34`.

## Passi di installazione in ombra su #001 (NON eseguiti; servono il vai di Daniele e Daniele alla bici)

0. Daniele alla bici: interruttore (master) su **0/OFF**, ruota **ferma**, bici sul cavalletto. Mai reboot, mai safe_shutdown.
1. **Backup della SD** prima di tutto (Pi spento, SD nel Mac): `diskutil list` per trovare il disco, poi
   `sudo dd if=/dev/rdiskN of=~/asmile_backup/sd_001_YYYYMMDD.img bs=4m` (N = il disco della SD, controllato due volte);
   in alternativa, a Pi acceso, `rsync` di `/home/asmile/wip`, `/data` (senza video), `/etc/systemd/system` sul Mac.
2. Controlli in sola lettura (come il piano 04/12): `/data/limiter_ombra` presente, `/data/asmile_comanda_ok` ASSENTE, master_switch
   enabled, servofreno disabled, nessun `--comanda` nei servizi, `/data` >= 2 GB liberi, nessuna sessione in registrazione.
3. **Una volta sola** (da fermo, root): controllo e chiave pubblica fuori dalla versione:
   `/usr/local/lib/asmile-sicurezza/` = `pi/sicurezza/` (sola lettura), `/etc/asmile/chiave_pubblica_rilascio.pub` (vedi `deploy/firma/LEGGIMI.md` §3).
4. Copia del pacchetto (da fermo): `scp -r ~/asmile_rilasci/asmile-v1.0 asmile-001:/home/asmile/` (la firma `manifest.json.sig` dentro).
5. Installazione A/B (da fermo, root): `sudo /usr/local/lib/asmile-sicurezza/installa_versione.sh installa /home/asmile/asmile-v1.0`
   -> verifica firma + sha256 di ogni file, copia in `/data/asmile/versioni/asmile-v1.0/` (sola lettura), sposta `attiva`;
   non riavvia niente. Poi `installa_versione.sh stato`.
6. Modello: il manifesto legge i modelli da `/data/asmile/modelli`: copiare lì `asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8.onnx`
   dal pacchetto (`files/modelli/`) e confrontare lo sha256.
7. Perché la v1 GIRI (solo dopo un altro vai): applicare `master_switch_modo.patch` (servizi lanciati da `attiva` via
   `avvia_attiva.sh`) e `/data/asmile_bordo` presente (Asmile apre le camere). **Solo avviso**: limiter in ombra, niente `--comanda`.
8. Prima accensione: nel registro di Asmile (`/data/logging/asmile/`) `asmile_v1_avvio`, righe `asmile_v1` con `comanda=false`, nessun
   `asmile_v1_spento`, `ms` per passo << 200; da fermi `regola=Z0`. Dopo 10 minuti sani la versione diventa `buona`.
9. Ritorno indietro: da solo (versione `buona` precedente); a mano da fermo `installa_versione.sh ripristina`; con la SD: il backup del punto 1.
10. `bash deploy/registra_deploy.sh 001 "asmile v1.0 in ombra"`.

Poi: il **giro nuovo** (mai visto) guidato normalmente, e rigioco v1 su quel giro contro Daniele.
