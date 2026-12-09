#!/usr/bin/env python3
"""amt22_spi_sterzo.py — #001: AMT22 dello sterzo letto in SPI DIRETTO dal Pi 5, almeno 1 kHz (dall'08/12 sull'uscita della 1:5).

Perche': il ponte Arduino (usb_encoder_bridge.py) da' lo sterzo a ~100 Hz utili per il loop: troppo lento per il controllo in
corrente a 400 Hz di sterzo_fluido_001.py ("perfetto" del 09/11). Gli hall restano alla VESC per la commutazione.

PROTOCOLLO (datasheet ufficiale Same Sky AMT22, rev. 09/12/2024, docs/datasheets/AMT22_V_datasheet.pdf, pag. 2-3):
  - SPI Mode 0 (CPOL 0, CPHA 0), parole da 8 bit, al massimo 2 MHz: qui 500 kHz di default (cavo in bici, margine).
  - lettura posizione: 2 byte 0x00 0x00. Risposta 16 bit: K1 K0 + 14 bit di posizione (encoder a 12 bit: i 2 bit bassi sono 0,
    teniamo comunque la scala a 14 bit = 0..16383 come il ponte Arduino, cosi' epoche, calib e /tmp/encoder_steer non cambiano).
  - tempi: TCLK >= 2,5 us fra CS basso e primo clock; TB >= 2,5 us fra i due byte; TR >= 3 us prima di rialzare CS;
    TCS >= 40 us fra due letture. Qui: UN messaggio SPI del kernel con 3 trasferimenti [0 byte + 3 us][1 byte + 3 us][1 byte + 3 us]:
    il CS resta basso per tutto il messaggio (lo gestisce il kernel) e le pause le fa il kernel (spi_transfer_delay_exec).
    Prima (amt22_reader.py) i due byte erano due xfer2 separati: il CS si rialzava in mezzo e la lettura non poteva funzionare.
  - checkbit: K1 = !(H5^H3^H1^L7^L5^L3^L1) (bit dispari), K0 = !(H4^H2^H0^L6^L4^L2^L0) (bit pari). Esempio del datasheet:
    0x61AB -> posizione 0x21AB = 8619, valida. Letture con checkbit sbagliati: SCARTATE (contate in n_err).
  - set zero: 0x00 0x70 (solo encoder single-turn; encoder FERMO; poi l'encoder si resetta: start-up 200 ms) -> amt22_set_zero_sterzo.py.
  - accensione: 200 ms di start-up con l'encoder FERMO.

FILE SCRITTI (scrittura atomica tmp+rename):
  /tmp/encoder_steer       intero 0..16383, STESSO FORMATO di oggi (sterzo_fluido_001.rd_enc lo legge com'e', mtime = istante)
  /tmp/encoder_steer_t     "pos t_monotonic t_boot_ms seq n_err pid" (il tempo della lettura; CLOCK_MONOTONIC come sensor_hub)
  /tmp/encoder_position    = sterzo (retro-compatibilita'), al massimo 50 Hz
  /data/sterzo_ultima_pos_<unita>.json  ultima posizione (sterzo_posizione.py), /tmp/sterzo_posizione_stato.json esito all'avvio
  /data/logging/encoder_spi_sterzo/*.jsonl  registro eventi (avvio, controllo posizione, errori, riepilogo ogni 10 s)
Se per piu' di 20 ms non arriva una lettura valida i file NON si aggiornano piu': diventano vecchi e sterzo_fluido si ferma
("encoder vecchio > 100 ms"). Salto impossibile fra due letture (> SALTO_MAX count in 1 ms): accettato solo se confermato dalla
lettura dopo (non e' un controllo di salto di dente: e' rumore elettrico).

Il ponte Arduino resta per la RUOTA: con /data/sterzo_encoder_spi_001 presente non scrive piu' lo sterzo (usb_encoder_bridge.py).

Uso (sul Pi, SPI1 gia' attivo su #001: dtoverlay=spi1-2cs,cs1_pin=16 -> /dev/spidev1.0 = CE0 GPIO18):
  python3 amt22_spi_sterzo.py prova        lettura di prova sul bus (daemon FERMO): 2000 letture, errori, frequenza, posizione
  python3 amt22_spi_sterzo.py daemon       il servizio (config/encoder_spi_sterzo.service)
  python3 amt22_spi_sterzo.py leggi        stampa quello che scrive il daemon (raw, gradi encoder, gradi manubrio se la calib c'e')
Mac: i test usano un bus finto (test_amt22_spi_sterzo.py). Solo stdlib (fcntl/struct/ctypes): niente py-spidev.
"""
import argparse
import ctypes
import json
import os
import signal
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

DEV = "/dev/spidev1.0"
HZ_SPI = 500_000
HZ_SPI_MAX = 2_000_000           # datasheet
HZ_LETTURE = 1000                # >= 1 kHz (Daniele 08/12)
T_US = 3                         # TCLK 2,5 / TB 2,5 / TR 3 us -> 3 us ciascuno
CPR = 16384
SALTO_MAX = 400                  # count in una lettura: a 30 gradi/s di manubrio l'encoder fa ~3 count/ms
STALE_S = 0.020                  # senza letture valide da cosi': non si scrive piu' (file vecchi = motore fermo)
F_STEER = "/tmp/encoder_steer"
F_STEER_T = "/tmp/encoder_steer_t"
F_COMPAT = "/tmp/encoder_position"
REG_DIR = "/data/logging/encoder_spi_sterzo"
UNITA = "asmile-001"
_BOOT = getattr(time, "CLOCK_BOOTTIME", time.CLOCK_MONOTONIC)

CMD_LEGGI = (0x00, 0x00)
CMD_ZERO = (0x00, 0x70)


# ------------------------------------------------------------------------------------------------ protocollo (puro, testato sul Mac)
def checkbit_ok(w):
    """checkbit del datasheet su una risposta a 16 bit."""
    h, l = (w >> 8) & 0xFF, w & 0xFF
    b = lambda x, i: (x >> i) & 1
    k1 = 1 - (b(h, 5) ^ b(h, 3) ^ b(h, 1) ^ b(l, 7) ^ b(l, 5) ^ b(l, 3) ^ b(l, 1))
    k0 = 1 - (b(h, 4) ^ b(h, 2) ^ b(h, 0) ^ b(l, 6) ^ b(l, 4) ^ b(l, 2) ^ b(l, 0))
    return ((w >> 15) & 1) == k1 and ((w >> 14) & 1) == k0


def decodifica(hi, lo):
    """(posizione 0..16383, valida) da due byte. 0x0000 e 0xFFFF (filo staccato, MISO a massa o in aria) non passano mai."""
    w = ((hi & 0xFF) << 8) | (lo & 0xFF)
    return w & 0x3FFF, checkbit_ok(w)


def con_checkbit(pos):
    """parola a 16 bit valida per una posizione (per i test e il bus finto)."""
    w = pos & 0x3FFF
    for k1 in (0, 1):
        for k0 in (0, 1):
            x = w | (k1 << 15) | (k0 << 14)
            if checkbit_ok(x):
                return x
    raise ValueError(pos)


# ------------------------------------------------------------------------------------------------ bus SPI (Linux spidev, ioctl)
# struct spi_ioc_transfer (linux/spi/spidev.h): tx_buf u64, rx_buf u64, len u32, speed_hz u32, delay_usecs u16, bits_per_word u8,
# cs_change u8, tx_nbits u8, rx_nbits u8, word_delay_usecs u8, pad u8 = 32 byte
_XFER = struct.Struct("=QQIIHBBBBBB")
_IOW = lambda nr, size: (1 << 30) | (size << 16) | (ord("k") << 8) | nr
SPI_IOC_WR_MODE = _IOW(1, 1)
SPI_IOC_WR_BITS_PER_WORD = _IOW(3, 1)
SPI_IOC_WR_MAX_SPEED_HZ = _IOW(4, 4)


def SPI_IOC_MESSAGE(n):
    return _IOW(0, n * _XFER.size)


class BusLinux:
    """spidev del kernel con messaggi a piu' trasferimenti (CS basso per tutto il messaggio, pause fatte dal kernel)."""

    def __init__(self, dev=DEV, hz=HZ_SPI):
        import fcntl
        self._fcntl = fcntl
        self.fd = os.open(dev, os.O_RDWR)
        self.hz = int(hz)
        fcntl.ioctl(self.fd, SPI_IOC_WR_MODE, struct.pack("=B", 0))            # Mode 0
        fcntl.ioctl(self.fd, SPI_IOC_WR_BITS_PER_WORD, struct.pack("=B", 8))
        fcntl.ioctl(self.fd, SPI_IOC_WR_MAX_SPEED_HZ, struct.pack("=I", self.hz))

    def messaggio(self, segmenti):
        """segmenti = [(bytes_tx, pausa_us_dopo), ...]; ritorna i byte ricevuti di tutti i segmenti, in fila."""
        bufs, desc = [], b""
        for tx, pausa in segmenti:
            n = len(tx)
            txb = ctypes.create_string_buffer(bytes(tx), n) if n else None
            rxb = ctypes.create_string_buffer(n) if n else None
            bufs.append((txb, rxb, n))
            desc += _XFER.pack(ctypes.addressof(txb) if n else 0, ctypes.addressof(rxb) if n else 0, n, self.hz,
                               int(pausa), 8 if n else 0, 0, 0, 0, 0, 0)
        arg = ctypes.create_string_buffer(desc, len(desc))
        self._fcntl.ioctl(self.fd, SPI_IOC_MESSAGE(len(segmenti)), arg)
        return b"".join(r.raw for _, r, n in bufs if n)

    def close(self):
        os.close(self.fd)


class Amt22:
    """AMT22 su un bus (BusLinux sul Pi, bus finto nei test)."""

    def __init__(self, bus):
        self.bus = bus

    def _comando(self, c1, c2):
        rx = self.bus.messaggio([(b"", T_US), (bytes([c1]), T_US), (bytes([c2]), T_US)])   # TCLK, TB, TR
        return decodifica(rx[0], rx[1])

    def leggi(self):
        return self._comando(*CMD_LEGGI)

    def set_zero(self):
        """0x00 0x70: risponde con la posizione di PRIMA, salva lo zero e si resetta (200 ms di start-up, encoder FERMO)."""
        return self._comando(*CMD_ZERO)


# ------------------------------------------------------------------------------------------------ file
def scrivi_atomico(path, testo):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(testo)
    os.replace(tmp, path)


class Registro:
    def __init__(self, d=REG_DIR):
        self.f = None; self.d = d

    def __call__(self, cosa, **dati):
        try:
            if self.f is None:
                os.makedirs(self.d, exist_ok=True)
                self.f = open(os.path.join(self.d, time.strftime("encoder_spi_%Y%m%d_%H%M%S.jsonl")), "a", buffering=1)
            r = dict(t_ms_reg=int(time.clock_gettime(_BOOT) * 1000), t_wall=round(time.time(), 3), chi="amt22_spi_sterzo", cosa=cosa, **dati)
            self.f.write(json.dumps(r, separators=(",", ":"), default=str) + "\n")
        except Exception:
            pass                                                   # il registro non deve mai fermare la lettura


class Filtro:
    """Scarta checkbit sbagliati; un salto > SALTO_MAX passa solo se la lettura dopo lo conferma (entro SALTO_MAX/4)."""

    def __init__(self, salto_max=SALTO_MAX):
        self.ultimo = None; self.sospeso = None; self.n_err = 0; self.n_salti = 0; self.s = salto_max

    def passa(self, pos, ok):
        if not ok:
            self.n_err += 1; return None
        if self.ultimo is None or abs(pos - self.ultimo) <= self.s:
            self.ultimo = pos; self.sospeso = None; return pos
        if self.sospeso is not None and abs(pos - self.sospeso) <= self.s // 4:
            self.ultimo = pos; self.sospeso = None; return pos
        self.sospeso = pos; self.n_salti += 1; return None


# ------------------------------------------------------------------------------------------------ avvio: lettura da fermo + controllo posizione
def lettura_da_fermo(enc, n=50, toll=8, t_max=2.0):
    """mediana di n letture valide entro toll count (encoder fermo); None se non si riesce in t_max s."""
    t0 = time.monotonic(); v = []
    while time.monotonic() - t0 < t_max:
        p, ok = enc.leggi()
        if ok:
            v.append(p)
            if len(v) >= n:
                w = sorted(v[-n:])
                if w[-1] - w[0] <= toll:
                    return w[n // 2]
        time.sleep(0.001)
    return None


def controllo_avvio(enc, reg, data_dir=None, stato=None):
    """controllo dell'ultima posizione salvata (sterzo_posizione). Ritorna (raw, cal, stato_dict)."""
    import sterzo_calib as SC
    import sterzo_posizione as SP
    time.sleep(0.25)                                               # start-up 200 ms dell'encoder
    raw = lettura_da_fermo(enc)
    try:
        cal = SC.calib_bordo(UNITA)
    except SC.CalibSterzoErrore as e:
        cal = None; reg("calib_non_valida", errore=str(e))
    salvato = SP.carica(UNITA, data_dir)
    if raw is None:
        ok, perche = False, "encoder non fermo o senza letture valide all'avvio: rifiuto il motore (lettura continua)"
    else:
        ok, perche = SP.controlla_avvio(raw, cal, salvato)
    st = SP.scrivi_stato(ok, perche, raw=raw, salvato=salvato, **({"path": stato} if stato else {}))
    reg("controllo_posizione", ok=ok, perche=perche, raw=raw, salvato=salvato, epoca=(cal or {}).get("epoca"))
    print(("[posizione OK] " if ok else "[POSIZIONE NON OK] ") + perche, flush=True)
    return raw, cal, st


# ------------------------------------------------------------------------------------------------ daemon
def daemon(enc, hz=HZ_LETTURE, durata=None, data_dir=None, reg=None, stato=None, file_steer=F_STEER, file_t=F_STEER_T,
           file_compat=F_COMPAT, dormi=time.sleep):
    import sterzo_calib as SC
    import sterzo_posizione as SP
    reg = reg or Registro()
    reg("avvio", pid=os.getpid(), hz=hz)
    raw0, cal, _ = controllo_avvio(enc, reg, data_dir, stato)
    fil = Filtro(); fil.ultimo = raw0
    passo_salva = SC.passi_da_gradi_manubrio(SP.SALVA_OGNI_GRADI, cal) if cal else 100
    salvato_raw, t_salva = raw0, time.monotonic()
    periodo = 1.0 / hz; seq = 0; n_ok = 0; t_ok = time.monotonic(); t_compat = 0.0; t_riep = time.monotonic(); muto = False
    fine = [False]

    def _stop(*_):
        fine[0] = True
    signal.signal(signal.SIGTERM, _stop); signal.signal(signal.SIGHUP, _stop)
    t0 = t_next = time.monotonic()
    try:
        while not fine[0] and (durata is None or time.monotonic() - t0 < durata):
            p, ok = enc.leggi()
            tm = time.monotonic()
            q = fil.passa(p, ok)
            if q is not None:
                seq += 1; n_ok += 1; t_ok = tm
                if muto:
                    reg("letture_riprese"); muto = False
                scrivi_atomico(file_steer, str(q))
                scrivi_atomico(file_t, "%d %.6f %d %d %d %d" % (q, tm, int(time.clock_gettime(_BOOT) * 1000), seq, fil.n_err, os.getpid()))
                if tm - t_compat >= 0.02:
                    scrivi_atomico(file_compat, str(q)); t_compat = tm
                if abs(q - salvato_raw) >= passo_salva and tm - t_salva >= SP.SALVA_MIN_S:
                    SP.salva(q, cal, UNITA, data_dir); salvato_raw, t_salva = q, tm
            elif tm - t_ok > STALE_S and not muto:
                muto = True; reg("niente_letture_valide", da_ms=round((tm - t_ok) * 1000), n_err=fil.n_err, n_salti=fil.n_salti)
            if tm - t_riep >= 10.0:
                reg("riepilogo", letture_ok=n_ok, hz=round(n_ok / (tm - t_riep), 1), n_err=fil.n_err, n_salti=fil.n_salti, pos=fil.ultimo)
                n_ok = 0; t_riep = tm
            t_next += periodo
            ritardo = t_next - time.monotonic()
            if ritardo > 0:
                dormi(ritardo)
            elif ritardo < -0.05:
                t_next = time.monotonic()                          # in ritardo di molto (CPU): si riparte, niente raffica
    finally:
        if fil.ultimo is not None:
            SP.salva(fil.ultimo, cal, UNITA, data_dir, perche="fine daemon")
        reg("fine", n_err=fil.n_err, n_salti=fil.n_salti, pos=fil.ultimo)
    return fil


def prova(enc, n=2000):
    t0 = time.monotonic(); v = []; err = 0
    for _ in range(n):
        p, ok = enc.leggi()
        if ok:
            v.append(p)
        else:
            err += 1
        time.sleep(0.0005)
    dt = time.monotonic() - t0
    print(f"{n} letture in {dt:.2f} s ({n / dt:.0f} Hz), checkbit sbagliati {err} ({100.0 * err / n:.2f}%)")
    if v:
        print(f"posizione min {min(v)} max {max(v)} ultima {v[-1]} (0..16383; encoder a 12 bit = multipli di 4)")
        print(f"multipli di 4: {sum(1 for x in v if x % 4 == 0)}/{len(v)}")
    return err, v


def leggi_stampa():
    import sterzo_calib as SC
    try:
        cal = SC.calib_bordo(UNITA)
    except SC.CalibSterzoErrore as e:
        cal = None; print(f"(calib sterzo non valida: {e}) -> solo raw e gradi di ENCODER")
    try:
        while True:
            try:
                x = open(F_STEER_T).readline().split(); pos = int(x[0]); eta = time.monotonic() - float(x[1]); ne = int(x[4])
            except (OSError, ValueError, IndexError):
                print("\rnessuna lettura dal daemon            ", end="", flush=True); time.sleep(0.2); continue
            s = f"\rraw {pos:5d}  enc {pos * 360.0 / CPR:6.1f} gradi  eta' {eta * 1000:4.0f} ms  err {ne}"
            if cal:
                g = SC.gradi(pos, cal); s += f"  MANUBRIO {g:+6.1f} gradi ({'DX' if g > 0 else 'SX'})"
            print(s + "   ", end="", flush=True)
            time.sleep(0.1)
    except KeyboardInterrupt:
        print()


def main(argv=None):
    ap = argparse.ArgumentParser(description="AMT22 sterzo in SPI diretto dal Pi 5")
    ap.add_argument("modo", choices=["daemon", "prova", "leggi"])
    ap.add_argument("--dev", default=DEV)
    ap.add_argument("--spi-hz", type=int, default=HZ_SPI)
    ap.add_argument("--hz", type=float, default=HZ_LETTURE, help="letture al secondo (>= 1000)")
    a = ap.parse_args(argv)
    if a.modo == "leggi":
        return leggi_stampa()
    if not 10_000 <= a.spi_hz <= HZ_SPI_MAX:
        sys.exit(f"--spi-hz fuori da 10 kHz..{HZ_SPI_MAX} (datasheet: max 2 MHz)")
    if not 1000 <= a.hz <= 5000:
        sys.exit("--hz in [1000, 5000] (TCS 40 us + messaggio ~45 us a 500 kHz)")
    if a.modo == "prova":
        try:
            x = open(F_STEER_T).readline().split()
            if time.monotonic() - float(x[1]) < 1.0:
                sys.exit("il daemon sta leggendo il bus (sudo systemctl stop encoder_spi_sterzo): rifiuto")
        except (OSError, ValueError, IndexError):
            pass
    enc = Amt22(BusLinux(a.dev, a.spi_hz))
    if a.modo == "prova":
        prova(enc)
    else:
        daemon(enc, hz=a.hz)


if __name__ == "__main__":
    main()
