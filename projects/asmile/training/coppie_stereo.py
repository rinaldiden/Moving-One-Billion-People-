#!/usr/bin/env python3
"""coppie_stereo.py — UNA funzione comune per abbinare sinistra/destra delle sessioni di #001 sul Mac (09/12).

Perche': su alcune sessioni (03/12 173452, 114254, 171330; 07/12) la camera destra e' partita un fotogramma prima della
sinistra, quindi il fotogramma N sinistro = N+1 destro. Gli orari di scatto (sensor_ts_ns in frames_*.csv) invece sono
sincronizzati (mediana 0,03 ms). Gli strumenti offline che abbinavano per INDICE mettevano insieme istanti diversi
(66,7 ms di differenza = a 15 km/h la scena si e' spostata di 28 cm, e la disparita' e' sbagliata).

Regola, la stessa di bordo (pi/autonomous/asmile/camere.py, Replay e SYNC_MAX_NS):
  per ogni fotogramma sinistro k si prende il destro con lo scatto piu' vicino; la coppia e' valida solo se i due scatti
  distano meno di 5 ms. Differenza dal Replay: qui la ricerca e' su tutta la serie (searchsorted, gli scatti crescono),
  non solo in k-3..k+3, cosi' regge anche sfasamenti piu' grandi di 3 fotogrammi; dove il Replay trova una coppia
  questa funzione trova la stessa.

Indice video = riga del CSV (riga 0 = primo fotogramma decodificato del .h264), come in Replay.

Uso da riga di comando:  python3 training/coppie_stereo.py <sessione> [...]   -> sfasamento per tratto
"""
import csv
import json
import os
import subprocess
import sys

import numpy as np

SYNC_MAX_NS = 5_000_000          # come camere.py: coppia valida se gli scatti distano meno di 5 ms
W, H = 1280, 800                 # OV9281 di #001
LOG001 = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "asmile-loggers", "asmile-001"))


def cartella_sessione(sessione):
    """accetta il nome (session_2026...) o il percorso; restituisce il percorso della cartella con i frames_*.csv."""
    s = sessione.rstrip("/")
    if os.path.isdir(s):
        return s
    p = os.path.join(LOG001, os.path.basename(s))
    if os.path.isdir(p):
        return p
    raise FileNotFoundError(sessione)


def video_sessione(sessione):
    """(video_left, video_right) della sessione, nei due formati usati sul Mac; None se non ci sono."""
    s = cartella_sessione(sessione)
    for vl, vr in ((s + "_left.h264", s + "_right.h264"),
                   (os.path.join(s, "video_left.h264"), os.path.join(s, "video_right.h264"))):
        if os.path.exists(vl) and os.path.exists(vr):
            return vl, vr
    return None


def leggi_ts(sessione, cam):
    """righe valide di frames_<cam>.csv: (t_ms, sensor_ts_ns) come array int64, in ordine di riga (= indice video)."""
    f = os.path.join(cartella_sessione(sessione), f"frames_{cam}.csv")
    t, ts = [], []
    with open(f, errors="ignore") as fh:
        for r in csv.DictReader(fh):
            a, b = (r.get("t_ms") or "").strip(), (r.get("sensor_ts_ns") or "").strip()
            if not (a.lstrip("-").isdigit() and b.isdigit()):
                break                                    # riga troncata in fondo (sessione interrotta): mi fermo
            t.append(int(a)); ts.append(int(b))
    return np.array(t, np.int64), np.array(ts, np.int64)


def abbina(tsL, tsR, max_ns=SYNC_MAX_NS):
    """per ogni sinistro k: (jR[k], dts[k]) = indice del destro con lo scatto piu' vicino e scarto in ns.
    jR[k] = -1 se il piu' vicino dista max_ns o piu' (coppia NON valida, come a bordo)."""
    tsL = np.asarray(tsL, np.int64); tsR = np.asarray(tsR, np.int64)
    if len(tsR) == 0 or len(tsL) == 0:
        return np.full(len(tsL), -1, np.int64), np.full(len(tsL), 1 << 62, np.int64)
    ordine = np.argsort(tsR, kind="stable")             # di solito gia' crescente; per sicurezza
    tsRs = tsR[ordine]
    p = np.searchsorted(tsRs, tsL)
    a = np.clip(p - 1, 0, len(tsRs) - 1); b = np.clip(p, 0, len(tsRs) - 1)
    da, db = np.abs(tsL - tsRs[a]), np.abs(tsRs[b] - tsL)
    jj = np.where(db < da, b, a)
    dts = np.minimum(da, db)
    jR = ordine[jj].astype(np.int64)
    jR[dts >= max_ns] = -1
    return jR, dts


class Coppie:
    """abbinamento di una sessione: c.jR[k] = destro del sinistro k (-1 = scartato), c.t[k] = t_ms del sinistro."""

    def __init__(self, sessione, max_ns=SYNC_MAX_NS):
        self.sessione = cartella_sessione(sessione)
        self.t, self.tsL = leggi_ts(self.sessione, "left")
        self.tR, self.tsR = leggi_ts(self.sessione, "right")
        self.jR, self.dts = abbina(self.tsL, self.tsR, max_ns)
        self.valide = self.jR >= 0

    def destro(self, k):
        """indice del fotogramma destro da usare col sinistro k, o -1."""
        return int(self.jR[k]) if 0 <= k < len(self.jR) else -1

    def sinistro_di_t(self, t_ms):
        """il sinistro con t_ms piu' vicino (per chi lavora per orario dei sensori)."""
        return int(np.argmin(np.abs(self.t - int(t_ms))))

    def sfasamento(self):
        """array off[k] = jR[k]-k per le coppie valide (0 = indice giusto), np.nan dove scartata."""
        off = (self.jR - np.arange(len(self.jR))).astype(float)
        off[~self.valide] = np.nan
        return off

    def tratti(self):
        """tratti consecutivi con lo stesso sfasamento: lista di dict(da, a, n, off) (off=None = coppie scartate)."""
        off = self.sfasamento(); out = []
        k = 0
        while k < len(off):
            v = off[k]; j = k
            while j + 1 < len(off) and ((np.isnan(v) and np.isnan(off[j + 1])) or off[j + 1] == v):
                j += 1
            out.append(dict(da=k, a=j, n=j - k + 1, off=None if np.isnan(v) else int(v),
                            t_ms_da=int(self.t[k]), t_ms_a=int(self.t[j])))
            k = j + 1
        return out

    def riassunto(self):
        off = self.sfasamento(); n = len(off)
        val = ~np.isnan(off)
        dms = self.dts[self.valide] / 1e6
        return dict(sessione=os.path.basename(self.sessione), n_sinistri=int(n), n_destri=int(len(self.tsR)),
                    coppie_valide=int(val.sum()), scartate=int(n - val.sum()),
                    sfasate=int(np.sum(val & (off != 0))), pct_sfasate=round(100.0 * np.sum(val & (off != 0)) / max(1, n), 1),
                    offset_visti={str(int(o)): int(np.sum(off == o)) for o in np.unique(off[val])},
                    scarto_ms_mediana=round(float(np.median(dms)), 3) if len(dms) else None,
                    scarto_ms_max=round(float(np.max(dms)), 3) if len(dms) else None,
                    tratti=[x for x in self.tratti()])


def _ffmpeg(v):
    return subprocess.Popen(["ffmpeg", "-nostdin", "-loglevel", "quiet", "-f", "h264", "-i", v, "-fps_mode", "passthrough",
                             "-pix_fmt", "gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)


def conta_fotogrammi(video):
    """numero di fotogrammi del .h264 (ffprobe, conta i pacchetti: pochi secondi)."""
    r = subprocess.run(["ffprobe", "-v", "error", "-f", "h264", "-count_packets", "-select_streams", "v:0",
                        "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", video], capture_output=True, text=True)
    try:
        return int(r.stdout.strip().split()[0])
    except (ValueError, IndexError):
        return None


TOLL_RIGHE = 3   # righe CSV in piu'/meno rispetto ai fotogrammi del video oltre cui il CSV NON indicizza il video


def csv_indicizza_video(sessione):
    """True se le righe dei frames_*.csv corrispondono ai fotogrammi dei video (registratore di dicembre: video = righe-2).
    False sulle sessioni col registratore vecchio/orologio finto (es. 30/10 180026_*: 1300-2000 fotogrammi video in piu'):
    li' l'orario del CSV non dice quale fotogramma e', e la coppia non si puo' fare. None se mancano i video."""
    vv = video_sessione(sessione)
    if vv is None:
        return None
    c = Coppie(sessione)
    nl, nr = conta_fotogrammi(vv[0]), conta_fotogrammi(vv[1])
    if nl is None or nr is None:
        return None
    # video piu' corto del CSV = coda troncata (scarico/streaming interrotto, stessa perdita sui due lati): l'inizio resta
    # allineato e va bene. Video piu' LUNGO del CSV = fotogrammi senza riga: non si sa quali, la coppia non si fa.
    return nl <= len(c.tsL) + TOLL_RIGHE and nr <= len(c.tsR) + TOLL_RIGHE


def _scorri(vA, vB, mappa, voglio):
    """legge i due video una volta: per ogni fotogramma i di A (in ordine) con mappa[i] >= 0 restituisce (i, mappa[i], gA, gB).
    mappa cresce (gli scatti crescono), quindi B avanza soltanto."""
    pA, pB = _ffmpeg(vA), _ffmpeg(vB)
    jb, bb = -1, None
    ultimo = max(voglio) if voglio else len(mappa) - 1
    try:
        for i in range(len(mappa)):
            if i > ultimo:
                return
            ba = pA.stdout.read(W * H)
            if len(ba) < W * H:
                return
            j = int(mappa[i])
            if j < 0:
                continue
            while jb < j:
                b = pB.stdout.read(W * H)
                if len(b) < W * H:
                    return
                jb += 1; bb = b
            if jb != j or (voglio is not None and i not in voglio):
                continue
            yield i, j, np.frombuffer(ba, np.uint8).reshape(H, W), np.frombuffer(bb, np.uint8).reshape(H, W)
    finally:
        pA.kill(); pB.kill()


def mappa_destro(sessione, max_ns=SYNC_MAX_NS):
    """per ogni fotogramma DESTRO i (il video 'right' = riferimento di dataset e etichette): indice del sinistro con lo scatto
    piu' vicino, -1 se oltre 5 ms."""
    _, tsL = leggi_ts(sessione, "left"); _, tsR = leggi_ts(sessione, "right")
    jL, _ = abbina(tsR, tsL, max_ns)
    return jL


def coppie_destro(sessione, voglio=None, max_ns=SYNC_MAX_NS, video=None, controlla=True):
    """genera (i_destro, j_sinistro, img_right, img_left), indicizzato sul video 'right' come i dataset (frame = indice right).
    Sostituisce enumerate(zip(fotogrammi(right), fotogrammi(left))). voglio: indici destri da restituire (None = tutti).
    video: (v_right, v_left) se diversi da video_sessione(). controlla: rifiuta le sessioni dove il CSV non indicizza i video.
    Solleva FileNotFoundError senza frames_*.csv, ValueError se il CSV non indicizza i video: in entrambi i casi niente coppie
    (mai per indice)."""
    if video is None:
        vv = video_sessione(sessione)
        if vv is None:
            raise FileNotFoundError(f"video di {sessione}")
        video = (vv[1], vv[0])
    if controlla and csv_indicizza_video(sessione) is False:
        raise ValueError(f"{os.path.basename(sessione)}: frames_*.csv non corrisponde ai fotogrammi dei video, coppie non affidabili")
    m = mappa_destro(sessione, max_ns)
    want = None if voglio is None else set(int(x) for x in voglio)
    yield from _scorri(video[0], video[1], m, want)


def leggi_coppie(sessione, voglio=None, max_ns=SYNC_MAX_NS):
    """genera (k_sinistro, j_destro, t_ms, img_right, img_left), indicizzato sul video 'left' (come camere.Replay).
    voglio: indici sinistri da restituire (None = tutti). Coppie scartate saltate."""
    c = Coppie(sessione, max_ns)
    vv = video_sessione(sessione)
    if vv is None:
        raise FileNotFoundError(f"video di {sessione}")
    want = None if voglio is None else set(int(x) for x in voglio)
    for k, j, gl, gr in _scorri(vv[0], vv[1], c.jR, want):
        yield k, j, int(c.t[k]), gr, gl


def _sessione_e_lato(video):
    """dal percorso del video: (cartella con frames_*.csv, 'left'|'right')."""
    b = os.path.basename(video)
    for lato in ("right", "left"):
        if b.endswith(f"_{lato}.h264"):
            return video[:-len(f"_{lato}.h264")], lato
        if b == f"video_{lato}.h264":
            return os.path.dirname(video), lato
    raise ValueError(f"non riconosco il lato del video {video}")


def zip_coppie(vA, vB, max_ns=SYNC_MAX_NS, controlla=True):
    """SOSTITUTO di zip(gray_frames(vA), gray_frames(vB)) per i video di #001: per OGNI fotogramma i di vA restituisce
    (gA, gB) dove gB e' il fotogramma di vB con lo scatto piu' vicino (frames_*.csv), oppure (gA, None) se oltre 5 ms.
    L'indice di enumerate() resta quello di vA come prima; chi chiama salta le coppie con None.
    Solleva FileNotFoundError senza frames_*.csv e ValueError se il CSV non indicizza i video: mai coppie per indice."""
    dA, lA = _sessione_e_lato(vA); dB, lB = _sessione_e_lato(vB)
    if lA == lB:
        raise ValueError("vA e vB sono lo stesso lato")
    if controlla and csv_indicizza_video(dA) is False:
        raise ValueError(f"{os.path.basename(dA)}: frames_*.csv non corrisponde ai fotogrammi dei video, coppie non affidabili")
    _, tsA = leggi_ts(dA, lA); _, tsB = leggi_ts(dB, lB)
    m, _ = abbina(tsA, tsB, max_ns)
    pA, pB = _ffmpeg(vA), _ffmpeg(vB)
    jb, bb = -1, None
    try:
        i = -1
        while True:
            ba = pA.stdout.read(W * H)
            if len(ba) < W * H:
                return
            i += 1
            gA = np.frombuffer(ba, np.uint8).reshape(H, W)
            j = int(m[i]) if i < len(m) else -1
            if j < 0:
                yield gA, None; continue
            while jb < j:
                b = pB.stdout.read(W * H)
                if len(b) < W * H:
                    return
                jb += 1; bb = b
            yield gA, (np.frombuffer(bb, np.uint8).reshape(H, W) if jb == j else None)
    finally:
        pA.kill(); pB.kill()


def main():
    out = []
    for s in sys.argv[1:]:
        try:
            r = Coppie(s).riassunto()
        except Exception as e:                              # sessione senza csv o vuota
            r = dict(sessione=os.path.basename(s.rstrip("/")), errore=str(e))
        out.append(r)
        print(json.dumps({k: v for k, v in r.items() if k != "tratti"}))
        for t in r.get("tratti", [])[:20]:
            print("   ", t)
    return out


if __name__ == "__main__":
    main()
