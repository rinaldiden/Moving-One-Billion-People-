# 001 — stato fotografato 2026-12-23 10:03 dopo: Asmile v1.2.13: sterzo (velocita' decisa da Asmile), regole, sensor_hub con thread I2C, ombra strada, notte; freno tenuto durante il deploy
kernel: 6.12.75+rpt-rpi-2712
git sul Pi: 1967cbf 2026-05-13 fix: separate boot config for asmile (ov9281 dual cam, no arducam HAT)
overlay: si

## servizi attivi
asmile-carico.service
asmile-interruttori.service
asmile-on-check.service
asmile-scrittore-sd.service
asmile_health.service
camera_sync_lo.service
safe_shutdown.service
sensor_hub.service
tailscaled.service
usb_encoder_bridge.service

## servizi abilitati al boot
asmile-carico.service
asmile-interruttori.service
asmile-on-check.service
asmile-scrittore-sd.service
asmile_health.service
camera_sync_lo.service
safe_shutdown.service
sensor_hub.service
tailscaled.service
usb_encoder_bridge.service
