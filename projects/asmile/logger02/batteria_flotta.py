#!/usr/bin/env python3
"""Stato di carica dei logger HW3 (logger02 e poi tutta la flotta di flotta.csv), coi colori del LED che respira.

Richiesta di Daniele 26/11/2026: «lo stato di carica del logger 02 e poi di tutti gli altri della flotta»; sul logger il LED
respira (deep breath) verde 3,6-4,2 V · arancione 3,3-3,6 V · rosso 3,1-3,3 V (da ricaricare). Stesse fasce di
firmware/main/logger02_led_logic.h: se cambi una soglia là, cambiala anche qui (VERDE_V, ARANCIO_V).

  python3 logger02/batteria_flotta.py              # tutti i logger di flotta.csv
  python3 logger02/batteria_flotta.py logger02     # uno solo

- UNA sola GET /api/stato alla A di ogni logger (la batteria è sulla A): niente /b, niente letture ripetute
  (regola 24/11: letture ripetute via proxy fanno cadere la A). Tailscale se c'è in flotta.csv, se no IP di casa.
- Tensione = quella VERA (taratura del firmware), media di 5 s. Il colore è quello che il LED sta mostrando
  (campo "led" dello stato); col firmware senza LED lo calcolo qui con le stesse fasce e lo scrivo "(calcolato)".
- Logger che non risponde = di solito DORME (deep sleep dopo 2 min fermo) o è fuori rete: scossone e riprova.
  Allora mostro l'ultima tensione nota dall'ultimo CSV IMU scaricato sul Mac (colonna batt_v), se c'è.
"""
from __future__ import annotations

import csv
import json
import sys
import urllib.request
from pathlib import Path

QUI = Path(__file__).resolve().parent
FLOTTA = QUI / "flotta.csv"
SCARICATI = QUI.parent / "asmile-loggers"          # dove asmile-logger-ingest deposita i dati (locale, mai su git)

VERDE_V, ARANCIO_V = 3.6, 3.3                      # = L02_LED_VERDE_V, L02_LED_ARANCIO_V
COLORE_ANSI = {"verde": "\033[32m", "arancione": "\033[33m", "rosso": "\033[31m", "spento": "\033[90m"}
FINE = "\033[0m"


def fascia(v: float | None) -> str:
    if v is None or v < 0.5:
        return "spento"
    return "verde" if v >= VERDE_V else "arancione" if v >= ARANCIO_V else "rosso"


def cosa_fare(colore: str) -> str:
    return {"verde": "carica", "arancione": "a metà", "rosso": "DA RICARICARE", "spento": "batteria non leggibile"}[colore]


def stato(host: str) -> dict | None:
    try:
        with urllib.request.urlopen(f"http://{host}/api/stato", timeout=8) as r:
            return json.load(r)
    except Exception:
        return None


def ultima_nota(nome: str) -> tuple[float, str] | None:
    """ultima batt_v non vuota nel CSV IMU più recente scaricato per questo logger (nome nel percorso)"""
    if not SCARICATI.is_dir():
        return None
    csvs = sorted((p for p in SCARICATI.rglob("*.csv") if nome in str(p) and "imu" in p.name.lower()),
                  key=lambda p: p.stat().st_mtime, reverse=True)
    for p in csvs[:5]:
        try:
            with p.open() as f:
                righe = [r for r in csv.DictReader(f) if (r.get("batt_v") or "").strip()]
            if righe:
                return float(righe[-1]["batt_v"]), p.name
        except Exception:
            continue
    return None


def main() -> int:
    solo = sys.argv[1] if len(sys.argv) > 1 else None
    with FLOTTA.open() as f:
        flotta = [r for r in csv.DictReader(f) if not solo or r["nome"] == solo]
    if not flotta:
        print(f"{solo} non è in {FLOTTA.name}")
        return 1
    da_ricaricare = 0
    for r in flotta:
        host = r.get("tailscale") or r["ip_a"]
        s = stato(host)
        imu = (s or {}).get("imu") or {}
        if s is None:
            nota = ultima_nota(r["nome"])
            if nota:
                v, fonte = nota
                c = fascia(v)
                print(f"{r['nome']:10s} non risponde (dorme o fuori rete) · ultima nota {v:.2f} V "
                      f"{COLORE_ANSI[c]}● {c}{FINE} ({fonte})")
                da_ricaricare += c == "rosso"
            else:
                print(f"{r['nome']:10s} non risponde (dorme o fuori rete): scossone e riprova · nessun dato scaricato")
            continue
        v = imu.get("batt_media_v") or None
        if not v and isinstance(imu.get("batteria_v"), (int, float)):
            v = imu["batteria_v"]
        c = imu.get("led") or fascia(v)
        calc = "" if imu.get("led") else " (calcolato)"
        tens = f"{v:.2f} V" if v else "  —   "
        print(f"{r['nome']:10s} {tens}  {COLORE_ANSI.get(c, '')}● {c}{FINE}{calc}  {cosa_fare(c)}")
        da_ricaricare += c == "rosso"
    if len(flotta) > 1:
        print(f"\n{len(flotta)} logger, {da_ricaricare} da ricaricare")
    return 0


if __name__ == "__main__":
    sys.exit(main())
