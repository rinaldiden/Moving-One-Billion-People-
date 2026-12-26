"""albero.py -- albero di decisione di RIFERIMENTO (verdetto 18/12 «TIENI»: rete spiegabile/alberi come riferimento da battere).
CART con Gini in numpy puro (niente sklearn). Ingressi = vettore piatto del PASSO ATTUALE: glob + i 3 oggetti piu' urgenti + massimo e somma
su tutti gli oggetti. Bersagli: classe (azione o regola) + media foglia della decel."""
import numpy as np
import codifica as C

N_TOP = 3


def piatto(ogg, glob):
    """ogg [...,12,F], glob [...,G] -> [..., G + 3F + 2F]"""
    ogg = ogg.astype(np.float32)
    top = ogg[..., :N_TOP, :].reshape(*ogg.shape[:-2], N_TOP * C.F_OGG)
    return np.concatenate([glob, top, ogg.max(-2), ogg.sum(-2) / 4.0], axis=-1)


def nomi_piatto():
    n = list(C.GLOB_NOMI)
    for j in range(N_TOP):
        n += [f"ogg{j}.{x}" for x in C.OGG_NOMI]
    n += [f"max.{x}" for x in C.OGG_NOMI] + [f"somma.{x}" for x in C.OGG_NOMI]
    return n


class Albero:
    def __init__(self, profondita=9, min_foglia=15, soglie=24):
        self.pmax, self.minf, self.ns = profondita, min_foglia, soglie
        self.nodi = []

    def fit(self, X, y, n_classi, extra=None, peso=None):
        X = np.asarray(X, np.float32); y = np.asarray(y); n = len(y)
        w = np.ones(n, np.float32) if peso is None else np.asarray(peso, np.float32)
        self.K = n_classi; self.nodi = []; self.extra = extra
        qs = np.linspace(0.04, 0.96, self.ns)
        thr_glob = np.quantile(X, qs, axis=0).T           # [F, ns] soglie candidate (quantili globali: veloce, deterministico)
        thr_glob = [np.unique(t) for t in thr_glob]
        Y1 = np.eye(n_classi, dtype=np.float32)[y] * w[:, None]
        stack = [(np.arange(n), 0, -1, 0)]
        self.nodi.append(None)
        while stack:
            idx, prof, padre, nid = stack.pop()
            cnt = Y1[idx].sum(0)
            ginip = 1 - ((cnt / max(cnt.sum(), 1e-9)) ** 2).sum()
            nodo = dict(cnt=cnt, n=len(idx), feat=-1)
            if extra is not None:
                nodo["extra"] = extra[idx].mean(0)
            if prof >= self.pmax or len(idx) < 2 * self.minf or ginip < 1e-6:
                self.nodi[nid] = nodo; continue
            Xi, Yi = X[idx], Y1[idx]
            best = (0.0, None, None)
            tot = Yi.sum(0); tw = tot.sum(); nI = len(idx)
            for f0 in range(0, X.shape[1], 48):                    # a blocchi di feature: [n, f*t] <= ~ 48*24 colonne
                fs = range(f0, min(f0 + 48, X.shape[1]))
                th = np.stack([np.pad(thr_glob[f], (0, self.ns - len(thr_glob[f])), constant_values=np.inf) for f in fs])   # [f, ns]
                M = (Xi[:, f0:f0 + len(fs), None] <= th[None]).reshape(nI, -1).astype(np.float32)      # [n, f*ns]
                nl = M.sum(0)
                CL = Yi.T @ M                                       # [K, f*ns] conteggio pesato a sinistra
                CR = tot[:, None] - CL
                wl, wr = CL.sum(0), CR.sum(0)
                with np.errstate(divide="ignore", invalid="ignore"):
                    gl = 1 - ((CL / wl) ** 2).sum(0); gr = 1 - ((CR / wr) ** 2).sum(0)
                    gain = ginip - (wl / tw) * gl - (wr / tw) * gr
                gain = np.where((nl >= self.minf) & (nI - nl >= self.minf) & (wl > 0) & (wr > 0) & np.isfinite(gain), gain, -1.0)
                j = int(np.argmax(gain))
                if gain[j] > best[0] + 1e-9:
                    best = (float(gain[j]), f0 + j // self.ns, float(th.reshape(-1)[j]))
            if best[1] is None or best[0] < 1e-4:
                self.nodi[nid] = nodo; continue
            f, th = best[1], best[2]; m = Xi[:, f] <= th
            sx, dx = len(self.nodi), len(self.nodi) + 1
            self.nodi += [None, None]
            nodo.update(feat=f, thr=float(th), sx=sx, dx=dx); self.nodi[nid] = nodo
            stack.append((idx[m], prof + 1, nid, sx)); stack.append((idx[~m], prof + 1, nid, dx))
        return self

    def _foglia(self, x):
        n = self.nodi[0]
        while n["feat"] >= 0:
            n = self.nodi[n["sx"] if x[n["feat"]] <= n["thr"] else n["dx"]]
        return n

    def predici(self, X):
        P = np.zeros((len(X), self.K), np.float32); E = None
        for i, x in enumerate(X):
            n = self._foglia(x); P[i] = n["cnt"] / max(n["cnt"].sum(), 1e-9)
            if "extra" in n:
                if E is None:
                    E = np.zeros((len(X), len(n["extra"])), np.float32)
                E[i] = n["extra"]
        return P, E

    def n_foglie(self):
        return sum(1 for n in self.nodi if n and n["feat"] < 0)
