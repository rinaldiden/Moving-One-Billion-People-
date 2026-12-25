#!/usr/bin/env python3
"""vesc_tach.py - il giro del motore dello sterzo (VESC, encoder AS5048A sull'albero) come SECONDARIO dell'AMT22. Solo analisi sul Mac.

Domanda (Daniele 24/12): angolo_AMT22 = k * tach + offset regge? k stabile, deriva, gioco/isteresi, errore, ancoraggio,
rilevamento di incoerenza AMT22 vs tach (soglia, ritardo in ms, falsi allarmi), margine per lato ai finecorsa.

TAGLIO DEI DATI (Daniele 24/12, due precisazioni):
  1. Solo da quando l'encoder del motore e' sull'albero e il VESC fa l'anello di VELOCITA' con quello: encoder AS5048A calibrato
     17/12 ~18:38 (D041), pilotaggio in velocita' col suo PID dal 18/12 (primi file di banco 12:18, dopo il rimontaggio AMT22 11:55).
     TUTTO cio' che e' prima (hall/sensorless, giri 14-16/12, 17/12) e' scartato. Data di taglio: 2026-12-18 11:55.
  2. Solo tratti con AMT22 SANO, epoca per epoca; si taglia al primo segno di slittamento. I casi di slittamento (23/12 16:12,
     16:33, 18:49) servono SOLO per il rilevamento (punto 4), mai per il fit.
Il tach del VESC: passi elettrici = 6 per giro elettrico, 7 coppie polari -> 42 passi per giro del motore; rapporto 11,25
-> K_NOM = 360/(6*7*11,25) = 0,7619 gradi di manubrio per passo.  Convenzione: gradi + = destra, AMT22 epoca 18/12-23/12: il
grezzo SALE verso SX (gradi = -(raw-centro)*0,02197).

Uso:  nice /usr/bin/python3 vesc_tach.py     (numpy + matplotlib, Python 3.9 di sistema)
Scrive: vesc_tach_risultati.json (qui accanto) e i png in agents/rapporti/fallback_sterzo_vesc_tach_20261224_*.png
"""
import csv, glob, json, os, sys
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import carica  # noqa: E402

ASMILE = carica.ASMILE
R = carica.RADICE
OUT = os.path.join(ASMILE, "agents", "rapporti", "fallback_sterzo_vesc_tach_20261224")
K_NOM = 360.0 / (6 * 7 * 11.25)          # 0,7619 gradi di manubrio per passo di tach
DEG_STEP = 0.02197                        # gradi AMT22 per passo
CENTRO = 9223                             # epoca 18/12 .. 23/12 14:00 (config/epoche_sterzo_001.json)
FINECORSA = 50.7                          # +-50,7 gradi veri (6917/11534)
RIS = {}


def vel_deg(x, t, w=0.2):
    """derivata su finestra w secondi (robusta a tempi ripetuti)."""
    k = max(1, int(round(w / max(np.median(np.diff(t)), 1e-3))))
    v = np.zeros(len(x))
    dt = t[k:] - t[:-k]
    v[k:] = np.where(dt > 0, (x[k:] - x[:-k]) / np.where(dt > 0, dt, 1), 0)
    return v


def pct(x, p):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return float(np.percentile(x, p)) if len(x) else float("nan")


def stat(e):
    e = np.abs(np.asarray(e, float))
    e = e[np.isfinite(e)]
    return dict(n=int(len(e)), med=round(pct(e, 50), 2), p95=round(pct(e, 95), 2), p99=round(pct(e, 99), 2), max=round(float(e.max()), 2) if len(e) else None)


# ----------------------------------------------------------------------------------------------------------------- caricamento
def hub(nome):
    f = glob.glob(os.path.join(R, "_sensors", "sensors", "sensors_%s.csv" % nome))[0]
    d = carica.leggi(f)
    d["v"] = carica.velocita(d["t_ms"], d["enc_wheel_cum"])
    d["ts"] = (d["t_ms"] - d["t_ms"][0]) / 1000.0
    d["nome"] = nome
    return d


def tratti_tach(d, minlen=300):
    ok = np.isfinite(d["vesc_tach"]) & np.isfinite(d["enc_steer_raw"])
    i = np.where(ok)[0]
    if len(i) == 0:
        return []
    return [s for s in np.split(i, np.where(np.diff(i) > 1)[0] + 1) if len(s) >= minlen]


def gradi_dx(raw):
    return -(np.asarray(raw, float) - CENTRO) * DEG_STEP     # + = destra, raw sale verso SX


def loop(path):
    r = list(csv.DictReader(open(path, errors="replace")))
    g = lambda c: np.array([float(x[c]) if x[c] != "" else np.nan for x in r])
    d = dict(t_ms=g("t_ms"), raw=g("pos"), tach=g("tach"), i_motor=g("i_motor"), erpm=g("erpm"), stato=np.array([x["stato"] for x in r]))
    d["ts"] = (d["t_ms"] - d["t_ms"][0]) / 1000.0
    return d


def bench():
    """sterzo_vesc_vel_*.csv del 18/12 (banco, bici ferma, Daniele alla bici): amt = AMT22 in gradi, mot = angolo del motore/11,25 ancorato
    all'AMT22 alla partenza (sterzo_vesc_vel.py: pos_m = a0 + m_acc/11,25). Solo dopo il rimontaggio AMT22 delle 11:55."""
    out = []
    for f in sorted(glob.glob(os.path.join(R, "giro_20261218_sera_registri", "sterzo_vesc_vel_20261218_1[2-5]*.csv"))):
        r = list(csv.DictReader(open(f, errors="replace")))
        if len(r) < 200:
            continue
        g = lambda c: np.array([float(x[c]) for x in r])
        d = dict(f=os.path.basename(f), t=g("t"), amt=g("amt"), mot=g("mot"), erpm=g("erpm"), i=g("i_mot"), stato=np.array([x["stato"] for x in r]))
        out.append(d)
    return out


# ----------------------------------------------------------------------------------------------------------------- A: banco
def analisi_banco(B):
    sl, res_all, dirs = [], [], {"su": [], "giu": [], "fermo": []}
    per_file = []
    amt_all, e_all, v_all, i_all, t_all = [], [], [], [], []
    for d in B:
        da = d["amt"] - d["amt"][0]
        dm = d["mot"] - d["mot"][0]
        if np.ptp(dm) < 8:
            continue
        # pendenza (gradi AMT22 per grado "motore/11,25"): 1,000 = rapporto 11,25 esatto
        s = float(np.dot(dm, da) / np.dot(dm, dm))
        e = da - dm                                    # errore del secondario ancorato a inizio prova (gradi manubrio)
        vel = vel_deg(dm, d["t"])
        sl.append(s)
        res_all.append(e)
        dirs["su"].append(e[vel > 3]); dirs["giu"].append(e[vel < -3]); dirs["fermo"].append(e[np.abs(vel) <= 3])
        amt_all.append(d["amt"]); e_all.append(e); v_all.append(vel); i_all.append(d["i"]); t_all.append(d["t"])
        per_file.append(dict(f=d["f"], dur=round(float(d["t"][-1]), 1), escursione=round(float(np.ptp(d["amt"])), 1), pendenza=round(s, 4),
                             err_max=round(float(np.abs(e).max()), 2), err_fine=round(float(e[-1]), 2)))
    sl = np.array(sl)
    E = np.concatenate(res_all)
    out = dict(file=len(per_file), campioni=int(len(E)), secondi=round(float(sum(d["t"][-1] for d in B)), 0),
               pendenza_media=round(float(sl.mean()), 4), pendenza_sd=round(float(sl.std()), 4),
               pendenza_min=round(float(sl.min()), 4), pendenza_max=round(float(sl.max()), 4),
               errore=stat(E), errore_su=stat(np.concatenate(dirs["su"])), errore_giu=stat(np.concatenate(dirs["giu"])),
               errore_fermo=stat(np.concatenate(dirs["fermo"])),
               bias_su=round(float(np.mean(np.concatenate(dirs["su"]))), 2), bias_giu=round(float(np.mean(np.concatenate(dirs["giu"]))), 2))
    # gioco = differenza fra errore medio andando su e andando giu (sul verso AMT22 crescente)
    out["gioco_stimato_deg"] = round(abs(out["bias_su"] - out["bias_giu"]), 2)
    # errore contro corrente di fase (elasticita'): classi di |i_mot|
    A, Ev, I = np.concatenate(amt_all), np.concatenate(e_all), np.abs(np.concatenate(i_all))
    out["errore_per_corrente"] = {}
    for lo, hi in [(0, 2), (2, 5), (5, 10), (10, 20), (20, 99)]:
        m = (I >= lo) & (I < hi)
        if m.sum() > 100:
            out["errore_per_corrente"]["%g-%g A" % (lo, hi)] = stat(Ev[m])
    out["per_file"] = per_file
    out["_plot"] = dict(amt=A, e=Ev, vel=np.concatenate(v_all), i=np.concatenate(i_all))
    return out


# ----------------------------------------------------------------------------------------------------------------- B: fit su tach
def ancora(deg, tach, ts, finestra=2.0):
    """offset di ancoraggio = mediana di (deg - K*tach) nei primi 'finestra' secondi dello spezzone."""
    m = ts - ts[0] <= finestra
    return float(np.median(deg[m] - K_NOM * tach[m]))


def fit_tach(nome, deg, tach, ts, v=None, i=None, stato=None):
    A = np.vstack([tach, np.ones(len(tach))]).T
    k, o = np.linalg.lstsq(A, deg, rcond=None)[0]
    # k: fit con errore sia su x (quantizzazione 1 passo) sia su y: lo diamo con e senza vincolo
    off0 = ancora(deg, tach, ts)
    e_anc = deg - (K_NOM * tach + off0)                # secondario ancorato a inizio spezzone, k nominale
    e_fit = deg - (K_NOM * tach + float(np.median(deg - K_NOM * tach)))   # offset ideale (mediana): scarto puro
    # deriva dell'offset: mediana su blocchi da 30 s
    blocchi = []
    for s in np.arange(ts[0], ts[-1], 30):
        m = (ts >= s) & (ts < s + 30)
        if m.sum() > 100:
            blocchi.append(float(np.median(deg[m] - K_NOM * tach[m])))
    r = dict(nome=nome, n=int(len(tach)), durata_s=round(float(ts[-1] - ts[0]), 0), tach_min=int(tach.min()), tach_max=int(tach.max()),
             k_fit=round(float(k), 4), k_nominale=round(K_NOM, 4), k_rapporto=round(float(k / K_NOM), 4), offset_anc=round(off0, 2),
             err_anc=stat(e_anc), err_offset_ideale=stat(e_fit),
             deriva_offset_blocchi30s=[round(b - blocchi[0], 2) for b in blocchi] if blocchi else [])
    if v is not None:
        mv, mf = v > 1.0, v < 0.3
        r["err_anc_in_moto"] = stat(e_anc[mv]) if mv.sum() > 50 else None
        r["err_anc_fermo"] = stat(e_anc[mf]) if mf.sum() > 50 else None
    # isteresi: errore per verso di moto
    vel = vel_deg(deg, ts)
    r["bias_verso_su"] = round(float(np.mean(e_fit[vel > 3])), 2) if (vel > 3).sum() > 30 else None
    r["bias_verso_giu"] = round(float(np.mean(e_fit[vel < -3])), 2) if (vel < -3).sum() > 30 else None
    # vicino ai finecorsa
    for lo, nm in [(40, "oltre40"), (30, "oltre30")]:
        m = np.abs(deg) >= lo
        r["err_anc_" + nm] = stat(e_anc[m]) if m.sum() > 30 else None
    # lato pericoloso: la stima sottostima l'angolo vero nel verso del finecorsa
    sub = np.sign(deg) * (deg - (K_NOM * tach + off0))
    for lo, nm in [(30, "oltre30"), (40, "oltre40"), (20, "oltre20")]:
        m = np.abs(deg) >= lo
        r["sottostima_" + nm] = dict(n=int(m.sum()), p95=round(pct(sub[m], 95), 2), p99=round(pct(sub[m], 99), 2), max=round(float(np.nanmax(sub[m])), 2)) if m.sum() > 30 else None
    if i is not None:
        ok = np.isfinite(i)
        r["err_anc_per_corrente"] = {}
        for lo, hi in [(0, 3), (3, 8), (8, 99)]:
            m = ok & (np.abs(np.where(ok, i, 0)) >= lo) & (np.abs(np.where(ok, i, 0)) < hi)
            if m.sum() > 100:
                r["err_anc_per_corrente"]["%g-%g A" % (lo, hi)] = stat(e_anc[m])
    return r, e_anc


def ritardo_ms(deg, tach, t_ms, lo=-300, hi=300, passo=10):
    """ritardo del tach rispetto all'AMT22: sposta il tach e minimizza lo scarto (solo spezzoni in moto)."""
    dt = np.median(np.diff(t_ms))
    best = None
    out = []
    for L in range(lo, hi + 1, passo):
        sh = int(round(L / dt))
        if sh >= 0:
            a, b = deg[sh:], tach[:len(tach) - sh]
        else:
            a, b = deg[:len(deg) + sh], tach[-sh:]
        mv = np.abs(vel_deg(a, np.arange(len(a)) * dt / 1000.0, 0.2)) > 3
        if mv.sum() < 200:
            continue
        o = np.median(a - K_NOM * b)
        e = np.sqrt(np.mean((a[mv] - K_NOM * b[mv] - o) ** 2))
        out.append((L, e))
    L, e = min(out, key=lambda x: x[1])
    return int(L), round(float(e), 3)


# ----------------------------------------------------------------------------------------------------------------- C: rilevatore
class Rilevatore:
    """e(t) = AMT22(t) - (sg*K*tach(t) + off). Ancoraggio: off = mediana dei primi 2 s. Poi off segue lento (tau) SOLO finche' |e| < soglia/2.
    Allarme se |e| > soglia per almeno 'persist' ms di fila.  Rientro: |e| < soglia/2 per 'rientro' ms."""
    def __init__(self, soglia, persist_ms, tau_s=60.0, sg=1.0):
        self.S, self.P, self.tau, self.sg = soglia, persist_ms, tau_s, sg

    def corri(self, deg, tach, t_ms):
        n = len(deg)
        m0 = t_ms - t_ms[0] <= 2000
        off = float(np.median(deg[m0] - self.sg * K_NOM * tach[m0]))
        al = np.zeros(n, bool); e = np.zeros(n)
        t_sopra = None
        stato = False
        for j in range(n):
            e[j] = deg[j] - (self.sg * K_NOM * tach[j] + off)
            ae = abs(e[j])
            dt = (t_ms[j] - t_ms[j - 1]) / 1000.0 if j else 0.0
            if ae < self.S / 2:
                off += min(1.0, dt / self.tau) * e[j]
            if ae > self.S:
                if t_sopra is None:
                    t_sopra = t_ms[j]
                if t_ms[j] - t_sopra >= self.P:
                    stato = True
            else:
                t_sopra = None
                if ae < self.S / 2:
                    stato = False
            al[j] = stato
        return al, e


def falsi_allarmi(tratti, S, P):
    n_ev, sec = 0, 0.0
    for t_ms, deg, tach, sg in tratti:
        al, _ = Rilevatore(S, P, sg=sg).corri(deg, tach, t_ms)
        sec += (t_ms[-1] - t_ms[0]) / 1000.0
        n_ev += int(np.sum(np.diff(al.astype(int)) == 1) + (1 if al[0] else 0))
    return n_ev, sec


def eventi_slip(nome, ts, deg, tach, sg, soglia_evento=8.0):
    """Eventi veri nei casi di slittamento: offset(t)=AMT22 - sg*K*tach, mediana mobile 0,4 s. Un evento = l'offset si sposta di piu' di
    'soglia_evento' gradi rispetto alla mediana dei 3 s precedenti. Si da' l'ora, l'entita' e il tempo di rampa 10%-90%."""
    off = deg - sg * K_NOM * tach
    w = max(3, int(0.4 / np.median(np.diff(ts))))
    k = np.convolve(np.pad(off, (w // 2, w - 1 - w // 2), mode="edge"), np.ones(w) / w, mode="valid")   # media mobile 0,4 s
    ev = []
    j = int(3 / np.median(np.diff(ts)))
    ref = k[:j].mean() if j < len(k) else k[0]
    base_i = 0
    i = j
    step = max(1, int(0.1 / np.median(np.diff(ts))))
    while i < len(k):
        ref = np.median(k[max(0, i - j):i])
        if abs(k[i] - ref) > soglia_evento:
            # fine evento: quando l'offset si stabilizza (sd su 2 s < 1,5)
            i1 = i
            while i1 < len(k) - 1 and (k[i1:i1 + int(2 / np.median(np.diff(ts)))].std() > 1.5 or abs(k[i1] - k[min(len(k) - 1, i1 + 20)]) > 1.5):
                i1 += step
                if ts[min(i1, len(ts) - 1)] - ts[i] > 30:
                    break
            i1 = min(i1, len(k) - 1)
            nuovo = np.median(k[i1:i1 + int(1 / np.median(np.diff(ts)))])
            salto = nuovo - ref
            if abs(salto) > soglia_evento:
                # inizio: ultimo istante con scarto < 1 grado dal riferimento
                a = i
                while a > 0 and abs(k[a] - ref) > 1.0:
                    a -= 1
                ev.append(dict(t_inizio=round(float(ts[a]), 2), t_fine=round(float(ts[i1]), 2), salto_deg=round(float(salto), 1), ref=round(float(ref), 1)))
            i = i1 + j
        else:
            i += step
    return ev


def ritardo_rilevazione(ev, ts, deg, tach, t_ms, sg, S, P):
    """per ogni evento: ms dall'inizio dell'evento (offset +1 grado) al primo allarme del Rilevatore; la quota ritardo_soglia e' solo dovuta
    alla velocita' con cui l'AMT22 si sposta (rampa), il resto e' persistenza. Rilevatore riancorato 1 s prima di ogni evento (cosi' non dipende
    da slittamenti precedenti): ancoraggio = mediana dei 2 s precedenti l'evento."""
    out = []
    for e in ev:
        a = np.searchsorted(ts, e["t_inizio"])
        b = np.searchsorted(ts, e["t_inizio"] + 30)
        a0 = np.searchsorted(ts, e["t_inizio"] - 3)
        seg = slice(a0, min(len(ts), b))
        d, tc, tm = deg[seg], tach[seg], t_ms[seg]
        # ancoraggio = primi 2 s del pezzo (che precede l'evento)
        al, _ = Rilevatore(S, P, sg=sg).corri(d, tc, tm)
        idx = np.where(al & (ts[seg] >= e["t_inizio"]))[0]
        out.append(None if len(idx) == 0 else int(round(tm[idx[0]] - t_ms[a])))
    return out


# ----------------------------------------------------------------------------------------------------------------- main
def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # --- A banco
    B = bench()
    bA = analisi_banco(B)
    RIS["banco_18_12"] = {k: v for k, v in bA.items() if not k.startswith("_")}
    print("BANCO 18/12: %d file, %d s, pendenza %.4f (sd %.4f), errore med %.2f p95 %.2f p99 %.2f max %.2f, gioco %.2f"
          % (bA["file"], bA["secondi"], bA["pendenza_media"], bA["pendenza_sd"], bA["errore"]["med"], bA["errore"]["p95"], bA["errore"]["p99"], bA["errore"]["max"], bA["gioco_stimato_deg"]))

    # --- B tratti sani con tach
    tratti_fit, rows = [], []
    # B1: hub 19/12 17:38 e 22/12 15:58 (50 Hz) - tratto con tach valido
    sane_hub = []
    for nome, etich in [("20261219_173808", "19/12 17:38 (epoca 18/12 rimontato)"), ("20261222_155837", "22/12 15:58 (epoca 21/12 fissato)")]:
        d = hub(nome)
        for s in tratti_tach(d):
            a = d["enc_steer_raw"][s]
            deg = gradi_dx(a)
            ts = d["ts"][s]
            # taglio al primo salto AMT22 > 500 passi con dt <= 40 ms (slittamento vero, non buco di campionamento)
            dj = np.abs(np.diff(a)); dtt = np.diff(d["t_ms"][s])
            slip = np.where((dj > 500) & (dtt <= 40))[0]
            fine = slip[0] if len(slip) else len(s)
            tach_e = -d["vesc_tach"][s][:fine]
            r, e = fit_tach(etich, deg[:fine], tach_e, ts[:fine], v=d["v"][s][:fine])
            r["salti_amt22_gt500_con_buco"] = int(np.sum((dj > 500) & (dtt > 40)))
            r["salti_amt22_gt500_senza_buco"] = int(len(slip))
            r["ritardo_ms_tach_su_amt"] = ritardo_ms(deg[:fine], tach_e, d["t_ms"][s][:fine])
            r["vesc_t_ms_eta_mediana"] = None
            # eta' della telemetria VESC nel hub: t_ms - vesc_t_ms
            vt = np.array(carica.leggi.__defaults__ and []) if False else None
            sane_hub.append((etich, d["t_ms"][s][:fine], deg[:fine], tach_e, 1.0, e, r, d["ts"][s][:fine]))
            rows.append(r)
            print("HUB", etich, "k_fit/k_nom %.3f" % r["k_rapporto"], "err_anc", r["err_anc"], "ritardo", r["ritardo_ms_tach_su_amt"])
    RIS["hub_sani"] = rows

    # B2: loop del servizio 19/12 (tach + AMT22 a ~400 Hz in corsa)
    rl = []
    sane_loop = []
    for p, etich in [("giro_20261219_1805_registri/sterzo_asmile_loop_20261219_180455.csv", "19/12 giro 18:05 (loop servizio)"),
                     ("giro_20261219_1446_registri/raw/vesc/sterzo_asmile_loop_20261030_180042.csv", "19/12 giro 14:46 (loop servizio)")]:
        L = loop(os.path.join(R, p))
        # SCARTATI (verificato 24/12): la colonna 'pos' dei loop del servizio NON e' nello stesso riferimento del hub (alla stessa t_ms: 7897 contro 9088,
        # scala ~x2,2 nel fit contro tach). Il hub 50 Hz copre gli stessi giri con riferimento giusto. Da chiarire a parte (non e' lavoro di questo script).
        RIS["loop_scartati"] = "pos dei loop non nel riferimento del hub (alla stessa t_ms differisce di ~1190 passi, scala x2,2): non usabili per k"
        continue
        ok = np.isfinite(L["tach"]) & np.isfinite(L["raw"])
        if ok.sum() < 500:
            continue
        # spezzoni: tach non costante (VESC in azione)
        mv = ok & (L["stato"] != "riposo")
        for s in np.split(np.where(ok)[0], np.where(np.diff(np.where(ok)[0]) > 400)[0] + 1):
            if len(s) < 400 or np.ptp(L["tach"][s]) < 20:
                continue
            deg = gradi_dx(L["raw"][s])
            r, e = fit_tach(etich + " [%.0f-%.0f s]" % (L["ts"][s[0]], L["ts"][s[-1]]), deg, -L["tach"][s], L["ts"][s], i=L["i_motor"][s])
            rl.append(r)
            sane_loop.append((etich, L["t_ms"][s], deg, -L["tach"][s], 1.0, e, r, L["ts"][s]))
            print("LOOP", r["nome"], "k_rapp %.3f" % r["k_rapporto"], "err_anc", r["err_anc"])
    RIS["loop_servizio_sani"] = rl

    # --- k pooled, stabilita' fra giri
    ks = [r["k_rapporto"] for r in rows + rl if r["tach_max"] - r["tach_min"] > 60]
    RIS["k_stabilita"] = dict(rapporti_k_su_nominale=ks, media=round(float(np.mean(ks)), 4), sd=round(float(np.std(ks)), 4))
    allanc = [x for r in rows + rl for x in [r["err_anc"]] if x["n"] > 0]
    # errore aggregato anchored (pesato per n)
    tot = np.concatenate([np.abs(s[5]) for s in sane_hub + sane_loop])
    RIS["errore_ancorato_aggregato_hub_loop"] = stat(tot)

    # sottostima ai finecorsa dal banco non c'e' (escursione max ~30 gradi): dai tratti hub/loop
    sub_all = []
    for s in sane_hub + sane_loop:
        deg, tach = s[2], s[3]
        off0 = ancora(deg, tach, s[7])
        sub_all.append((np.abs(deg), np.sign(deg) * (deg - (K_NOM * tach + off0))))
    SA = np.concatenate([x[0] for x in sub_all]); SS = np.concatenate([x[1] for x in sub_all])
    RIS["sottostima_per_fascia_angolo"] = {}
    for lo, hi in [(0, 10), (10, 20), (20, 30), (30, 40), (40, 60)]:
        m = (SA >= lo) & (SA < hi)
        if m.sum() > 30:
            RIS["sottostima_per_fascia_angolo"]["%d-%d" % (lo, hi)] = dict(n=int(m.sum()), p50=round(pct(SS[m], 50), 2), p95=round(pct(SS[m], 95), 2), p99=round(pct(SS[m], 99), 2), max=round(float(np.nanmax(SS[m])), 2))

    # --- C rilevatore sui tratti sani: falsi allarmi
    tr = [(s[1], s[2], s[3], s[4]) for s in sane_hub] + [(s[1], s[2], s[3], s[4]) for s in sane_loop]
    # i loop a 400 Hz e il hub a 50 Hz sono lo stesso periodo (19/12 18:05): non sommo due volte -> tengo hub (50 Hz) + loop 14:46
    tr = [(s[1], s[2], s[3], s[4]) for s in sane_hub] + [(s[1], s[2], s[3], s[4]) for s in sane_loop if "14:46" in s[0]]
    tr_banco = []
    for d in B:
        if np.ptp(d["mot"]) < 8:
            continue
        # il banco ha 'mot' gia' ancorato: tach equivalente = (mot - mot0)/K_NOM; AMT22 = amt
        tr_banco.append(((d["t"] * 1000.0), d["amt"], (d["mot"] - d["mot"][0]) / K_NOM + 0 * d["t"], 1.0))
    # per i spezzoni del banco: deg = amt, 'tach' sintetico = motore in passi di tach (stessa scala) -> verifica il rilevatore con il motore a 166 Hz
    griglia = {}
    for S in [3, 4, 5, 6, 8, 10, 12]:
        for P in [0, 100, 200, 500]:
            n1, s1 = falsi_allarmi(tr, S, P)
            n2, s2 = falsi_allarmi(tr_banco, S, P)
            griglia["%g_%d" % (S, P)] = dict(soglia=S, persist_ms=P, eventi_giri=n1, s_giri=round(s1, 0), eventi_banco=n2, s_banco=round(s2, 0))
    RIS["falsi_allarmi"] = griglia
    # --- slip: casi veri
    casi = {}
    for nome, etich in [("20261223_161238", "23/12 16:12"), ("20261223_163339", "23/12 16:33"), ("20261223_184916", "23/12 18:49")]:
        d = hub(nome)
        info = []
        for s in tratti_tach(d, 300):
            a = d["enc_steer_raw"][s]
            ts = d["ts"][s]
            tach = d["vesc_tach"][s]
            deg = -(a - a[0]) * DEG_STEP
            # il wrap 16383->0 dell'AMT22 e' visibile: lo srotolo
            raw = a.copy()
            dd = np.diff(raw)
            corr = np.zeros(len(raw))
            corr[1:] = np.cumsum(np.where(dd > 8192, -16384, np.where(dd < -8192, 16384, 0)))
            deg = -((raw + corr) - raw[0]) * DEG_STEP
            sg = float(np.sign(np.corrcoef(deg, tach)[0, 1]))
            ev = eventi_slip(nome, ts, deg, tach, sg)
            info.append(dict(da_s=round(float(ts[0]), 1), a_s=round(float(ts[-1]), 1), n=int(len(s)), segno=sg, eventi=ev,
                             ritardo_ms_soglia8_p100=ritardo_rilevazione(ev, ts, deg, tach, d["t_ms"][s], sg, 8, 100),
                             ritardo_ms_soglia5_p100=ritardo_rilevazione(ev, ts, deg, tach, d["t_ms"][s], sg, 5, 100),
                             ritardo_ms_soglia10_p0=ritardo_rilevazione(ev, ts, deg, tach, d["t_ms"][s], sg, 10, 0)))
        casi[etich] = info
        print("SLIP", etich, json.dumps([{k: v for k, v in i.items()} for i in info])[:600])
    RIS["slip_casi"] = casi

    # --- verso: tach vs giroscopio nei file (il verso del motore e' stabile? o e' l'AMT22 a invertirsi?)
    verso = {}
    for nome in ["20261219_173808", "20261222_155837", "20261223_163339", "20261223_184916"]:
        d = hub(nome)
        ok = np.isfinite(d["vesc_tach"]) & np.isfinite(d["enc_steer_raw"]) & np.isfinite(d["imu_gz_dps"]) & (d["v"] > 1.5)
        if ok.sum() > 500:
            # tach e AMT22 come variazioni (derivata a 1 s) contro gz
            verso[nome] = dict(n=int(ok.sum()), corr_raw_gz=round(float(np.corrcoef(d["enc_steer_raw"][ok], d["imu_gz_dps"][ok])[0, 1]), 2),
                               corr_tach_gz=round(float(np.corrcoef(d["vesc_tach"][ok], d["imu_gz_dps"][ok])[0, 1]), 2),
                               corr_raw_tach=round(float(np.corrcoef(d["enc_steer_raw"][ok], d["vesc_tach"][ok])[0, 1]), 2))
    RIS["verso_giroscopio"] = verso
    print("VERSO", verso)

    # --- margine ai finecorsa
    sp = RIS["sottostima_per_fascia_angolo"]
    RIS["_scarico"] = "ok"

    # --- grafici
    fig, ax = plt.subplots(2, 2, figsize=(13, 9))
    P = bA["_plot"]
    sel = np.arange(0, len(P["amt"]), 7)
    ax[0, 0].scatter(P["amt"][sel], P["e"][sel], s=2, c=np.clip(P["vel"][sel], -30, 30), cmap="coolwarm")
    ax[0, 0].set_title("Banco 18/12: errore motore/11,25 - AMT22 (ancorato a inizio prova)\ncolore = verso del moto"); ax[0, 0].set_xlabel("AMT22 (gradi, + dx)"); ax[0, 0].set_ylabel("errore (gradi)"); ax[0, 0].grid(alpha=.3)
    ax[0, 1].hist(P["e"], bins=120, range=(-8, 8)); ax[0, 1].set_title("Banco: istogramma errore (gradi)"); ax[0, 1].grid(alpha=.3)
    for s in sane_hub[:2]:
        ax[1, 0].plot(s[7] - s[7][0], s[5], lw=.6, label=s[0][:22])
    ax[1, 0].set_title("Hub 50 Hz: errore ancorato a inizio spezzone (k nominale 0,7619)"); ax[1, 0].set_xlabel("s"); ax[1, 0].set_ylabel("gradi"); ax[1, 0].legend(fontsize=8); ax[1, 0].grid(alpha=.3)
    if sane_hub:
        s = sane_hub[0]
        ax[1, 1].scatter(K_NOM * s[3], s[2], s=1, alpha=.3); lo, hi = ax[1, 1].get_xlim()
        ax[1, 1].set_title("19/12: AMT22 (gradi) contro K*tach"); ax[1, 1].set_xlabel("K*tach (gradi motore/11,25)"); ax[1, 1].grid(alpha=.3)
    fig.tight_layout(); fig.savefig(OUT + "_fit.png", dpi=110); plt.close(fig)

    fig, ax = plt.subplots(3, 1, figsize=(13, 10))
    for a_, (nome, etich) in zip(ax, [("20261223_161238", "23/12 16:12"), ("20261223_163339", "23/12 16:33"), ("20261223_184916", "23/12 18:49")]):
        d = hub(nome)
        for s in tratti_tach(d, 300):
            ra = d["enc_steer_raw"][s].copy(); dd = np.diff(ra); c = np.zeros(len(ra)); c[1:] = np.cumsum(np.where(dd > 8192, -16384, np.where(dd < -8192, 16384, 0)))
            deg = -((ra + c) - ra[0]) * DEG_STEP
            sg = float(np.sign(np.corrcoef(deg, d["vesc_tach"][s])[0, 1]))
            off = deg - sg * K_NOM * d["vesc_tach"][s]
            a_.plot(d["ts"][s] - d["ts"][0], off, lw=.7)
        a_.set_title("%s: offset AMT22 - K*tach (gradi): piatto = coerente, gradino = AMT22 slittato" % etich); a_.set_ylabel("gradi"); a_.grid(alpha=.3)
    ax[-1].set_xlabel("s dall'inizio del file")
    fig.tight_layout(); fig.savefig(OUT + "_slittamenti.png", dpi=110); plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(13, 5))
    for P_ in [0, 100, 200, 500]:
        xs = [g for g in [3, 4, 5, 6, 8, 10, 12]]
        ys = [griglia["%g_%d" % (S, P_)]["eventi_giri"] + griglia["%g_%d" % (S, P_)]["eventi_banco"] for S in xs]
        ax[0].plot(xs, ys, "o-", label="persistenza %d ms" % P_)
    ax[0].set_title("Falsi allarmi (eventi) sui tratti sani"); ax[0].set_xlabel("soglia (gradi)"); ax[0].legend(); ax[0].grid(alpha=.3)
    sl = RIS["sottostima_per_fascia_angolo"]
    ks_ = list(sl.keys())
    ax[1].bar(range(len(ks_)), [sl[k]["p99"] for k in ks_], label="p99"); ax[1].bar(range(len(ks_)), [sl[k]["p95"] for k in ks_], label="p95")
    ax[1].set_xticks(range(len(ks_))); ax[1].set_xticklabels(ks_); ax[1].set_title("Sottostima verso il finecorsa per fascia |angolo| (gradi)"); ax[1].legend(); ax[1].grid(alpha=.3)
    fig.tight_layout(); fig.savefig(OUT + "_soglie.png", dpi=110); plt.close(fig)

    def clean(o):
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items() if not k.startswith("_")}
        if isinstance(o, (list, tuple)):
            return [clean(x) for x in o]
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, (np.integer,)):
            return int(o)
        return o
    with open(os.path.join(QUI, "vesc_tach_risultati.json"), "w") as fh:
        json.dump(clean(RIS), fh, indent=1, ensure_ascii=False)
    print("scritto vesc_tach_risultati.json")


if __name__ == "__main__":
    main()
