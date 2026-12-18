#!/bin/bash
# ═══════════════════════════════════════════════════════════
# Asmile Health Check — verifies all hardware post-boot
#
# Runs after boot to verify cam, IMU, GPS, encoder work.
# If critical failures are detected → sends a notification.
#
# Usage: sudo bash health_check.sh
# ═══════════════════════════════════════════════════════════

set -e

LOG="/var/log/asmile_health.log"

log() {
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $1" | tee -a "$LOG"
}

errors=0

# ─── IMU (I2C) ───
if i2cdetect -y 1 2>/dev/null | grep -q "68"; then
    log "OK: IMU MPU6050 found at 0x68"
else
    log "FAIL: IMU not found on I2C1"
    errors=$((errors + 1))
fi

# ─── GPS (UART3) ───
if [ -c /dev/ttyAMA3 ]; then
    log "OK: GPS UART3 device present"
else
    log "FAIL: /dev/ttyAMA3 not found"
    errors=$((errors + 1))
fi

# ─── Encoder (SPI1) ───
if [ -c /dev/spidev1.0 ]; then
    log "OK: SPI1 encoder device present"
else
    log "FAIL: /dev/spidev1.0 not found"
    errors=$((errors + 1))
fi

# ─── Camera ───
if [ -e /dev/video0 ]; then
    log "OK: Camera device /dev/video0 present"
else
    log "WARN: /dev/video0 not found (cam may need HAT)"
    # Not a critical failure — cam might not be mounted
fi

# ─── GPIO chip ───
if python3 -c "import lgpio; h=lgpio.gpiochip_open(4); lgpio.gpiochip_close(h)" 2>/dev/null; then
    log "OK: GPIO chip 4 accessible"
else
    log "FAIL: Cannot open gpiochip4"
    errors=$((errors + 1))
fi

# ─── Evaluate ───
if [ $errors -eq 0 ]; then
    log "HEALTH CHECK PASSED — all systems OK"
    exit 0
else
    log "HEALTH CHECK FAILED — $errors errors detected"

    /home/$(whoami)/asmile/deploy/notify.sh "Health check failed ($errors errors)." 2>/dev/null || true
    exit 1
fi
