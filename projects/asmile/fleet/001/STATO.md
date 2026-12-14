# 001 — stato fotografato 2026-12-14 14:07 dopo: zeri sterzo 14/12 pomeriggio (zero riscivolato ~10 gradi): centro 7451, SX 2786, DX 12354 in /data/steering_limits e epoche (Pi vivo + root-ro); backup .pre_zeri_pomeriggio_20261214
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
