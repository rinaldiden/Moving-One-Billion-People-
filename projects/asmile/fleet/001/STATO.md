# 001 — stato fotografato 2026-12-10 15:07 dopo: Asmile v1.2 in ombra (non comanda): regole v1.2e (stop a terra), visione s4m dal maestro M3 in uso (c1 come ritorno), sterzo epoca 1:5, catena completa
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
