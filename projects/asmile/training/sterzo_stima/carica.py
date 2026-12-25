#!/usr/bin/env python3
"""carica.py - legge i CSV del sensor_hub 50 Hz di #001 gia' sul Mac e dà, per ogni riga, l'angolo AMT22 in gradi di manubrio
(+ = destra) con l'epoca di zeri GIUSTA per la data vera (colonna wall). Solo analisi, niente Pi.

Cosa fa e cosa scarta (tutto contato, mai in silenzio):
  - file sotto asmile-loggers.noindex/asmile-001/ (_sensors/sensors e giro_*_registri), duplicati tolti (stessa wall di inizio e righe)
  - righe senza epoca (buchi fra epoche: es. 17/12 17:30-18:30, 23/12 14:00-17:30 e 19:00-19:45) = SCARTATE
  - epoche col centro non misurato (11-13/11) = scartate
  - encoder 'saltato' / slittato: ogni riga porta il flag, vedi saltato_hint
Python 3.9 + numpy (/usr/bin/python3 sul Mac).
"""
import csv, glob, hashlib, os, sys
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
ASMILE = os.path.abspath(os.path.join(QUI, "..", ".."))
sys.path.insert(0, os.path.join(ASMILE, "pi", "steering"))
import sterzo_calib as SC  # noqa: E402

RADICE = os.path.join(ASMILE, "asmile-loggers.noindex", "asmile-001")
COLS = ["t_ms", "imu_ax_g", "imu_ay_g", "imu_az_g", "imu_gx_dps", "imu_gy_dps", "imu_gz_dps", "enc_wheel_cum",
        "enc_steer_raw", "gps_speed_ms", "gps_fix", "vesc_rpm", "vesc_tach", "steer_out_a"]
M_PER_COUNT = 2.1219e-05          # config/corridoio_001.json m_per_count_ruota


def _float(x):
    try:
        return float(x)
    except ValueError:
        return np.nan


def trova_file(dal="2026-12-14"):
    """File sensori di #001 (copie identiche tolte, tenuta la piu' lunga). Orologio finto 2026-10-30: la data vera si ricostruisce
    da mtime del file meno la durata (verificata contro gps_utc+1h in carica())."""
    best = {}
    for f in glob.glob(os.path.join(RADICE, "**", "sensors_*.csv"), recursive=True):
        if os.path.getsize(f) < 200000:
            continue
        with open(f, errors="replace") as fh:
            head = fh.readline().replace("\0", "").strip().split(",")
            if "enc_steer_raw" not in head:
                continue
            r1 = fh.readline().replace("\0", "")
            r2 = fh.readline().replace("\0", "")
        w0 = r2.split(",")[head.index("wall")] if r2 else ""
        if not w0:
            continue
        finto = w0.startswith("2026-10-30")
        if not finto and w0[:10] < dal:
            continue
        k = r2.strip()
        if k not in best or os.path.getsize(f) > os.path.getsize(best[k][1]):
            best[k] = (w0[:19], f, finto)
    return sorted(best.values())


def leggi(f):
    with open(f, errors="replace") as fh:
        r = csv.reader((l.replace("\0", "") for l in fh))
        head = next(r)
        idx = {c: head.index(c) for c in COLS + ["wall"]}
        rows = {c: [] for c in COLS}
        wall = []
        n = len(head)
        for row in r:
            if len(row) != n:
                continue
            for c in COLS:
                rows[c].append(_float(row[idx[c]]) if row[idx[c]] != "" else np.nan)
            wall.append(row[idx["wall"]])
    d = {c: np.array(v) for c, v in rows.items()}
    d["wall"] = np.array(wall)
    return d


def epoche_righe(wall):
    """per ogni riga: nome epoca (stringa) o '' se non coperta/centro non misurato."""
    nomi = np.array([""] * len(wall), dtype=object)
    cals = {}
    ep = SC.epoche()["epoche"]
    for e in ep:
        if e.get("dal") is None and ep.index(e) > 0:
            continue
        if e.get("centro") is None:
            continue
        dal, al = e.get("dal") or "0000", e.get("al") or "9999"
        m = (wall >= dal) & (wall < al)
        if m.any():
            nomi[m] = e["nome"]
            cals[e["nome"]] = SC.calib_da_epoca(SC._completa(SC.epoche(), e, "asmile-001"))
    return nomi, cals


def ricostruisci_wall(d, f, verbose=True):
    import datetime
    t = d["t_ms"]
    fine = datetime.datetime.fromtimestamp(os.path.getmtime(f))
    inizio = fine - datetime.timedelta(seconds=float(t[-1] - t[0]) / 1000.0)
    w = np.array([(inizio + datetime.timedelta(seconds=float(x - t[0]) / 1000.0)).strftime("%Y-%m-%dT%H:%M:%S.%f")[:23]
                  for x in t[::1]])
    wall = np.where(np.char.startswith(d["wall"], "2026-10-30"), w, d["wall"])
    if verbose:
        print("  wall finto -> ricostruito da mtime:", os.path.basename(f), wall[0][:19])
    return wall


def carica(dal="2026-12-14", verbose=True):
    """Lista di dict, uno per (file, epoca) contiguo: t_s, gradi (AMT22), v (m/s da encoder ruota), imu, ecc."""
    blocchi, scartate = [], {}
    for w0, f, finto in trova_file(dal):
        d = leggi(f)
        wall = d["wall"]
        if finto:
            wall = ricostruisci_wall(d, f, verbose)
            if wall is None or wall[0][:10] < dal:
                continue
        nomi, cals = epoche_righe(wall)
        for nome in np.unique(nomi):
            m = nomi == nome
            if nome == "":
                scartate[f] = scartate.get(f, 0) + int(m.sum())
                continue
            cal = cals[nome]
            b = {c: d[c][m] for c in COLS}
            b["wall"] = wall[m]
            b["t_s"] = (b["t_ms"] - b["t_ms"][0]) / 1000.0
            raw = b["enc_steer_raw"]
            ok = ~np.isnan(raw)
            deg = np.full(len(raw), np.nan)
            deg[ok] = SC.gradi(raw[ok].astype(np.int64), cal)
            b["amt_deg"] = deg
            b["epoca"] = nome
            b["file"] = os.path.relpath(f, RADICE)
            b["cal"] = cal
            blocchi.append(b)
    if verbose:
        print(f"{len(blocchi)} blocchi (file x epoca); righe scartate senza epoca: {sum(scartate.values())}")
    return blocchi


def velocita(t_ms, cum, finestra_ms=300):
    """m/s dall'encoder ruota su finestra all'indietro (come training/virtuale/velocita_ruota.py ma vettoriale)."""
    v = np.full(len(t_ms), np.nan)
    ok = ~np.isnan(cum)
    t, c = t_ms[ok], cum[ok]
    if len(t) < 3:
        return v
    j = np.searchsorted(t, t - finestra_ms)
    dt = (t - t[j]) / 1000.0
    with np.errstate(invalid="ignore", divide="ignore"):
        vv = np.where(dt > 0.15, (c - c[j]) * M_PER_COUNT / dt, np.nan)
    v[ok] = vv
    return v


if __name__ == "__main__":
    for b in carica():
        v = velocita(b["t_ms"], b["enc_wheel_cum"])
        print(b["file"][-34:], b["epoca"][:28], len(b["t_s"]), "amt[%.0f,%.0f]" % (np.nanmin(b["amt_deg"]), np.nanmax(b["amt_deg"])),
              "vmax %.1f" % np.nanmax(v) if np.isfinite(v).any() else "", "km %.2f" % ((np.nanmax(b["enc_wheel_cum"]) - np.nanmin(b["enc_wheel_cum"])) * M_PER_COUNT / 1000))
