# 001 — stato fotografato 2026-12-01 14:35 dopo: usb_encoder_bridge meno CPU (15%->6%): lettura seriale a blocchi + scrive sterzo/ruota/posizione solo se cambiano o ogni 20 ms; wheel_cum a ogni riga; A/B su pty identico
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
