#!/usr/bin/env python3
"""tempo_v5.py — ASMILE CHE GUARDA NEL TEMPO (Daniele 04/12: "fai con i video della chiavetta visti dal maestro che capisce come
e dove sto andando. e da li' addestra asmile e fallo girare su quei due video e vediamo").

Il primo v5 (teste_v5.py) guardava UN fotogramma alla volta: corridoio appena meglio di quello di bordo, freno inutile (1/23).
Qui Asmile riceve gli ULTIMI 3 s (15 fotogrammi a 5 Hz, come a bordo) e la storia dei sensori, e impara dalla LETTURA DEL MAESTRO
sui video (training/perception_pipeline/maestro_video.py -> asmile-loggers/_maestro_video/<sess>.jsonl):
  ingresso per ogni passo: feature della base CONGELATA round4 c1 (segmentazione identica, 128x9x16, cache
           ~/.asmile_seg_models/pi/tempo_v5/<sess>.npz) + velocita' ruota, accelerazione, sterzo, imbardata, curvatura di bordo;
  rete:    per fotogramma conv 1x1 128->32 + conv 3x3 + lineare -> 128; GRU 128 sui 15 passi; tre teste sull'ultimo passo:
  uscite:  (1) CORRIDOIO futuro: x a 0,5..15 m e posizione a 1/2/3/5 s, come CORREZIONE del corridoio di bordo (L 2,5 m);
           (2) FRENATA: probabilita' che Daniele cominci a frenare entro 2 s + decelerazione di picco/media nei 3 s dopo;
           (3) CAUSA: nessuna / persona_bici / veicolo / stop / stretto / curva (imparata sui fotogrammi dei 2 s prima di ogni
               frenata di Daniele, col perche' del maestro: Daniele > VLM > oggetti stereo > curva del percorso vero).
  Frenate di PROVA e del limiter fuori dalla perdita del freno (maestro_video: escludi_freno).
DIVISIONE PER SESSIONE: PROVA = 03/12 pomeriggio (171330, 173452) MAI nel train ne' per scegliere epoca/soglia (se Asmile imparasse
su quei due video li "ricorderebbe" e il risultato sarebbe falso); VAL (epoca e soglia del freno) = altre sessioni; TRAIN = il resto.
Comandi:
  nice -n 10 ~/.asmile_depth_venv/bin/python tempo_v5.py allena [--epoche 30] [--seme 0]
  ~/.asmile_depth_venv/bin/python tempo_v5.py prova      -> numeri sulla PROVA contro: corridoio di bordo, dritto, v5 a fotogrammi
           singoli rigiocato sugli stessi fotogrammi, e la policy di bordo (rigioca_moto_relativo.py); rigioco in ordine di tempo
           -> risultati_tempo_v5.json (git) + ~/.asmile_seg_models/pi/runs/tempo_v5/rigioco_<sess>.npz (per il video)
  ~/.asmile_depth_venv/bin/python tempo_v5.py tempi      -> ms per passo della parte nuova su CPU a 1 thread (stima per il Pi)
"""
import argparse, glob, json, os, random, sys, time
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ASM, "training", "traiettoria"))
MV = os.path.join(ASM, "asmile-loggers", "_maestro_video")
FEAT = os.path.expanduser("~/.asmile_seg_models/pi/tempo_v5")
RUN = os.path.expanduser("~/.asmile_seg_models/pi/runs/tempo_v5")
RIS = os.path.join(HERE, "risultati_tempo_v5.json")
PROVA = ["session_20261203_171330", "session_20261203_173452"]
VAL = ["session_20261203_114254", "session_20261202_154400", "session_20261125_100852", "session_20261125_092522"]
CAUSE = ["nessuna", "persona_bici", "veicolo", "stop", "stretto", "curva"]
W = 15                     # passi di storia (3 s a 5 Hz)
NZ = 30; Z5, Z10 = 9, 19
L_BORDO = 2.5
V_MIN_CORR = 0.8           # come il dataset del corridoio: sotto = bici ferma
H_PREAVVISO = 2.0


# ------------------------------------------------------------------------------------------------ dati
def carica_sessione(sess):
    L = [json.loads(l) for l in open(os.path.join(MV, f"{sess}.jsonl"))]
    testa = L[0]; fot = [x for x in L if x["tipo"] == "fotogramma"]; ev = [x for x in L if x["tipo"] in ("frenata", "sterzata")]
    z = np.load(os.path.join(FEAT, f"{sess}.npz"))
    assert len(z["t_ms"]) == len(fot) and np.all(z["t_ms"] == np.array([f["t_ms"] for f in fot])), sess
    return testa, fot, ev, z


def prior_bordo(k, v, segno=1.0):
    """corridoio di bordo (curvatura che decade con L 2,5 m) e posizione sull'arco a v*t: la rete ne impara la correzione."""
    import prove_corridoio as PC
    import valuta_v5 as V
    X = PC.percorso_k(segno * k, L_BORDO).astype(np.float32)
    P = np.array([V.arco(segno * k, L_BORDO, v * h) for h in (1, 2, 3, 5)], np.float32)
    return X, P


class Dati:
    """tutte le sessioni in RAM: feature (N,128,9,16) fp16 normali e specchiate, sensori, bersagli, indici delle finestre."""
    def __init__(self, sessioni):
        self.sess, F9, FS, S, X, P, X0, P0, X0s, P0s = [], [], [], [], [], [], [], [], [], []
        self.ok_f, self.y, self.dec, self.causa, self.v, self.t, self.rec, self.ev, self.storia, self.inmoto = [], [], [], [], [], [], [], {}, [], []
        self.t0 = {}
        n0 = 0
        for s in sessioni:
            testa, fot, ev, z = carica_sessione(s)
            self.ev[s] = ev; self.t0[s] = testa["t0_ms"] / 1000.0
            F9.append(z["feat9"]); FS.append(z["feat9_specchio"])
            caus = np.full(len(fot), -1, np.int64)
            tt = np.array([f["t_ms"] / 1000 for f in fot])
            for e in ev:
                if e["tipo"] != "frenata" or e.get("prova"):
                    continue
                m = (tt >= e["t_ms"] / 1000 - H_PREAVVISO) & (tt <= e["t_ms"] / 1000 + 0.5)
                caus[m] = CAUSE.index(e["causa"])
            for j, f in enumerate(fot):
                S.append([f["v"] / 5.0, f["acc"] / 2.0, f["sterzo_deg"] / 30.0, f["imbardata_dps"] / 30.0, f["k_bordo"] * 10.0])
                X.append([np.nan if q is None else q for q in f["x_vero"]])
                P.append([[np.nan, np.nan] if f["tempo"].get(h) is None else f["tempo"][h] for h in ("1s", "2s", "3s", "5s")])
                a, b = prior_bordo(f["k_bordo"], f["v"]); X0.append(a); P0.append(b)
                a, b = prior_bordo(f["k_bordo"], f["v"], -1.0); X0s.append(a); P0s.append(b)
                self.ok_f.append(f["dec_picco3"] is not None and not f["escludi_freno"])
                self.y.append(float(f["frena_entro2"])); self.dec.append([f["dec_picco3"] or 0.0, f["dec_media3"] or 0.0])
                self.v.append(f["v"]); self.t.append(f["t_ms"] / 1000); self.sess.append(s); self.rec.append(f)
                # finestra: i W passi precedenti della stessa sessione, contigui (salto > 0,5 s = si ricomincia)
                st = [n0 + j]
                while len(st) < W:
                    k = st[0] - n0 - 1
                    if k < 0 or tt[k + 1] - tt[k] > 0.5:
                        break
                    st.insert(0, n0 + k)
                self.storia.append([st[0]] * (W - len(st)) + st)
            self.causa.append(caus); n0 += len(fot)
        self.F9 = np.concatenate(F9); self.FS = np.concatenate(FS)
        self.S = np.array(S, np.float32); self.X = np.array(X, np.float32); self.P = np.array(P, np.float32)
        self.X0 = np.array(X0); self.P0 = np.array(P0); self.X0s = np.array(X0s); self.P0s = np.array(P0s)
        self.ok_f = np.array(self.ok_f); self.y = np.array(self.y, np.float32); self.dec = np.array(self.dec, np.float32)
        self.causa = np.concatenate(self.causa); self.v = np.array(self.v); self.t = np.array(self.t); self.sess = np.array(self.sess)
        self.storia = np.array(self.storia, np.int64)
        self.segno_s = np.array([1, 1, -1, -1, -1], np.float32)            # sensori che cambiano segno con lo specchio

    def lotto(self, ii, specchio=False, dev="cpu"):
        h = self.storia[ii]                                                # (B, W)
        f = torch.from_numpy((self.FS if specchio else self.F9)[h.ravel()].astype(np.float32)).view(len(ii), W, 128, 9, 16)
        s = self.S[h] * (self.segno_s if specchio else 1.0)
        sg = -1.0 if specchio else 1.0
        X = self.X[ii] * sg; P = self.P[ii].copy(); P[..., 0] *= sg
        X0 = self.X0s[ii] if specchio else self.X0[ii]; P0 = self.P0s[ii] if specchio else self.P0[ii]
        T = lambda a: torch.from_numpy(np.ascontiguousarray(a, np.float32)).to(dev)
        return f.to(dev), T(s), T(X), T(P), T(X0), T(P0)


# ------------------------------------------------------------------------------------------------ rete
class AsmileTempo(nn.Module):
    def __init__(self, c=32, d=128, ns=5, drop=0.3):
        super().__init__()
        self.enc = nn.Sequential(nn.Conv2d(128, c, 1, bias=False), nn.BatchNorm2d(c), nn.ReLU(inplace=True),
                                 nn.Conv2d(c, c, 3, 1, 1, bias=False), nn.BatchNorm2d(c), nn.ReLU(inplace=True),
                                 nn.Flatten(), nn.Dropout(drop), nn.Linear(c * 9 * 16, d), nn.ReLU(inplace=True))
        self.gru = nn.GRU(d + ns, d, batch_first=True)
        n = d + ns
        self.corr = nn.Sequential(nn.Dropout(drop), nn.Linear(n, 256), nn.ReLU(inplace=True), nn.Linear(256, NZ + 8))
        self.freno = nn.Sequential(nn.Dropout(drop), nn.Linear(n, 128), nn.ReLU(inplace=True), nn.Linear(128, 3))
        self.causa = nn.Sequential(nn.Dropout(drop), nn.Linear(n, 64), nn.ReLU(inplace=True), nn.Linear(64, len(CAUSE)))

    def forward(self, f, s):
        B, T = f.shape[:2]
        e = self.enc(f.reshape(B * T, *f.shape[2:])).view(B, T, -1)
        h, _ = self.gru(torch.cat([e, s], 2))
        z = torch.cat([h[:, -1], s[:, -1]], 1)
        c = self.corr(z); b = self.freno(z)
        return c[:, :NZ], c[:, NZ:].view(-1, 4, 2), F.softplus(b[:, :2]), b[:, 2], self.causa(z)


@torch.no_grad()
def predici(net, D, ii, dev):
    net.eval(); out = [[] for _ in range(5)]
    for a in range(0, len(ii), 256):
        b = ii[a:a + 256]
        f, s, _, _, X0, P0 = D.lotto(b, False, dev)
        xs, ps, dc, lg, ca = net(f, s)
        for k, y in enumerate((xs + X0, ps + P0, dc, torch.sigmoid(lg), torch.softmax(ca, 1))):
            out[k].append(y.cpu().numpy())
    return [np.concatenate(o) for o in out]


# ------------------------------------------------------------------------------------------------ misure
def errori_corridoio(X, P, Xv, Pv):
    out = {}
    for nome, iz in (("5m", Z5), ("10m", Z10)):
        m = np.isfinite(Xv[:, iz]); e = np.abs(X[m, iz] - Xv[m, iz]) * 100
        out[f"laterale_{nome}_cm"] = dict(mediana=round(float(np.median(e)), 1), p90=round(float(np.percentile(e, 90)), 1), n=int(m.sum()))
    for nome, ih in (("2s", 1), ("3s", 2)):
        m = np.isfinite(Pv[:, ih, 0]); e = np.hypot(*(P[m, ih] - Pv[m, ih]).T); el = np.abs(P[m, ih, 0] - Pv[m, ih, 0])
        out[f"posizione_{nome}_m"] = dict(mediana=round(float(np.median(e)), 2), p90=round(float(np.percentile(e, 90)), 2),
                                          solo_laterale_mediana=round(float(np.median(el)), 2), n=int(m.sum()))
    return out


def frenate_eval(D, ii, prob, soglia, causa_p=None):
    """frenate di Daniele prese (un fotogramma sopra soglia nei 2 s prima dell'inizio), frenate in piu' per minuto in moto,
    causa giusta (media delle probabilita' di causa nei 2 s prima, contro il perche' del maestro)."""
    ii = np.asarray(ii); pos = prob > soglia
    ss, tt = D.sess[ii], D.t[ii]
    tot = prese = giuste = giuste_prese = n_c = 0; lista = []
    falsi = 0; minuti = 0.0; episodi = []
    for s in sorted(set(ss)):
        m = ss == s; idx = np.where(m)[0]; idx = idx[np.argsort(tt[idx])]
        evs = [e for e in D.ev[s] if e["tipo"] == "frenata" and not e.get("prova")]
        evs = [e for e in evs if np.any((tt[idx] >= e["t_ms"] / 1000 - H_PREAVVISO) & (tt[idx] <= e["t_ms"] / 1000))]
        g = np.diff(tt[idx]); minuti += float(g[g <= 0.5].sum() + 0.2) / 60
        for e in evs:
            t0 = e["t_ms"] / 1000; w = idx[(tt[idx] >= t0 - H_PREAVVISO) & (tt[idx] <= t0)]
            pr = bool(pos[w].any()); tot += 1; prese += pr
            cp = None
            if causa_p is not None:
                cp = CAUSE[int(causa_p[w].mean(0).argmax())]; n_c += 1; giuste += cp == e["causa"]; giuste_prese += pr and cp == e["causa"]
            t_first = float(tt[w][pos[w]][0] - t0) if pr else None
            lista.append(dict(sessione=s, t_video_s=e["t_video_s"], v0_kmh=e["v0_kmh"], presa=pr, anticipo_s=None if t_first is None else round(-t_first, 1),
                              causa_maestro=e["causa"], causa_da=e["causa_da"], causa_asmile=cp))
        ultimo = -1e9; cur = None
        for j in idx:
            if not pos[j]:
                continue
            r = D.rec[j]
            vero = any(tt[j] <= e["t_ms"] / 1000 + 0.01 and e["t_ms"] / 1000 - tt[j] <= H_PREAVVISO for e in evs) or r["in_frenata"] or r["escludi_freno"]
            if not vero:
                if tt[j] - ultimo > 1.0:
                    falsi += 1; cur = dict(sessione=s, t0=float(tt[j]), t1=float(tt[j])); episodi.append(cur)
                elif cur is not None:
                    cur["t1"] = float(tt[j])
                ultimo = tt[j]
    return dict(frenate_daniele=tot, prese=prese, frazione_presa=round(prese / max(tot, 1), 3), frenate_in_piu=falsi,
                minuti_in_moto=round(minuti, 1), in_piu_al_minuto=round(falsi / max(minuti, 1e-6), 2), soglia=round(float(soglia), 3),
                causa_giusta=None if causa_p is None else round(giuste / max(n_c, 1), 3),
                causa_giusta_sulle_prese=None if causa_p is None else round(giuste_prese / max(prese, 1), 3)), lista, episodi


def soglia_val(D, ii, prob):
    """la soglia che prende piu' frenate con <= 1 frenata in piu' al minuto (a parita', meno in piu')."""
    best = None
    for s in sorted(set(np.round(np.quantile(prob, np.linspace(0.5, 0.998, 50)), 4))):
        m, _, _ = frenate_eval(D, ii, prob, s)
        key = (m["in_piu_al_minuto"] <= 1.0, m["frazione_presa"], -m["in_piu_al_minuto"])
        if best is None or key > best[0]:
            best = (key, float(s), m)
    return best[1], best[2]


def punteggio_corr(e):
    return sum(e[k]["mediana"] / 100 + 0.25 * e[k]["p90"] / 100 for k in ("laterale_5m_cm", "laterale_10m_cm")) + \
        sum(e[k]["mediana"] + 0.25 * e[k]["p90"] for k in ("posizione_2s_m", "posizione_3s_m"))


def divisione():
    tutte = sorted(os.path.basename(f)[:-6] for f in glob.glob(os.path.join(MV, "session_*.jsonl"))
                   if os.path.exists(os.path.join(FEAT, os.path.basename(f)[:-6] + ".npz")))
    va = [s for s in tutte if s in VAL]; te = [s for s in tutte if s in PROVA]
    tr = [s for s in tutte if s not in VAL and s not in PROVA]
    return tr, va, te


# ------------------------------------------------------------------------------------------------ allena
def allena(a):
    torch.manual_seed(a.seme); random.seed(a.seme); np.random.seed(a.seme)
    tr_s, va_s, te_s = divisione()
    print(f"sessioni train {len(tr_s)} {tr_s}\nval {va_s}\nprova {te_s} (NON caricate)", flush=True)
    D = Dati(tr_s + va_s)                                                 # la PROVA non viene nemmeno letta
    tr = np.where(np.isin(D.sess, tr_s))[0]; va = np.where(np.isin(D.sess, va_s))[0]
    va_c = va[D.v[va] >= V_MIN_CORR]
    print(f"fotogrammi: train {len(tr)}, val {len(va)}; frenate train {int(sum(1 for s in tr_s for e in D.ev[s] if e['tipo'] == 'frenata' and not e.get('prova')))}"
          f", val {int(sum(1 for s in va_s for e in D.ev[s] if e['tipo'] == 'frenata' and not e.get('prova')))}", flush=True)
    dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    if dev.type == "mps":
        torch.mps.set_per_process_memory_fraction(0.35)
    net = AsmileTempo().to(dev)
    okb = D.ok_f[tr]; pw = torch.tensor(float((D.y[tr][okb] == 0).sum() / max(1, (D.y[tr][okb] == 1).sum())), device=dev)
    cc = np.bincount(D.causa[tr][D.causa[tr] >= 0], minlength=len(CAUSE)).astype(np.float32)
    wc = torch.tensor(np.where(cc > 0, cc.sum() / np.maximum(cc, 1) / len(CAUSE), 0.0), dtype=torch.float32, device=dev).clamp(max=10)
    print("cause nei fotogrammi di train:", dict(zip(CAUSE, cc.astype(int).tolist())), flush=True)
    opt = torch.optim.AdamW(net.parameters(), lr=a.lr, weight_decay=a.wd)
    passi = a.epoche * (len(tr) // a.batch)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, a.lr, total_steps=passi, pct_start=0.1)
    os.makedirs(RUN, exist_ok=True); storia = []; best_c = best_f = None; t0 = time.time()
    # campionamento: i fotogrammi prima delle frenate (pochi) contano di piu'
    pesi = np.where(D.y[tr] > 0, 3.0, 1.0); pesi /= pesi.sum()
    for ep in range(1, a.epoche + 1):
        net.train(); tl = 0.0; nb = len(tr) // a.batch
        for _ in range(nb):
            b = np.random.choice(tr, a.batch, p=pesi)
            sp = random.random() < 0.5
            f, s, X, P, X0, P0 = D.lotto(b, sp, dev)
            ok = torch.from_numpy(D.ok_f[b]).to(dev); y = torch.from_numpy(D.y[b]).to(dev); dc = torch.from_numpy(D.dec[b]).to(dev)
            ca = torch.from_numpy(D.causa[b]).to(dev)
            if random.random() < 0.3:                                    # a volte niente storia: Asmile deve reggere anche all'avvio
                f = f[:, -1:].expand_as(f).contiguous(); s = s[:, -1:].expand_as(s).contiguous()
            xp, pp, dp, lp, cp = net(f, s); xp = xp + X0; pp = pp + P0
            mx = torch.isfinite(X); mp = torch.isfinite(P); mv = torch.from_numpy(D.v[b] >= V_MIN_CORR).to(dev)
            mx &= mv[:, None]; mp &= mv[:, None, None]
            l_x = F.smooth_l1_loss(xp[mx], X[mx], beta=0.3) if mx.any() else xp.sum() * 0
            l_p = F.smooth_l1_loss(pp[mp], P[mp], beta=0.5) if mp.any() else pp.sum() * 0
            l_d = F.smooth_l1_loss(dp[ok], dc[ok], beta=0.3) if ok.any() else dp.sum() * 0
            l_b = F.binary_cross_entropy_with_logits(lp[ok], y[ok], pos_weight=pw / 3.0) if ok.any() else lp.sum() * 0
            mc = ca >= 0
            l_c = F.cross_entropy(cp[mc], ca[mc], weight=wc) if mc.any() else cp.sum() * 0
            loss = l_x + 0.5 * l_p + l_d + 0.5 * l_b + 0.3 * l_c
            opt.zero_grad(set_to_none=True); loss.backward(); opt.step(); sched.step(); tl += float(loss.detach())
        Xv, Pv, Dv, Bv, Cv = predici(net, D, va, dev)
        jc = np.isin(va, va_c)
        ec = errori_corridoio(Xv[jc], Pv[jc], D.X[va_c], D.P[va_c]); sc = punteggio_corr(ec)
        so, mf = soglia_val(D, va, Bv)
        mfc, _, _ = frenate_eval(D, va, Bv, so, Cv)
        sf = mf["frazione_presa"] - 0.1 * mf["in_piu_al_minuto"]
        storia.append(dict(ep=ep, loss=round(tl / nb, 4), corridoio=ec, freno=mfc))
        print(f"ep {ep}/{a.epoche} loss {tl / nb:.3f} | val 5m {ec['laterale_5m_cm']['mediana']} 10m {ec['laterale_10m_cm']['mediana']} cm "
              f"pos2s {ec['posizione_2s_m']['mediana']} 3s {ec['posizione_3s_m']['mediana']} m | freno {mf['prese']}/{mf['frenate_daniele']} "
              f"in piu'/min {mf['in_piu_al_minuto']} s {so:.3f} causa {mfc['causa_giusta']} | {(time.time() - t0) / 60:.1f} min", flush=True)
        stato = dict(modello=net.state_dict(), ep=ep, soglia=so)
        if best_c is None or sc < best_c[0]:
            best_c = (sc, ep); torch.save(stato, os.path.join(RUN, "corridoio.pt"))
        if best_f is None or sf > best_f[0]:
            best_f = (sf, ep, so, mfc); torch.save(stato, os.path.join(RUN, "freno.pt"))
    json.dump(dict(epoche=a.epoche, seme=a.seme, epoca_corridoio=best_c[1], epoca_freno=best_f[1], soglia_val=best_f[2], freno_val=best_f[3],
                   sessioni=dict(train=tr_s, val=va_s, prova=te_s), n=dict(train=int(len(tr)), val=int(len(va))),
                   minuti=round((time.time() - t0) / 60, 1), storia=storia), open(os.path.join(RUN, "risultati.json"), "w"), indent=1)
    print(f"FATTO in {(time.time() - t0) / 60:.1f} min: corridoio ep {best_c[1]}, freno ep {best_f[1]} soglia {best_f[2]:.3f}", flush=True)


# ------------------------------------------------------------------------------------------------ prova (una volta, alla fine)
def v5_sugli_stessi(D, te):
    """il v5 a fotogrammi singoli (teste_v5, varianti i e ik) rigiocato sugli STESSI fotogrammi della prova (ritaglio del dataset)."""
    import train_v5 as TR
    feats = np.concatenate([np.load(os.path.join(FEAT, f"{s}.npz"))["feat18_v5"] for s in PROVA])
    righe = [dict(v=D.v[i], k=D.rec[i]["k_bordo"]) for i in te]
    out = {}
    for var in ("i", "ik"):
        run = os.path.expanduser(f"~/.asmile_seg_models/pi/runs/v5_{var}")
        if not os.path.exists(os.path.join(run, "corridoio.pt")):
            continue
        ii = list(range(len(te)))
        Xc, Pc, _, _ = TR.predici(os.path.join(run, "corridoio.pt"), feats, righe, ii, torch.device("cpu"))
        _, _, _, Pb = TR.predici(os.path.join(run, "freno.pt"), feats, righe, ii, torch.device("cpu"))
        out[var] = (Xc, Pc, Pb, json.load(open(os.path.join(run, "risultati.json")))["soglia_val"])
    return out


def prova(a):
    tr_s, va_s, te_s = divisione()
    assert sorted(te_s) == sorted(PROVA), te_s
    D = Dati(PROVA)
    te = np.arange(len(D.t)); tc = te[D.v >= V_MIN_CORR]
    dev = torch.device("cpu"); ris = json.load(open(os.path.join(RUN, "risultati.json")))
    net = {}
    for k in ("corridoio", "freno"):
        sd = torch.load(os.path.join(RUN, f"{k}.pt"), map_location="cpu", weights_only=False)
        n = AsmileTempo(); n.load_state_dict(sd["modello"]); net[k] = n
    t0 = time.time()
    Xc, Pc, _, _, _ = predici(net["corridoio"], D, te, dev)
    _, _, Db, Bp, Cp = predici(net["freno"], D, te, dev)
    ms = (time.time() - t0) / len(te) * 1000
    so = ris["soglia_val"]
    out = dict(_nota="tempo_v5 (04/12): Asmile con 3 s di storia (15 fotogrammi a 5 Hz + sensori) allenato sulla lettura del maestro dei VIDEO. "
               "PROVA = 03/12 pomeriggio (171330, 173452), mai vista in train ne' per epoca/soglia. Errori laterali in cm, posizioni in m: "
               "mediana e p90; fotogrammi con ruota >= 0,8 m/s per il corridoio.",
               sessioni=ris["sessioni"], n=dict(ris["n"], prova=int(len(te)), prova_corridoio=int(len(tc))),
               epoca_corridoio=ris["epoca_corridoio"], epoca_freno=ris["epoca_freno"], soglia_freno_da_val=so, freno_val=ris["freno_val"])
    Xv, Pv = D.X[tc], D.P[tc]
    cor = dict(tempo_v5=errori_corridoio(Xc[tc], Pc[tc], Xv, Pv), attuale_di_bordo_L2_5=errori_corridoio(D.X0[tc], D.P0[tc], Xv, Pv))
    Xd = np.zeros_like(D.X0[tc]); Pd = np.zeros_like(D.P0[tc]); Pd[:, :, 1] = D.v[tc][:, None] * np.array([1, 2, 3, 5])
    cor["dritto"] = errori_corridoio(Xd, Pd, Xv, Pv)
    v5 = v5_sugli_stessi(D, te)
    fr = {}
    m, lista, epi = frenate_eval(D, te, Bp, so, Cp); fr["tempo_v5_soglia_da_val"] = m
    fr["tempo_v5_curva"] = [frenate_eval(D, te, Bp, s, Cp)[0] for s in (0.3, 0.5, 0.7, 0.8, 0.9)]
    for var, (X5, P5, B5, s5) in v5.items():
        cor[f"v5_fotogrammi_singoli_{var}"] = errori_corridoio(X5[tc], P5[tc], Xv, Pv)
        fr[f"v5_fotogrammi_singoli_{var}_soglia_da_val"] = frenate_eval(D, te, B5, s5)[0]
    out["corridoio"] = cor; out["frenata"] = fr; out["frenate_prova"] = lista
    out["frenate_in_piu"] = [dict(sessione=e["sessione"], t_video_s=round(e["t0"] - D.t0[e["sessione"]], 1),
                                  durata_s=round(e["t1"] - e["t0"] + 0.2, 1)) for e in epi]
    ok = D.ok_f[te]
    out["decelerazione_mae_ms2"] = dict(picco=round(float(np.abs(Db[ok, 0] - D.dec[te][ok, 0]).mean()), 3),
                                        media=round(float(np.abs(Db[ok, 1] - D.dec[te][ok, 1]).mean()), 3))
    out["ms_per_fotogramma_mac_cpu_parte_nuova_con_storia_ricalcolata"] = round(ms, 2)
    # policy di oggi a regole (rigioco del registro di bordo): stessa definizione delle frenate prese (2 s prima .. 0,5 s dopo)
    try:
        sys.path.insert(0, os.path.join(ASM, "training", "virtuale"))
        import rigioca_moto_relativo as RG
        trio = RG.carica_policy(ASM); reg = {}
        for s, f in (("session_20261203_171330", "asmile_20261203_171331.jsonl"), ("session_20261203_173452", "asmile_20261203_173452.jsonl")):
            cs = RG.campioni(os.path.join(RG.BORDO, f)); ser = RG.gira(cs, trio)
            agisce = lambda x: x[2] in ("STOP", "EMERGENZA") and x[1] > RG.IN_MOTO
            ep_ = RG.episodi(ser, agisce)
            evs = [e for e in D.ev[s] if e["tipo"] == "frenata" and not e.get("prova")]
            cop = sum(any(agisce(x) for x in ser if e["t_ms"] / 1000 - RG.ANTICIPO_S <= x[0] <= e["t_ms"] / 1000 + RG.TOLL_S) for e in evs)
            mm = D.sess == s; minuti = float(mm.sum()) * 0.2 / 60
            # episodi in moto della policy dentro i tratti in moto del maestro, senza una frenata di Daniele vicina
            tt = D.t[mm]
            falsi = [e for e in ep_ if np.any(np.abs(tt - e[0]) < 0.3) and not any(-0.5 <= x["t_ms"] / 1000 - e[0] <= H_PREAVVISO or
                                                                                 x["t_ms"] / 1000 <= e[0] <= x["t_ms"] / 1000 + x["durata_s"] for x in evs)]
            reg[s] = dict(frenate_daniele=len(evs), coperte=cop, episodi_frena_in_moto=len(ep_), episodi_in_piu_nei_tratti=len(falsi),
                          minuti_in_moto=round(minuti, 1))
        tot = {k: sum(r[k] for r in reg.values()) for k in ("frenate_daniele", "coperte", "episodi_frena_in_moto", "episodi_in_piu_nei_tratti")}
        tot["minuti_in_moto"] = round(sum(r["minuti_in_moto"] for r in reg.values()), 1)
        tot["in_piu_al_minuto"] = round(tot["episodi_in_piu_nei_tratti"] / max(tot["minuti_in_moto"], 1e-6), 2)
        fr["policy_di_bordo_a_regole"] = dict(per_sessione=reg, **tot)
    except Exception as ex:                                                # noqa: BLE001
        fr["policy_di_bordo_a_regole"] = dict(errore=str(ex))
    print(json.dumps(out, indent=1, ensure_ascii=False))
    json.dump(out, open(RIS, "w"), indent=1, ensure_ascii=False)
    for s in PROVA:
        m = D.sess == s
        np.savez(os.path.join(RUN, f"rigioco_{s}.npz"), t_ms=(D.t[m] * 1000).round().astype(np.int64), x=Xc[m], pos=Pc[m], p_freno=Bp[m],
                 frena=Bp[m] > so, dec=Db[m], causa=Cp[m], x_bordo=D.X0[m], soglia=so,
                 **({f"p_freno_v5_{k}": v[2][m] for k, v in v5.items()}))
    print("rigioco salvato in", RUN)


def tempi(a):
    torch.set_num_threads(1); net = AsmileTempo().eval()
    f = torch.randn(1, W, 128, 9, 16); s = torch.randn(1, W, 5)
    with torch.no_grad():
        for _ in range(5):
            net(f, s)
        t0 = time.time()
        for _ in range(50):
            net(f, s)
        full = (time.time() - t0) / 50 * 1000
        e1 = torch.randn(1, 128, 9, 16); t0 = time.time()
        for _ in range(200):
            net.enc(e1)
        enc = (time.time() - t0) / 200 * 1000
    npar = sum(p.numel() for p in net.parameters())
    print(json.dumps(dict(parametri=npar, ms_mac_cpu_1thread_finestra_intera=round(full, 2), ms_mac_cpu_1thread_encoder_un_fotogramma=round(enc, 3),
                          nota="a bordo l'encoder gira una volta per fotogramma (cache delle ultime 15 uscite) + GRU sui 15 passi; il Pi 5 e' ~3-5x piu' lento "
                               "di un core del Mac -> stima"), indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["allena", "prova", "tempi"])
    ap.add_argument("--epoche", type=int, default=30); ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--lr", type=float, default=1e-3); ap.add_argument("--wd", type=float, default=5e-2); ap.add_argument("--seme", type=int, default=0)
    a = ap.parse_args()
    {"allena": allena, "prova": prova, "tempi": tempi}[a.cmd](a)
