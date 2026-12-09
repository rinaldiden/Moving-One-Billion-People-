"""Fuoco ASSOLUTO di una camera: larghezza 10-90% dei bordi netti (px), sul profilo lungo il gradiente.
A fuoco su OV9281 1280x800 ~1.5-2.5 px; morbido > 3 px. Indipendente dall'altra camera (non serve la B).
Uso: python3 logger02/larghezza_bordi.py img1.jpg [img2.jpg ...]   oppure  --live A|B [host]"""
import sys
import numpy as np, cv2


def larghezze(im, n_max=3000):
    g = cv2.GaussianBlur(im, (3, 3), 0).astype(np.float32)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    mag = np.hypot(gx, gy)
    ed = cv2.Canny(im, 60, 150) > 0
    if ed.sum() < 50:                        # fotogramma nero/coperto: nessun bordo
        return np.zeros((0, 3))
    ys, xs = np.nonzero(ed & (mag > np.percentile(mag[ed], 70)))
    if len(xs) > n_max:
        k = np.random.default_rng(0).choice(len(xs), n_max, replace=False); ys, xs = ys[k], xs[k]
    t = np.arange(-7, 7.01, 0.25)
    out = []
    h, w = im.shape
    for x, y in zip(xs, ys):
        if not (10 < x < w - 10 and 10 < y < h - 10):
            continue
        nx, ny = gx[y, x] / mag[y, x], gy[y, x] / mag[y, x]
        px = (x + t * nx).astype(np.float32); py = (y + t * ny).astype(np.float32)
        p = cv2.remap(im.astype(np.float32), px[None], py[None], cv2.INTER_LINEAR)[0]
        lo, hi = p[:6].mean(), p[-6:].mean()
        if hi - lo < 40:                     # bordo con poco contrasto: non usato
            continue
        q = (p - lo) / (hi - lo)
        try:
            a = t[np.nonzero(q >= 0.1)[0][0]]; b = t[np.nonzero(q >= 0.9)[0][0]]
        except IndexError:
            continue
        if 0 < b - a < 8 and np.all(np.diff(np.convolve(q, np.ones(3) / 3, 'same')[2:-2]) > -0.08):
            out.append((x, y, b - a))
    return np.array(out)


def riassunto(nome, im):
    r = larghezze(im)
    h, w = im.shape
    print('%s: bordi %d, larghezza 10-90%% mediana %.2f px (p25 %.2f, p75 %.2f)' % (
        nome, len(r), np.median(r[:, 2]), *np.percentile(r[:, 2], [25, 75])))
    for j, yn in enumerate(('alto', 'centro', 'basso')):
        cel = []
        for i, xn in enumerate(('sx', 'centro', 'dx')):
            m = (r[:, 0] // (w / 3) == i) & (r[:, 1] // (h / 3) == j)
            cel.append('%s %s' % (xn, '%.2f' % np.median(r[m, 2]) if m.sum() > 10 else ' -- '))
        print('   %-6s ' % yn + '  '.join(cel))
    return float(np.median(r[:, 2]))


if __name__ == '__main__':
    if sys.argv[1] == '--live':
        sys.path.insert(0, __file__.rsplit('/', 2)[0] + '/logger/depth/calib_rock/logger02_v2')
        import foto_metro as F
        sys.path.insert(0, __file__.rsplit('/', 1)[0])
        from flotta import ip_a, serve
        host = sys.argv[3] if len(sys.argv) > 3 else serve(ip_a())   # 07/12: niente IP nel repo pubblico (flotta.csv locale)
        url = f'http://{host}:81/stream' if sys.argv[2] == 'A' else f'http://{host}:82/b/stream'
        riassunto(sys.argv[2], F.grab(url, 1.5))
    else:
        for f in sys.argv[1:]:
            riassunto(f.rsplit('/', 1)[-1], cv2.imread(f, 0))
