# 001 — stato fotografato 2026-12-01 21:27 dopo: freno: PWM del GPIO12 cercato per indirizzo (pwm@98000). Con la ventola montata pwmchip0 = PWM ventola (pwm@9c000): impulsi del freno finivano li', servo fermo. Sul Pi solo la patch sul suo hw.py del 25/11 (live + root-ro, .bak_20261201); stesso fix nel repo e negli script officina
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
