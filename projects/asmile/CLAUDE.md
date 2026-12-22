# Asmile — Claude development guide

## Critical safety rules

- **NEVER reboot or shutdown the Raspberry Pi** unless the user explicitly says to
- **NEVER start safe_shutdown.service** manually — it arms only after GPIO HIGH
- The user controls all power operations manually

## Comparti di Asmile (riferimento unico)
Asmile è fatto di 7 comparti (blocchi, gradini): 1 segmentazione, 2 distanza dalle due camere, 3 oggetti, 4 tracce, 5 filtri, 6 corridoio, 7 regole. Ogni lavoro si giudica solo sulle misure del suo comparto. Vedi `COMPARTI.md`.

## Raspi "asmile"

- **SSH**: alias ssh del Mac: `asmile` (#001 in casa), `asmile-001` (#001 via Tailscale), `asmile2`, `asmile-logger` / `asmile-logger001` (logger001 casa / Tailscale). Gli indirizzi stanno solo in `~/.ssh/config` sul Mac: il repo è PUBBLICO, mai IP qui (Daniele 03/12).
- **Password sudo**: nel Portachiavi del Mac, voce `asmile-pi-sudo` (`security find-generic-password -s asmile-pi-sudo -w`). Negli script: `printf "%s\n" "$PWS" | ssh $H "sudo -S -p '' ..."` (via stdin, mai su riga di comando né nei file).
- **Repo**: `/home/asmile/wip/Moving-One-Billion-People-/`
- **OS**: Debian Trixie, Raspberry Pi 5, kernel 6.12

## Hardware parameters (do not change without testing)

### Servo freno (DFRobot SER0062 brushless waterproof)
- GPIO 12, PWM **50Hz** (NOT 330Hz — il SER0062 brusha se >50Hz)
- Pulse 500-2500us, RELEASE_ANGLE=0° (raw 180°), BRAKE_ANGLE=50° su #001 dal 23/11 (linea rossa 60°); master OFF = 50° di stazionamento
- Pattern: impulso solo durante il movimento, poi PWM spento (mai tenere il servo sotto impulso fermo; dettaglio in locale: memorie feedback_dfrobot_pulse_lock, feedback_servo_burnout)
- Sistema **idraulico MTB**: servo → camma eccentrica → master piston → caliper
- NON superare 60° (a 65° l'idraulico inchioda meccanicamente, vedi feedback_brake_angle_hydraulic)
- Via level shifter 3.3V→6V (Pololu D24V55F6)

### IMU (MPU6050)
- I2C bus 1, address 0x68
- smbus2 library, ±2g / ±250°/s
- Longitudinal deceleration = -ax

### GPS (NEO-M10)
- UART3 /dev/ttyAMA3, 38400 baud
- NMEA parsing: GGA for position, RMC for speed
- Speed conversion: knots × 1.852 / 3.6 = m/s

### INA219 (servo current sensor)
- I2C bus 1, address 0x40 (shared bus with MPU6050)
- Shunt 0.1Ω, monitors brake servo PDI-6221MG current
- smbus2 library, current_LSB = 0.1mA
- Inline between 6V supply and servo power pin

### Encoder (Briter SSI 12-bit)
- SPI1, daemon writes to /tmp/encoder_position
- systemd service: encoder-ssi.service

### Power sense (safe shutdown)
- GPIO 26 (Pin 37) via Level Shifter #2 channel 3 (same shifter as encoder)
- Shifter HV powered from Pololu F5 VOUT (before LM74700)
- **Bleed resistor 10kΩ tra Pololu VOUT e GND** (essenziale: scarica il cap di uscita del Pololu in <2ms quando stacchi batteria, altrimenti shifter resta alive per secondi e Pi va in brownout prima di vedere il LOW)
- HV jumpered to HV3 on the board, GND pins jumpered with one wire to common terminal
- Battery ON → shifter alive → LV3=2.7V (partitore pull-up shifter + pull-down interno Pi) → GPIO HIGH
- Battery OFF → bleed scarica cap → shifter muore in ms → LV3=0V → GPIO LOW → shutdown
- safe_shutdown.py usa edge detection (lgpio.callback BOTH_EDGES) + backup poll 50ms + debounce 200ms
- Log persistente: /var/log/safe_shutdown.log + tombstone /var/lib/asmile/last_shutdown.txt

### Hold-up circuit (supercap + pre-charge)
- Supercap 10F 5.5V tra Node B e GND
- LM74700_1 in carica: Pololu VOUT → LM74700_1.VIN, LM74700_1.VOUT = Node A = Pi 5V (Pin 2)
- **6.8Ω 5W in serie tra Node A e Node B** (limita inrush al power-on a 735mA peak quando supercap scarico)
- **LM74700_2 in scarica** in parallelo alla 6.8Ω: VIN su B (Supercap+), VOUT su A (Pi 5V). Conduce solo da B→A in scarica con ~5mV drop (Rds(on)×I), bypassa la 6.8Ω → hold-up massimo
- Drain post-shutdown: 2N2222 sensing Pololu+ → IRFZ44N gate → Drain → 22Ω 5W → GND. Pololu ON = drain off (zero consumo), Pololu OFF = drain on (scarica supercap in ~6 min sotto 2V dove Vgs del MOSFET scende sotto soglia)

### VESC (steering motor)
- UART0 /dev/ttyAMA0, 115200 baud
- Serial console disabled in cmdline.txt

## Services

```
encoder-ssi.service     — SPI encoder daemon (enabled, starts on boot)
safe_shutdown.service   — GPIO 26 power monitor (enabled, arms after HIGH)
```

Both have crash-loop protection: max 5 restarts in 60s.

## Logging structure

```
pi/logging/servofreno/      → servofreno_YYYYMMDD.csv (brake events)
pi/logging/training_data/   → training_YYYYMMDD.csv (10Hz continuous)
```

Training CSV: `timestamp,gps_lat,gps_lon,gps_speed_ms,gps_heading,imu_accel_x,imu_accel_y,imu_accel_z,imu_gyro_x,imu_gyro_y,imu_gyro_z,encoder_pos,evento`

## Camera — critical notes

**IMPORTANT:** Use `rpicam-vid` for video recording, NOT `gst-launch + libcamerasrc`.
gst-launch produces very dark frames (brightness ~36) while rpicam-vid exposes correctly (~110).

```bash
# CORRECT — good exposure
LD_PRELOAD=~/streaming/arducam_fix.so rpicam-vid --width 2560 --height 800 \
  --framerate 15 --bitrate 500000 --codec h264 --profile baseline \
  --timeout 0 --nopreview --vflip --hflip -o output.h264

# WRONG — dark frames, broken auto-exposure
gst-launch-1.0 libcamerasrc ! ... ! openh264enc ! filesink  # DO NOT USE
```

Camera notes:
- Cameras mounted upside down → use `--vflip --hflip` (rpicam) or `videoflip method=rotate-180` (gst)
- LD_PRELOAD of arducam_fix.so is required for Camarray HAT
- First ~2 seconds of recording are warm-up (exposure stabilizing), skip frame 0-30
- OV9281 global shutter mono — poor low-light performance, record in daylight
- Stereo side-by-side: 2560x800 total, left 1280x800 | right 1280x800

## Running the brake server

```bash
sudo python3 pi/braking/servofreno_server.py
# → http://<PI_IP>:5000
```

Server is resilient: works with or without IMU/GPS connected.

## Setup a new Raspi

```bash
cd projects/asmile/config
sudo bash setup_new_raspi.sh
# Then reboot to activate I2C, UART3, SPI1 overlays
```

## Voce email (ereditata da Moving One Billion People)
Se scrivi/invii email per conto di Daniele, segui la voce in `../../shared/email-voce-daniele.md` (copia di `council/voce/email-pattern-antipattern.md`). Regole dure: no "FOUNDER&CEO"/Rinaldi Telai srl (liquidata); default daniele@movingonebillionpeople.org; firma "Con profonda gratitudine 🙏 Daniele MM"; niente invio autonomo su denaro/numeri/nuove relazioni/immagini di persone senza ok.

## Impara da ogni lavoro: pattern, antipattern, knowledge (Daniele 22/12/2026)
«ogni volta che fai cose e devi rifare o sono corrette impara». Vale per ogni agente, a fine di OGNI lavoro (non solo dopo una correzione di Daniele):
- **Rifatto o sbagliato** (Daniele corregge, una prova smentisce un'idea, un test o un rigioco fallisce, un bug mio) = ANTIPATTERN / da non fare piu':
  cosa, perche' e' successo, il controllo che ora lo ferma (test o script che fallisce senza la correzione). Stesso errore due volte = controllo, mai solo testo.
- **Giusto al primo colpo o confermato da Daniele** = PATTERN / da rifare: cosa ha funzionato e come lo si riconosce.
- **Dato nuovo** (misura, soglia, causa, comportamento di Daniele) = KNOWLEDGE, con la fonte (giro, secondo, file).
Dove: guida/freno/sterzo/stop -> `training/driving_patterns.md` (P/A/M); metodo di lavoro -> `python3 agents/palla.py bilancio --da <agente> --giusto .. --sbagliato ..`
(finisce in `agents/lezioni/<agente>.md`, da leggere prima di ogni lavoro); decisioni di Daniele -> `.collegio/DECISION_LOG.md`. Poi 2 righe a Daniele.
