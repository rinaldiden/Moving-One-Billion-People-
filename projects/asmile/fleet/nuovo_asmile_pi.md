# Nuovo asmile (tipo #001) — cosa sistemare sul Pi prima del deploy

Lista nata il 01/12/2026 dalla serata su #001 (ventola montata, prova modello piccolo + avoid_collision).
Base di partenza: `config/setup_new_raspi.sh`. Questa lista dice cosa manca o cosa ci ha fregato.

## 1. Radice in sovrapposizione (overlay): tutto quello che non sta in /data si perde al riavvio
- #001 ha `/` in overlay. Un file copiato solo nella vista viva sparisce al primo riavvio.
  Il 01/12 così si sono persi: codice `avoid_collision`, `camere_dirette.py`, il registratore del 30/11
  (`--inline --flush`), la versione del limiter con avoid, `python3-opencv`.
- Ogni deploy scrive DUE volte: vista viva + `/media/root-ro` (remount rw, copia, sync, remount ro),
  con `.bak_<data>` per il rollback. Modello: `deploy/deploy_bridge_cpu_20261201.sh`.
- Pacchetti apt/pip: installarli con l'overlay spento (o nel root-ro), oppure in un venv su `/data`
  (oggi: `/data/seg/venv` con onnxruntime, numpy, opencv-python-headless).
- Dopo il deploy: `bash deploy/registra_deploy.sh <unità> "..."` e guardare
  `fleet/<unità>/differenze_dal_repo.txt`. Il 01/12 su #001 erano 15 file diversi dal repo:
  **prima di clonare su un'unità nuova bisogna riallineare repo e Pi**, mai copiare un file del repo
  su un Pi con versione diversa (01/12: `hw.py` del repo sul limiter del 25/11 → limiter in crash).

## 2. Ventola e PWM del freno
- Con la ventola montata compare `pwmchip0` = PWM della ventola (RP1 `pwm@9c000`, GPIO45).
  Il PWM del freno (GPIO12) è l'RP1 `pwm@98000` e va cercato **per indirizzo** (`1f00098000.pwm`), mai per nome.
  Corretto in `pi/autonomous/speed_limiter_v3/hw.py` e `deploy/officina/servo_hw.py`, `servo_seq.py`.
- Collaudo obbligatorio: interruttore 1 → 0 → 1. Nel log del master: freno 0→50 a rampa (+ arretro se corrente),
  poi 50→0; in `/dev/shm/asmile_actuators.log` righe `brake,pwm`. Il servo deve muoversi davvero.
- Ventola: parte da sola a ~50-54 °C (default Pi 5), a 60 °C ~3600-3800 giri. Verificare `fan1_input`.

## 3. Camere
- `rpicam-hello --list-cameras` deve dare **2** camere a ogni accensione. Se ne manca una:
  cavo piatto/connettore (dmesg: `ov9282 11-0060: failed to power-on the sensor`, errore -5).
- Una camera che parte e muore dopo qualche minuto (`Device timeout`, `Failed to queue buffer`) =
  contatto del cavo che non tiene. 01/12: camera destra morta alle 21:17 dopo 2 min. Fissare il cavo, non solo inserirlo.
- Dopo ogni lavoro meccanico vicino ai cavi (es. montaggio ventola): ricontrollare le due camere sotto carico per 10 min.
- Modo "camere dirette" (`/data/camere_dirette`): il 01/12 la destra non scriveva nella memoria condivisa → avoid fermo.
  Da riprovare con camere sane prima di renderlo default.

## 4. Orologio
- Senza rete né RTC il Pi riparte dal 2026-10-30 18:00: sessioni chiamate `20261030_1800xx`, righe di salute
  con data finta. Serve batteria RTC (Pi 5 ha il connettore) o NTP prima di registrare.

## 5. Registro di salute
- `pi/power/health_logger.py` apriva un SMBus al secondo senza chiuderlo: dopo ~1000 righe (limite 1024 file)
  smetteva di scrivere. Corretto nel repo il 01/12 (`with smbus2.SMBus(1)`), **da deployare su #001**.

## 6. Alimentazione
- 5V a riposo ≥ 4,9 V. Con camere + modello + avoid: 4,86-4,91 V e ~60 °C con ventola (01/12).
- 30/11: 7 riavvii con 5V a 4,69-4,75 V e 6-7 W. Cavi Pololu corti e grossi, misurare EXT5V sotto carico.

## 7. Impostazioni per unità (mai copiare da un'altra unità)
- `/data/limiter_ombra` presente di default (ombra finché Daniele non dice diversamente).
- `/data/steering_limits_<unità>.json`, calib stereo `logger/depth/calib_<unità>.json`, circonferenza ruota.
- master_switch sempre enabled. Tailscale (01/12 #001 raggiungibile solo in LAN).

## 8. Nei comandi e negli script
- `pkill -f <nome>` / `pgrep -f` lanciati via ssh trovano anche la shell che li contiene e la chiudono:
  usare `[n]ome` o il PID.

## IMU su un bus I2C tutto suo (Daniele 19/12 sera, D054: «lo possiamo fare quando facciamo la 002»)
- Su #001 IMU MPU6050 (0x68) e INA219 (0x40) stanno sullo stesso bus I2C 1; il 19/12 il bus si è bloccato 14 volte (SDA stuck at low,
  timeout 1 s) e con lui l'IMU. Sulla #002: IMU da sola su un'altra I2C del Pi 5 (overlay in config.txt + 4 fili), INA219 sul bus 1
  (o senza, se a bordo non serve: oggi solo log). Fili I2C corti e lontani da motore sterzo, VESC e cicalino.
- Il codice (sensor_hub, limiter) legge il numero del bus dalla config per unità, mai fisso a 1.
