#!/usr/bin/env python3
"""estrai_manovre_logger.py — manovre dei LOGGER per il set (qualita' BASSA, mai mischiate con #001).
asmile-logger001: riusa gli eventi gia' estratti e passati dallo scettico (agents/registro_guide, unita asmile-logger001:
  frenate 'candidata_imu' da IMU con mapping assi 09/11 NON verificato con la ruota, sterzate da imbardata). Nessuna soglia nuova.
  Aggancio al video come training/eventi/logger_guide.py: ora di ogni fotogramma = mtime fine clip - (N-1-k)/15 (N = pacchetti
  contati da ffprobe). L'ora dell'evento nel registro ha risoluzione 1 s -> fotogramma +-15.
logger02 (dal 25/11 sera): velocita' = odometria visiva stereo A+B fusa con l'IMU (velocita_logger02.py, vel_<sess>.csv a 10 Hz),
  assi IMU da assi_imu_logger02.json. STESSE soglie di training/eventi/soglie_dalle_guide.py (#001), riscalate a 10 Hz:
  tratti in moto |v|>0.5 m/s per >5 s; frenata a<-0.3 m/s2 (SG 1.5 s) estesa finche' a<-0.1, durata>=1 s, calo>=0.5 m/s, v0>=0.7 m/s;
  sterzata |imbardata|>22 gradi/s con v>1 m/s per >=0.5 s (niente encoder sterzo: niente soglia di ampiezza manubrio, come logger001).
  Entra SOLO la manovra con velocita' affidabile su >=90% della finestra [inizio-1 s, fine]; le altre sono contate e scartate.
  Frenata: in piu' l'accelerometro (asse avanti, pendenza tolta dal Kalman) deve vedere >= meta' della decelerazione visiva
  (a 30-40 km/h la VO su punti lontani oscilla e inventa rallentamenti che l'IMU non vede: scartati e contati).
  Classe: niente freno automatico sul logger -> stop_umano (v1<2 km/h) o umano. Qualita' 'media' (o 'bassa' se la sessione ha avvisi).
Uscita: training/set_manovre/manovre_logger.csv
"""
import csv, datetime, glob, os, subprocess
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
import sys; sys.path.insert(0, os.path.join(ROOT, "logger", "depth"))
from registro_calib import sessione_di_calibrazione   # Daniele 05/12: il tabellone non e' un giro
REG = os.path.join(ROOT, "agents", "registro_guide")
LOG = os.path.join(ROOT, "asmile-loggers", "asmile-logger")
DATA = {"20261109_ride1050": ("2026-11-09", "clip_20261109_100554"), "20261109_ride1109": ("2026-11-09", "clip_20261109_100554")}


def clips(prefix):
    out = []
    for f in sorted(glob.glob(os.path.join(LOG, f"{prefix}_*.h264"))):
        o = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets",
                            "-of", "csv=p=0", f], capture_output=True, text=True).stdout.strip()
        if not o.isdigit(): continue           # clip illeggibile
        n = int(o)
        m = os.path.getmtime(f)
        out.append((m - (n - 1) / 15.0, m, n, f))
    return out


def logger02():
    """manovre di logger02 dalle velocita' fuse (vel_<sess>.csv); ritorna righe + conteggi degli scarti"""
    import sys
    sys.path.insert(0, HERE)
    import numpy as np
    from scipy.signal import savgol_filter
    from logger02_comune import WORK, frames, ora_vera
    HZ = 10.0
    ses = pd.read_csv(os.path.join(HERE, "velocita_logger02_sessioni.csv")).set_index("sessione")

    def runs(mask, gap):
        idx = np.where(mask)[0]
        if len(idx) == 0: return []
        cut = np.where(np.diff(idx) > gap)[0]
        return list(zip(idx[np.r_[0, cut + 1]], idx[np.r_[cut, len(idx) - 1]]))

    rows, scarti = [], {"frenate_v_non_affidabile": 0, "sterzate_v_non_affidabile": 0}
    for f in sorted(glob.glob(os.path.join(WORK, "vel_2*.csv"))):
        pref = os.path.basename(f)[4:-4]
        if sessione_di_calibrazione("logger02", pref): continue    # Daniele 05/12: il tabellone non e' un giro
        d = pd.read_csv(f)
        if len(d) < 100: continue
        qs = ses.loc[pref] if pref in ses.index else None
        qual = (qs.qualita if qs is not None and isinstance(qs.qualita, str) else "bassa")
        avv = qs.avvisi if qs is not None and isinstance(qs.avvisi, str) else ""
        cum = np.cumsum(d.v_ms.values) / HZ
        v = savgol_filter(cum, 5, 2, deriv=1, delta=1 / HZ)
        v15 = savgol_filter(cum, 15, 2, deriv=1, delta=1 / HZ)
        a = savgol_filter(cum, 15, 2, deriv=2, delta=1 / HZ)
        gz = savgol_filter(d.imbardata_dps.values, 5, 2)
        aff = d.affidabile.values.astype(bool)
        FA, cl = frames(pref, "A"); off_ora = ora_vera(pref)
        segs = [(i, j) for i, j in runs(np.abs(v) > 0.5, gap=100) if (j - i) / HZ > 5]

        def aggancio(k):
            tu = d.t_us_video.values[k]
            q = int(np.argmin(np.abs(FA[:, 0] - tu)))
            if abs(FA[q, 0] - tu) > 200000: return "", None
            return os.path.relpath(cl[FA[q, 3]], ROOT), int(FA[q, 2])

        def base(tipo, k, i, j):
            vid, fr = aggancio(k)
            tms = int(d.t_us_video.values[k] / 1000)
            ora = datetime.datetime.fromtimestamp(tms / 1000 + off_ora).isoformat(timespec="seconds") if off_ora else ""
            fa = float(aff[max(0, i - 10):j + 1].mean())
            return dict(unita="logger02", tipo=tipo, sessione=pref, t_ms=tms, ora=ora, chi="Daniele", video=vid, frame=fr,
                        meta_video="A = camera SINISTRA di logger02 (frame = indice nel clip A)", fonte_v="vo_stereo+imu",
                        qualita=qual, frazione_v_affidabile=round(fa, 2),
                        nota=("vel. odometria visiva stereo A+B + IMU (velocita_logger02.py); assi assi_imu_logger02.json" + (f"; {avv}" if avv else ""))), fa
        for i0, j0 in segs:
            for i, j in runs(a[i0:j0] < -0.3, gap=5):
                i += i0; j += i0
                while i > i0 and a[i - 1] < -0.1: i -= 1
                while j < j0 - 1 and a[j + 1] < -0.1: j += 1
                dur = (j - i) / HZ; v0 = float(v15[i]); v1 = float(v15[j])
                if dur < 1.0 or v0 - v1 < 0.5 or v0 < 0.7: continue
                r, fa = base("frenata", i, i, j)
                if fa < 0.9: scarti["frenate_v_non_affidabile"] += 1; continue
                dimu = float(-d.a_avanti_imu_ms2.values[i:j + 1].mean())
                conferma = dimu >= 0.5 * (v0 - v1) / dur      # l'accelerometro deve vedere almeno meta' della decelerazione visiva
                if not conferma: scarti["frenate_imu_non_conferma"] = scarti.get("frenate_imu_non_conferma", 0) + 1; continue
                r.update(classe="stop_umano" if v1 * 3.6 < 2.0 else "umano", v0_kmh=round(v0 * 3.6, 2), v1_kmh=round(v1 * 3.6, 2),
                         durata_s=round(dur, 2), dec_media=round((v0 - v1) / dur, 3), dec_picco=round(float(-a[i:j + 1].min()), 3),
                         spazio_m=round(float(np.clip(v[i:j + 1], 0, None).sum() / HZ), 2),
                         dec_imu_media=round(float(-d.a_avanti_imu_ms2.values[i:j + 1].mean()), 3),
                         imbardata_picco_dps=round(float(np.abs(gz[i:j + 1]).max()), 1))
                if rows and rows[-1]["tipo"] == "frenata" and rows[-1]["sessione"] == pref and rows[-1]["t_ms"] == r["t_ms"]: continue
                rows.append(r)
            m = np.zeros(len(d), bool); m[i0:j0] = (np.abs(gz[i0:j0]) > 22) & (v[i0:j0] > 1.0)
            for i, j in runs(m, gap=5):
                if (j - i) / HZ < 0.5: continue
                r, fa = base("sterzata", i, i, j)
                if fa < 0.9: scarti["sterzate_v_non_affidabile"] += 1; continue
                s_ = slice(i, j + 1); pk = int(np.argmax(np.abs(gz[s_])))
                r.update(classe="sterzata", v0_kmh=round(float(v[s_].mean() * 3.6), 2), durata_s=round((j - i) / HZ, 2),
                         imbardata_picco_dps=round(float(np.abs(gz[s_]).max()), 1),
                         verso="sinistra" if gz[i + pk] > 0 else "destra",
                         curvatura_1_m=round(float(np.median(np.abs(gz[s_]) * np.pi / 180 / np.clip(v[s_], 0.5, None))), 3))
                rows.append(r)
    return rows, scarti


def main():
    rows = []
    cache = {}
    for tipo, fn in (("frenata", "frenate.csv"), ("sterzata", "sterzate.csv")):
        d = pd.read_csv(os.path.join(REG, fn))
        d = d[d.unita == "asmile-logger001"]
        for _, r in d.iterrows():
            data, pref = DATA.get(r.sess, (None, None))
            vid = fr = None
            if pref and isinstance(r.get("wall"), str):   # le sterzate nel registro non hanno l'ora: niente aggancio
                ep = datetime.datetime.fromisoformat(f"{data}T{r.wall}").timestamp()
                if pref not in cache: cache[pref] = clips(pref)
                for t0, t1, n, f in cache[pref]:
                    if t0 <= ep <= t1:
                        vid = os.path.relpath(f, ROOT); fr = int(round((ep - t0) * 15)); break
            rows.append(dict(unita="asmile-logger001", tipo=tipo, sessione=r.sess, t_ms=r.t_ms0, ora=f"{data}T{r.get('wall', '')}" if data else "",
                             chi="Daniele", classe=r.get("classe", "sterzata" if tipo == "sterzata" else ""), video=vid or "", frame=fr, meta_video="sx (camera sinistra del file side-by-side)",
                             durata_s=r.get("dur_s"), dec_imu_media=r.get("a_imu_mean"), imbardata_picco_dps=r.get("gz_peak"),
                             fonte_v=r.get("fonte_v"), qualita=r.get("qualita", "bassa"), nota="registro_guide 13/11; aggancio video da mtime clip +-1 s"))
    n1 = len(rows)
    print(n1, "manovre logger001;", sum(1 for r in rows if r["video"]), "con video")
    if os.path.exists(os.path.join(HERE, "velocita_logger02_sessioni.csv")):
        r2, sc = logger02()
        rows += r2
        print(len(r2), "manovre logger02 (", sum(1 for r in r2 if r["tipo"] == "frenata"), "frenate,",
              sum(1 for r in r2 if r["tipo"] == "sterzata"), "sterzate ); scartate:", sc)
    pd.DataFrame(rows).to_csv(os.path.join(HERE, "manovre_logger.csv"), index=False)


if __name__ == "__main__":
    main()
