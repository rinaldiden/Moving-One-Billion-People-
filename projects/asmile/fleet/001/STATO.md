# 001 — stato fotografato 2026-11-30 15:36 dopo: camere dirette 30 fps (flag /data/camere_dirette) + avoid --diretta 2 core + latenza emergenza 1,4 s + compensazione eta' immagine + regole filo strada/cose in alto - CANDIDATO, da validare su strada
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
