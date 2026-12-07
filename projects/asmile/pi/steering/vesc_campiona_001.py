#!/usr/bin/env python3
"""
vesc_campiona_001.py — campionamento INTERNO della VESC (come "Sampled Data" di VESC Tool) per vedere con i numeri
la VIBRAZIONE del motore sterzo di #001 che l'encoder del manubrio non vede (07/12, Daniele).

NON comanda il motore: manda solo COMM_SAMPLE_PRINT (stato di debug in RAM, niente mcconf/appconf), COMM_FW_VERSION e
GET_VALUES_SELECTIVE (letture).

FORMATO (fw 5.02, github.com/vedderb/bldc tag 5.02, verificato sul sorgente il 07/12):
- datatypes.h:808-828  COMM_SAMPLE_PRINT = 19 nell'enum COMM_PACKET_ID.
- datatypes.h:191-200  debug_sampling_mode: 0 OFF, 1 NOW, 2 START, 3 TRIGGER_START, 4 TRIGGER_FAULT,
                       5 TRIGGER_START_NOSEND, 6 TRIGGER_FAULT_NOSEND, 7 SEND_LAST_SAMPLES.
- commands.c:552-563   richiesta = [19][mode u8][sample_len u16 big-endian][decimation u8] (nessun altro campo in 5.02).
- mc_interface.c:1307-1325  sample_len limitato a ADC_SAMPLE_MAX_LEN = 2000 (mc_interface.c:95); mode 7 non tocca len/dec.
- mc_interface.c:1684-1840  campionamento nell'interrupt del controllo (mc_interface_mc_timer_isr) a f_samp
                       (FOC: f_sw/2, o f_sw se foc_sample_v0_v7: mcpwm_foc.c:1057-1067), un campione ogni `decimation`
                       chiamate (0 o 1 = tutti). NOW: subito, anche a motore fermo; START: quando lo stato e' RUNNING;
                       TRIGGER_*: buffer circolare, scatta quando RUNNING (o fault), tiene `sample_len` campioni PRIMA
                       del trigger e 2000-sample_len DOPO.
- mc_interface.c:2257-2311  invio: thread SampleSender, UN pacchetto per campione, NESSUN pacchetto di fine.
                       Quanti: NOW/START -> sample_len; TRIGGER_* -> sempre 2000 (offset = trigger - sample_len).
                       Il pacchetto parte dalla stessa porta da cui e' arrivato l'ultimo comando (commands.c:95-99, 179).
                       payload 35 byte = [19] + 8 float32_auto (buffer.c:96-113, 4 byte) + 2 byte:
                         1 corrente fase A [A]        (ADC_curr_norm_value[0] * FAC_CURRENT)
                         2 corrente fase B [A]        (ADC_curr_norm_value[1] * FAC_CURRENT)
                         3,4,5 tensione fase A,B,C [V] rispetto a vzero (media delle tre fasi in FOC)
                         6 vzero [V]                  (media delle tensioni di fase: NON e' la tensione batteria)
                         7 corrente motore totale [A] (mcpwm_foc_get_tot_current_motor = segno(vq*iq)*|i|, mcpwm_foc.c:1088)
                         8 f_samp [Hz]                (frequenza dell'interrupt, quantizzata a 10 Hz)
                         9 status u8 = passo_comm | (fase_hall << 3)
                        10 fase u8 = angolo elettrico FOC (0..360 gradi) * 250/360
  Fine trasmissione = contati i pacchetti attesi (o silenzio). 2000 pacchetti x 40 byte a 115200 = ~7 s.
- ATTENZIONE (dal sorgente): in TRIGGER se si arma col motore GIA' in RUNNING il trigger e' il campione 0 e i primi
  `sample_len` campioni scaricati sono VECCHI (buffer non riscritto): li segno pre=1 e non li analizzo. Con sample_len=0
  e trigger al campione 0 il firmware non si ferma piu' (confronta m_sample_now==0 che non avviene): per questo pre>=1.

USO
  a banco (motore fermo):  python3 vesc_campiona_001.py --modo now -n 1000 -d 1
  durante una corsa (UNA porta, UN processo che legge): arma mentre gira, scarica a motore fermo:
      --modo arma --pre 1 -d 10   (scrive solo 1 pacchetto, nessuna risposta; --uart-condivisa se un altro processo
                                   tiene la UART e scrive soltanto)
      --modo scarica              (a corsa finita, UART libera: chiede gli ultimi 2000 campioni)
  oppure da codice: arma(ser, pre, dec) / scarica(ser) / analizza(campioni, dec).
  rianalisi: --csv /data/logging/vesc/campioni_xxx.csv
"""
import argparse, csv, math, os, struct, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

COMM_FW_VERSION = 0
COMM_SAMPLE_PRINT = 19
COMM_GET_VALUES_SELECTIVE = 50
MODI = {"off": 0, "now": 1, "start": 2, "trigger": 3, "trigger_fault": 4, "arma": 5, "arma_fault": 6, "scarica": 7}
MAX_LEN = 2000
PL_LEN = 35
DIR_OUT = "/data/logging/vesc"
CAMPI = ["ia", "ib", "va", "vb", "vc", "vzero", "i_tot", "f_samp"]


def crc16(data):
    c = 0
    for b in data:
        c ^= b << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021) & 0xFFFF if c & 0x8000 else (c << 1) & 0xFFFF
    return c


def pkt(payload):
    return bytes([0x02, len(payload)]) + payload + struct.pack(">H", crc16(payload)) + bytes([0x03])


def f32auto(u):
    """buffer_get_float32_auto (buffer.c:155)."""
    e = (u >> 23) & 0xFF
    sig_i = u & 0x7FFFFF
    if e == 0 and sig_i == 0:
        return 0.0
    v = math.ldexp(sig_i / (8388608.0 * 2.0) + 0.5, e - 126)
    return -v if u >> 31 else v


def f32auto_enc(x):
    """buffer_append_float32_auto (buffer.c:96), solo per l'autoprova."""
    sig, e = math.frexp(x)
    sa = abs(sig); si = 0
    if sa >= 0.5:
        si = int((sa - 0.5) * 2.0 * 8388608.0); e += 126
    r = ((e & 0xFF) << 23) | (si & 0x7FFFFF)
    if sig < 0: r |= 1 << 31
    return r


def decodifica(pl):
    """payload COMM_SAMPLE_PRINT (35 byte) -> dict."""
    u = struct.unpack(">8I", pl[1:33])
    d = {k: f32auto(x) for k, x in zip(CAMPI, u)}
    st, ph = pl[33], pl[34]
    d["ic"] = -(d["ia"] + d["ib"])
    d["hall"] = st >> 3
    d["comm_step"] = st & 7
    d["fase_deg"] = ph * 360.0 / 250.0
    return d


class Lettore:
    """Pacchetti VESC corti (0x02 len payload crc16 0x03) da uno stream, con CRC e 0x03 controllati. Byte non validi
    scartati uno alla volta (si contano)."""

    def __init__(self, ser):
        self.ser = ser; self.buf = b""; self.scartati = 0; self.crc_ko = 0

    def prossimo(self, t_fine, cmd=None, n_len=None):
        while True:
            k = self.buf.find(b"\x02")
            if k > 0: self.scartati += k; self.buf = self.buf[k:]
            elif k < 0: self.scartati += len(self.buf); self.buf = b""
            if len(self.buf) >= 2:
                n = self.buf[1]
                if n == 0 or (n_len is not None and n != n_len):
                    self.buf = self.buf[1:]; self.scartati += 1; continue
                if len(self.buf) >= n + 5:
                    pl = self.buf[2:2 + n]
                    crc = struct.unpack(">H", self.buf[2 + n:4 + n])[0]
                    if self.buf[4 + n] != 3 or crc16(pl) != crc:
                        self.crc_ko += 1; self.buf = self.buf[1:]; self.scartati += 1; continue
                    self.buf = self.buf[n + 5:]
                    if cmd is not None and pl[0] != cmd:
                        self.scartati += n + 5; continue
                    return pl
            if time.monotonic() >= t_fine:
                return None
            self.buf += self.ser.read(max(1, self.ser.in_waiting or 1))


def domanda(ser, payload, cmd, t_max=0.3, n_len=None):
    ser.reset_input_buffer()
    ser.write(pkt(payload))
    return Lettore(ser).prossimo(time.monotonic() + t_max, cmd, n_len)


def fw_version(ser):
    pl = domanda(ser, bytes([COMM_FW_VERSION]), COMM_FW_VERSION)
    if pl is None or len(pl) < 3: return None
    nome = pl[3:].split(b"\x00")[0].decode(errors="replace")
    return pl[1], pl[2], nome


def stato(ser):
    """erpm (bit7, f32 x1) e tensione batteria (bit8, f16 x10), commands.c:341-346."""
    mask = (1 << 7) | (1 << 8)
    pl = domanda(ser, struct.pack(">BI", COMM_GET_VALUES_SELECTIVE, mask), COMM_GET_VALUES_SELECTIVE, n_len=11)
    if pl is None or struct.unpack(">I", pl[1:5])[0] != mask: return None
    return struct.unpack(">i", pl[5:9])[0], struct.unpack(">h", pl[9:11])[0] / 10.0


def richiesta(modo, n, dec):
    return struct.pack(">BBHB", COMM_SAMPLE_PRINT, modo, n, dec)


def ricevi(ser, n_atteso, t_max):
    """Riceve fino a n_atteso pacchetti COMM_SAMPLE_PRINT; si ferma anche dopo 1,5 s di silenzio dopo il primo."""
    lt = Lettore(ser); out = []
    t_fine = time.monotonic() + t_max
    while len(out) < n_atteso:
        lim = t_fine if not out else min(t_fine, time.monotonic() + 1.5)
        pl = lt.prossimo(lim, COMM_SAMPLE_PRINT, PL_LEN)
        if pl is None: break
        out.append(decodifica(pl))
    return out, lt


def t_attesa(n, dec, f_min=1000.0):
    return n * max(dec, 1) / f_min + n * 40 * 10 / 115200.0 * 1.3 + 2.0


def campiona_now(ser, n, dec):
    ser.reset_input_buffer()
    ser.write(pkt(richiesta(MODI["now"], n, dec)))
    return ricevi(ser, n, t_attesa(n, dec))


def arma(ser, pre=1, dec=10):
    """TRIGGER_START_NOSEND: scatta quando il motore e' RUNNING (subito se gia' gira), nessun invio automatico."""
    ser.write(pkt(richiesta(MODI["arma"], max(1, pre), dec)))


def scarica(ser):
    """SEND_LAST_SAMPLES: ultimi campioni dell'ultima cattura (2000 se era un trigger). Da fare a motore FERMO e senza
    altri che leggono la porta: l'invio dura ~7 s."""
    ser.reset_input_buffer()
    ser.write(pkt(richiesta(MODI["scarica"], 0, 0)))
    return ricevi(ser, MAX_LEN, t_attesa(MAX_LEN, 0, 1e9))


# ------------------------------------------------------------------ analisi
def analizza(camp, dec, pre=0):
    """Stampa e ritorna i numeri della vibrazione. camp = lista di dict (decodifica). pre = campioni da non usare."""
    import numpy as np
    c = camp[pre:]
    if len(c) < 16:
        print("troppo pochi campioni per l'analisi"); return {}
    fsw = float(np.median([x["f_samp"] for x in c]))
    fs = fsw / max(dec, 1)
    ia = np.array([x["ia"] for x in c]); ib = np.array([x["ib"] for x in c])
    th = np.radians([x["fase_deg"] for x in c])
    ial = ia; ibe = (ia + 2 * ib) / math.sqrt(3)                    # Clarke come mcpwm_foc
    i_d = ial * np.cos(th) + ibe * np.sin(th)                        # Park: toglie la fondamentale elettrica
    i_q = ibe * np.cos(th) - ial * np.sin(th)
    itot = np.array([x["i_tot"] for x in c])
    vz = np.array([x["vzero"] for x in c])
    n = len(c); t = np.arange(n) / fs
    fe = np.polyfit(t, np.unwrap(th), 1)[0] / (2 * math.pi) if n > 2 else 0.0   # frequenza elettrica [Hz]
    fase_ferma = np.ptp(np.unwrap(th)) < math.radians(10)

    def ac(y):
        return y - np.polyval(np.polyfit(t, y, 1), t)                # tolgo media e rampa lenta

    r = {"n": n, "fsw": fsw, "fs": fs, "durata_s": n / fs, "fe_hz": fe}
    print(f"\ncampioni analizzati {n}  f_samp interrupt {fsw:.0f} Hz  decimazione {dec}  ->  "
          f"campionamento effettivo {fs:.1f} Hz  (finestra {n / fs * 1000:.1f} ms, Nyquist {fs / 2:.0f} Hz)")
    print(f"frequenza elettrica dalla fase FOC: {fe:+.1f} Hz" + ("  (fase ferma: motore fermo)" if fase_ferma else ""))
    print(f"vzero (media tensioni di fase, non batteria): media {vz.mean():.2f} V")
    for nome, y in (("iq (Park)", i_q), ("id (Park)", i_d), ("i_tot VESC", itot), ("ia fase", ia), ("ib fase", ib)):
        a = ac(y)
        r[nome] = {"media": float(y.mean()), "pp": float(np.ptp(a)), "rms": float(np.sqrt(np.mean(a ** 2)))}
        print(f"  {nome:11s} media {y.mean():+7.3f} A   oscillazione: picco-picco {np.ptp(a):6.3f} A   RMS {r[nome]['rms']:6.3f} A")
    # spettro di iq (componente alternata), finestra di Hann, ampiezza in A di picco
    a = ac(i_q); w = np.hanning(n)
    X = np.abs(np.fft.rfft(a * w)) * 2 / w.sum(); f = np.fft.rfftfreq(n, 1 / fs)
    ok = f >= max(2 * fs / n, 1.0)
    picchi = [i for i in range(1, len(X) - 1) if ok[i] and X[i] >= X[i - 1] and X[i] >= X[i + 1]]
    picchi.sort(key=lambda i: -X[i])
    fondo = float(np.median(X[ok])) if ok.any() else 0.0
    r["spettro_fondo_A"] = fondo
    r["picchi"] = [(float(f[i]), float(X[i])) for i in picchi[:6]]
    print(f"spettro di iq (risoluzione {fs / n:.1f} Hz, fondo mediano {fondo * 1000:.1f} mA):")
    for fi, xi in r["picchi"]:
        nota = ""
        if abs(fe) > 1:
            k = fi / abs(fe)
            if abs(k - round(k)) < 0.08 and round(k) >= 1: nota = f"  ~{round(k)} x f elettrica"
        print(f"   {fi:8.1f} Hz   {xi * 1000:8.1f} mA{nota}")
    return r


# ------------------------------------------------------------------ file
def salva_csv(camp, dec, pre, tag=""):
    os.makedirs(DIR_OUT, exist_ok=True)
    nome = os.path.join(DIR_OUT, f"campioni_{time.strftime('%Y%m%d_%H%M%S')}{('_' + tag) if tag else ''}.csv")
    fsw = sorted(x["f_samp"] for x in camp)[len(camp) // 2] if camp else 0
    fs = fsw / max(dec, 1) if fsw else 0
    col = ["i", "t_s", "pre"] + CAMPI + ["ic", "hall", "comm_step", "fase_deg", "decimazione"]
    with open(nome, "w", newline="") as fh:
        wr = csv.writer(fh); wr.writerow(col)
        for i, x in enumerate(camp):
            wr.writerow([i, f"{i / fs:.6f}" if fs else "", 1 if i < pre else 0]
                        + [f"{x[k]:.5f}" for k in CAMPI + ["ic"]]
                        + [x["hall"], x["comm_step"], f"{x['fase_deg']:.2f}", dec])
    return nome


def leggi_csv(path):
    camp = []; dec = 1; pre = 0
    with open(path) as fh:
        for row in csv.DictReader(fh):
            d = {k: float(row[k]) for k in CAMPI + ["ic", "fase_deg"]}
            d["hall"] = int(row["hall"]); d["comm_step"] = int(row["comm_step"])
            dec = int(row["decimazione"]); pre += int(row["pre"]); camp.append(d)
    return camp, dec, pre


def autoprova():
    """Senza VESC: codifica come il firmware, impacchetta, rumore in mezzo, rilegge."""
    import random, io
    vals = [1.25, -0.033, 0.0, 26.1, -3.5e-4, 52.3, -12.75, 30000.0]
    pl = bytes([COMM_SAMPLE_PRINT]) + struct.pack(">8I", *[f32auto_enc(v) for v in vals]) + bytes([0x1A, 125])
    assert len(pl) == PL_LEN

    class S:
        def __init__(s, b): s.b = io.BytesIO(b)
        in_waiting = 0
        def read(s, n): return s.b.read(n)
    flusso = bytes([0x02, 0x23, 0x55]) + pkt(pl)[:-1] + b"\x04" + bytes(random.randrange(256) for _ in range(7)) + pkt(pl) * 3
    out, lt = ricevi(S(flusso), 4, 0.5)
    assert len(out) == 3, len(out)
    for k, v in zip(CAMPI, vals): assert abs(out[0][k] - v) <= abs(v) * 1e-6 + 1e-9, (k, out[0][k], v)
    assert out[0]["hall"] == 3 and out[0]["comm_step"] == 2 and abs(out[0]["fase_deg"] - 180) < 1e-9
    print(f"autoprova decodifica OK (3/3 pacchetti, {lt.scartati} byte scartati, {lt.crc_ko} CRC/fine errati)")
    try:
        import numpy as np
    except ImportError:
        print("numpy assente: analisi non provata"); return
    fs, fe, n = 15000.0, 40.0, 1500
    camp = []
    for i in range(n):
        t = i / fs; th = 2 * math.pi * fe * t
        iq = 3.0 + 0.5 * math.sin(2 * math.pi * 120 * t)               # 3 A + vibrazione 120 Hz 0,5 A
        ial, ibe = -iq * math.sin(th), iq * math.cos(th)
        ia = ial; ib = (ibe * math.sqrt(3) - ia) / 2
        camp.append({"ia": ia, "ib": ib, "va": 0, "vb": 0, "vc": 0, "vzero": 0, "i_tot": iq, "f_samp": fs,
                     "ic": -(ia + ib), "hall": 0, "comm_step": 0, "fase_deg": math.degrees(th) % 360})
    r = analizza(camp, 1)
    assert abs(r["iq (Park)"]["media"] - 3.0) < 0.05 and abs(r["fe_hz"] - fe) < 0.5
    assert abs(r["picchi"][0][0] - 120) < 15 and abs(r["picchi"][0][1] - 0.5) < 0.1, r["picchi"][:2]
    print("autoprova analisi OK (trovati 3 A medi, fe 40 Hz, picco 120 Hz ~0,5 A)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--modo", choices=["now", "arma", "scarica", "off"], help="now = cattura subito e scarica")
    ap.add_argument("-n", type=int, default=1000, help="campioni (now), max 2000")
    ap.add_argument("-d", "--dec", type=int, default=1, help="decimazione: 1 campione ogni d interrupt")
    ap.add_argument("--pre", type=int, default=1, help="arma/scarica: campioni prima del trigger (>=1)")
    ap.add_argument("--uart-condivisa", action="store_true",
                    help="solo per arma: non controlla la UART (scrive 1 pacchetto, non legge)")
    ap.add_argument("--tag", default="")
    ap.add_argument("--csv", help="rianalizza un CSV gia' salvato")
    ap.add_argument("--autoprova", action="store_true")
    a = ap.parse_args()
    if a.autoprova: return autoprova()
    if a.csv:
        camp, dec, pre = leggi_csv(a.csv); analizza(camp, dec, pre); return
    if not a.modo: ap.error("serve --modo, --csv o --autoprova")
    if not 1 <= a.n <= MAX_LEN: sys.exit("-n fra 1 e 2000")
    if not 0 <= a.dec <= 255: sys.exit("-d fra 0 e 255")

    import serial
    from vesc_return_to_center_duty import UART, BAUD
    if not (a.modo == "arma" and a.uart_condivisa):
        from safety_001 import uart_libera
        ok, why = uart_libera(UART)
        if not ok: sys.exit(f"UART non libera: {why}")
    ser = serial.Serial(UART, BAUD, timeout=0.02)
    try:
        if a.modo == "arma":
            arma(ser, a.pre, a.dec)
            print(f"armato TRIGGER_START_NOSEND pre={max(1, a.pre)} dec={a.dec}: a corsa finita --modo scarica --pre {max(1, a.pre)} -d {a.dec}")
            return
        fw = fw_version(ser)
        if fw is None: sys.exit("nessuna risposta a COMM_FW_VERSION")
        print(f"VESC fw {fw[0]}.{fw[1]:02d}  hw {fw[2]}")
        if (fw[0], fw[1]) != (5, 2): sys.exit("formato verificato solo su fw 5.02: rifiuto")
        st = stato(ser)
        if st: print(f"prima: erpm {st[0]}  batteria {st[1]:.1f} V")
        else: print("stato (erpm/tensione) non letto")
        if a.modo == "off":
            ser.write(pkt(richiesta(MODI["off"], 0, 0))); print("campionamento OFF"); return
        t0 = time.monotonic()
        if a.modo == "now":
            camp, lt = campiona_now(ser, a.n, a.dec); pre = 0; atteso = a.n
        else:
            camp, lt = scarica(ser); pre = max(1, a.pre); atteso = MAX_LEN
        dt = time.monotonic() - t0
        print(f"ricevuti {len(camp)}/{atteso} pacchetti in {dt:.1f} s  (byte scartati {lt.scartati}, CRC/fine errati {lt.crc_ko})")
        if not camp: sys.exit("nessun campione")
        nome = salva_csv(camp, a.dec, pre, a.tag); print(f"CSV: {nome}")
        try:
            analizza(camp, a.dec, pre)
        except ImportError:
            print("numpy assente: solo CSV")
    finally:
        ser.close()


if __name__ == "__main__":
    main()
