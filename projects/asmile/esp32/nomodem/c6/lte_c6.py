#!/usr/bin/env python3
"""Celle LTE sentite dal C6 della JC (logger03/04) con esp-sdr — prova in casa, 22/12/2026. Solo ricezione.

esp-sdr sul C6 manda raffiche di I/Q (16 MS/s, 16380 campioni ~ 1 ms, con buchi in mezzo). Qui, sul Mac, in ogni
raffica si cercano i sincronismi LTE (PSS, ogni 5 ms; SSS nel simbolo prima, FDD) su tutta la griglia a 100 kHz che
la raffica copre: PSS -> N_ID_2, SSS -> N_ID_1 e sottotrama, PCI = 3*N_ID_1 + N_ID_2. La raffica dura 1 ms, il PSS
arriva ogni 5: circa una raffica su cinque lo contiene, per questo se ne prendono tante.

  python lte_c6.py --prova                       # controllo senza scheda (segnale LTE sintetico + solo rumore)
  python lte_c6.py --porta /dev/cu.usbserial-X --mhz 2140 2150 2160 --raffiche 40
  python lte_c6.py --porta ... --banda 1         # tutta la banda 1 discesa (2110-2170), passi di 10 MHz
  python lte_c6.py --porta ... --banda 7         # banda 7 discesa (2620-2690)

Il C6 aggancia il PLL da ~1950 a ~2850 MHz (esp-sdr docs/rx-controls.md): bande 1 e 7 sì, banda 3 (1800) no.
"""
import argparse
import sys
import time
import zlib

import numpy as np
from scipy.signal import resample_poly

FS_SDR = 16e6          # rate code 6 di esp-sdr
RATE_CODE = 6
FS_LTE = 1.92e6        # FFT 128: basta per PSS/SSS (62 sottoportanti attorno alla DC)
UP, DOWN = 3, 25       # 16 MS/s * 3/25 = 1.92 MS/s
NFFT = 128
CP = 9                 # prefisso ciclico normale dei simboli 1-6 a 1.92 MS/s
SOGLIA_PSS = 0.25      # correlazione normalizzata minima per tenere un PSS
SOGLIA_SSS = 4.0       # picco SSS / media degli altri 335 candidati (il rumore arriva a ~3)
BANDE = {1: (2110, 2170), 7: (2620, 2690)}


# --- sequenze LTE (3GPP 36.211 §6.11) ---
def _sottoportanti(d):
    """62 valori -> 128 celle di frequenza (DC esclusa), come PSS e SSS."""
    X = np.zeros(NFFT, complex)
    for n in range(62):
        k = n - 31 if n < 31 else n - 30
        X[k % NFFT] = d[n]
    return X


def pss_freq(n2):
    u = (25, 29, 34)[n2]
    n = np.arange(62)
    return np.where(n < 31, np.exp(-1j * np.pi * u * n * (n + 1) / 63),
                    np.exp(-1j * np.pi * u * (n + 1) * (n + 2) / 63))


def _msequenza(taps):
    x = [0, 0, 0, 0, 1]
    for i in range(26):
        x.append(sum(x[i + t] for t in taps) % 2)
    return 1 - 2 * np.array(x)


_S, _C, _Z = _msequenza((0, 2)), _msequenza((0, 3)), _msequenza((0, 1, 2, 4))


def sss_freq(n1, n2, sottotrama):
    qp = n1 // 30
    q = (n1 + qp * (qp + 1) // 2) // 30
    mp = n1 + q * (q + 1) // 2
    m0 = mp % 31
    m1 = (m0 + mp // 31 + 1) % 31
    n = np.arange(31)
    s0, s1 = _S[(n + m0) % 31], _S[(n + m1) % 31]
    c0, c1 = _C[(n + n2) % 31], _C[(n + n2 + 3) % 31]
    z0, z1 = _Z[(n + m0 % 8) % 31], _Z[(n + m1 % 8) % 31]
    d = np.empty(62)
    if sottotrama == 0:
        d[0::2], d[1::2] = s0 * c0, s1 * c1 * z0
    else:
        d[0::2], d[1::2] = s1 * c0, s0 * c1 * z1
    return d


PSS_T = [np.fft.ifft(_sottoportanti(pss_freq(i))) for i in range(3)]
for _p in PSS_T:
    _p /= np.linalg.norm(_p)
_BINS = np.array([(n - 31 if n < 31 else n - 30) % NFFT for n in range(62)])
def _sss_tab(n2):
    return np.array([sss_freq(n1, n2, sf) for n1 in range(168) for sf in (0, 5)])


SSS_TABS = [_sss_tab(i) for i in range(3)]


# --- ricerca ---
def _corr_norm(y, p):
    """|<p, y[t:t+128]>|^2 / |y[t:t+128]|^2 per ogni t (p già normalizzato)."""
    num = np.abs(np.correlate(y, p, mode="valid")) ** 2
    en = np.convolve(np.abs(y) ** 2, np.ones(NFFT), mode="valid")
    return num / np.maximum(en, 1e-12)


def _sss(y, t, n2):
    """PSS che inizia in t (senza CP): SSS nel simbolo prima. Ritorna (n1, sottotrama, qualità) o None."""
    ts = t - NFFT - CP
    if ts < 0:
        return None
    Yp = np.fft.fft(y[t:t + NFFT])[_BINS]
    Ys = np.fft.fft(y[ts:ts + NFFT])[_BINS]
    H = Yp / pss_freq(n2)                       # canale stimato sul PSS, vale anche per l'SSS accanto
    Ye = Ys * np.conj(H)
    m = np.abs(SSS_TABS[n2] @ Ye)
    i = int(np.argmax(m))
    altri = np.delete(m, i)
    q = m[i] / (np.mean(altri) + 1e-12)
    if q < SOGLIA_SSS:
        return None
    return i // 2, (0, 5)[i % 2], float(q)


def cerca(iq, fs=FS_SDR, griglia_khz=100, larghezza_mhz=6.5, cfo_khz=(-20, -10, 0, 10, 20)):
    """Una raffica a fs. Ritorna lista di dict: offset dal centro (MHz), PCI, correlazione, potenza (dB)."""
    t = np.arange(len(iq)) / fs
    trovate = []
    for off in np.arange(-larghezza_mhz, larghezza_mhz + 1e-9, griglia_khz / 1000):
        y0 = resample_poly(iq * np.exp(-2j * np.pi * off * 1e6 * t), UP, DOWN)
        tl = np.arange(len(y0)) / FS_LTE
        best = None
        for cfo in cfo_khz:
            y = y0 * np.exp(-2j * np.pi * cfo * 1e3 * tl)
            for n2 in range(3):
                c = _corr_norm(y, PSS_T[n2])
                i = int(np.argmax(c))
                if c[i] >= SOGLIA_PSS and (best is None or c[i] > best[0]):
                    best = (float(c[i]), n2, i, y, cfo)
        if best is None:
            continue
        cval, n2, i, y, cfo = best
        s = _sss(y, i, n2)
        if s is None:
            continue
        n1, sf, q = s
        p_db = 10 * np.log10(np.mean(np.abs(y[i:i + NFFT]) ** 2) + 1e-12)
        trovate.append(dict(off_mhz=round(float(off), 3), pci=3 * n1 + n2, corr=round(cval, 2),
                            sss_q=round(q, 1), sottotrama=sf, cfo_khz=cfo, db=round(float(p_db), 1)))
    # la stessa cella si vede anche sui raster accanto (±100-300 kHz, a volte con un PCI sbagliato): tieni la più
    # forte per finestra. Due celle sulla stessa portante (siti diversi) escono in raffiche diverse, non nella stessa.
    trovate.sort(key=lambda d: -d["corr"])
    tenute = []
    for d in trovate:
        if not any(abs(d["off_mhz"] - e["off_mhz"]) < 0.35 for e in tenute):
            tenute.append(d)
    return tenute


# --- esp-sdr via UART (docs/protocol.md) ---
class EspSdr:
    def __init__(self, porta, baud=2_000_000):
        import serial
        self.s = serial.Serial(porta, baud, timeout=3)
        self.s.reset_input_buffer()
        nonce = str(int(time.time()) % 100000)
        self.s.write(f"SYNC {nonce}\n".encode())
        fine = time.time() + 5
        while time.time() < fine:
            if self.s.readline().decode(errors="replace").strip() == f"SYNC {nonce}":
                return
        raise SystemExit(f"STOP: nessuna risposta SYNC da {porta}. Fili TX/RX incrociati? C6 fuori dal boot (IO9 libero)?")

    def cmd(self, riga):
        self.s.write((riga + "\n").encode())
        r = self.s.readline().decode(errors="replace").strip()
        if r.startswith("ERR"):
            raise RuntimeError(f"{riga} -> {r}")
        return r

    def cattura(self, n=16380):
        r = self.cmd(f"CAP16 {n} {RATE_CODE}")
        _, ns, crc, _us = r.split()
        ns = int(ns)
        raw = self.s.read(ns * 2)
        if len(raw) != ns * 2 or f"{zlib.crc32(raw):08x}" != crc.lower().zfill(8):
            raise RuntimeError("raffica corrotta (CRC)")
        v = np.frombuffer(raw, np.int8).astype(np.float32)
        return v[0::2] - 1j * v[1::2]            # esp-sdr manda (I, -Q)


def _somma(righe, f, iq):
    for d in cerca(iq):
        k = (round(f + d["off_mhz"], 1), d["pci"])
        e = righe.setdefault(k, dict(volte=0, corr=0, db=-99, cfo=d["cfo_khz"]))
        e["volte"] += 1
        e["corr"] = max(e["corr"], d["corr"])
        e["db"] = max(e["db"], d["db"])


def _tabella(righe):
    print("\n   MHz   PCI  volte  corr  dB(rel)  cfo kHz")
    for (fm, pci), e in sorted(righe.items(), key=lambda kv: -kv[1]["volte"]):
        if e["volte"] >= 2:               # una sola volta = probabile falso
            print(f"{fm:7.1f} {pci:5d} {e['volte']:6d} {e['corr']:5.2f} {e['db']:8.1f} {e['cfo']:8d}")


def scansiona(sdr, mhz, raffiche):
    print(sdr.cmd("INFO"))
    righe = {}
    for f in mhz:
        sdr.cmd(f"FREQ {f}")
        time.sleep(0.05)
        for _ in range(raffiche):
            try:
                iq = sdr.cattura()
            except RuntimeError as e:
                print("  ", e)
                continue
            _somma(righe, f, iq)
        print(f"  {f} MHz: fatto")
    _tabella(righe)
    sdr.cmd("RELEASE")


# --- file della scansione fatta dal logger (logger02_lte.c): "LTEIQ1 ...\n" poi "B <MHz> <n> <us>\n" + 2n byte ---
def leggi_file(percorso):
    with open(percorso, "rb") as fh:
        testa = fh.readline().decode(errors="replace").strip()
        if not testa.startswith("LTEIQ1"):
            raise SystemExit(f"{percorso}: non e' un file LTEIQ1")
        print(testa)
        while True:
            r = fh.readline()
            if not r:
                return
            _, f, n, _us = r.decode().split()
            v = np.frombuffer(fh.read(int(n) * 2), np.int8).astype(np.float32)
            yield int(f), v[0::2] - 1j * v[1::2]


def analizza_file(percorso):
    righe, per_f = {}, {}
    for f, iq in leggi_file(percorso):
        _somma(righe, f, iq)
        per_f[f] = per_f.get(f, 0) + 1
    print("raffiche:", ", ".join(f"{f} MHz x{n}" for f, n in sorted(per_f.items())))
    _tabella(righe)


def dal_logger(host, mhz, raffiche, cartella="."):
    """POST /lte_scan, aspetta che il Wi-Fi torni, scarica il file e lo analizza."""
    import json
    import urllib.request
    url = f"http://{host}/lte_scan?conferma=si&n={raffiche}&mhz=" + ",".join(map(str, mhz))
    print(urllib.request.urlopen(urllib.request.Request(url, method="POST"), timeout=10).read().decode())
    print("il Wi-Fi del logger ora e' giu' (scansione + reset del C6): aspetto...")
    time.sleep(15)
    for _ in range(60):
        try:
            st = json.loads(urllib.request.urlopen(f"http://{host}/lte_stato", timeout=5).read())
            if st["fase"] in ("finita",) or st["fase"].startswith("errore"):
                break
        except OSError:
            pass
        time.sleep(10)
    else:
        raise SystemExit("il logger non e' tornato in 10 minuti")
    print(st)
    if not st.get("file"):
        raise SystemExit("nessun file")
    dest = f"{cartella}/{st['file']}"
    with urllib.request.urlopen(f"http://{host}/lte_iq?f={st['file']}", timeout=60) as r, open(dest, "wb") as fh:
        fh.write(r.read())
    print("scaricato", dest)
    analizza_file(dest)


# --- prova senza scheda ---
def _lte_sintetico(pci, durata_ms=12, snr_db=5, seme=1):
    rng = np.random.default_rng(seme)
    n1, n2 = divmod(pci, 3)
    simboli = []
    for slot in range(int(durata_ms * 2)):
        for sym in range(7):
            X = np.zeros(NFFT, complex)
            dati = (rng.choice([-1, 1], 72) + 1j * rng.choice([-1, 1], 72)) / np.sqrt(2)
            for j, k in enumerate(list(range(-36, 0)) + list(range(1, 37))):
                X[k % NFFT] = dati[j]
            if slot % 10 == 0 and sym in (5, 6):
                sf = 0 if slot % 20 == 0 else 5
                d = pss_freq(n2) if sym == 6 else sss_freq(n1, n2, sf)
                X[:] = 0
                X[_BINS] = d
            x = np.fft.ifft(X)
            cp = 10 if sym == 0 else 9
            simboli.append(np.concatenate([x[-cp:], x]))
    s = np.concatenate(simboli)
    s /= np.sqrt(np.mean(np.abs(s) ** 2))
    rumore = (rng.normal(size=len(s)) + 1j * rng.normal(size=len(s))) / np.sqrt(2) * 10 ** (-snr_db / 20)
    return s + rumore


def prova():
    ok = True
    off_mhz, cfo_hz, pci = 2.3, 7000, 37
    s = _lte_sintetico(pci)
    x = resample_poly(s, DOWN, UP)                       # 1.92 -> 16 MS/s
    t = np.arange(len(x)) / FS_SDR
    x = x * np.exp(2j * np.pi * (off_mhz * 1e6 + cfo_hz) * t)
    x += (np.random.default_rng(2).normal(size=len(x)) + 1j * np.random.default_rng(3).normal(size=len(x))) * 0.3
    # raffica di 16380 campioni che contiene il PSS dello slot 10 (sottotrama 5)
    t_pss = int((10 * 960 + 6 * 137 + 10) / FS_LTE * FS_SDR)
    iq = x[t_pss - 8000:t_pss - 8000 + 16380]
    r = cerca(iq.astype(np.complex64))
    giusta = [d for d in r if d["pci"] == pci and abs(d["off_mhz"] - off_mhz) <= 0.1]
    print(("ok  " if giusta else "NO  ") + f"cella sintetica PCI {pci} a +{off_mhz} MHz trovata: {giusta[:1]}")
    ok &= bool(giusta)
    sbagliate = [d for d in r if d["pci"] != pci]
    print(("ok  " if not sbagliate else "NO  ") + f"nessuna cella inventata accanto ({len(sbagliate)})")
    ok &= not sbagliate
    rum = np.random.default_rng(9)
    solo = (rum.normal(size=16380) + 1j * rum.normal(size=16380)).astype(np.complex64)
    r0 = cerca(solo)
    print(("ok  " if not r0 else "NO  ") + f"solo rumore: nessuna cella ({len(r0)})")
    ok &= not r0
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prova", action="store_true")
    ap.add_argument("--porta")
    ap.add_argument("--file", help="file lte_<n>.iq scaricato dal logger")
    ap.add_argument("--logger", help="IP o nome Tailscale del logger: fa la scansione col suo C6")
    ap.add_argument("--mhz", type=int, nargs="*")
    ap.add_argument("--banda", type=int, choices=sorted(BANDE))
    ap.add_argument("--raffiche", type=int, default=40)
    a = ap.parse_args()
    if a.prova:
        sys.exit(0 if prova() else 1)
    if a.file:
        return analizza_file(a.file)
    if not a.porta and not a.logger:
        ap.error("serve --porta, --logger, --file (o --prova)")
    mhz = a.mhz or []
    if a.banda:
        lo, hi = BANDE[a.banda]
        mhz += list(range(lo + 6, hi, 10))           # finestre di ±6,5 MHz, sovrapposte
    if not mhz:
        ap.error("serve --mhz o --banda")
    if a.logger:
        return dal_logger(a.logger, mhz, a.raffiche)
    scansiona(EspSdr(a.porta), mhz, a.raffiche)


if __name__ == "__main__":
    main()
