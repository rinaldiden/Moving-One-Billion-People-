# 001 — stato fotografato 2026-12-11 14:24 dopo: Asmile v1.2.2: freno comandato dalle regole v1.2 + sterzo di Asmile (servizio persistente, ATTIVO solo con /data/asmile_sterzo_ok, finche manca e in ombra)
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
