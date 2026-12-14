# 001 — stato fotografato 2026-12-14 18:12 dopo: Asmile v1.2.6: regole, sterzo e velocita' di riserva aggiornati, freno aggiornato; zeri sterzo 14/12
kernel: 6.12.75+rpt-rpi-2712
git sul Pi: 1967cbf 2026-05-13 fix: separate boot config for asmile (ov9281 dual cam, no arducam HAT)
overlay: si

## servizi attivi
asmile-carico.service
asmile-on-check.service
asmile_health.service
camera_sync_lo.service
safe_shutdown.service
sensor_hub.service
tailscaled.service
usb_encoder_bridge.service

## servizi abilitati al boot
asmile-carico.service
asmile-on-check.service
asmile_health.service
camera_sync_lo.service
safe_shutdown.service
sensor_hub.service
tailscaled.service
usb_encoder_bridge.service
