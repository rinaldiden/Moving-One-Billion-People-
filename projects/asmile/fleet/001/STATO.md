# 001 — stato fotografato 2026-12-03 16:42 dopo: Asmile depth fine4 -> fine4_v3d in ombra (impara il lontano: >25 m visti <10 m 36%->7,8%; esame metro 1,7%); PASSA parziale asmile-occhio, ALLOW con condizioni asmile-sicurezza; prova catena sul Pi 0 errori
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
