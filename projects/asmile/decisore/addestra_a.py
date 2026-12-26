"""addestra_a.py -- fase A: copiare le regole buone. Corpus (con filtri regole_buone.json), rete, albero, predizione.
Nessun dato del giorno INTATTO (dataset._guardia). Iperparametri FISSATI a priori (non tarati sui giorni di prova):
epoche 25, batch 256, AdamW lr 3e-3, wd 1e-4, seme 0."""
import os, sys, time
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as Fn
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import codifica as C, dataset as D, pavimento as PV, rete, albero   # noqa: E401,E402

torch.set_num_threads(4)
EPOCHE, BATCH, LR, WD, SEME = 25, 256, 3e-3, 1e-4, 0
ABL_GLOB = ("frenando", "a_freno_proprio")                          # stato scritto dalle regole al passo prima (non una misura)
ABL_OGG = ("in_frena_per", "in_tenuti_prima", "in_v3_prima", "c6_n")  # idem: memoria delle regole
IDX_FRENI = [D.AZ_IDX[a] for a in D.FRENI]


class Corpus:
    def __init__(self, sessioni, versione, ablazione=False):
        self.versione, self.ablazione = versione, ablazione
        O, G, W, self.giorno, self.sess, self.t, self.v, self.ferma, self.valido = [], [], [], [], [], [], [], [], []
        pa, pd, az, ri, de, la, sm, fuori = [], [], [], [], [], [], [], []
        off = 0
        for s in sessioni:
            Z = D.tensori(s); B = D.bersagli(Z, versione); T = len(Z["t"])
            O.append(Z["ogg"]); G.append(Z["glob"]); W.append(D.finestre(T) + off); off += T
            self.giorno += [D.giorno(s)] * T; self.sess += [s] * T
            self.t.append(Z["t"]); self.v.append(Z["v"]); self.ferma.append(Z["ferma"]); self.valido.append(B["valido"])
            pa.append(Z["pav_az"]); pd.append(Z["pav_dec"]); az.append(B["az"]); ri.append(B["regola_idx"]); de.append(B["decel"])
            la.append(B["lato"]); sm.append(B["sterzo_m"]); fuori.append(B["fuori"])
        cat = lambda L: np.concatenate(L)
        self.ogg, self.glob, self.win = cat(O), cat(G), cat(W)
        if ablazione:
            ci = [C.GLOB_NOMI.index(n) for n in ABL_GLOB]; co = [C.OGG_NOMI.index(n) for n in ABL_OGG]
            self.glob[:, ci] = 0.0; self.ogg[:, :, co] = 0
        self.giorno, self.sess = np.array(self.giorno), np.array(self.sess)
        self.t, self.v, self.ferma, self.valido = cat(self.t), cat(self.v), cat(self.ferma), cat(self.valido)
        self.pav_az, self.pav_dec = cat(pa), cat(pd)
        self.az, self.regola_idx, self.decel, self.lato, self.sterzo_m, self.fuori = cat(az), cat(ri), cat(de), cat(la), cat(sm), cat(fuori)
        self.N = len(self.t)

    def batch(self, rows):
        w = self.win[rows]                                           # [B,5]
        return (torch.from_numpy(self.ogg[w].astype(np.float32)), torch.from_numpy(self.glob[w]))

    def piatto(self, rows):
        return albero.piatto(self.ogg[rows], self.glob[rows])


def pesi_classe(az, n=7):
    c = np.bincount(az, minlength=n).astype(np.float64) + 1.0
    w = (c.sum() / (n * c)) ** 0.5
    return np.clip(w / w.mean(), 0.2, 5.0).astype(np.float32)


def addestra_rete(K, righe, seme=SEME, epoche=EPOCHE, log=None):
    torch.manual_seed(seme); rng = np.random.RandomState(seme)
    n_reg = len(D.regole_elenco())
    m = rete.Decisore(7, n_reg)
    opt = torch.optim.AdamW(m.parameters(), lr=LR, weight_decay=WD)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epoche)
    wc = torch.from_numpy(pesi_classe(K.az[righe]))
    az = torch.from_numpy(K.az[righe].astype(np.int64)); ri = torch.from_numpy(K.regola_idx[righe].astype(np.int64))
    de = torch.from_numpy(K.decel[righe]); la = torch.from_numpy(K.lato[righe].astype(np.int64)); sm = torch.from_numpy(K.sterzo_m[righe])
    freno = torch.isin(az, torch.tensor(IDX_FRENI + [D.AZ_IDX["rallenta"]]))
    m.train()
    for ep in range(epoche):
        perm = rng.permutation(len(righe)); tot = 0.0
        for i in range(0, len(perm), BATCH):
            b = perm[i:i + BATCH]
            og, gl = K.batch(righe[b])
            o = m(og, gl)
            l = Fn.cross_entropy(o["az"], az[b], weight=wc)
            fb = freno[b]
            if fb.any():
                l = l + 0.5 * Fn.smooth_l1_loss(o["dec"][fb], de[b][fb])
            l = l + 0.3 * Fn.cross_entropy(o["lato"], la[b])
            sb = la[b] > 0
            if sb.any():
                l = l + 0.3 * Fn.smooth_l1_loss(o["sm"][sb], sm[b][sb])
            l = l + 0.5 * Fn.cross_entropy(o["reg"], ri[b])
            opt.zero_grad(); l.backward(); nn.utils.clip_grad_norm_(m.parameters(), 2.0); opt.step(); tot += float(l) * len(b)
        sched.step()
        if log and (ep % 5 == 4 or ep == epoche - 1):
            log(f"   epoca {ep + 1}/{epoche} loss {tot / len(perm):.4f}")
    m.eval()
    return m


@torch.no_grad()
def predici_rete(m, K, righe, chunk=2048):
    R = dict(az=[], dec=[], lato=[], sm=[], reg=[], paz=[])
    for i in range(0, len(righe), chunk):
        og, gl = K.batch(righe[i:i + chunk]); o = m(og, gl)
        R["paz"].append(torch.softmax(o["az"], -1).numpy()); R["az"].append(o["az"].argmax(-1).numpy())
        R["dec"].append(o["dec"].clamp(min=0).numpy()); R["lato"].append(o["lato"].argmax(-1).numpy()); R["sm"].append(o["sm"].clamp(min=0).numpy())
        R["reg"].append(o["reg"].argmax(-1).numpy())
    return {k: np.concatenate(v) for k, v in R.items()}


def addestra_albero(K, righe):
    X = K.piatto(righe)
    peso = pesi_classe(K.az[righe])[K.az[righe]]
    ta = albero.Albero().fit(X, K.az[righe], 7, extra=K.decel[righe][:, None], peso=peso)
    tr = albero.Albero().fit(X, K.regola_idx[righe], len(D.regole_elenco()), peso=None)
    return ta, tr


def predici_albero(alberi, K, righe):
    ta, tr = alberi
    X = K.piatto(righe)
    Pa, E = ta.predici(X); Pr, _ = tr.predici(X)
    return dict(az=Pa.argmax(1), paz=Pa, dec=np.maximum(E[:, 0], 0), reg=Pr.argmax(1))


def proposta(az_idx, decel, lato_idx=0):
    a = D.AZIONI[int(az_idx)]
    return dict(azione=a, decel=float(decel) if a in D.FRENI else 0.0, sterzo_lato=D.LATI[int(lato_idx)])
