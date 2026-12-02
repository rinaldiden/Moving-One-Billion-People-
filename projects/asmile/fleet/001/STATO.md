# 001 — stato fotografato 2026-12-02 16:11 dopo: rimontaggio 02/12: calib = ritocco R (dy 0), montaggio h 0,821 pitch +0,85, pitch dal file di montaggio in seg_ombra e piano fisso avoid, corridoio seg_ombra 15 m; .bak_20261202m; solo servizi in ombra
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
