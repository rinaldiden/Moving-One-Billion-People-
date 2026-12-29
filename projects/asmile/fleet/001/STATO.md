# 001 — stato fotografato 2026-12-29 07:55 dopo: Asmile v1.3.2: corridoio senza giroscopio, guardia IMU/I2C nel hub, ble_stato nuovo, Bluetooth solo LE (R074); controllo IMU prima/durante/dopo; freno e sterzo non toccati
kernel: 6.12.75+rpt-rpi-2712
git sul Pi: 1967cbf 2026-05-13 fix: separate boot config for asmile (ov9281 dual cam, no arducam HAT)
overlay: si

## servizi attivi
asmile-ble-chiavi-carica.service
asmile-ble-stato.service
asmile-carico.service
asmile-interruttori.service
asmile-scrittore-sd.service
asmile_health.service
camera_sync_lo.service
safe_shutdown.service
sensor_hub.service
tailscaled.service
usb_encoder_bridge.service

## servizi abilitati al boot
asmile-ble-chiavi-carica.service
asmile-ble-stato.service
asmile-carico.service
asmile-interruttori.service
asmile-scrittore-sd.service
asmile_health.service
camera_sync_lo.service
safe_shutdown.service
sensor_hub.service
tailscaled.service
usb_encoder_bridge.service
asmile-ble-chiavi-salva.timer
