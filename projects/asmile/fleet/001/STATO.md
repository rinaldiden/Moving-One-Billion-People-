# 001 — stato fotografato 2026-12-10 17:32 dopo: Asmile v1.2.1: freno comandato dalle regole v1.2 via limiter (si accende con /data/asmile_comanda_ok e senza /data/limiter_ombra), sterzo in ombra, zeri 8150/3397/12877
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
