"""rete_numpy.py -- il decisore a bordo SENZA torch: stessa rete di rete.py in numpy puro (float32), pesi da un .npz.
esporta(m, path): dai pesi torch al .npz (sul Mac). DecisoreNP(path).passo(ogg[5,N,F], glob[5,G]) -> dict (azione, decel, lato, sm, regola).
Solo numpy + math: deve girare uguale sul Pi (test: test_rete_numpy in esame_a.py confronta con torch, differenza < 1e-4)."""
import numpy as np


def esporta(m, path):
    sd = {k: v.detach().cpu().numpy().astype(np.float32) for k, v in m.state_dict().items()}
    np.savez(path, **sd)


def _sig(x):
    return 1.0 / (1.0 + np.exp(-x))


class DecisoreNP:
    def __init__(self, path):
        z = np.load(path)
        self.W = {k: z[k] for k in z.files}
        W = self.W
        self.o1, self.b1 = W["ogg.0.weight"].T.copy(), W["ogg.0.bias"]
        self.o2, self.b2 = W["ogg.2.weight"].T.copy(), W["ogg.2.bias"]
        self.p, self.pb = W["passo.0.weight"].T.copy(), W["passo.0.bias"]
        self.wi, self.wh = W["gru.weight_ih_l0"].T.copy(), W["gru.weight_hh_l0"].T.copy()
        self.bi, self.bh = W["gru.bias_ih_l0"], W["gru.bias_hh_l0"]
        self.H = self.wh.shape[0]
        self.teste = {n: (W[f"t_{n}.weight"].T.copy(), W[f"t_{n}.bias"]) for n in ("az", "dec", "lato", "sm", "reg")}

    def avanti(self, ogg, glob):
        """ogg [S,N,F] float32, glob [S,G] -> uscite grezze (logit) dell'ultimo passo."""
        ogg = np.asarray(ogg, np.float32); glob = np.asarray(glob, np.float32)
        pres = ogg[..., 0:1]
        e = np.maximum(np.maximum(ogg @ self.o1 + self.b1, 0) @ self.o2 + self.b2, 0) * pres      # [S,N,h]
        mx = np.maximum((e - 1e4 * (1 - pres)).max(1), 0.0)
        sm = e.sum(1) / 4.0
        x = np.maximum(np.concatenate([glob, mx, sm], -1) @ self.p + self.pb, 0)                    # [S,h_passo]
        h = np.zeros(self.H, np.float32); H = self.H
        gi_all = x @ self.wi + self.bi
        for t in range(x.shape[0]):
            gi = gi_all[t]; gh = h @ self.wh + self.bh
            r = _sig(gi[:H] + gh[:H]); z = _sig(gi[H:2 * H] + gh[H:2 * H]); n = np.tanh(gi[2 * H:] + r * gh[2 * H:])
            h = (1 - z) * n + z * h
        return {k: h @ w + b for k, (w, b) in self.teste.items()}

    def passo(self, ogg, glob):
        o = self.avanti(ogg, glob)
        return dict(azione=int(np.argmax(o["az"])), decel=max(float(o["dec"][0]), 0.0), lato=int(np.argmax(o["lato"])),
                    sm=max(float(o["sm"][0]), 0.0), regola=int(np.argmax(o["reg"])), logit_az=o["az"])
