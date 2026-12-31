#!/usr/bin/env python3
"""STL di mesh_v96/ -> mesh_v96/mesh_v96.js (compatto, caricabile da file:// con <script src>).
Ogni parte: posizioni int16 quantizzate, normali int8 (lisce con angolo di piega 40 gradi), indici uint32, tutto base64.
Il frame resta quello di MISURE_3D (mm; x avanti, y sinistra, z su). Controlla anche che la tacca -1 + foro dietro,
derivati dal modello a tacca 0, coincidano con i file _001 esportati da Fusion."""
import base64, json, os, sys
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
Q = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mesh_v96")
DT = np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])

def leggi(nome):
    f = os.path.join(Q, nome)
    n = int(np.fromfile(f, dtype='<u4', count=1, offset=80)[0])
    d = np.fromfile(f, dtype=DT, count=n, offset=84)
    assert 84 + 50 * n == os.path.getsize(f)
    t = d['v'].astype(np.float64)
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    # orienta secondo la normale scritta nel file (se c'e')
    sg = np.sign(np.einsum('ij,ij->i', fn, d['n'].astype(np.float64)))
    flip = sg < 0
    t[flip] = t[flip][:, ::-1]
    return t

def componenti(t):
    v = t.reshape(-1, 3); k = np.round(v * 1000).astype(np.int64)
    u, inv = np.unique(k, axis=0, return_inverse=True); f = inv.reshape(-1, 3)
    N = len(u); r = np.concatenate([f[:, 0], f[:, 1]]); c = np.concatenate([f[:, 1], f[:, 2]])
    nc, lab = connected_components(coo_matrix((np.ones(len(r)), (r, c)), shape=(N, N)), directed=False)
    return lab[f[:, 0]]

def codifica(t, crease=40.0):
    v = t.reshape(-1, 3); k = np.round(v * 1000).astype(np.int64)
    u, inv = np.unique(k, axis=0, return_inverse=True); f = inv.reshape(-1, 3); P = u / 1000.0
    fn = np.cross(P[f[:, 1]] - P[f[:, 0]], P[f[:, 2]] - P[f[:, 0]])
    ar = np.linalg.norm(fn, axis=1); ok = ar > 1e-12
    fnu = np.zeros_like(fn); fnu[ok] = fn[ok] / ar[ok, None]
    ns = np.zeros_like(P)
    for j in range(3): np.add.at(ns, f[:, j], fn)
    nl = np.linalg.norm(ns, axis=1); nl[nl == 0] = 1; ns /= nl[:, None]
    cn = ns[f]                                           # (T,3,3) normale liscia per angolo
    uso = np.einsum('tkj,tj->tk', cn, fnu) > np.cos(np.radians(crease))
    nc = np.where(uso[:, :, None], cn, fnu[:, None, :])
    nq = np.clip(np.round(nc * 127), -127, 127).astype(np.int8)
    ok3 = np.repeat(ok, 3)
    f = f[ok]; nq = nq[ok]
    chiave = np.concatenate([f.reshape(-1, 1), nq.reshape(-1, 3).astype(np.int64)], axis=1)
    uk, ii = np.unique(chiave, axis=0, return_inverse=True)
    pos = P[uk[:, 0]]; nor = uk[:, 1:].astype(np.int8); idx = ii.reshape(-1).astype(np.uint32)
    lo, hi = pos.min(0), pos.max(0); c0 = (lo + hi) / 2; sc = max((hi - lo).max() / 2 / 32767.0, 1e-6)
    pq = np.round((pos - c0) / sc).astype(np.int16)
    b64 = lambda a: base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()
    return dict(nv=int(len(pq)), nt=int(len(idx) // 3), s=sc, o=[float(x) for x in c0], p=b64(pq), n=b64(nor), i=b64(idx))

def parte(t, lab, sel):
    return t[np.isin(lab, sel)]

def main():
    out = {}
    dx = leggi("sterzo_dx_tacca0_come_disegno.stl"); ld = componenti(dx)
    sx = leggi("sterzo_sx_tacca0_come_disegno.stl"); ls = componenti(sx)
    tel = leggi("telaio_dietro_tacca0_come_disegno.stl"); lt = componenti(tel)
    def ruota_lab(t, lab):   # componente con piu' di 5000 triangoli e ingombro 532 = gomma+cerchio
        r = []
        for c in np.unique(lab):
            p = t[lab == c].reshape(-1, 3)
            if (lab == c).sum() > 5000 and abs((p[:, 2].max() - p[:, 2].min()) - 532) < 2: r.append(c)
        return r
    rd, rs, rt = ruota_lab(dx, ld), ruota_lab(sx, ls), ruota_lab(tel, lt)
    assert len(rd) == 1 and len(rs) == 1 and len(rt) == 1, (rd, rs, rt)
    pezzi = {
        "ruota_dx": parte(dx, ld, rd), "fuso_dx": parte(dx, ld, [c for c in np.unique(ld) if c not in rd]),
        "ruota_sx": parte(sx, ls, rs), "fuso_sx": parte(sx, ls, [c for c in np.unique(ls) if c not in rs]),
        "ruota_dietro": parte(tel, lt, rt), "telaio_dietro": parte(tel, lt, [c for c in np.unique(lt) if c not in rt]),
        "giunti": leggi("giunti_dentati_tacca0_come_disegno.stl"),
        "fisso": leggi("avantreno_fisso_tacca0_come_disegno.stl"),
        "piantone": leggi("piantone_tacca0_come_disegno.stl"),
    }
    # controllo: tacca -1 + foro dietro derivati = file _001 di Fusion
    th = np.radians(12.0); c, s = np.cos(th), np.sin(th)
    def deriva(t, shift):
        p = t.reshape(-1, 3).copy(); p[:, 0] += shift; x, z = p[:, 0].copy(), p[:, 2] - 266.0
        p[:, 0] = c * x + s * z; p[:, 2] = -s * x + c * z + 266.0; return p
    ref = leggi("sterzo_dx_001_tacca-1_foro_dietro.stl"); lr = componenti(ref); rr = ruota_lab(ref, lr)
    a = deriva(pezzi["ruota_dx"], -61.57); b = parte(ref, lr, rr).reshape(-1, 3)
    e = max(np.abs(a.min(0) - b.min(0)).max(), np.abs(a.max(0) - b.max(0)).max())
    print("ruota dx derivata vs _001 Fusion: scarto massimo sull'ingombro %.3f mm" % e); assert e < 0.5
    g = leggi("giunti_dentati_001_tacca-1.stl").reshape(-1, 3); g2 = deriva(pezzi["giunti"], 0)
    e2 = max(np.abs(g.min(0) - g2.min(0)).max(), np.abs(g.max(0) - g2.max(0)).max())
    print("giunti derivati vs _001: %.3f mm" % e2); assert e2 < 0.5
    tot = 0
    for k, t in pezzi.items():
        out[k] = codifica(t); tot += len(out[k]["p"]) + len(out[k]["n"]) + len(out[k]["i"])
        print(k, "triangoli", len(t), "vertici", out[k]["nv"])
    fo = os.path.join(Q, "mesh_v96.js")
    open(fo, "w").write("window.MESH_V96=" + json.dumps(out, separators=(",", ":")) + ";\n")
    print("scritto", fo, "%.1f MB" % (os.path.getsize(fo) / 1e6))
main()
