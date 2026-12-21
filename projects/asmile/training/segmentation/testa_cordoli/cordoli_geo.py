"""cordoli_geo.py — D056: l'etichetta del CORDOLO non si copia dal maestro (nel parchetto il maestro lo vede solo allo 0,7-1,2%
dell'immagine e chiama 'marciapiede' il fondo del parco): la conferma la DA' LA GEOMETRIA DELLE DUE CAMERE.

Cordolo / bordo del marciapiede / gradino basso / bordo di aiuola o fioriera a terra = un GRADINO di 5-25 cm sopra il piano su
cui sta la bici, lungo una linea continua (>= 1 m nella vista dall'alto). Passi, tutto nell'ingresso di Asmile (rif 288x512):
  1. piano della strada SOTTO LA BICI: RANSAC sui punti della disparita' davanti (z 1,2-4,5 m, |x| < 1 m) con l'altezza della
     camera vicina al montaggio (+-6 cm); poi tutti i punti entro 4 cm rifiniscono. (Nel parchetto il piano piu' grande e' il prato
     rialzato: per questo il piano si prende dove sta la bici, non il piu' grande.)
  2. altezza H di ogni pixel sopra quel piano (disparita' 72x128 ricampionata, pixel a 512).
  3. SALITO = pixel a 5-35 cm; STRADA = |H| < tolleranza (3 cm + 0,8 cm per metro). Un pixel e' di TRANSIZIONE se entro ~25 cm
     (metrici, raggio in pixel che cresce verso il basso) c'e' sia STRADA sia SALITO, e il salire si ferma (entro ~60 cm piu' in la'
     non si va oltre 45 cm: altrimenti e' la base di un muro, di un'auto, di una persona -> 'ignora', non cordolo).
  4. la fascia si stringe sullo SPIGOLO vero: dove l'altezza passa a meta' del gradino (H fra 0,35 e 0,75 del gradino locale)
     allargato di 2 px, oppure sul bordo d'immagine (Canny) dentro la fascia.
  5. pezzi continui: componente con lunghezza >= 1 m nella vista dall'alto e altezza mediana del gradino 5-25 cm -> CORDOLO (1).
Etichetta: 1 = cordolo confermato, 0 = sicuro non cordolo (piano strada o cielo/lontano oltre 12 m esclusi), 255 = ignora
(fascia di transizione non confermata, basi di oggetti alti, oltre 10 m, disparita' incerta).
"""
import numpy as np, cv2

H512, W512 = 288, 512


def punti(z):
    D = cv2.resize(z["disp"], (W512, H512), interpolation=cv2.INTER_LINEAR)
    f, cx, cy, fB = float(z["f"]), float(z["cx"]), float(z["cy"]), float(z["fB"])
    vv, uu = np.mgrid[0:H512, 0:W512].astype(np.float32)
    Z = fB / np.maximum(D, 0.3); X = (uu - cx) * Z / f; Y = (vv - cy) * Z / f
    return X, Y, Z, D


def piano_bici(z, X, Y, Z):
    h0 = float(z["h0"]); cy = float(z["cy"])
    vv = np.mgrid[0:H512, 0:W512][0]
    ok = (vv > cy + 10) & (Z > 1.2) & (Z < 4.5) & (np.abs(X) < 1.0)
    P = np.stack([X[ok], Y[ok], Z[ok]], 1)
    if len(P) < 150:
        return None
    rng = np.random.RandomState(0)
    P = P[rng.choice(len(P), min(3000, len(P)), replace=False)]
    best = None
    for _ in range(200):
        a = P[rng.choice(len(P), 3, replace=False)]; n = np.cross(a[1] - a[0], a[2] - a[0]); nn = np.linalg.norm(n)
        if nn < 1e-6:
            continue
        n = n / nn; n = n if n[1] > 0 else -n
        if n[1] < 0.96:
            continue
        d = float(n @ a[0])
        if abs(d - h0) > 0.06:
            continue
        inl = np.abs(P @ n - d) < 0.03
        if best is None or inl.sum() > best[2]:
            best = (n, d, int(inl.sum()))
    if best is None or best[2] < 0.35 * len(P):
        return None
    # rifinitura su tutti i punti vicini al piano (fino a 9 m), minimi quadrati y = a z + b x + c
    ok2 = (vv > cy + 4) & (Z > 1.2) & (Z < 9) & (np.abs(X) < 4)
    Q = np.stack([X[ok2], Y[ok2], Z[ok2]], 1); Q = Q[np.abs(Q @ best[0] - best[1]) < 0.04]
    if len(Q) < 100:
        return best[0], best[1], best[2] / len(P)
    A = np.stack([Q[:, 2], Q[:, 0], np.ones(len(Q))], 1); a_, b_, c_ = np.linalg.lstsq(A, Q[:, 1], rcond=None)[0]
    n = np.array([-b_, 1.0, -a_]); k = np.linalg.norm(n)
    return n / k, c_ / k, best[2] / len(P)


def _filtro_righe(H, cy, fun, fatt, rmin=2, rmax=40):
    """min/max locale con raggio che dipende dalla riga (metri costanti sul piano): r = fatt * (v - cy)."""
    out = np.full_like(H, np.nan)
    v0 = int(max(0, cy + 2))
    bande = list(range(v0, H512, 8))
    for b in bande:
        r = int(np.clip(fatt * (b + 4 - cy), rmin, rmax))
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
        a, e = max(0, b - r), min(H512, b + 8 + r)
        blk = H[a:e]
        res = cv2.dilate(blk, k) if fun == "max" else cv2.erode(blk, k)
        out[b:b + 8] = res[b - a:b - a + min(8, H512 - b)]
    return out


def gradino_lati(H, valido, cy, fatt=0.35):
    """per ogni pixel: medie di H in 4 riquadri (sopra/sotto/sinistra/destra, lato ~fatt*(v-cy) px ~ 30 cm sul piano) staccati di
    2 px; -> (massimo salto fra lati opposti, media del lato basso, media del lato alto)."""
    Hv = np.where(valido, H, 0).astype(np.float32); Wv = valido.astype(np.float32)
    best = np.zeros_like(Hv); lo = np.zeros_like(Hv); hi = np.zeros_like(Hv)
    v0 = int(max(0, cy + 2))
    for b in range(v0, H512, 8):
        r = int(np.clip(fatt * (b + 4 - cy), 3, 40)); s = r // 2 + 2
        a_, e_ = max(0, b - r - s), min(H512, b + 8 + r + s)
        S = cv2.boxFilter(Hv[a_:e_], -1, (r, r), normalize=False, borderType=cv2.BORDER_CONSTANT)
        N = cv2.boxFilter(Wv[a_:e_], -1, (r, r), normalize=False, borderType=cv2.BORDER_CONSTANT)
        M = np.where(N > 0.5 * r * r, S / np.maximum(N, 1), np.nan)
        def sh(dy, dx):
            o = np.full_like(M, np.nan); hh, ww = M.shape
            ys, yd = (slice(dy, hh), slice(0, hh - dy)) if dy >= 0 else (slice(0, hh + dy), slice(-dy, hh))
            xs, xd = (slice(dx, ww), slice(0, ww - dx)) if dx >= 0 else (slice(0, ww + dx), slice(-dx, ww))
            o[yd, xd] = M[ys, xs]; return o
        coppie = [(sh(-s, 0), sh(s, 0)), (sh(0, -s), sh(0, s))]
        rb = slice(b - a_, b - a_ + min(8, H512 - b))
        g = np.zeros((rb.stop - rb.start, W512), np.float32); l_ = np.zeros_like(g); h_ = np.zeros_like(g)
        for A, B in coppie:
            A, B = A[rb], B[rb]; dlt = np.abs(A - B); dlt = np.nan_to_num(dlt, nan=0.0)
            m = dlt > g; g[m] = dlt[m]; l_[m] = np.fmin(A, B)[m]; h_[m] = np.fmax(A, B)[m]
        best[b:b + 8] = g; lo[b:b + 8] = l_; hi[b:b + 8] = h_
    return best, lo, hi


STRADA_IN_USO = (43, 32, 33, 40, 44, 52, 54)                               # classi di Asmile sul piano strada (vernice compresa)
SALITO_IN_USO = (45, 47, 42, 31)                                            # marciapiede, prato, fioriera, gradino
CORDOLO_IN_USO = 46
M2F_STRADA, M2F_MARC, M2F_CORD, M2F_PRATO = 0, 2, 3, 4                      # indici dello sfondo del maestro (STUFF)


def etichetta(z, zmax=8.0, debug=False):
    """CANDIDATI (Asmile in uso 'cordolo', maestro 'cordolo', confine strada|marciapiede-prato di Asmile e del maestro, piede del
    salito della stereo) CONFERMATI dal gradino misurato con le due camere entro ~45 cm: dal lato basso il piano della bici, dal
    lato alto 5-30 cm, e oltre (~90 cm) niente sopra 45 cm (se no e' la base di un muro/auto/persona). Pezzi >= 1 m -> 1.
    Negativi difficili: candidati di Asmile o del maestro dove la stereo dice PIANO (gradino < 2,5 cm entro 7 m) -> 0.
    -> (lab 288x512: 1 cordolo, 0 no, 255 ignora; info) o (None, info) se il piano sotto la bici non si trova."""
    X, Y, Z, D = punti(z)
    p = piano_bici(z, X, Y, Z)
    if p is None:
        return None, dict(piano=None)
    n, d, frac = p
    H = (d - (n[0] * X + n[1] * Y + n[2] * Z)).astype(np.float32)
    cy = float(z["cy"])
    vv = np.mgrid[0:H512, 0:W512][0]
    valido = (vv > cy + 3) & (Z < zmax) & (Z > 0.8) & (D > 1.0)
    tol = 0.03 + 0.008 * Z
    strada_g = valido & (np.abs(H) < tol)
    gradino, basso, alto_lato = gradino_lati(H, valido, cy)
    # gradino a DUE LATI (medie di riquadri ~30 cm da una parte e dall'altra della linea, non minimi/massimi: sul porfido il rumore
    # della stereo arriva a +-5-10 cm a macchie e coi minimi/massimi le rotaie di granito dei vicoli passavano per cordoli, 02/12):
    # lato basso vicino al piano della bici, lato alto 6-40 cm piu' su (soglia che cresce con la distanza); lato alto oltre 40 cm =
    # parete (muro, auto, gamba): non cordolo
    conferma = valido & (np.abs(basso) < 0.10 + 0.01 * Z) & (gradino > np.maximum(0.06, 0.03 + 0.006 * Z)) & (alto_lato - basso < 0.40)
    piatto = valido & (gradino < 0.025) & (Z < 7)
    cl, m2 = z["classi"], z["m2f"]
    k3 = np.ones((3, 3), np.uint8); dil = lambda m, r=1: cv2.dilate(m.astype(np.uint8), np.ones((2 * r + 1, 2 * r + 1), np.uint8)).astype(bool)
    c_uso = cl == CORDOLO_IN_USO
    c_m2f = m2 == M2F_CORD
    # confine SOTTILE fra la strada di Asmile e il salito di Asmile (marciapiede/prato/fioriera/gradino): 2 px per lato
    strada_c = np.isin(cl, STRADA_IN_USO); salito_c = np.isin(cl, SALITO_IN_USO)
    c_conf = dil(strada_c, 2) & dil(salito_c, 2)
    up = valido & (H > np.maximum(0.05, tol + 0.02)) & (H < 0.30)
    c_geo = dil(up, 2) & ~up & strada_g          # piede del salito: 2 px sul lato strada
    cand = (c_uso | c_m2f | c_conf | c_geo) & valido
    pos = cand & conferma
    k, L, st, _ = cv2.connectedComponentsWithStats(pos.astype(np.uint8), connectivity=8)
    lab = np.zeros((H512, W512), np.uint8)
    pezzi = []
    for i in range(1, k):
        if st[i, 4] < 12:
            lab[L == i] = 255; continue
        m = L == i
        P = np.stack([X[m], Z[m]], 1); c = P.mean(0)
        w, V = np.linalg.eigh(np.cov((P - c).T)); pl = (P - c) @ V[:, 1]
        lung = float(np.percentile(pl, 97) - np.percentile(pl, 3))
        g = float(np.median(gradino[m]))
        da = "".join(s for s, c_ in (("u", c_uso), ("m", c_m2f), ("c", c_conf), ("g", c_geo)) if (c_ & m).sum() >= 0.2 * m.sum())
        # una sola fonte debole (solo confine di Asmile o solo stereo): gradino >= 10 cm (sul porfido il confine sbaglia, 02/12)
        ok = lung >= 1.0 and 0.06 <= g <= 0.40 and (len(da) >= 2 or "u" in da or "m" in da or g >= 0.10)
        pezzi.append(dict(lung=round(lung, 2), gradino=round(g, 3), z=round(float(np.median(Z[m])), 2), px=int(m.sum()), ok=ok, da=da))
        lab[m] = 1 if ok else 255
    # ignora: candidati non confermati e non piatti, il bordo attorno ai positivi, il fondo oltre zmax
    # FASCIA INTERA (2o giro 21/12, Daniele: «li devi vedere tutti anche tu maestro»): la conferma della stereo cade sul piede
    # del cordolo; l'etichetta e' tutta la fascia fra il piano strada e il piano sopra (alzata + spigolo):
    #  a) pezzi del maestro 'cordolo' che toccano un pezzo confermato e che la stereo non smentisce (non piatti, sotto 45 cm);
    #  b) SOLO dove il maestro non c'e' (fotogrammi senza maschere): l'alzata, pixel entro ~12 cm dal pezzo confermato fra 2 cm e il
    #     70% del lato alto (con la disparita' liscia, di piu' allagava il prato e le collinette dietro: guardato 21/12).
    conf1 = lab == 1
    fascia = np.zeros_like(conf1)
    senza_maestro = bool((m2 == 255).mean() > 0.95)
    if conf1.any():
        km, Lm = cv2.connectedComponents((c_m2f & valido).astype(np.uint8), connectivity=8)
        tocca = set(np.unique(Lm[dil(conf1, 3) & (Lm > 0)]).tolist())
        for i in tocca:
            mm = Lm == i
            if (piatto[mm].mean() < 0.5) and (H[mm] < 0.45).mean() > 0.9:
                fascia |= mm
        Hm = cv2.medianBlur(H.astype(np.float32), 5)
        vic = np.zeros_like(conf1); v0 = int(max(0, cy + 2))
        for b in range(v0, H512, 8):                                       # ~25 cm sul piano: raggio in pixel che cresce in basso
            r = int(np.clip(0.14 * (b + 4 - cy), 2, 15)); a_, e_ = max(0, b - r), min(H512, b + 8 + r)
            vic[b:b + 8] = cv2.dilate(conf1[a_:e_].astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))[b - a_:b - a_ + min(8, H512 - b)] > 0
        if senza_maestro:
            fascia |= vic & valido & (Hm > 0.02) & (Hm < basso + 0.7 * (alto_lato - basso)) & (alto_lato - basso < 0.40)
    lab[fascia] = 1
    neg_diff = (c_uso | c_m2f) & piatto & (lab != 1)
    incerto = (cand & ~neg_diff & (lab != 1)) | (dil(lab == 1, 2) & (lab != 1)) | ((vv > cy + 3) & ~valido)
    lab[incerto] = 255
    info = dict(piano=dict(n=[round(float(x), 4) for x in n], d=round(float(d), 3), frac=round(float(frac), 2)), pezzi=pezzi,
                px_cordolo=int((lab == 1).sum()), px_zero=int((lab == 0).sum()), px_neg_diff=int((neg_diff & (lab == 0)).sum()),
                px_uso=int(c_uso.sum()), px_m2f=int(c_m2f.sum()))
    if debug:
        info.update(H=H, conferma=conferma, piatto=piatto, cand=cand, Z=Z)
    return lab, info
