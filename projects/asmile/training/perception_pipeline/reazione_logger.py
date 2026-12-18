#!/usr/bin/env python3
"""reazione_logger.py — D042 (Daniele 17/12): cosa fa chi guida nelle situazioni viste dai LOGGER (logger02), dalla IMU.

Aggiunge a ogni episodio di logger02 in 03_situations/episodi_situazioni.jsonl i campi
  reazione   ferma | si_ferma | frena | rallenta | curva_sx | curva_dx | (combinazioni "frena+curva_sx") | prosegue | None (niente IMU)
  decel_max  m/s2, positivo = rallenta (accelerazione in avanti filtrata 1 s, tolto il fondo lento di 20 s)
  gz_medio   dps, imbardata MEDIA nella finestra, + = curva a SINISTRA (vedi nota assi sotto)
  yaw_picco  dps, picco dell'imbardata filtrata 0,5 s (col segno)
  fermo      True se la bici sta ferma (vibrazioni quasi zero) per >= 80% della finestra (o >= 60% senza nulla di notevole)
  fermo_frac, imu_sessione, imu_nota
Gli episodi #001 (e asmile2 / logger001) NON vengono toccati: le loro righe restano uguali, byte per byte.

NOTA ASSI (importante): su logger02 la scheda A e' montata girata. Da fermo l'accelerometro legge +1 g su imu_x: la VERTICALE e'
imu_x, non imu_z. Quindi "gz" di questo script NON e' imu_gz_dps: e' l'imbardata vera (giroscopio proiettato sulla verticale).
Gli assi sono quelli gia' autocalibrati con l'odometria visiva (training/set_manovre/assi_imu_logger02.json: R_imu_to_bici, ISO 8855,
x avanti, y sinistra, z su; frenata = accelerazione x NEGATIVA). Verifica del segno (23-24/11, 4 sessioni con avanti affidabile):
segno accelerazione concorde con dv/dt visivo, angolo 0,1-4,6 gradi, correlazione 0,92 (2 sessioni), imbardata correlazione 0,99 e
guadagno 0,99 con la visione. Per ogni sessione si ricontrolla la verticale da fermo: se e' a >20 gradi dalla globale (rimontaggio)
la reazione NON si calcola (reazione=None, nota). Dopo il 25/11 NON c'e' una verifica visiva nuova (vedi CONFRONTO_LOGGER_001.md).

Solo CPU leggera, solo lettura di asmile-loggers/logger02/sensors_*.csv e clip_*_frames.csv. Mai SAM 3, mai Pi.
Si lancia dopo registro_situazioni.py (che riscrive il file); e' idempotente.
"""
import csv, datetime, glob, json, os, re, sys, tempfile
import numpy as np
import pandas as pd
from scipy.ndimage import uniform_filter1d

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))                 # projects/asmile
EPISODI = os.path.join(HERE, "03_situations", "episodi_situazioni.jsonl")
LOG02 = os.path.join(ROOT, "asmile-loggers", "logger02")
ASSI = os.path.join(ROOT, "training", "set_manovre", "assi_imu_logger02.json")

# soglie (le stesse si usano per #001 in confronto_logger_001.py: stessa regola, stessa lettura)
SOGLIA_FRENA = 0.7        # m/s2 (filtro 1 s). #001: dec_picco p10 = 0,65 su 289 frenate di Daniele (regole_da_daniele.json)
SOGLIA_RALLENTA = 0.4     # m/s2: rallenta ma non frena (#001 dec_media p10 = 0,26)
SOGLIA_CURVA_DPS = 22.0   # tassonomia: curva = |imbardata| > 22 gradi/s
PRE_S, POST_S, DUR_MAX_S = 1.5, 1.5, 6.0   # finestra = [t - 1,5 s, t + min(durata, 6 s) + 1,5 s] (come l'event-miner)
FERMO_VIB_G, FERMO_GYRO_DPS = 0.008, 0.4   # come assi_imu_logger02.fermi()
MAX_DEG_VERTICALE = 20.0
G = 9.80665


def _ts(pref):
    return datetime.datetime.strptime(pref, "%Y%m%d_%H%M%S").timestamp()


def indice_sensori():
    """{sessione_sensori: {pezzo: (path, t_min_us, t_max_us)}}"""
    idx = {}
    for f in sorted(glob.glob(os.path.join(LOG02, "sensors_*_*.csv"))):
        m = re.match(r"sensors_(\d{8}_\d{6})_(\d+)\.csv$", os.path.basename(f))
        if not m or os.path.getsize(f) < 100:
            continue
        try:
            t = pd.read_csv(f, usecols=["t_us"]).t_us.values
        except Exception:
            continue
        if len(t):
            idx.setdefault(m.group(1), {})[int(m.group(2))] = (f, int(t.min()), int(t.max()))
    return idx


_FR = {}


def frames_clip(pref, pezzo):
    """t_us dei fotogrammi del pezzo di clip (riga = indice del fotogramma 0-based)."""
    k = (pref, pezzo)
    if k not in _FR:
        p = os.path.join(LOG02, f"clip_{pref}_A_{pezzo}_frames.csv")
        try:
            _FR[k] = pd.read_csv(p, usecols=["t_us"]).t_us.values.astype(np.int64) if os.path.exists(p) else None
        except Exception:
            _FR[k] = None
    return _FR[k]


def sessione_sensori_per(pref, t_lo, t_hi, idx):
    """sessione sensori con nome piu' vicino (stesso giorno, <= 5 min) la cui IMU copre [t_lo, t_hi] us (+- 2 s).
    Tutte le sessioni ripartono da t~10 s: il solo orologio non basta, serve il nome vicino."""
    best = None
    for s, pezzi in idx.items():
        if s[:8] != pref[:8]:
            continue
        dn = abs(_ts(s) - _ts(pref))
        if dn > 300:
            continue
        lo = min(v[1] for v in pezzi.values()); hi = max(v[2] for v in pezzi.values())
        if lo - 2_000_000 <= t_lo and t_hi <= hi + 2_000_000 and (best is None or dn < best[0]):
            best = (dn, s)
    return best[1] if best else None


def vertical_global():
    R = np.array(json.load(open(ASSI))["R_imu_to_bici"], float)
    return R


def prepara_sessione(pezzi):
    """concatena i pezzi della sessione, calcola i segnali filtrati. Ritorna dict o (None, motivo)."""
    d = pd.concat([pd.read_csv(p[0], usecols=["t_us", "imu_ax_g", "imu_ay_g", "imu_az_g", "imu_gx_dps", "imu_gy_dps", "imu_gz_dps"])
                   for _, p in sorted(pezzi.items())]).dropna()
    d = d.drop_duplicates("t_us").sort_values("t_us").reset_index(drop=True)
    if len(d) < 200:
        return None, "IMU troppo corta"
    t = d.t_us.values.astype(np.int64)
    a = d[["imu_ax_g", "imu_ay_g", "imu_az_g"]].values.astype(float)
    g = d[["imu_gx_dps", "imu_gy_dps", "imu_gz_dps"]].values.astype(float)
    R = vertical_global()
    vib = pd.Series(np.linalg.norm(a, axis=1)).rolling(50, center=True, min_periods=25).std().values
    gv = pd.Series(np.linalg.norm(g, axis=1)).rolling(50, center=True, min_periods=25).std().values
    fermo = (vib < FERMO_VIB_G) & (gv < FERMO_GYRO_DPS)
    # assi = quelli globali autocalibrati (R). La verticale da fermo serve SOLO come allarme di rimontaggio: da fermo la bici
    # sta su un cavalletto/appoggio inclinato (4-12 gradi in dicembre) e non e' la verticale in marcia; l'inclinazione costante
    # entra nel fondo lento che si toglie. Il bias del giroscopio e' la mediana dei tratti fermi.
    nota = ""
    up = R[2] / np.linalg.norm(R[2])
    if fermo.sum() >= 500:
        upr = a[fermo].mean(axis=0); upr /= np.linalg.norm(upr)
        bias = np.median(g[fermo], axis=0)
        ang = float(np.degrees(np.arccos(np.clip(upr @ R[2], -1, 1))))
        if ang > MAX_DEG_VERTICALE:
            return None, f"verticale da fermo a {ang:.0f} gradi dalla globale: montaggio cambiato, assi non validi"
    else:
        bias = np.median(g, axis=0)
        nota = "nessuna sosta >=10 s: bias giroscopio = mediana"
    fwd = R[0] - (R[0] @ up) * up; fwd /= np.linalg.norm(fwd)
    af = (a @ fwd) * G                                             # m/s2, + = accelera in avanti
    base = pd.Series(af).rolling(1000, center=True, min_periods=100).median().values
    decel = -uniform_filter1d(af - base, 50)                       # filtro 1 s; + = rallenta
    yaw = uniform_filter1d((g - bias) @ up, 25)                    # filtro 0,5 s; + = sinistra
    return dict(t=t, decel=decel, yaw=yaw, fermo=fermo, nota=nota, vib=vib), None


def classifica(dmax, ypk, fermo_frac, inizio_fermo, fine_fermo, con_lato=True):
    """STESSA regola per logger02 (IMU) e #001 (ruota + giroscopio): confronto onesto. ypk con segno (+ sinistra)."""
    parti = []
    if fermo_frac >= 0.8 or (fermo_frac >= 0.6 and dmax < SOGLIA_RALLENTA and abs(ypk) < SOGLIA_CURVA_DPS):
        return "ferma"                                             # quasi sempre fermo e niente di notevole = non e' guida
    if inizio_fermo < 0.3 and fine_fermo > 0.7 and dmax >= SOGLIA_RALLENTA:      # deve davvero rallentare (un logger fermo che trema non 'si ferma')
        return "si_ferma"
    if dmax >= SOGLIA_FRENA:
        parti.append("frena")
    elif dmax >= SOGLIA_RALLENTA:
        parti.append("rallenta")
    if abs(ypk) >= SOGLIA_CURVA_DPS:
        parti.append(("curva_sx" if ypk > 0 else "curva_dx") if con_lato else "curva")
    return "+".join(parti) if parti else "prosegue"


def reazione_finestra(S, t0_us, dur_s):
    lo = t0_us - int(PRE_S * 1e6); hi = t0_us + int((min(dur_s, DUR_MAX_S) + POST_S) * 1e6)
    i, j = np.searchsorted(S["t"], [lo, hi])
    if j - i < 50:
        return None
    dec = S["decel"][i:j]; yaw = S["yaw"][i:j]; fer = S["fermo"][i:j]
    n1 = min(50, (j - i) // 3)
    fermo_frac = float(fer.mean())
    inizio_fermo = float(fer[:n1].mean()); fine_fermo = float(fer[-n1:].mean())
    dmax = float(dec.max())
    ipk = int(np.argmax(np.abs(yaw))); ypk = float(yaw[ipk])
    r = classifica(dmax, ypk, fermo_frac, inizio_fermo, fine_fermo)
    return dict(reazione=r, decel_max=round(dmax, 2), gz_medio=round(float(yaw.mean()), 1), yaw_picco=round(ypk, 1),
                fermo=bool(r == "ferma"), fermo_frac=round(fermo_frac, 2))


def main():
    righe = open(EPISODI).read().splitlines()
    idx = indice_sensori()
    cache, sess_cache = {}, {}
    out, n_l, n_ok, motivi = [], 0, 0, {}
    for riga in righe:
        e = json.loads(riga)
        if e.get("unita") != "logger02":
            out.append(riga)                                       # #001 e altri: riga identica
            continue
        n_l += 1
        for k in ("reazione", "decel_max", "gz_medio", "yaw_picco", "fermo", "fermo_frac", "imu_sessione", "imu_nota"):
            e.pop(k, None)
        e.update(reazione=None, decel_max=None, gz_medio=None, yaw_picco=None, fermo=None, fermo_frac=None, imu_sessione=None)
        m = re.match(r"clip_(\d{8}_\d{6})/A_(\d+)$", e.get("sessione", ""))
        motivo = None
        if not m:
            motivo = "nome sessione non riconosciuto"
        else:
            pref, pezzo = m.groups()
            fr = frames_clip(pref, pezzo)
            if fr is None or len(fr) == 0:
                motivo = "frames.csv della clip assente"
            else:
                ks = (pref, pezzo)
                if ks not in sess_cache:
                    sess_cache[ks] = sessione_sensori_per(pref, int(fr.min()), int(fr.max()), idx)
                ss = sess_cache[ks]
                if ss is None:
                    motivo = "sensori della sessione assenti o che non coprono la clip"
                else:
                    if ss not in cache:
                        cache[ss] = prepara_sessione(idx[ss])
                    S, mot = cache[ss]
                    if S is None:
                        motivo = mot
                    else:
                        fi = int(e.get("frame") or 0)
                        t0 = int(fr[fi]) if 0 <= fi < len(fr) else int(fr[0] + (e.get("t_ms") or 0) * 1000)
                        r = reazione_finestra(S, t0, float(e.get("durata_s") or 1.0))
                        if r is None:
                            motivo = "finestra IMU fuori dai dati"
                        else:
                            e.update(r); e["imu_sessione"] = ss
                            if S["nota"]:
                                e["imu_nota"] = S["nota"]
                            n_ok += 1
        if motivo:
            e["imu_nota"] = motivo
            motivi[motivo] = motivi.get(motivo, 0) + 1
        out.append(json.dumps(e, ensure_ascii=False, sort_keys=True))
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(EPISODI), suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        f.write("\n".join(out) + "\n")
    os.replace(tmp, EPISODI)
    print(f"reazione_logger: {n_ok}/{n_l} episodi logger02 con reazione dalla IMU")
    for k, v in motivi.items():
        print(f"  senza IMU ({v}): {k}")


if __name__ == "__main__":
    main()
