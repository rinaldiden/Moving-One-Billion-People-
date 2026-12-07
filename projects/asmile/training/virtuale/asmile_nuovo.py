#!/usr/bin/env python3
"""asmile_nuovo.py — il NUOVO ASMILE rigiocato sui giri (Daniele 05/12, 22 correzioni sul video 03/12 11:42): stessa catena di bordo
(segmentazione round4 c1 INT8 + stereo due camere, dati grezzi da estrai_catena_ricca.py) e sopra:
  1) oggetti RICCHI (come piccolino/oggetti.py: celle 36x64, 0,10-2 m da terra, corridoio 1,30 m + fascia ai lati) con in piu'
     cima dal piano strada, largo/alto fisico, tocca il fondo, occlusione (strada vista sotto l'oggetto), quanto e' attaccato a un muro,
     classe fine (palo, fioriera, muri...);
  2) TRACCE con modello di moto e gating (tracce_asmile.py: la distanza non salta, un blob nuovo non eredita la traccia);
  3) LINEA DI STOP: classi stop di Asmile (come rigioca_corridoio_v5) + RIGA BIANCA LARGA TRASVERSALE alla via (#22) dalle maschere
     'segnaletica orizzontale'/'linee_stradali': forma sul piano strada larga >= 1,0 m e corta lungo la via (<= max(1,2 m, 0,4 x larghezza)), con la STRADA che continua oltre per 3 m, distanza dalla STEREO;
  4) VARCO e MARGINI dagli oggetti tenuti;
  5) CORRIDOIO NUOVO (training/traiettoria/corridoio_curva.py, NUOVO) dai sensori fino all'istante del fotogramma (solo passato);
  6) LIVELLO REGOLE DETERMINISTICO (regole_asmile.py) -> azione + id della regola.
Misure (stesse di rigioca_corridoio_v5.misura): frenate di Daniele prese, frenate/emergenze in piu' al minuto, PRIMA (catena di bordo +
corridoio arancione + policy di oggi, regole_<sess>_arancione.json) e DOPO. Per le 22 correzioni: cosa fa Asmile prima/dopo.
Uscite: training/virtuale/risultati_asmile_nuovo.json, ~/.asmile_seg_models/pi/runs/tempo_v5/nuovo_<sess>.json (per il video).
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/virtuale/asmile_nuovo.py [--lr] [--corridoio T4|NUOVO] [--sessioni a,b]
"""
import argparse, json, math, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rigioca_corridoio_v5 as V5          # noqa: E402  (sys.path: pi/autonomous, traiettoria, perception_pipeline, ...)
import rigioca_moto_relativo as RG          # noqa: E402
import regole_asmile as RA                  # noqa: E402
import tracce_asmile as TA                  # noqa: E402
import corridoio_curva as CC                # noqa: E402
import prove_corridoio as PC                # noqa: E402
import ferma_asmile as FA                   # noqa: E402  (correzione 26: bici ferma = nessun azionamento)

SESSIONI = ["session_20261203_114254", "session_20261203_171330", "session_20261203_173452"]
OUT = os.path.join(HERE, "risultati_asmile_nuovo.json")
MUSO, ZG, HW = PC.MUSO, PC.ZG, PC.HW
FASCIA = 1.35                         # oggetti fino a 2 m dal centro del corridoio (varco e margini; avoid ne guarda 0,8)
FRENA = ("rallenta", "frena_dolce", "stop_linea", "emergenza")
PASSO_S = 0.19                        # 5 Hz come a bordo (asmile_v1_ombra.PASSO_S)
CORREZIONI = json.load(open(os.path.join(HERE, "correzioni_114254.json")))


# ------------------------------------------------------------------------------------------------ oggetti ricchi
class OggettiRicchi:
    def __init__(self, f, cx, cy, montaggio_path):
        import maestro_video as M, cv2
        self.cv2 = cv2
        self.o = M.OggettiStereo(f, cx, cy, montaggio_path=montaggio_path)
        cl = json.load(open(os.path.join(V5.ASM, "training", "segmentation", "modello_pi", "classi_pi.json")))["classi"]
        self.nome = {c["id"]: c["it"] for c in cl}
        # 06/12: le STRISCE PEDONALI non sono una linea di stop (5 delle 11 linee false della sera erano strisce viste da Asmile)
        self.id_linee = [c["id"] for c in cl if c["it"] in ("segnaletica orizzontale", "linee_stradali", "freccia a terra")]
        self.id_strisce = [c["id"] for c in cl if c["it"] == "strisce"]
        self.id = {c["it"]: c["id"] for c in cl}
        self.id_strada = [c["id"] for c in cl if c["it"] in ("strada", "tombino", "segnaletica orizzontale", "linee_stradali", "strisce", "freccia a terra", "linea di stop a terra")]
        self.id_bordo = [c["id"] for c in cl if c["it"] in ("marciapiede", "cordolo", "muri", "edifici", "prato", "gradino")]
        o = self.o
        self.hcell = (o.v[1] - o.v[0])                       # px del rettificato per riga di celle
        self.zrow_cell = np.array([o.z_riga[min(int(r * 8 + 4), len(o.z_riga) - 1)] for r in range(o.hc)])

    def misura(self, classi, Z, xcor):
        cv2, o = self.cv2, self.o
        cor = lambda zz: np.interp(zz, ZG, xcor)
        cel = o.celle(classi)
        X = (o.u[None, :] - o.cx) * Z / o.f
        h = o.h_cam - Z * np.tan(o.ang)[:, None]
        ok = (cel != 255) & np.isfinite(Z) & (Z >= MUSO) & (Z <= 15.0) & (h >= 0.10) & (h <= 2.0)
        dx = np.abs(X - cor(np.clip(np.nan_to_num(Z, nan=1.0), MUSO, 15.0)))
        strut = cv2.resize(o.is_strut[classi].astype(np.float32), (o.wc, o.hc), interpolation=cv2.INTER_AREA) >= 0.5
        suolo = cv2.resize(o.is_suolo[classi].astype(np.float32), (o.wc, o.hc), interpolation=cv2.INTER_AREA) >= 0.5
        fine = classi[4::8, 4::8][:o.hc, :o.wc]
        # SPAZIO LIBERO (come oggetti.py a bordo, qui per tutti i FERMI dentro il corridoio): una cella ferma piu' vicina di dove la
        # strada nel corridoio continua libera non e' nel corridoio (muri lontani "tirati" dentro dalla stereo, porfido, riflessi)
        import maestro_video as M
        self.n_libero = 0
        mob = np.isin(cel, [o.nomi.index(q) for q in ("persona", "bici", "animale", "veicolo")])
        cand = ok & (dx <= HW) & ~mob
        if cand.any():
            cv_ = M.CorVero(np.asarray(xcor, float), MUSO)
            lib = o.spazio_libero(classi, cv_)
            xp = cor(np.clip(np.nan_to_num(Z, nan=1.0), MUSO, 15.0))
            k_ = np.clip(((X - xp + HW) / (2 * HW) * 4).astype(int), 0, 3)
            smentita = cand & (Z < 0.8 * lib[k_] - 0.5)
            self.n_libero = int(smentita.sum())
            ok = ok & ~smentita
        out = []
        # larghezza dell'oggetto INTERO (06/12, controllo a occhio delle 125 persone/auto tolte: F3 misurava solo il pezzo dentro il
        # corridoio o a lato, e una persona a cavallo del bordo diventava una striscia "troppo stretta")
        tutto = {}
        for k in o.contano:
            m = (ok & (dx <= HW + FASCIA) & (cel == k)).astype(np.uint8)
            if m.sum() >= 2:
                n_, lab_ = cv2.connectedComponents(m, connectivity=8)
                tutto[k] = lab_
        for zona, mz in (("dentro", ok & (dx <= HW)), ("lato", ok & (dx > HW) & (dx <= HW + FASCIA))):
            for k in o.contano:
                m = (mz & (cel == k)).astype(np.uint8)
                if m.sum() < 2:
                    continue
                n, lab = cv2.connectedComponents(m, connectivity=8)
                for j in range(1, n):
                    mk = lab == j
                    if mk.sum() < 2:
                        continue
                    rr, cc = np.nonzero(mk)
                    zz, xx, hh = Z[mk], X[mk], h[mk]
                    z20, z50 = np.percentile(zz, [20, 50])
                    xr = xx - cor(np.clip(zz, MUSO, 15.0))
                    macro = o.nomi[k]; fr_strut = strut[mk].mean()
                    vals, cnt = np.unique(fine[mk], return_counts=True); fn = self.nome.get(int(vals[np.argmax(cnt)]), macro)
                    cat = {"persona": "vulnerabile", "bici": "vulnerabile", "animale": "vulnerabile", "veicolo": "veicolo", "vetro": "vetro"}.get(macro)
                    if cat is None:
                        cat = "struttura" if fr_strut >= 0.5 else "statico"
                    classe = {"vulnerabile": macro, "veicolo": "veicolo"}.get(cat, fn)
                    # occlusione: per ogni colonna, la prima cella di STRADA sotto l'oggetto (entro 3 righe): la sua distanza sul piano
                    # strada non puo' essere molto piu' lunga della distanza STEREO dell'oggetto (l'oggetto la coprirebbe)
                    imp = tot = imp80 = 0
                    z80 = float(np.percentile(zz, 80))
                    for c in np.unique(cc):
                        rb = rr[cc == c].max()
                        for r in range(rb + 1, min(rb + 4, o.hc)):
                            if suolo[r, c]:
                                zg = self.zrow_cell[r]
                                if np.isfinite(zg):
                                    tot += 1; imp += z50 < (zg - 0.5) / 1.6; imp80 += z80 < (zg - 0.5) / 1.6
                                break
                    dil = cv2.dilate(mk.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
                    ring = dil & ~mk
                    largo = (cc.max() - cc.min() + 1) * 8 / o.sc * z50 / o.f
                    lt = largo
                    if k in tutto:
                        ids_ = np.unique(tutto[k][mk]); ids_ = ids_[ids_ > 0]
                        if len(ids_):
                            _, cc2 = np.nonzero(np.isin(tutto[k], ids_))
                            lt = max(largo, (cc2.max() - cc2.min() + 1) * 8 / o.sc * z50 / o.f)
                    out.append(dict(z=round(float(z20), 2), d=round(float(z20 - MUSO), 2), x=round(float(np.median(xx)), 2),
                                    xr0=round(float(np.percentile(xr, 5)), 2), xr1=round(float(np.percentile(xr, 95)), 2),
                                    x0c=round(float(np.percentile(xx, 5)), 2), x1c=round(float(np.percentile(xx, 95)), 2),
                                    h_top=round(float(hh.max()), 2), alto_fis=round(float(hh.max() - hh.min()) + 0.05, 2),
                                    largo_fis=round(float(largo), 2), largo_tot=round(float(lt), 2), d50=round(float(z50 - MUSO), 2),
                                    occl80_ok=not (tot >= 1 and imp80 / tot >= 0.5), tocca_fondo=bool(rr.max() >= o.hc - 1), celle=int(mk.sum()),
                                    occlusione_ok=not (tot >= 1 and imp / tot >= 0.5), frac_muro=round(float(strut[ring].mean()) if ring.any() else 0.0, 2),
                                    classe=classe, cat=cat, zona=zona, fonte="sfondo" if fr_strut >= 0.5 else "piccolino"))
        out.sort(key=lambda b: b["d"])
        return out

    def riga_trasversale(self, classi, Z, xcor):
        """#22: riga bianca larga TRASVERSALE alla via. Maschera linee a 144x256 -> piano strada (forma), distanza dalla STEREO."""
        cv2, o = self.cv2, self.o
        m = np.isin(classi[::2, ::2], self.id_linee).astype(np.uint8)
        if m.sum() < 20:
            return None
        rows = (np.arange(m.shape[0]) * 2 + 1)
        zr = o.z_riga[np.minimum(rows, len(o.z_riga) - 1)]
        n, lab, stt, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
        best = None
        for j in range(1, n):
            if stt[j, cv2.CC_STAT_AREA] < 200:              # una riga larga vera a 3-8 m e' >= 300 px a 144x256; i pezzetti no
                continue
            r, c = np.nonzero(lab == j)
            zg = zr[r]
            okz = np.isfinite(zg) & (zg > MUSO + 0.5) & (zg < 15)
            if okz.sum() < 10:
                continue
            r, c, zg = r[okz], c[okz], zg[okz]
            u = o.x0 + (c * 2 + 1) / o.sc
            Xg = (u - o.cx) * zg / o.f
            dxr = np.percentile(Xg, 95) - np.percentile(Xg, 5); dzr = np.percentile(zg, 95) - np.percentile(zg, 5)
            # 06/12: STRETTA lungo la via (la linea di arresto e' larga 0,5 m: sul piano strada diventa al massimo 0,6 m + l'errore
            # della riga, che cresce con la distanza); un blocco profondo e largo (strisce viste da lontano, chiazze di luce) no
            if dxr < 1.0 or dzr > min(max(1.2, 0.4 * dxr), 0.6 + 0.08 * float(np.median(zg))):
                continue
            zm = float(np.median(zg)); xp = float(np.interp(zm, ZG, xcor))
            if Xg.max() < xp - HW or Xg.min() > xp + HW:
                continue                                       # non attraversa il corridoio
            # OLTRE la riga deve continuare la STRADA (la via che si incrocia) per ~3 m: la riga di bordo di una strada che stiamo
            # attraversando ha subito dietro marciapiede/cordolo/muri (giri della sera 171330 08:21, 173452 01:42: falsi stop)
            ctop = r.min(); cs_ = np.unique(c); zfar = zm + 3.0
            rr_ = [q for q in range(ctop - 1, -1, -1) if np.isfinite(zr[q]) and zr[q] <= zfar]
            if len(rr_) < 2:
                continue
            sub = classi[::2, ::2][rr_][:, cs_]
            if np.isin(sub, self.id_strada).mean() < 0.6 or np.isin(sub, self.id_bordo).mean() > 0.15:
                continue
            # distanza STEREO: celle 36x64 della riga con distanza valida
            ci = np.clip(r * 2 // 8, 0, o.hc - 1); cj = np.clip((c * 2) // 8, 0, o.wc - 1)
            zs = Z[ci, cj]; zs = zs[np.isfinite(zs)]
            if len(zs) < 3:
                continue
            zst = float(np.median(zs))
            if abs(zst - zm) > 0.35 * zm + 0.5:
                continue                                       # stereo e piano non d'accordo: non si usa
            if best is None or zst < best["z"]:
                best = dict(z=zst, d=round(zst - MUSO, 2), da="riga trasversale", largo=round(float(dxr), 1), lungo=round(float(dzr), 1))
        return best


def strisce_pedonali(R, classi, d_cam, xcor):
    """06/12: alla distanza della linea (+-1,5 m sul piano strada) ci sono STRISCE PEDONALI? bande PARALLELE alla via: >= 3 tratti
    separati nella stessa riga dentro il corridoio allargato (+-1,5 m) per >= 2 m di profondita', oppure la classe 'strisce' copre
    >= 40% dei segni a terra."""
    o = R.o; c2 = classi[::2, ::2]
    rows = np.arange(c2.shape[0]) * 2 + 1; zr = o.z_riga[np.minimum(rows, len(o.z_riga) - 1)]
    band = np.nonzero(np.isfinite(zr) & (np.abs(zr - d_cam) <= 2.5))[0]
    if not len(band):
        return False
    segni = np.isin(c2[band], R.id_linee + R.id_strisce + [R.id["linea di stop a terra"]])
    strisce = np.isin(c2[band], R.id_strisce)
    if segni.sum() >= 20 and strisce.sum() >= 0.4 * segni.sum():
        return True
    u = o.x0 + (np.arange(c2.shape[1]) * 2 + 1) / o.sc
    runs, zrun = [], []
    for i, r in enumerate(band):
        X = (u - o.cx) * zr[r] / o.f; xp = float(np.interp(np.clip(zr[r], ZG[0], ZG[-1]), ZG, xcor))
        m = segni[i] & (np.abs(X - xp) <= HW + 1.5)
        if m.sum() < 4:
            continue
        d_ = np.diff(np.concatenate([[0], m.astype(np.int8), [0]]))
        a_, b_ = np.nonzero(d_ == 1)[0], np.nonzero(d_ == -1)[0]
        nr = int(((b_ - a_) >= 2).sum()); runs.append(nr)
        if nr >= 3:
            zrun.append(zr[r])
    # bande parallele LUNGHE lungo la via (strisce: 2,5-4 m); le lettere della scritta STOP (~1,6 m) o una linea spezzata no
    return len(zrun) >= 2 and float(np.median(runs)) >= 3 and (max(zrun) - min(zrun)) >= 2.0


def incrocio(R, classi, d_cam, xcor):
    """06/12 (Daniele: la linea di stop sta a un INCROCIO): oltre la linea la strada si APRE di lato (un'altra via): estensione
    laterale della strada (strada + segni) fra +0,5 e +5 m oltre la linea piu' larga di >= 1,5 m, da un lato, di quella fra -3 e -0,5 m
    prima della linea. -> (aperta: bool, dettaglio)"""
    o = R.o; c2 = classi[::2, ::2]
    rows = np.arange(c2.shape[0]) * 2 + 1; zr = o.z_riga[np.minimum(rows, len(o.z_riga) - 1)]
    u = o.x0 + (np.arange(c2.shape[1]) * 2 + 1) / o.sc
    strada = np.isin(c2, R.id_strada)

    def estensione(z0, z1):
        sx, dx = [], []
        for r in np.nonzero(np.isfinite(zr) & (zr >= z0) & (zr <= z1))[0]:
            X = (u - o.cx) * zr[r] / o.f; xp = float(np.interp(np.clip(zr[r], ZG[0], ZG[-1]), ZG, xcor))
            m = strada[r]
            if m.sum() < 3:
                continue
            j = int(np.argmin(np.abs(X - xp)))
            if not m[j]:
                continue
            a_ = j
            while a_ > 0 and m[a_ - 1]:
                a_ -= 1
            b_ = j
            while b_ < len(m) - 1 and m[b_ + 1]:
                b_ += 1
            sx.append(xp - X[a_]); dx.append(X[b_] - xp)
        return (float(np.median(sx)), float(np.median(dx))) if sx else (None, None)
    pr = estensione(max(d_cam - 3.0, 1.0), d_cam - 0.5); ol = estensione(d_cam + 0.5, d_cam + 5.0)
    if ol[0] is None:
        return False, None
    if pr[0] is None:                                      # prima della linea la strada non si vede (linea vicina): basta che oltre sia larga
        return (ol[0] >= 2.5 or ol[1] >= 2.5), dict(oltre=ol)
    return (ol[0] - pr[0] >= 1.5 or ol[1] - pr[1] >= 1.5), dict(prima=pr, oltre=ol)


def fondo(R, classi, xcor):
    """06/12 (#23): su cosa si va? classe a terra dentro il corridoio a 1,5-5 m: 'marciapiede' se il marciapiede e' piu' della meta'
    di (strada + marciapiede), altrimenti 'strada' (la pista ciclabile la segmentazione non la ha: vale strada, la scelta prudente)."""
    o = R.o; c2 = classi[::2, ::2]
    rows = np.arange(c2.shape[0]) * 2 + 1; zr = o.z_riga[np.minimum(rows, len(o.z_riga) - 1)]
    u = o.x0 + (np.arange(c2.shape[1]) * 2 + 1) / o.sc
    n_m = n_s = 0
    for r in np.nonzero(np.isfinite(zr) & (zr >= 1.5) & (zr <= 5.0))[0]:
        X = (u - o.cx) * zr[r] / o.f; xp = float(np.interp(np.clip(zr[r], ZG[0], ZG[-1]), ZG, xcor))
        m = np.abs(X - xp) <= HW
        n_m += int((c2[r][m] == R.id["marciapiede"]).sum()); n_s += int(np.isin(c2[r][m], R.id_strada).sum())
    return "marciapiede" if n_m > 0.5 * max(n_m + n_s, 1) and n_m >= 20 else "strada"


def cartello_stop_visto(R, classi):
    """cartello STOP della segmentazione (>= 12 px a 288x512): conta come conferma dell'incrocio con lo stop (il cartello sta alla linea)."""
    return int((classi == R.id["cartello stop"]).sum()) >= 12


def stop_classi(R, classi, Z, xcor):
    import maestro_video as M
    cv_ = M.CorVero(np.asarray(xcor, float), MUSO)
    s = V5.stop_dalle_maschere(classi, Z, cv_, R.o, R.id["linea di stop a terra"], R.id["cartello stop"], MUSO)
    return min(s, key=lambda q: q["d"]) if s else None


# ------------------------------------------------------------------------------------------------ corridoi dai sensori
def stati_sensori(testa, fot):
    """k0, dk, v, deg dello sterzo (T4, solo passato) a ogni fotogramma."""
    from corridoio_due_letture import CorridoioDueLetture, PARAMETRI, linea_tesla
    RIS = json.load(open(os.path.join(V5.ASM, "training", "traiettoria", "risultati_linea_tesla.json")))
    par = dict(PARAMETRI, **{k: (float("inf") if v == "inf" else v) for k, v in RIS["varianti"]["T4_tesla_clotoide_ritorno_migliore"].items()})
    par = linea_tesla(par)                                  # tabella in gradi + dritto vero dall'epoca (07/12)
    D = PC.prepara(PC.carica(os.path.join(V5.ASM, "asmile-loggers", "asmile-001", "_sensors", "sensors", testa["sensori"])))
    c = CorridoioDueLetture(D["cal"], params=par)           # calib sterzo dell'epoca del giro
    j = 0; S = np.zeros((len(fot), 4))
    for n, r in enumerate(fot):
        while j < len(D["t"]) and D["t"][j] <= r["t_ms"] / 1000.0:
            c.update(D["t"][j], D["st"][j], D["cum"][j], D["gz"][j]); j += 1
        S[n] = (c.k0, c.dk, c.v, c.deg)
    return S


def stati_ferma(testa, fot, CL):
    """correzione 26: BICI FERMA a ogni fotogramma (ferma_asmile.BiciFerma) da ruota (encoder, 50 Hz), IMU, GPS e scena (quota di pixel
    della segmentazione cambiati fra due fotogrammi), solo passato."""
    fs = os.path.join(V5.ASM, "asmile-loggers", "asmile-001", "_sensors", "sensors", testa["sensori"])
    D = PC.prepara(PC.carica(fs)); righe = FA.carica_sensori(fs)
    B = FA.BiciFerma(); i = j = 0; out = []
    mob = FA.ids_mobili(os.path.join(V5.ASM, "training", "segmentation", "modello_pi", "classi_pi.json"))
    for n, r in enumerate(fot):
        tf = r["t_ms"] / 1000.0
        while i < len(D["t"]) and D["t"][i] <= tf:
            B.aggiorna_ruota(D["t"][i], float(D["v"][i])); i += 1
        while j < len(righe) and righe[j][0] <= tf:
            q = righe[j]; B.aggiorna_imu(q[0], *q[1:7]); B.aggiorna_gps(q[0], q[7], q[8]); j += 1
        B.aggiorna_scena(tf, FA.scena_cambiata(CL[n - 1], CL[n], mob) if n else None)
        out.append(B.stato(tf))
    return out


# ------------------------------------------------------------------------------------------------ rigioco di una sessione
# ------------------------------------------------------------------------------------------------ la catena v1, un fotogramma alla volta
class CatenaV1:
    """La catena di Asmile v1 SOPRA la percezione (oggetti ricchi, tracce, linea di stop, varco, margini, fondo, regole + bici ferma),
    UN FOTOGRAMMA ALLA VOLTA: la stessa classe gira nel rigioco sul Mac (gira()) e a bordo in ombra (pi/autonomous/asmile_v1/ombra_v1.py,
    pacchetto di rilascio). Stato solo del passato.
    fotogramma(t, v, acc_mis, imbardata_dps, classi 288x512, Z 36x64, xc (x del corridoio su ZG), s_row (k0, dk, v, deg dello sterzo),
               ferma (bool usato dalle regole: Z0), ferma_vista (bool misurato, per i conteggi)) -> dec di regole_asmile."""

    def __init__(self, f, cx, cy, montaggio_path):
        self.R = OggettiRicchi(f, cx, cy, montaggio_path)
        self.T = TA.Tracce(); self.ser, self.viste = [], []
        self.linee, self.fermo_da, self.ignora_fino, self.mem, self.kst, self.frena_per, self.n_centro = [], None, -1.0, None, [], set(), {}
        self.odo, self.t_cart, self.storia, self.conta_linee, self.varchi, self.frenando = 0.0, -99.0, [], dict(strisce=0, senza_incrocio=0, mai_vista_lontano=0), [], False
        self.lontane = []; self.c6_t = {}
        self.us = []; self.conta = dict(blob=0, vicini_dentro=0, vicini_tenuti=0, scarti={}, salti=0)
        self.prec_deg = None; self.t_prec = None

    def fotogramma(self, t, v, acc_mis, imbardata_dps, classi, Z, xc, s_row, ferma=False, ferma_vista=None):
        ferma_vista = ferma if ferma_vista is None else ferma_vista
        bl = self.R.misura(classi, Z, xc)
        self.T.aggiorna(t, v, bl, MUSO, imbardata_dps)
        # linea di stop: classi stop + riga trasversale; vista in 2 degli ultimi 3
        s1 = stop_classi(self.R, classi, Z, xc); s2 = self.R.riga_trasversale(classi, Z, xc)
        # 06/12 PLAUSIBILITA' della linea (Daniele: linea larga, di traverso alla via, a un incrocio e/o col cartello/scritta STOP;
        # niente strisce pedonali ne' self.linee lungo la via; confermata su piu' fotogrammi): il cartello vale da solo; una linea/riga vale
        # se non e' una striscia pedonale E (la strada si apre oltre la linea = incrocio, o un cartello STOP visto negli ultimi 3 s)
        dt_ = 0.2 if self.t_prec is None else t - self.t_prec
        self.odo += v * dt_
        if cartello_stop_visto(self.R, classi):
            self.t_cart = t
        acc = []
        for q in (s1, s2):
            if q is None:
                continue
            if q.get("da") == "cartello":
                acc.append(q); continue
            dc = q["d"] + MUSO
            if strisce_pedonali(self.R, classi, dc, xc):
                self.conta_linee["strisce"] += 1; continue
            if not (incrocio(self.R, classi, dc, xc)[0] or t - self.t_cart <= 3.0):
                self.conta_linee["senza_incrocio"] += 1; continue
            acc.append(q)
        sl = min(acc, key=lambda q: q["d"], default=None)
        self.storia = (self.storia + [(self.odo + sl["d"]) if sl else None])[-5:]
        # conferma: >= 3 degli ultimi 5 fotogrammi con la linea FERMA nel mondo (odometro + distanza) entro max(1 m, 15% d)
        pos = [x for x in self.storia if x is not None]
        conf = 0
        if sl is not None and len(pos) >= 3:
            md = float(np.median(pos)); tol = max(1.0, 0.15 * sl["d"])
            conf = sum(abs(x - md) <= tol for x in pos)
        # 06/12 (#25): la linea vale solo se CONFERMATA almeno una volta da lontano (>= 3,5 m): una linea vera si vede da lontano;
        # una 'riga' che nasce gia' a 2-3 m (sotto un camion, un'ombra) non e' uno stop, neanche in memoria. Il cartello vale da solo.
        if sl is not None and conf >= 3:
            pw = self.odo + sl["d"]
            if sl["d"] >= RA.P["D_LINEA_LONTANO"] or sl.get("da") == "cartello":
                self.lontane = [q for q in self.lontane if self.odo - q <= 30.0] + [pw]
            if not any(abs(pw - q) <= max(1.0, 0.15 * sl["d"]) for q in self.lontane):
                self.conta_linee["mai_vista_lontano"] += 1; conf = 0
        self.linee = (self.linee + [sl if conf >= 3 else None])[-3:]
        if v < 0.3:                                           # fermi 2 s DAVANTI a una linea (entro 3 m) -> quella linea si ignora 10 s (A7)
            self.fermo_da = t if self.fermo_da is None else self.fermo_da
            if t - self.fermo_da >= 2.0 and self.mem is not None and self.mem["d"] <= 3.0:
                self.ignora_fino = t + 10.0
        else:
            self.fermo_da = None
        # MEMORIA della linea (la riga esce dal basso dell'immagine a ~3 m): confermata (2 su 3) -> si porta avanti con l'odometro
        # (d -= v dt) finche' non la si passa o ci si ferma; rivista -> si aggiorna
        dt = 0.2 if self.t_prec is None else t - self.t_prec
        if self.mem is not None:
            self.mem["d"] -= v * dt
            if self.mem["d"] <= 0.0:                               # 06/12: linea gia' raggiunta/passata col muso: non si frena piu' per lei
                self.mem = None
        vis = sum(q is not None for q in self.linee)
        if sl is not None and conf >= 3:
            self.mem = dict(d=sl["d"], viste=vis, da=sl.get("da"))
        L = None
        if self.mem is not None:
            L = dict(d=round(self.mem["d"], 2), viste=max(self.mem["viste"], 2), ignora=t <= self.ignora_fino, da=self.mem["da"] + ("" if sl is not None else " (memoria)"))
        elif sl is not None:
            L = dict(d=sl["d"], viste=vis, ignora=t <= self.ignora_fino, da=sl.get("da"))
        if t <= self.ignora_fino:
            self.mem = None
        # stato per le regole; self.n_centro = fotogrammi consecutivi in cui la traccia sta al CENTRO del corridoio (E1: >= 3)
        ogg = []
        nc_new = {}
        for b in bl:
            q, _ = RA.penetrazione(b)
            nc_new[b["id"]] = (self.n_centro.get(b["id"], 0) + 1) if q >= RA.P["P_BORDO"] else 0
            b["n_centro"] = nc_new[b["id"]]; ogg.append(b)
        self.n_centro = nc_new
        deg = s_row[3]; dsdt = 0.0 if self.prec_deg is None else (deg - self.prec_deg) / 0.2; self.prec_deg = deg
        self.kst = [(tt, kk) for tt, kk in self.kst if t - tt <= 2.0] + [(t, abs(s_row[0]))]
        st = dict(v=v, k=s_row[0], dk=s_row[1], dsterzo_dps=dsdt, oggetti=ogg, linea_stop=L, varco=None, margini=(None, None), fondo=fondo(self.R, classi, xc),
                  c6_n={i: sum(1 for x in tt if t - x <= RA.P["C6_RICORDA_S"]) for i, tt in self.c6_t.items()},
                  k_recente=max(kk for _, kk in self.kst), a_mis=max(-acc_mis, 0.0), frena_per=self.frena_per, frenando=self.frenando,
                  ferma=bool(ferma))
        # varco e margini dagli oggetti TENUTI (filtri F*) e non a terra
        ten = [b for b in ogg if RA.filtra(b, st)[0]]
        sx, dx, dsx, ddx, csx, cdx = -2.0, 2.0, None, None, None, None
        msx = mdx = None
        for b in ten:
            if not (0.3 <= b["d"] <= 8.0):
                continue
            cen = 0.5 * (b["xr0"] + b["xr1"])
            if b["xr0"] < -0.3 and b["xr1"] > 0.3:
                continue                                       # al centro: e' un ostacolo, non un lato del varco
            if cen < 0 and b["xr1"] > sx:
                sx, dsx, csx = b["xr1"], b["d"], b["cat"]
            if cen >= 0 and b["xr0"] < dx:
                dx, ddx, cdx = b["xr0"], b["d"], b["cat"]
            if 1.5 <= b["d"] <= 4.0:
                if cen < 0:
                    msx = min(msx, -HW - b["xr1"]) if msx is not None else -HW - b["xr1"]
                else:
                    mdx = min(mdx, b["xr0"] - HW) if mdx is not None else b["xr0"] - HW
        W = None
        if dsx is not None and ddx is not None and dx - sx < 3.0 and abs(dsx - ddx) < 3.0:
            W = dict(larghezza=round(dx - sx, 2), d=min(dsx, ddx), centro=round(0.5 * (sx + dx), 2),
                     fra_veicoli=csx == "veicolo" and cdx == "veicolo")
        self.varchi = (self.varchi + [W])[-3:]
        if W is not None:
            W["conferme"] = sum(q is not None for q in self.varchi)          # 06/12: visto in 2 degli ultimi 3 fotogrammi
        st["varco"] = W; st["margini"] = (msx, mdx)
        t0c = time.perf_counter(); dec = RA.decidi(st); self.us.append((time.perf_counter() - t0c) * 1e6)
        self.frenando = dec["azione"] in FRENA
        self.frena_per = {dec['oid']} if dec['regola'] in ('P1', 'P2') else set()     # isteresi: si continua a frenare per lo stesso oggetto finche' e' dentro
        # conteggi per il punto C
        self.conta["blob"] += len(bl)
        for b in bl:
            ok, rid = RA.filtra(b, st)
            if not ok:
                self.conta["scarti"][rid] = self.conta["scarti"].get(rid, 0) + 1
            if b["zona"] == "dentro" and b["d"] < 1.5:
                self.conta["vicini_dentro"] += 1; self.conta["vicini_tenuti"] += ok
        self.ser.append((t, v, dec["azione"], dec["regola"], dec["motivo"], dec["decel"], dec["sterzo_lato"], dec["sterzo_m"], bool(ferma_vista)))
        if ferma_vista:
            self.conta["fot_ferma"] = self.conta.get("fot_ferma", 0) + 1
            sf = dec.get("senza_ferma")
            if sf and sf["azione"] != "niente":
                k_ = sf["azione"]; self.conta.setdefault("z0_tolte", {}); self.conta["z0_tolte"][k_] = self.conta["z0_tolte"].get(k_, 0) + 1
        occ = {q["id"]: q for q in dec.get("occhio", [])}
        for q in occ.values():
            if q["misurato"]:
                self.c6_t[q["id"]] = [x for x in self.c6_t.get(q["id"], []) if t - x <= RA.P["C6_RICORDA_S"]] + [t]
        self.conta["c6_occhio"] = self.conta.get("c6_occhio", 0) + len(occ); self.conta["c6_entra"] = self.conta.get("c6_entra", 0) + sum(q["entra"] for q in occ.values())
        self.viste.append([dict({k: b[k] for k in ("d", "x", "xr0", "xr1", "h_top", "classe", "cat", "zona", "id", "n", "vp", "vp_sig", "vx", "vx_p", "vx_psig", "vx0", "sx0", "vx1", "sx1", "eta_s", "da_lato", "largo_fis", "largo_tot", "d50", "occl80_ok", "tocca_fondo", "occlusione_ok")},
                           tenuto=RA.filtra(b, st)[0], perche=RA.filtra(b, st)[1], occhio=occ.get(b["id"])) for b in bl[:14]] +
                     ([dict(stop=True, d=L["d"], viste=L["viste"], da=L["da"])] if L else []) +
                     ([dict(varco=True, **W)] if W else []) + [dict(fondo=st["fondo"])])
        self.t_prec = t
        return dec

    def chiudi(self):
        self.conta["salti"] = self.T.salti; self.conta["linee_scartate"] = self.conta_linee
        return self.conta



def gira(sess, lr=False, corr="NUOVO", ferma=True):
    testa, fot, ev, tf, _, _, Xvero = V5.leggi(sess)
    R0 = np.load(os.path.join(V5.RUN, f"ricca_{sess}.npz"))
    CL, ZZ = R0["classi"], (R0["Zlr"] if lr else R0["Z"]).astype(np.float32)
    # 06/12 (v1): le regole sono tarate a 5 Hz (conferme "2 su 3", "3 su 5", n_centro in FOTOGRAMMI) e a bordo la v1 gira a 5 Hz
    # (asmile_v1_ombra.PASSO_S). Un giro estratto piu' fitto (155957: 10 Hz) si prende un fotogramma ogni >= 0,19 s, come a bordo.
    tieni, tl = [], None
    for n, r in enumerate(fot):
        if tl is None or r["t_ms"] / 1000.0 - tl >= PASSO_S:
            tieni.append(n); tl = r["t_ms"] / 1000.0
    if len(tieni) < len(fot):
        fot = [fot[n] for n in tieni]; CL = CL[tieni]; ZZ = ZZ[tieni]
    S = stati_sensori(testa, fot)
    FS = stati_ferma(testa, fot, CL)
    par = CC.NUOVO if corr == "NUOVO" else CC.T4
    XC, *_ = CC.x_su_griglia(S[:, 0], S[:, 1], S[:, 2], par, ZG)
    C = CatenaV1(float(R0["f"]), float(R0["cx"]), float(R0["cy"]), os.path.join(V5.ASM, testa["montaggio"]))
    for n, r in enumerate(fot):
        C.fotogramma(r["t_ms"] / 1000.0, r["v"], r.get("acc", 0.0), r.get("imbardata_dps", 0.0), CL[n], ZZ[n], XC[n], S[n],
                     ferma=bool(ferma and FS[n]["ferma"]), ferma_vista=bool(FS[n]["ferma"]))
    conta = C.chiudi()
    return dict(testa=testa, fot=fot, ev=ev, tf=tf, ser=C.ser, viste=C.viste, XC=XC, S=S, us=C.us, conta=conta)


# ------------------------------------------------------------------------------------------------ misure
def a_stati(ser):
    """(t, v, stato, allerta, motivo, cat) per rigioca_corridoio_v5.misura: EMERGENZA / STOP (ogni frenata) / NORMALE."""
    return [(x[0], x[1], "EMERGENZA" if x[2] == "emergenza" else ("STOP" if x[2] in FRENA else "NORMALE"), False,
             f"{x[3]} {x[4]}", x[3]) for x in ser]


def prima(sess, cauto=False):
    reg = json.load(open(os.path.join(V5.RUN, f"regole_{sess}_arancione.json")))
    s = reg["serie"]["bordo_asmile_arancione"]
    return [(x[0], x[2], ("STOP" if (cauto and x[1] == "CAUTO" and x[2] > 2.2) else x[1]), False, x[3], x[4], x[5], x[6]) for x in s]


def peggiore(ser_like, t0, t1, chiave):
    w = [x for x in ser_like if t0 <= x[0] <= t1]
    if not w:
        return None
    return max(w, key=chiave)


def tabella_correzioni(sess, ser, ser_prima, t0v):
    if sess != "session_20261203_114254":
        return []
    G = RA.GRAVITA; GP = {"NORMALE": 0, "CAUTO": 3, "STOP": 4, "EMERGENZA": 6}
    out = []
    for c in CORREZIONI:
        a, b = t0v + c["da_s"], t0v + c["a_s"]
        n = peggiore(ser, a, b, lambda x: (G[x[2]], -x[0]))
        p = peggiore(ser_prima, a, b, lambda x: (GP.get(x[2], 0), -x[0]))
        az = n[2] if n else None
        if c["atteso"] == ["stop_linea"]:                    # 12, 22: deve esserci il comando di STOP nella finestra
            ok = any(x[2] == "stop_linea" for x in ser if a <= x[0] <= b)
        else:
            ok = None if az is None else (az in c["atteso"])
        out.append(dict(n=c["n"], video=c["video"], atteso=c["atteso"], prima=f"{p[2]}: {p[4][:60]}" if p else "-",
                        dopo=f"{az} [{n[3]}] {n[4][:70]}" if n else "-", esito="ok" if ok else ("ANCORA SBAGLIATO" if ok is False else "?")))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--lr", action="store_true"); ap.add_argument("--corridoio", default="NUOVO")
    ap.add_argument("--sessioni", default=",".join(SESSIONI)); ap.add_argument("--tag", default="")
    ap.add_argument("--senza-ferma", action="store_true", help="come prima della correzione 26 (bici ferma non considerata)"); a = ap.parse_args()
    t0 = time.time(); ris = dict(_nota="asmile_nuovo.py 05/12: catena di bordo (seg round4 c1 INT8 + stereo) + oggetti ricchi + tracce + "
                                       "linea trasversale + corridoio " + a.corridoio + " + regole_asmile. PRIMA = catena di bordo + arancione + "
                                       "policy di oggi (regole_<sess>_arancione.json). 'frenate' = ogni azione che frena (rallenta, frena_dolce, "
                                       "stop_linea, emergenza); prima = STOP/EMERGENZA (prima_con_cauto: anche CAUTO sopra 2,2 m/s).",
                                 opzioni=dict(lr=a.lr, corridoio=a.corridoio, ferma=not a.senza_ferma), sessioni={})
    tot = {}
    for sess in a.sessioni.split(","):
        G = gira(sess, a.lr, a.corridoio, ferma=not a.senza_ferma)
        t0v = G["testa"]["t0_ms"] / 1000.0; minuti = len(G["fot"]) * 0.2 / 60
        m_new, pr_new, in_new = V5.misura(a_stati(G["ser"]), G["ev"], G["tf"], t0v, minuti)
        sp = prima(sess); spc = prima(sess, True)
        m_old, pr_old, in_old = V5.misura(sp, G["ev"], G["tf"], t0v, minuti)
        m_oldc, _, _ = V5.misura(spc, G["ev"], G["tf"], t0v, minuti)
        perse = []
        for x in G["ev"]:
            if pr_old[x["t_ms"]] and not pr_new[x["t_ms"]]:
                perse.append(dict(video=f"{int(x['t_video_s'] // 60):02d}:{x['t_video_s'] % 60:04.1f}", v0_kmh=x["v0_kmh"], causa=x["causa"]))
        fren = []
        for x in G["ev"]:
            tt = x["t_ms"] / 1000
            w = [s for s in G["ser"] if tt - RG.ANTICIPO_S <= s[0] <= tt + RG.TOLL_S and s[2] in FRENA]
            wp = [s for s in sp if tt - RG.ANTICIPO_S <= s[0] <= tt + RG.TOLL_S and s[2] in ("STOP", "EMERGENZA")]
            fren.append(dict(video=f"{int(x['t_video_s'] // 60):02d}:{x['t_video_s'] % 60:04.1f}", v0_kmh=round(x["v0_kmh"], 1), causa=x["causa"],
                             prima="SI" if wp else "NO", dopo="SI" if w else "NO", dopo_regola=(f"{w[0][2]} [{w[0][3]}] {w[0][4][:60]}" if w else "")))
        us = np.array(G["us"])
        ris["sessioni"][sess] = dict(frenate_escluse_dal_registro=G["testa"].get("frenate_escluse", []), prima=m_old, prima_con_cauto=m_oldc, dopo=m_new, frenate_vere_perse_rispetto_a_prima=perse,
                                     frenate_daniele=fren, in_piu_dopo=in_new, conteggi=G["conta"],
                                     regole_us=dict(mediana=round(float(np.median(us)), 1), p99=round(float(np.percentile(us, 99)), 1), max=round(float(us.max()), 1)),
                                     regole_per_frenata={k: sum(1 for e in in_new if e["motivo"].startswith(k + " ")) for k in [r[0] for r in RA.TABELLA]},
                                     correzioni=tabella_correzioni(sess, G["ser"], sp, t0v))
        ris["sessioni"][sess]["regole_per_frenata"] = {k: v for k, v in ris["sessioni"][sess]["regole_per_frenata"].items() if v}
        for k, m in (("prima", m_old), ("prima_con_cauto", m_oldc), ("dopo", m_new)):
            q = tot.setdefault(k, dict(frenate_daniele=0, prese=0, episodi_in_moto=0, emergenze=0, in_piu=0, minuti_in_moto=0.0))
            for kk in ("frenate_daniele", "prese", "episodi_in_moto", "emergenze", "in_piu"):
                q[kk] += m[kk]
            q["minuti_in_moto"] = round(q["minuti_in_moto"] + minuti, 1)
        json.dump(dict(sessione=sess, corridoio=a.corridoio, serie=G["ser"], viste=G["viste"], XC=np.round(G["XC"], 3).tolist(),
                       t_ms=[r["t_ms"] for r in G["fot"]]),
                  open(os.path.join(V5.RUN, f"nuovo_{sess}{('_' + a.tag) if a.tag else ''}.json"), "w"))
        s = ris["sessioni"][sess]
        print(f"{sess}: PRIMA prese {m_old['prese']}/{m_old['frenate_daniele']} in piu' {m_old['in_piu']} ({m_old['in_piu_al_minuto']}/min) emerg {m_old['emergenze']} | "
              f"DOPO prese {m_new['prese']} in piu' {m_new['in_piu']} ({m_new['in_piu_al_minuto']}/min) emerg {m_new['emergenze']} | perse {len(perse)} | "
              f"us {s['regole_us']} | {s['conteggi']['scarti']} salti {s['conteggi']['salti']}", flush=True)
    for q in tot.values():
        q["in_piu_al_minuto"] = round(q["in_piu"] / max(q["minuti_in_moto"], 1e-6), 2)
    ris["totale"] = tot; ris["minuti_mac"] = round((time.time() - t0) / 60, 2)
    out = OUT[:-5] + (f"_{a.tag}" if a.tag else "") + ".json"
    json.dump(ris, open(out, "w"), indent=1, ensure_ascii=False)
    print(json.dumps(tot, indent=0)); print("->", out)


if __name__ == "__main__":
    main()
