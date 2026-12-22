#!/usr/bin/env python3
"""Prepara i sorgenti di esp-sdr (commit fissato) per girare DENTRO esp_hosted sul C6 della JC. 22/12/2026.

genera.py <esp-sdr/main> <cartella di uscita>
- receiver.c: app_main di esp-sdr (NVS, event loop, Wi-Fi da zero, USB) tolto: lo ha già fatto esp_hosted;
  resta esp_sdr_hosted_serve() che serve i comandi.
- chip.h: si riserva SOLO il blocco della cattura a raffiche (0x40840000-0x40860000, SRAM owner bit 0x400).
  esp-sdr riserva anche 0x40820000 per il modo continuo (anello, SPEC): qui il modo continuo non c'è
  (stub in sdr_hosted.c) e quel blocco resta a esp_hosted.
- sram_guard.ld: niente codice o dati fissi dentro il blocco della cattura.
Se un pezzo atteso non c'è più (esp-sdr cambiato) si ferma: niente patch a metà.
"""
import sys
from pathlib import Path

src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)


def sostituisci(testo, vecchio, nuovo, dove):
    if testo.count(vecchio) != 1:
        sys.exit(f"genera.py: in {dove} non trovo una volta sola:\n{vecchio}")
    return testo.replace(vecchio, nuovo)


r = (src / "families/c5_c6_c61/receiver.c").read_text()
inizio = r.index("void app_main(void) {")
fine_marca = "    burst_serial_init();\n    burst_serial_serve(handle_command);\n}\n"
fine = r.index(fine_marca, inizio) + len(fine_marca)
r = r[:inizio] + (
    "/* esp_hosted ha già NVS, event loop e Wi-Fi: qui solo il servizio dei comandi (sdr_hosted.c). */\n"
    "void esp_sdr_hosted_serve(void) {\n"
    "    burst_serial_init();\n"
    "    burst_serial_serve(handle_command);\n"
    "}\n") + r[fine:]
(out / "receiver_hosted.c").write_text(r)

c = (src / "targets/esp32c6/chip.h").read_text()
c = sostituisci(c, "SOC_RESERVE_MEMORY_REGION(0x40820000, 0x40860000, c6_rf_dump);",
                "SOC_RESERVE_MEMORY_REGION(0x40840000, 0x40860000, c6_rf_dump); /* solo raffiche */", "chip.h")
if "#define IQ_BUFFER      ((uint32_t *)0x40840000)" not in c:
    sys.exit("genera.py: IQ_BUFFER non e' piu' a 0x40840000: il blocco riservato va rifatto")
(out / "chip.h").write_text(c)

(out / "sram_guard.ld").write_text(
    'ASSERT(_iram_end <= 0x40840000, "C6 cattura sopra IRAM")\n'
    'ASSERT(_data_end <= 0x40840000, "C6 cattura sopra data")\n'
    'ASSERT(_bss_end <= 0x40840000, "C6 cattura sopra BSS")\n')

(out / "build_version.h").write_text(
    '#pragma once\n#define ESP_SDR_VERSION_RECORD '
    '"ESP-SDR-VERSION:{\\"rev\\":\\"3ab3b65\\",\\"variante\\":\\"esp_hosted-jc\\"}"\n')
print("genera.py: ok ->", out)
