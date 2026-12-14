# 001 — stato fotografato 2026-12-14 10:30 dopo: zeri sterzo 14/12 (encoder 1:5 richiuso): centro 6491, SX 1748, DX 11116 in /data/steering_limits e config/epoche_sterzo_001.json (Pi vivo + root-ro); backup .pre_zeri_20261214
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
