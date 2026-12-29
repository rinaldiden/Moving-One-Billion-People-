# 001 — stato fotografato 2026-12-29 17:39 dopo: Asmile v1.3.4a: PILOTA (video solo con la scheda aperta, D137), tensione batteria a master OFF (HUB_VESC), solo-camere a master OFF, app 0.13, correzioni a mano del 29/12 rese ufficiali (SC on, drop-in PILOTA, permessi, flag); freno e sterzo non toccati
kernel: 6.12.75+rpt-rpi-2712
git sul Pi: 1967cbf 2026-05-13 fix: separate boot config for asmile (ov9281 dual cam, no arducam HAT)
overlay: si

## servizi attivi
asmile-ble-chiavi-carica.service
asmile-ble-stato.service
asmile-camere-off.service
asmile-carico.service
asmile-interruttori.service
asmile-pilota-guardia.service
asmile-pilota.service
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
asmile-camere-off.service
asmile-carico.service
asmile-interruttori.service
asmile-pilota-guardia.service
asmile-pilota.service
asmile-scrittore-sd.service
asmile_health.service
camera_sync_lo.service
safe_shutdown.service
sensor_hub.service
tailscaled.service
usb_encoder_bridge.service
asmile-ble-chiavi-salva.timer
