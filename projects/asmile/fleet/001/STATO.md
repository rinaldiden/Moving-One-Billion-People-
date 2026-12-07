# 001 — stato fotografato 2026-12-07 14:49 dopo: Asmile v1.1 installata in ombra (non comanda) + sterzo per epoca: centro 2440, dx 344, sx 4520, verso invertito, trasmissione 1:18,75; backup SD del 07/12 fatto prima
kernel: 6.12.75+rpt-rpi-2712
git sul Pi: 1967cbf 2026-05-13 fix: separate boot config for asmile (ov9281 dual cam, no arducam HAT)
overlay: si

## servizi attivi
asmile_health.service
camera_sync_lo.service
master_switch.service
safe_shutdown.service
sensor_hub.service
tailscaled.service
usb_encoder_bridge.service

## servizi abilitati al boot
asmile_health.service
camera_sync_lo.service
master_switch.service
safe_shutdown.service
sensor_hub.service
tailscaled.service
usb_encoder_bridge.service
