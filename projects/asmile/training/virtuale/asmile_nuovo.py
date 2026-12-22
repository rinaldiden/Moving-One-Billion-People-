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

# 14/12 v1.2.3 (COPIA di training/virtuale/asmile_nuovo.py, file attivo NON toccato): stessa catena, regole regole_asmile_v1_2_3 e
# dopo ogni decisione lo strato con memoria di Daniele 14/12 (RA.dopo: freno TENUTO, emergenza dalla decel misurata, sterzo senza
# alternanze sx/dx). HERE resta training/virtuale (dati e moduli di sempre), la cartella della copia va davanti nel path.
# 14/12 UNITO: nel pacchetto questo file torna al suo posto (training/virtuale/asmile_nuovo.py) col nome di sempre.
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rigioca_corridoio_v5 as V5          # noqa: E402  (sys.path: pi/autonomous, traiettoria, perception_pipeline, ...)
import rigioca_moto_relativo as RG          # noqa: E402
import regole_asmile as RA                  # noqa: E402  (14/12 v1.2.3: le regole v1.2.3 al posto di sempre)
import tracce_asmile as TA                  # noqa: E402
import corridoio_curva as CC                # noqa: E402
import prove_corridoio as PC                # noqa: E402
import ferma_asmile as FA                   # noqa: E402  (correzione 26: bici ferma = nessun azionamento)

SESSIONI = ["session_20261203_114254", "session_20261203_171330", "session_20261203_173452"]
OUT = os.path.join(HERE, "risultati_asmile_nuovo.json")
MUSO, ZG, HW = PC.MUSO, PC.ZG, PC.HW
FASCIA = 1.35                         # oggetti fino a 2 m dal centro del corridoio (varco e margini; avoid ne guarda 0,8)
# 08/12 (Daniele, correzione 2): sotto D_CONO tutto il cono dell'immagine (FASCIA_CONO = oltre il bordo immagine anche a 5 m: f ~700 px,
# mezza immagine 576 px -> 4,1 m a 5 m), fra D_CONO e D_SOLO_CORRIDOIO la fascia di 1,35 m, oltre solo il corridoio 1,30 m
D_CONO, FASCIA_CONO, D_SOLO_CORRIDOIO = 5.0, 6.0, 10.0
MOBILI = ("persona", "bici", "animale", "veicolo")
W_IN = 512
FRENA = ("rallenta", "frena_dolce", "stop_linea", "emergenza")
PASSO_S = 0.19                        # 5 Hz come a bordo (asmile_v1_ombra.PASSO_S)
CORREZIONI = json.load(open(os.path.join(HERE, "correzioni_114254.json")))
# 22/12 D075.5/D075.6 (giro 16:00, Daniele: linea all'uscita del parcheggio «sì, stop: dovevi fermarti»; 157 s «sbagliata: qui non c'è
# stop»). ASMILE_STOP_D075=0 rifa' la v1.2.12 (prima/dopo).
STOP_D075 = os.environ.get("ASMILE_STOP_D075", "1") != "0"
RIGA_ANG_MAX = 35.0         # D075.5: la riga e' trasversale al PERCORSO (arco della curvatura misurata), non all'asse della camera; 35 gradi
#                             come la linea di stop a terra (LS_ANGOLO). Uscendo in curva la vera linea sta a 12-23 gradi dall'arco, a 30-40
#                             dall'asse della camera (152-153 s): la v1.2.12 la scartava "profonda/fuori"; la riga di bordo 160 s: 60-69
RIGA_UNISCI = (3, 9)        # D075.5: pezzi della stessa riga (vernice consumata, la rete la vede a tratti) uniti prima di misurarla
RIGA_ESTENDI_M = 1.5        # D075.5: la parte vista, allungata 1,5 m per lato, deve arrivare al percorso (arco o corridoio)
CART_LATO_M = (0.40, 1.10)  # D075.6: il cartello STOP misurato con la stereo (§7 maestro: diametro 0,4-1,1 m) ...
CART_ALTO_LARGO = 0.75      #   ... e quasi quadrato (ottagono: visto di sbieco si stringe, non si allarga): alto/largo >= 0,75. Lo specchio
#                             tondo sul palo a 157 s: 0,57 x 0,32 m, alto/largo 0,42-0,57 (letto «cartello stop» da 151 s)
CART_MIN_PX_ALTO = 14       #   sotto 14 px di altezza (a 512x288) la forma non si misura: vale il conteggio di prima
RIGA_CARTELLO_M = 3.0       # D075.6: riga e cartello si confermano a vicenda solo se stanno nello stesso punto (il cartello sta alla linea):
#                             entro 3 m nel mondo (odometro + distanza). A 157 s riga di bordo a 4,6 m e specchio a 8,2 m: non e' uno stop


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
        # 09/12 (forma del veicolo): prima e ultima colonna di celle con la stereo (oltre: una camera sola) = bordo di cio' che si misura
        colv = np.nonzero(np.isfinite(Z).any(axis=0))[0]
        self._c_sx, self._c_dx = (int(colv[0]), int(colv[-1])) if len(colv) else (0, o.wc - 1)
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
        # 08/12 (Daniele, video v1.1 165941, correzione 2 "allargare la visuale vicino"): quanto guardare ai lati dipende dalla distanza.
        # Sotto 5 m tutto il cono dell'immagine (chi si muove verso il corridoio va tenuto d'occhio); 5-10 m la fascia di 1,35 m ai lati;
        # oltre 10 m solo il corridoio 1,30 m. (Valori e verifica: training/virtuale/studia_ingressi.py.)
        Zd = np.nan_to_num(Z, nan=99.0) - MUSO
        fz = np.where(Zd < D_CONO, FASCIA_CONO, np.where(Zd <= D_SOLO_CORRIDOIO, FASCIA, 0.0))
        # 08/12 (correzione 3, identita' stabile): persona/bici/animale/veicolo sono UN gruppo (la segmentazione spezza la stessa persona in
        # pezzi persona/veicolo/animale); i fermi restano per classe. (correzione 6, distanza per oggetto): ogni macchia si divide nei suoi
        # GRUPPI DI PROFONDITA' (salto > 0,6 m + 12% della distanza): una persona davanti a un'auto non prende piu' la distanza dell'auto ne'
        # viceversa; le celle di bordo che la stereo "allarga" dal vicino (gruppo piccolo, < 25% delle celle e tutto sul bordo) si scartano.
        mob_k = [o.nomi.index(q) for q in MOBILI]
        gruppi = [("mob", np.isin(cel, mob_k))] + [(k, cel == k) for k in o.contano if k not in mob_k]
        tutto = {}
        for g, mg in gruppi:
            m = (ok & (dx <= HW + fz) & mg).astype(np.uint8)
            if m.sum() >= 2:
                n_, lab_ = cv2.connectedComponents(m, connectivity=8)
                tutto[g] = lab_
        croce = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], np.uint8)
        self.n_bordo = self.n_divisi = self.n_fusi = 0
        for zona, mz in (("dentro", ok & (dx <= HW)), ("lato", ok & (dx > HW) & (dx <= HW + fz))):
            for g, mg in gruppi:
                m = (mz & mg).astype(np.uint8)
                if m.sum() < 2:
                    continue
                n, lab = cv2.connectedComponents(m, connectivity=8)
                for j in range(1, n):
                    mc = lab == j
                    if mc.sum() < 2:
                        continue
                    for mk in self._gruppi_profondita(mc, Z, croce):
                        if g != "mob":
                            out.append(self._blob(mk, g, zona, Z, X, h, cor, strut, suolo, fine, tutto.get(g)))
                            continue
                        # classe del pezzo mobile (stesso gruppo di profondita'): voto delle celle; vulnerabili >= 30% -> tutto vulnerabile
                        # (prudenza: alla stessa distanza, attaccato a una persona, il pezzo "veicolo" e' quasi sempre la persona stessa o la
                        # stereo che la allarga: 165941 02:43.3 'veicolo 6,5 m' accanto alle persone sulle strisce)
                        cnt = {k: int((mk & (cel == k)).sum()) for k in mob_k}
                        nt = sum(cnt.values()); kv = max(mob_k[:3], key=lambda k: cnt[k]); vul = sum(cnt[k] for k in mob_k[:3])
                        kveic = mob_k[3]
                        kk = kv if vul >= 0.3 * nt else kveic
                        if len([k for k in mob_k if cnt[k]]) > 1:
                            self.n_fusi += 1
                        out.append(self._blob(mk, kk, zona, Z, X, h, cor, strut, suolo, fine, tutto.get(g)))
                        # 10/12 (v1.2 corretta, 173452 05:01.7): quota di celle 'veicolo' della macchia mobile. Una macchia che il voto
                        # chiama persona/bici ma che e' in maggioranza veicolo (fari di un'auto di notte: passeggino/moto sui fari, auto
                        # intorno) la usano le regole come MISTA (regole_asmile.MISTO_VEICOLO): vale anche la frenata del veicolo
                        out[-1]["q_veicolo"] = round(cnt[kveic] / nt, 2) if nt else 0.0
        out.sort(key=lambda b: b["d"])
        return out

    def _gruppi_profondita(self, mc, Z, croce):
        """08/12 (correzione 6): divide una macchia (celle) nei gruppi di profondita'. -> lista di maschere."""
        zz = np.sort(Z[mc]); tagli = [zz[0]]
        for a_, b_ in zip(zz[:-1], zz[1:]):
            if b_ - a_ > 0.6 + 0.12 * a_:
                tagli.append(b_)
        if len(tagli) == 1:
            return [mc]
        bordi = list(tagli) + [np.inf]; out = []; tot = mc.sum()
        inter = (self.cv2.erode(mc.astype(np.uint8), croce) > 0)
        for z0, z1 in zip(bordi[:-1], bordi[1:]):
            mk = mc & (Z >= z0) & (Z < z1)
            nk = int(mk.sum())
            if nk < 2:
                continue
            if nk < 0.25 * tot and not (mk & inter).any():
                self.n_bordo += 1; continue                 # celle di bordo "allargate" dalla stereo da un oggetto vicino
            out.append(mk)
        if not out:
            out = [mc]
        else:
            self.n_divisi += len(out) > 1
        return out

    def _blob(self, mk, k, zona, Z, X, h, cor, strut, suolo, fine, lab_tutto):
        cv2, o = self.cv2, self.o
        rr, cc = np.nonzero(mk)
        zz, xx, hh = Z[mk], X[mk], h[mk]
        # distanza: 20mo percentile delle celle INTERNE (se ce ne sono >= 3): il bordo della macchia prende la distanza di cio' che sta
        # davanti/dietro (08/12, correzione 6)
        mi = (cv2.erode(mk.astype(np.uint8), np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], np.uint8)) > 0) & mk
        zd = Z[mi] if mi.sum() >= 3 else zz
        z20 = float(np.percentile(zd, 20)); z50 = float(np.percentile(zz, 50))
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
        if lab_tutto is not None:
            ids_ = np.unique(lab_tutto[mk]); ids_ = ids_[ids_ > 0]
            if len(ids_):
                _, cc2 = np.nonzero(np.isin(lab_tutto, ids_))
                lt = max(largo, (cc2.max() - cc2.min() + 1) * 8 / o.sc * z50 / o.f)
        return dict(z=round(z20, 2), d=round(z20 - MUSO, 2), x=round(float(np.median(xx)), 2),
                    xr0=round(float(np.percentile(xr, 5)), 2), xr1=round(float(np.percentile(xr, 95)), 2),
                    x0c=round(float(np.percentile(xx, 5)), 2), x1c=round(float(np.percentile(xx, 95)), 2),
                    h_top=round(float(hh.max()), 2), alto_fis=round(float(hh.max() - hh.min()) + 0.05, 2),
                    largo_fis=round(float(largo), 2), largo_tot=round(float(lt), 2), d50=round(float(z50 - MUSO), 2),
                    occl80_ok=not (tot >= 1 and imp80 / tot >= 0.5), tocca_fondo=bool(rr.max() >= o.hc - 1), celle=int(mk.sum()),
                    tocca_cima=bool(rr.min() == 0),          # 15/12 v1.2.7 (D028, F8): tagliato in alto = persona vicina con la testa fuori
                    occlusione_ok=not (tot >= 1 and imp / tot >= 0.5), frac_muro=round(float(strut[ring].mean()) if ring.any() else 0.0, 2),
                    classe=classe, cat=cat, zona=zona, fonte="sfondo" if fr_strut >= 0.5 else "piccolino", classe_fine=fn,
                    bordo=bool(cc.min() <= getattr(self, "_c_sx", 0) + 1 or cc.max() >= getattr(self, "_c_dx", o.wc - 1) - 1 or rr.min() == 0))

    def veicoli_lontani(self, classi, Z, xcor, z0=15.0, z1=30.0, lat=1.0):
        """08/12 (Daniele #7, 165941 02:38.3 f2374: auto che entra nella via stretta davanti, a 20-27 m): veicoli OLTRE la portata degli
        oggetti (15 m) fino a 30 m, solo davanti (corridoio + 1 m per lato; oltre 10 m conta solo il corridoio), per vedere chi viene
        contro in tempo (a 12 km/h contro un'auto a 18 km/h ci si avvicina di 8 m/s). Distanza stereo per cella (a 25 m +-1 m)."""
        cv2, o = self.cv2, self.o
        cel = o.celle(classi)
        X = (o.u[None, :] - o.cx) * Z / o.f
        h = o.h_cam - Z * np.tan(o.ang)[:, None]
        kv = o.nomi.index("veicolo")
        ok = (cel == kv) & np.isfinite(Z) & (Z > z0) & (Z <= z1) & (h >= 0.10) & (h <= 2.5)
        if ok.sum() < 3:
            return []
        dx = np.abs(X - np.interp(np.clip(np.nan_to_num(Z, nan=1.0), ZG[0], ZG[-1]), ZG, xcor))
        m = (ok & (dx <= HW + lat)).astype(np.uint8)
        n, lab = cv2.connectedComponents(m, connectivity=8)
        out = []
        for j in range(1, n):
            mk = lab == j
            if mk.sum() < 3:
                continue
            zz, xx = Z[mk], X[mk]
            out.append(dict(z=round(float(np.percentile(zz, 20)), 2), d=round(float(np.percentile(zz, 20)) - MUSO, 2), x=round(float(np.median(xx)), 2),
                            classe="veicolo", cat="veicolo", zona="lontano", celle=int(mk.sum())))
        return out

    def riga_trasversale(self, classi, Z, xcor, k=None):
        """#22: riga bianca larga TRASVERSALE alla via. Maschera linee a 144x256 -> piano strada (forma), distanza dalla STEREO.
        22/12 D075.5: con k (curvatura misurata, 1/m) la riga si misura nel riferimento del PERCORSO (riga_nel_percorso)."""
        if STOP_D075 and k is not None:
            return self.riga_nel_percorso(classi, Z, xcor, k)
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

    def riga_nel_percorso(self, classi, Z, xcor, k):
        """22/12 D075.5 (Daniele «sì, stop: dovevi fermarti», linea all'uscita del parcheggio 152-154 s presa in curva): come
        riga_trasversale, ma (1) i pezzi della stessa riga si uniscono (la rete la vede a tratti); (2) direzione e spessore si misurano
        rispetto all'ARCO di adesso (curvatura misurata k: direzione atan(k z) alla distanza della riga), non all'asse della camera:
        trasversale = entro RIGA_ANG_MAX dalla perpendicolare all'arco; (3) attraversa = la parte vista, allungata RIGA_ESTENDI_M per lato,
        arriva al percorso (arco o corridoio). Restano: lunga di traverso >= 1 m, strada che continua oltre, stereo d'accordo col piano."""
        cv2, o = self.cv2, self.o
        m = np.isin(classi[::2, ::2], self.id_linee).astype(np.uint8)
        if m.sum() < 20:
            return None
        rows = (np.arange(m.shape[0]) * 2 + 1)
        zr = o.z_riga[np.minimum(rows, len(o.z_riga) - 1)]
        mc = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones(RIGA_UNISCI, np.uint8))
        n, lab, stt, _ = cv2.connectedComponentsWithStats(mc, connectivity=8)
        best = None
        for j in range(1, n):
            if stt[j, cv2.CC_STAT_AREA] < 200:
                continue
            r, c = np.nonzero((lab == j) & (m > 0))
            zg = zr[r]
            okz = np.isfinite(zg) & (zg > MUSO + 0.5) & (zg < 15)
            if okz.sum() < 10:
                continue
            r, c, zg = r[okz], c[okz], zg[okz]
            u = o.x0 + (c * 2 + 1) / o.sc
            Xg = (u - o.cx) * zg / o.f
            zm = float(np.median(zg))
            th = float(np.arctan(k * zm))                      # direzione dell'arco alla distanza della riga (+ = verso dx)
            lungo = Xg * np.cos(th) - zg * np.sin(th)          # di traverso al percorso
            prof = Xg * np.sin(th) + zg * np.cos(th)           # lungo il percorso
            l0 = lungo - lungo.mean()
            b = float(np.linalg.lstsq(np.vstack([l0, np.ones_like(l0)]).T, prof, rcond=None)[0][0])
            res = prof - b * l0
            dxr = float(np.percentile(lungo, 95) - np.percentile(lungo, 5)); spess = float(np.percentile(res, 95) - np.percentile(res, 5))
            if dxr < 1.0 or abs(math.degrees(math.atan(b))) > RIGA_ANG_MAX or spess > 0.6 + 0.08 * zm:
                continue
            a95, a05 = float(np.percentile(lungo, 95)) + RIGA_ESTENDI_M, float(np.percentile(lungo, 5)) - RIGA_ESTENDI_M
            dentro = False
            for xp in (0.5 * k * zm * zm, float(np.interp(zm, ZG, xcor))):
                xl = xp * math.cos(th) - zm * math.sin(th)
                dentro = dentro or not (a95 < xl - HW or a05 > xl + HW)
            if not dentro:
                continue                                       # non attraversa il percorso
            ctop = r.min(); cs_ = np.unique(c); zfar = zm + 3.0
            rr_ = [q for q in range(ctop - 1, -1, -1) if np.isfinite(zr[q]) and zr[q] <= zfar]
            if len(rr_) < 2:
                continue
            sub = classi[::2, ::2][rr_][:, cs_]
            if np.isin(sub, self.id_strada).mean() < 0.6 or np.isin(sub, self.id_bordo).mean() > 0.15:
                continue
            ci = np.clip(r * 2 // 8, 0, o.hc - 1); cj = np.clip((c * 2) // 8, 0, o.wc - 1)
            zs = Z[ci, cj]; zs = zs[np.isfinite(zs)]
            if len(zs) < 3:
                continue
            zst = float(np.median(zs))
            if abs(zst - zm) > 0.35 * zm + 0.5:
                continue
            if best is None or zst < best["z"]:
                best = dict(z=zst, d=round(zst - MUSO, 2), da="riga trasversale", largo=round(dxr, 1), lungo=round(spess, 1),
                            angolo=round(math.degrees(math.atan(b))))
        return best

    def cartello_misura(self, classi, Z):
        """22/12 D075.6: il cartello STOP piu' grande della segmentazione misurato con la stereo -> dict(px, alto_px, lato_m, alto_largo,
        z) o None. Lo specchio tondo sul palo (157 s) e' largo e basso; l'ottagono e' quasi quadrato, 0,4-1,1 m."""
        cv2, o = self.cv2, self.o
        m = (classi == self.id["cartello stop"]).astype(np.uint8)
        if m.sum() < 12:
            return None
        n, lab, stt, _ = cv2.connectedComponentsWithStats(m)
        j = 1 + int(np.argmax(stt[1:, cv2.CC_STAT_AREA]))
        x, y, w, h = (int(q) for q in stt[j, :4])
        zz = Z[min(y // 8, o.hc - 1):min((y + h) // 8 + 1, o.hc), min(x // 8, o.wc - 1):min((x + w) // 8 + 1, o.wc)]   # celle 36x64 = 8 px
        zz = zz[np.isfinite(zz)]
        z = float(np.median(zz)) if zz.size else None
        lato = None if z is None else max(w, h) / o.sc * z / o.f
        return dict(px=int(stt[j, cv2.CC_STAT_AREA]), alto_px=h, lato_m=lato, alto_largo=h / max(w, 1), z=z)

    def cartello_plausibile(self, classi, Z):
        """22/12 D075.6: True se il cartello puo' essere un ottagono STOP (o e' troppo piccolo per dirlo), False se la forma o la misura
        lo escludono (specchio, cartello rettangolare), None se non c'e'."""
        c = self.cartello_misura(classi, Z)
        if c is None:
            return None
        if c["alto_px"] < CART_MIN_PX_ALTO:
            return True
        if c["alto_largo"] < CART_ALTO_LARGO:
            return False
        return c["lato_m"] is None or CART_LATO_M[0] <= c["lato_m"] <= CART_LATO_M[1]

    def linea_stop_terra(self, classi, Z, xcor):
        """09/12 (Daniele, v1.1e): la classe 'linea di stop a terra' vale come STOP solo se e' una riga TRASVERSALE alla nostra
        direzione e DENTRO il corridoio, con la distanza STEREO. Maschera a 144x256 (tratti uniti di lato, chiusura 1x7) -> piano
        strada -> riferimento del CORRIDOIO (scarto laterale Xl = X - x_corridoio(z)): larga di lato >= LS_LARGO, corta lungo la via
        (come la riga trasversale), retta z = a + b Xl con |atan b| <= LS_ANGOLO (riga perpendicolare alla via, non lungo la via: la
        scritta STOP / la linea della via che si incrocia a 171444 f845 corre lungo la via, a lato), dentro il corridoio per >= LS_DENTRO.
        -> dict(z, d, da='linea a terra', largo, lungo, angolo, dentro) o None. Nei conteggi: perche' e' stata scartata."""
        cv2, o, P = self.cv2, self.o, RA.P
        self.ls_scarto = None
        m = (classi[::2, ::2] == self.id["linea di stop a terra"]).astype(np.uint8)
        if m.sum() < P["LS_PX_MIN"]:
            return None
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((1, 7), np.uint8))
        rows = np.arange(m.shape[0]) * 2 + 1
        zr = o.z_riga[np.minimum(rows, len(o.z_riga) - 1)]
        n, lab, stt, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
        best = None; self.ls_scarto = None
        for j in range(1, n):
            if stt[j, cv2.CC_STAT_AREA] < P["LS_PX_MIN"]:
                continue
            r, c = np.nonzero(lab == j)
            zg = zr[r]
            okz = np.isfinite(zg) & (zg > MUSO + 0.5) & (zg < P["LS_D_MAX"])
            if okz.sum() < 10:
                self.ls_scarto = "distanza"; continue
            r, c, zg = r[okz], c[okz], zg[okz]
            u = o.x0 + (c * 2 + 1) / o.sc
            Xg = (u - o.cx) * zg / o.f
            Xl = Xg - np.interp(zg, ZG, xcor)
            dxl = float(np.percentile(Xl, 95) - np.percentile(Xl, 5)); dz = float(np.percentile(zg, 95) - np.percentile(zg, 5))
            zm = float(np.median(zg))
            # la classe comprende spesso anche la SCRITTA "STOP" prima della riga (114254 05:05: blocco largo 2-2,6 m e profondo 2-3 m sul
            # piano strada): si accetta un blocco fino a LS_PROF m lungo la via purche' sia piu' largo di lato che LS_RAPP x la sua
            # profondita' (la scritta per chi viene dalla via laterale, 171444 f845, e' girata: stretta di lato, lunga lungo la via)
            if dxl < P["LS_LARGO"] or dz > P["LS_PROF"] or dxl < P["LS_RAPP"] * dz:
                self.ls_scarto = "forma"; self.ls_forma = (round(dxl, 2), round(dz, 2), round(zm, 1)); continue
            # bordo LONTANO della macchia, colonna per colonna (= la riga, oltre la scritta): retta z = a + b Xl, quasi perpendicolare alla via
            cs_ = np.unique(c); ftop = np.array([r[c == q].min() for q in cs_])
            sel = np.isin(r, ftop) & (r == np.array([ftop[np.searchsorted(cs_, q)] for q in c]))
            zf, Xf = zg[sel], Xl[sel]
            b = np.polyfit(Xf, zf, 1)[0] if np.ptp(Xf) > 0.3 and len(zf) >= 4 else 99.0
            ang = math.degrees(math.atan(abs(b)))
            if ang > P["LS_ANGOLO"]:
                self.ls_scarto = "non trasversale"; continue
            zfar = float(np.median(zf))
            a0, a1 = np.percentile(Xl, 5), np.percentile(Xl, 95)
            # la nostra corsia e' a DESTRA (si tiene la destra): la linea di stop nostra copre la meta' destra della via e la segmentazione
            # spesso ne vede solo il pezzo a destra (165941 f1119-f1143: da +0,44 a +1,7 m dal centro del corridoio) -> il corridoio si
            # allunga a destra di LS_DESTRA; a sinistra no (una linea trasversale a sinistra e staccata e' quella di chi viene contro)
            dentro = min(a1, HW + P["LS_DESTRA"]) - max(a0, -HW)
            if dentro < P["LS_DENTRO"]:
                self.ls_scarto = "fuori corridoio"; self.ls_dentro = (round(float(dentro), 2), round(float(a0), 2), round(float(a1), 2), round(zm, 1)); continue
            ci = np.clip(r * 2 // 8, 0, o.hc - 1); cj = np.clip((c * 2) // 8, 0, o.wc - 1)
            zs = Z[ci, cj]; zs = zs[np.isfinite(zs)]
            if len(zs) < 3:
                self.ls_scarto = "senza stereo"; continue
            zst = float(np.median(zs))
            if abs(zst - zm) > 0.35 * zm + 0.5:
                self.ls_scarto = "stereo e piano non d'accordo"; continue
            # distanza della RIGA = stereo della macchia + (bordo lontano - mezzo della macchia) sul piano strada (la scritta sta prima)
            zst = zst + max(zfar - zm, 0.0)
            if best is None or zst < best["z"]:
                best = dict(z=zst, d=round(zst - MUSO, 2), da="linea a terra", largo=round(dxl, 1), lungo=round(dz, 1),
                            angolo=round(ang, 0), dentro=round(float(dentro), 2))
        return best


    def scritta_stop(self, classi, Z, xcor):
        """10/12 (v12e, caso 101): la SCRITTA "STOP" a terra (classe 'linea di stop a terra' a lettere separate) presa INSIEME + la RIGA di
        arresto cercata oltre la scritta. Vedi regole_asmile SC_*. -> dict(z, d, da='linea a terra (scritta+riga)', ...) o None."""
        o, P = self.o, RA.P
        self._classi_sc = classi
        c2 = classi[::2, ::2]
        m = c2 == self.id["linea di stop a terra"]
        if m.sum() < P["SC_PX_MIN"]:
            return None
        rows = np.arange(c2.shape[0]) * 2 + 1
        zr = o.z_riga[np.minimum(rows, len(o.z_riga) - 1)]
        r, c = np.nonzero(m)
        zg = zr[r]
        ok = np.isfinite(zg) & (zg > MUSO + 0.5) & (zg < P["LS_D_MAX"])
        if ok.sum() < P["SC_PX_MIN"]:
            return None
        r, c, zg = r[ok], c[ok], zg[ok]
        u = o.x0 + (c * 2 + 1) / o.sc
        Xl = (u - o.cx) * zg / o.f - np.interp(zg, ZG, xcor)
        dentro_c = (Xl >= -HW - 0.5) & (Xl <= HW + P["LS_DESTRA"] + 0.5)      # le lettere vicine al corridoio (la nostra corsia)
        if dentro_c.sum() < P["SC_PX_MIN"]:
            return None
        r, c, zg, Xl = r[dentro_c], c[dentro_c], zg[dentro_c], Xl[dentro_c]
        zm = float(np.median(zg)); k = np.abs(zg - zm) <= P["SC_DZ"]
        r, c, zg, Xl = r[k], c[k], zg[k], Xl[k]
        if len(r) < P["SC_PX_MIN"]:
            return None
        a0, a1 = float(np.percentile(Xl, 3)), float(np.percentile(Xl, 97))
        dz = float(np.percentile(zg, 95) - np.percentile(zg, 5)); zm = float(np.median(zg))
        if a1 - a0 < P["SC_LARGO"] or dz > P["SC_PROF"]:
            self.sc_scarto = f"forma {a1 - a0:.2f}x{dz:.2f}"; return None
        dentro = min(a1, HW + P["LS_DESTRA"]) - max(a0, -HW)
        if dentro < P["LS_DENTRO"]:
            self.sc_scarto = "fuori corridoio"; return None
        ci = np.clip(r * 2 // 8, 0, o.hc - 1); cj = np.clip((c * 2) // 8, 0, o.wc - 1)
        zs = Z[ci, cj]; zs = zs[np.isfinite(zs)]
        if len(zs) < 3:
            self.sc_scarto = "senza stereo"; return None
        zst = float(np.median(zs))
        if abs(zst - zm) > 0.35 * zm + 0.5:
            self.sc_scarto = "stereo e piano non d'accordo"; return None
        zfar = float(np.percentile(zg, 95))
        Xg_t = Xl + np.interp(zg, ZG, xcor)                     # la scritta nel riferimento della CAMERA (la riga sta davanti a lei,
        g0, g1 = float(np.percentile(Xg_t, 3)), float(np.percentile(Xg_t, 97))   # anche se il corridoio oltre la linea gira)
        # la RIGA di arresto oltre la scritta: righe del piano con segni a terra davanti alla scritta per >= SC_RIGA_LARGO m
        segni = np.isin(c2, self.id_linee + [self.id["linea di stop a terra"]])
        uu = o.x0 + (np.arange(c2.shape[1]) * 2 + 1) / o.sc
        z_riga = None
        if RA.V128:
            # 16/12 10:35:51 (D038.5): la riga di arresto e' dipinta ATTACCATA alle lettere (stessa classe, 0,1-0,4 m oltre): la si cerca
            # anche fra le righe alte della scritta. Riga = banda PIENA (>= 75% dell'estensione, >= 1,0 m di lato): le lettere STOP
            # hanno i buchi fra una e l'altra e non passano
            mc = c2 == self.id["linea di stop a terra"]
            for q in range(int(np.percentile(r, 40)), int(r.min()) - 1, -1):
                zq = zr[q]
                if not np.isfinite(zq):
                    continue
                X = (uu - o.cx) * zq / o.f
                sel = mc[q] & (X >= g0 - P["SC_RIGA_SX"]) & (X <= g1 + 0.5)
                if sel.sum() < 4:
                    continue
                ii = np.nonzero(sel)[0]
                est = float(X[ii.max()] - X[ii.min()])
                if est >= 1.0 and sel[ii.min():ii.max() + 1].mean() >= 0.75:
                    z_riga = float(zq)
        for q in range(int(r.min()) - 1, -1, -1) if z_riga is None else ():   # dal bordo lontano della scritta verso l'orizzonte
            zq = zr[q]
            if not np.isfinite(zq) or zq < zfar + (0.0 if RA.V128 else P["SC_RIGA_MIN"]):
                continue                                       # v1.2.8 (10:35:51): la riga puo' stare subito oltre le lettere
            if zq > zfar + P["SC_RIGA_MAX"]:
                break
            X = (uu - o.cx) * zq / o.f
            sel = segni[q] & (X >= g0 - P["SC_RIGA_SX"]) & (X <= g1 + 0.5)   # la riga copre la corsia: oltre la scritta e verso sinistra
            if sel.sum() >= 2 and float(X[sel].max() - X[sel].min()) >= P["SC_RIGA_LARGO"] and \
                    sel.sum() * (o.f / zq) ** -1 * 2 / o.sc >= 0.6 * P["SC_RIGA_LARGO"]:
                z_riga = float(zq); break
        da = "linea a terra (scritta+riga)"
        if z_riga is None and RA.V128 and self._classi_sc is not None:
            # 16/12 10:35:51 (D038.5): la riga sottile oltre le lettere a 6-8 m la segmentazione non la dipinge (strada). Seconda prova
            # indipendente (maestro §7): oltre la scritta la strada si APRE di lato (incrocio). Scritta + incrocio = STOP; la linea si
            # mette subito oltre le lettere. Le conferme di sempre restano (ferma nel mondo 3 su 5, vista una volta a >= 3,5 m)
            for dz_ in (0.5, 1.5, 3.0):
                if incrocio(self, self._classi_sc, zfar + dz_, xcor)[0]:
                    z_riga = zfar + 0.3; da = "linea a terra (scritta+incrocio)"; break
        if z_riga is None:                                     # la scritta da sola non basta (155957 28:47: pezzi rossi sotto un furgone
            self.sc_scarto = "scritta senza riga"; return None  # in un vicolo, nessuna riga): Daniele "c'e' scritto E linea perpendicolare"
        z = zst + (z_riga - zm)
        return dict(z=z, d=round(z - MUSO, 2), da=da, largo=round(a1 - a0, 1), lungo=round(dz, 1), dentro=round(float(dentro), 2))


def veicolo_intero(bl):
    """19/12 v1.2.11 (4, furgone 133-139 s): la segmentazione divide un veicolo nel pezzo DENTRO il corridoio e quello A LATO (e in
    pezzetti di bordo): la traccia del pezzo dentro nasce e muore (sempre 1 misura, F10) e la regola guarda il pezzo a lato. Pezzi
    'veicolo' alla stessa distanza (+-0,6 m + 12%) che si toccano di lato (buco <= 0,3 m) = UN veicolo: bordi esterni, distanza del piu'
    vicino, 'dentro' se un pezzo e' dentro."""
    vei = [b for b in bl if b.get("cat") == "veicolo"]
    if len(vei) < 2:
        return bl
    vei.sort(key=lambda b: b["xr0"])
    gruppi = []
    for b in vei:
        for g in gruppi:
            if any(abs(b["d"] - c["d"]) <= 0.6 + 0.12 * min(b["d"], c["d"]) and b["xr0"] <= c["xr1"] + 0.3 and c["xr0"] <= b["xr1"] + 0.3 for c in g):
                g.append(b); break
        else:
            gruppi.append([b])
    out = [b for b in bl if b.get("cat") != "veicolo"]
    for g in gruppi:
        if len(g) == 1:
            out.append(g[0]); continue
        m = dict(min(g, key=lambda c: c["d"]))
        n = sum(c.get("celle", 1) for c in g)
        m.update(xr0=min(c["xr0"] for c in g), xr1=max(c["xr1"] for c in g), x0c=min(c.get("x0c", c["xr0"]) for c in g),
                 x1c=max(c.get("x1c", c["xr1"]) for c in g), x=round(sum(c["x"] * c.get("celle", 1) for c in g) / n, 2),
                 h_top=max(c["h_top"] for c in g), alto_fis=max(c["alto_fis"] for c in g), celle=n,
                 largo_tot=max(c.get("largo_tot", c["largo_fis"]) for c in g),
                 tocca_fondo=any(c["tocca_fondo"] for c in g), tocca_cima=any(c.get("tocca_cima") for c in g),
                 bordo=any(c.get("bordo") for c in g), zona="dentro" if any(c["zona"] == "dentro" for c in g) else m["zona"],
                 occlusione_ok=all(c["occlusione_ok"] for c in g), occl80_ok=all(c.get("occl80_ok", True) for c in g),
                 q_veicolo=max(c.get("q_veicolo", 0.0) for c in g), pezzi=len(g))
        m["largo_fis"] = round(max(m["x1c"] - m["x0c"], max(c["largo_fis"] for c in g)), 2)
        out.append(m)
    out.sort(key=lambda b: b["d"])
    return out


def forma_veicolo(b, conta=None):
    """09/12 (Daniele: tronchi 171444 f339, muretto di notte 165941 f2246 = 'veicolo'; la segmentazione li sbaglia, SAM 3 no): un
    'veicolo' vicino (< VF_D) resta veicolo solo se la stereo ne conferma la FORMA (largo >= VF_LARGO o cima >= VF_ALTO dal piano strada),
    o se e' tagliato dal bordo di cio' che la stereo vede, o se il suo moto proprio e' confermato (lungo la via o di lato verso il
    corridoio, come C6). Altrimenti diventa un ostacolo FERMO
    (non sparisce) con le regole del MURO ('struttura': si frena se resta davanti >= 1 s)."""
    P = RA.P
    if b["cat"] != "veicolo" or b["d"] >= P["VF_D"]:
        return
    mosso = b.get("eta_s", 0.0) >= P["VP_ETA_VEICOLO_S"] and abs(b.get("vp", 0.0)) - 2 * b.get("vp_sig", 0.0) >= 0.5
    if b.get("eta_s", 0.0) >= P["C6_ETA"]:                       # o si muove DI LATO verso il corridoio (C6: chi entra si guarda sempre)
        v_in, sg_in, _ = RA.c6_moto(b)
        mosso = mosso or v_in - 2 * sg_in >= P["C6_VX"]
    if b.get("largo_tot", b["largo_fis"]) >= P["VF_LARGO"] or b["h_top"] >= P["VF_ALTO"] or b.get("bordo") or mosso:
        return
    # struttura = le regole del MURO (E1/O1 solo se resta davanti >= 1 s, non in curva): un 'veicolo' che non ha la forma di un veicolo
    # e' quasi sempre un pezzo dello sfondo che la rete scambia (muretto nero di notte = 'camion', tronchi, facciate): se resta davanti
    # si frena comunque come per un muro
    b["cat"] = "struttura"
    fn = b.get("classe_fine") or "veicolo"
    b["classe"] = (fn if fn not in ("auto", "furgone", "camion", "autobus", "trattore", "veicolo") else "ostacolo") + " (non auto: forma)"
    b["forma_no"] = True
    if conta is not None:
        conta["veicolo_forma_no"] = conta.get("veicolo_forma_no", 0) + 1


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


def strada_lati(R, classi, xcor, fasce=((1.5, 3.0), (3.0, 5.0), (5.0, 8.0))):
    """08/12 (Daniele #5, f2266: "se sterzi devi sterzare a DX verso la strada, non a SX verso il muretto"): per fasce di distanza sul
    piano strada, fin dove la STRADA (strada + segni a terra) continua a sinistra e a destra del centro del corridoio, partendo dalla
    colonna del centro e senza buchi. -> [(z centro fascia, sx m, dx m)] (fascia senza strada al centro: non c'e')."""
    o = R.o; c2 = classi[::2, ::2]
    rows = np.arange(c2.shape[0]) * 2 + 1; zr = o.z_riga[np.minimum(rows, len(o.z_riga) - 1)]
    u = o.x0 + (np.arange(c2.shape[1]) * 2 + 1) / o.sc
    # la strada vista a pezzi (porfido, ombre, tombini, segni a terra con classi diverse) non e' un bordo: si chiudono i buchi
    # orizzontali fino a 9 px (144x256: ~0,4 m a 5 m) e per ogni fascia si prende il 75mo percentile (la riga piu' "aperta" vince
    # sulle righe tagliate da una macchia)
    import cv2
    strada = cv2.morphologyEx(np.isin(c2, R.id_strada).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((1, 9), np.uint8)) > 0
    out = []
    for z0, z1 in fasce:
        sx, dx = [], []
        for r in np.nonzero(np.isfinite(zr) & (zr >= z0) & (zr <= z1))[0]:
            X = (u - o.cx) * zr[r] / o.f; xp = float(np.interp(np.clip(zr[r], ZG[0], ZG[-1]), ZG, xcor))
            m = strada[r]; j = int(np.argmin(np.abs(X - xp)))
            if not m[j]:
                continue
            a_ = j
            while a_ > 0 and m[a_ - 1]:
                a_ -= 1
            b_ = j
            while b_ < len(m) - 1 and m[b_ + 1]:
                b_ += 1
            sx.append(xp - X[a_]); dx.append(X[b_] - xp)
        if len(sx) >= 2:
            out.append((round(0.5 * (z0 + z1), 2), round(float(np.percentile(sx, 75)), 2), round(float(np.percentile(dx, 75)), 2)))
    return out


def strisce_davanti(R, classi, xcor, lat=1.5, min_px=30):
    """08/12 (Daniele #6, 165941 02:43.3 f2450: persone sulle strisce, Daniele frena): STRISCE PEDONALI davanti (classe 'strisce' nel
    corridoio + 1,5 m per lato, sul piano strada): -> dict(d (bordo vicino, m dal muso), d_lontano) o None."""
    o = R.o; c2 = classi[::2, ::2]
    rows = np.arange(c2.shape[0]) * 2 + 1; zr = o.z_riga[np.minimum(rows, len(o.z_riga) - 1)]
    u = o.x0 + (np.arange(c2.shape[1]) * 2 + 1) / o.sc
    m = c2 == R.id["strisce"]
    rr = np.nonzero(m.any(1) & np.isfinite(zr) & (zr <= 20.0))[0]
    zs, n, area, bande = [], 0, 0.0, 0
    # 10/12 (critico asmile-regressione): AREA sul piano strada (m2), che non dipende dalla distanza come i pixel (~1/d2): ogni pixel
    # della maschera 144x256 copre di lato zr * (2 / sc) / f m e lungo la via la distanza fra le sue righe vicine (dz del piano strada)
    dz = np.abs(np.gradient(np.where(np.isfinite(zr), zr, np.nan)))
    for r in rr:
        X = (u - o.cx) * zr[r] / o.f; xp = float(np.interp(np.clip(zr[r], ZG[0], ZG[-1]), ZG, xcor))
        mr_ = m[r] & (np.abs(X - xp) <= HW + lat)
        k = int(mr_.sum())
        if k >= 3:
            zs.append(zr[r]); n += k
            d_ = np.diff(np.concatenate([[0], mr_.astype(np.int8), [0]]))
            if int(((np.nonzero(d_ == -1)[0] - np.nonzero(d_ == 1)[0]) >= 2).sum()) >= 2:
                bande += 1
            if np.isfinite(dz[r]):
                area += k * (zr[r] * 2.0 / o.sc / o.f) * float(dz[r])
    if n < min_px or len(zs) < 3:
        return None
    return dict(d=round(float(min(zs)) - MUSO, 2), d_lontano=round(float(max(zs)) - MUSO, 2), px=int(n), righe=len(zs),
                area_m2=round(area, 2), bande=bande)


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
    if RA.V11E:                                   # 09/12 v1.1e: la classe linea di stop passa da linea_stop_terra (trasversale, nel corridoio)
        s = [q for q in s if q.get("da") == "cartello"]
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
        self.lontane = []; self.c6_t = {}; self.t_riga = -99.0; self.TL = TA.Tracce(); self.v3_prima = set()     # 08/12 #7: tracce dei veicoli lontani (15-30 m)
        self.us = []; self.conta = dict(blob=0, vicini_dentro=0, vicini_tenuti=0, scarti={}, salti=0)
        self.prec_deg = None; self.t_prec = None
        self.mem_v123 = RA.memoria_nuova()                   # 14/12 v1.2.3: freno tenuto / escalation / isteresi sterzo
        self.k_firmata = []                                  # 15/12 v1.2.7 (D028.2/D028.4): (t, k) con segno, ultimi 1 s
        self.sterzo_ok, self.sterzo_motivo = True, None      # 16/12 v1.2.8 (D038.4): sterzo disponibile? (no -> le regole frenano, SN)

    def fotogramma(self, t, v, acc_mis, imbardata_dps, classi, Z, xc, s_row, ferma=False, ferma_vista=None, yaw_sterzo_dps=None):
        ferma_vista = ferma if ferma_vista is None else ferma_vista
        bl = self.R.misura(classi, Z, xc)
        vt = getattr(RA, "V1211", False) and RA.P.get("VT", True)
        if vt:
            bl = veicolo_intero(bl)                           # 19/12 v1.2.11 (4): il furgone a pezzi dentro/lato = UN veicolo
        self.T.aggiorna(t, v, bl, MUSO, imbardata_dps, yaw_sterzo_dps)     # 15/12 D031.3: moto proprio vero (giroscopio + controllo sterzo)
        if vt:
            self.tieni_dentro(t, bl, float(s_row[0]))
        if RA.V11E:
            for b in bl:
                forma_veicolo(b, self.conta)
        vl = self.R.veicoli_lontani(classi, Z, xc)
        self.TL.aggiorna(t, v, vl, MUSO, imbardata_dps)
        for b in vl:
            b["xc"] = float(np.interp(b["z"], ZG, xc))
        # linea di stop: classi stop + riga trasversale; vista in 2 degli ultimi 3
        k_mis = float(s_row[0]) if STOP_D075 else None             # D075.5: curvatura misurata (la stessa del corridoio di bordo)
        s1 = stop_classi(self.R, classi, Z, xc); s2 = self.R.riga_trasversale(classi, Z, xc, k=k_mis)
        cart_ok = self.R.cartello_plausibile(classi, Z) if STOP_D075 else True
        if STOP_D075 and cart_ok is False and s1 is not None and s1.get("da") == "cartello":
            self.conta_linee["cartello_non_ottagono"] = self.conta_linee.get("cartello_non_ottagono", 0) + 1
            s1 = None                                              # D075.6: specchio / cartello non STOP: niente cartello
        s3 = self.R.linea_stop_terra(classi, Z, xc) if RA.V11E else None
        if RA.V12E and s3 is None:                             # 10/12: la scritta STOP a lettere separate + la riga oltre (caso 101)
            s3 = self.R.scritta_stop(classi, Z, xc)
        if RA.V11E and s3 is None and getattr(self.R, "ls_scarto", None):
            k_ = "linea_terra_" + self.R.ls_scarto.replace(" ", "_"); self.conta_linee[k_] = self.conta_linee.get(k_, 0) + 1
        # 06/12 PLAUSIBILITA' della linea (Daniele: linea larga, di traverso alla via, a un incrocio e/o col cartello/scritta STOP;
        # niente strisce pedonali ne' self.linee lungo la via; confermata su piu' fotogrammi): il cartello vale da solo; una linea/riga vale
        # se non e' una striscia pedonale E (la strada si apre oltre la linea = incrocio, o un cartello STOP visto negli ultimi 3 s)
        dt_ = 0.2 if self.t_prec is None else t - self.t_prec
        self.odo += v * dt_
        if cartello_stop_visto(self.R, classi) and cart_ok is not False and (s1 is None or s1.get("da") != "cartello"
                                                                             or incrocio(self.R, classi, s1["d"] + MUSO, xc)[0]):
            self.t_cart = t
            if s1 is not None and s1.get("da") == "cartello":
                self.cart_pw = self.odo + s1["d"]                  # D075.6: dove sta il cartello nel mondo
        acc = []
        for q in (s1, s2, s3):
            if q is None or q.get("da") == "cartello":
                continue
            dc = q["d"] + MUSO
            if strisce_pedonali(self.R, classi, dc, xc):
                self.conta_linee["strisce"] += 1; continue
            self.t_riga = t                                   # una riga/linea vista (non strisce): conferma un cartello per 3 s
            self.riga_pw = self.odo + q["d"]                  # D075.6: dove sta la riga nel mondo
            # 09/12 (v1.1e): la LINEA DI STOP A TERRA della segmentazione, trasversale e nel corridoio (linea_stop_terra), vale da sola:
            # e' gia' la cosa che la regola di Daniele chiede (165941 01:14.4: l'incrocio largo non si vede dalla via stretta)
            if str(q.get("da", "")).startswith("linea a terra"):
                self.conta_linee["linea_terra_ok"] = self.conta_linee.get("linea_terra_ok", 0) + 1
                acc.append(q); continue
            if STOP_D075:
                pw = self.odo + q["d"]
                inc = incrocio(self.R, classi, dc, xc)[0]
                if inc:
                    self.inc_pw = [x for x in getattr(self, "inc_pw", []) if t - x[0] <= 3.0] + [(t, pw)]
                # D075.5: l'incrocio visto da poco (3 s) alla stessa linea vale ancora (da vicino la strada oltre esce dall'immagine);
                # D075.6: il cartello conferma la riga solo se sta nello stesso punto (entro RIGA_CARTELLO_M)
                inc = inc or any(t - tt <= 3.0 and abs(pw - xx) <= max(1.0, 0.15 * q["d"]) for tt, xx in getattr(self, "inc_pw", []))
                cart = t - self.t_cart <= 3.0 and getattr(self, "cart_pw", None) is not None and abs(pw - self.cart_pw) <= RIGA_CARTELLO_M
                if not (inc or cart):
                    self.conta_linee["senza_incrocio"] += 1; continue
                acc.append(q); continue
            if not (incrocio(self.R, classi, dc, xc)[0] or t - self.t_cart <= 3.0):
                self.conta_linee["senza_incrocio"] += 1; continue
            acc.append(q)
        # 08/12 (Daniele #4, 165941 02:29.7 f2246: "cartello di senso unico letto come STOP"): la forma non basta a distinguerli a 10-15 m
        # (riempimento 0,4-0,85 sia per gli stop veri sia per i falsi, 7 giri); un CARTELLO vale come stop solo se alla sua distanza c'e'
        # un INCROCIO (la strada si apre di lato) o se negli ultimi 3 s si e' vista una linea/riga trasversale
        if s1 is not None and s1.get("da") == "cartello":
            vicina = t - self.t_riga <= 3.0 and (not STOP_D075 or (getattr(self, "riga_pw", None) is not None
                                                                   and abs(self.odo + s1["d"] - self.riga_pw) <= RIGA_CARTELLO_M))
            if incrocio(self.R, classi, s1["d"] + MUSO, xc)[0] or vicina:      # D075.6: la riga nello stesso punto del cartello
                acc.append(s1)
            else:
                self.conta_linee["cartello_senza_incrocio"] = self.conta_linee.get("cartello_senza_incrocio", 0) + 1
        sl = min(acc, key=lambda q: q["d"], default=None)
        # v1.2.8 (10:35:51): la segmentazione vede lo STOP a sprazzi (10-11 m, poi 5-6 m): 3 viste ferme nel mondo negli ultimi 8 (prima 5)
        self.storia = (self.storia + [(self.odo + sl["d"]) if sl else None])[-(8 if RA.V128 else 5):]
        self.storia_d = (getattr(self, "storia_d", []) + [sl["d"] if sl else None])[-len(self.storia):]   # D075.5: da che distanza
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
            # D075.5 (152-153 s: vista a 5,9 m, confermata a 3,3 m, scartata «mai vista da lontano»): conta la vista PIU' LONTANA fra quelle
            # che la confermano (stesso punto nel mondo), non solo quella di adesso
            lontano = sl["d"] >= RA.P["D_LINEA_LONTANO"] or (STOP_D075 and any(
                x is not None and dd is not None and abs(x - md) <= tol and dd >= RA.P["D_LINEA_LONTANO"]
                for x, dd in zip(self.storia, self.storia_d)))
            if lontano or sl.get("da") == "cartello":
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
        # 15/12 v1.2.7 (D028.2/D028.4): curvatura massima dell'ultimo secondo (sto raddrizzando?), curva TENUTA (|k| >= K_CURVA, stesso
        # verso, da >= K_STABILE_S) e bordi degli oggetti rispetto al percorso a CURVATURA COSTANTE (arco di raggio 1/k dalla camera)
        k_now = float(s_row[0])
        self.k_firmata = [(tt, kk) for tt, kk in self.k_firmata if t - tt <= 1.0] + [(t, k_now)]
        k_max_1s = max(abs(kk) for _, kk in self.k_firmata)
        kk_t = [(tt, kk) for tt, kk in self.k_firmata if t - tt <= RA.P.get("K_STABILE_S", 0.5) + 0.05]
        k_stabile = None
        if kk_t and t - kk_t[0][0] >= RA.P.get("K_STABILE_S", 0.5) - 0.05 and all(abs(kk) >= RA.P["K_CURVA"] and (kk > 0) == (k_now > 0) for _, kk in kk_t):
            k_stabile = float(np.median([kk for _, kk in kk_t]))
        if getattr(RA, "V127", False):
            for b in ogg:
                if "x0c" in b:
                    z = b["d"] + MUSO
                    if abs(k_now) > 1e-4:
                        R = 1.0 / abs(k_now); xa = math.copysign(R - math.sqrt(max(R * R - min(z, R) ** 2, 0.0)), k_now)
                    else:
                        xa = 0.0
                    b["xa0"], b["xa1"] = round(b["x0c"] - xa, 2), round(b["x1c"] - xa, 2)
        st = dict(v=v, k=s_row[0], dk=s_row[1], dsterzo_dps=dsdt, oggetti=ogg, linea_stop=L, varco=None, margini=(None, None), fondo=fondo(self.R, classi, xc),
                  c6_n={i: sum(1 for x in tt if t - x <= RA.P["C6_RICORDA_S"]) for i, tt in self.c6_t.items()},
                  k_recente=max(kk for _, kk in self.kst), a_mis=max(-acc_mis, 0.0), frena_per=self.frena_per, frenando=self.frenando,
                  ferma=bool(ferma), strada=strada_lati(self.R, classi, xc), lontani=vl, v3_prima=self.v3_prima,
                  strisce=self.strisce_mem(t, v, strisce_davanti(self.R, classi, xc)), cieca=self.zona_cieca(t, classi, Z, xc),
                  tenuti_prima=getattr(self, "tenuti_prima", set()), t=t, k_max_1s=k_max_1s, k_stabile=k_stabile,
                  a_freno_proprio=getattr(self, "a_freno_proprio", None),
                  sterzo_ok=bool(getattr(self, "sterzo_ok", True)), sterzo_motivo=getattr(self, "sterzo_motivo", None))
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
        # 14/12 v1.2.3 IC (IN PROVA, Daniele 9032 «incrocio cieco: deve capirlo e rallentare»): via fra i muri (muri a < 1 m dal
        # corridoio da entrambi i lati, a 1,5-4 m) e la strada che si apre di lato piu' avanti (incrocio(), lo stesso delle linee di stop)
        if getattr(RA, "V123", False) and msx is not None and mdx is not None and msx < RA.P["IC_MURO"] and mdx < RA.P["IC_MURO"]:
            for dc in RA.P["IC_D"]:
                if incrocio(self.R, classi, dc + MUSO, xc)[0]:
                    st["incrocio_cieco"] = dc; break
        t0c = time.perf_counter(); dec = RA.decidi(st); dec = RA.dopo(dec, st, self.mem_v123); self.us.append((time.perf_counter() - t0c) * 1e6)
        self.ultimo_st = st                                   # 14/12: per il rigioco (margini, oggetti) — non entra nelle decisioni
        self.frenando = dec["azione"] in FRENA
        self.tenuti_prima = {b["id"] for b in bl if RA.filtra(b, st)[0]}       # 10/12: per E1 (tenuto anche al fotogramma prima)
        self.v3_prima = dec.get("v3_ids", set())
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
        self.viste.append([dict({k: b[k] for k in ("d", "x", "xr0", "xr1", "h_top", "classe", "cat", "zona", "id", "n", "vp", "vp_sig", "vx", "vx_p", "vx_psig", "vx0", "sx0", "vx1", "sx1", "eta_s", "da_lato", "vm_lat", "vm_lat_sig", "vm_lon", "vm_lon_sig", "vm_n", "largo_fis", "largo_tot", "d50", "occl80_ok", "tocca_fondo", "occlusione_ok")},
                           tenuto=RA.filtra(b, st)[0], perche=RA.filtra(b, st)[1], occhio=occ.get(b["id"])) for b in bl[:14]] +
                     [dict(lontano=True, d=b["d"], x=b["x"], id=b["id"], n=b["n"], vp=b["vp"], eta_s=b["eta_s"]) for b in vl[:3]] +
                     ([dict(stop=True, d=L["d"], viste=L["viste"], da=L["da"])] if L else []) +
                     ([dict(varco=True, **W)] if W else []) + [dict(fondo=st["fondo"])])
        self.t_prec = t
        return dec

    def tieni_dentro(self, t, bl, k_now):
        """19/12 v1.2.11 (4, furgone fermo 133-139 s del giro 19/12 18:05): il furgone visto "dentro" a 10-11 m sparisce per 1,5 s e resta
        solo il pezzo "a lato"; la regola guarda il pezzo a lato e frena solo a 3,3 m (emergenza). Un VEICOLO a >= VT_D_MIN m tiene il
        BORDO verso il corridoio piu' interno visto negli ultimi 1,5 s (fisso nel mondo, tracce_asmile._bordi_tenuti: x0t/x1t), se non si
        muove di lato da solo (moto proprio laterale non confermato): il pezzo dentro non si perde per 1-2 s. Chi si muove davvero lo
        giudicano C6/P4/E4 come sempre."""
        P = RA.P
        for b in bl:
            if b.get("cat") != "veicolo" or "x0c" not in b or b["d"] < P["VT_D_MIN"]:
                continue
            if abs(b.get("vm_lat", 0.0)) - 2 * b.get("vm_lat_sig", 9.0) >= 0.2:
                continue                                         # si muove di lato davvero: niente memoria del bordo
            if b["x0c"] + b["x1c"] < 0 and "x1t" in b and b["x1t"] > b["x1c"] + 0.05:      # a sinistra: bordo interno = destro
                dx_ = min(b["x1t"] - b["x1c"], P["VT_MAX"])
                b["vt_prima"] = (b["xr0"], b["xr1"]); b["xr1"] = round(b["xr1"] + dx_, 2); b["x1c"] = round(b["x1c"] + dx_, 2); b["_tenuta"] = True
            elif b["x0c"] + b["x1c"] >= 0 and "x0t" in b and b["x0t"] < b["x0c"] - 0.05:   # a destra: bordo interno = sinistro
                dx_ = min(b["x0c"] - b["x0t"], P["VT_MAX"])
                b["vt_prima"] = (b["xr0"], b["xr1"]); b["xr0"] = round(b["xr0"] - dx_, 2); b["x0c"] = round(b["x0c"] - dx_, 2); b["_tenuta"] = True
            if b.get("_tenuta") and RA.penetrazione(b)[0] > 0:
                b["zona"] = "dentro"

    def zona_cieca(self, t, classi, Z, xc):
        """08/12 (Daniele C, 171444 00:35.6 f535: persona vicina a sinistra che entra, Daniele si ferma, v1.1 NIENTE). Le prime ~14
        colonne di celle a SINISTRA (e a volte a destra) non hanno stereo: le vede una camera sola. Li' NON si stima la distanza (regola
        DUE CAMERE SEMPRE): si dice solo "persona/bici VICINA" quando la sua macchia e' grande (>= 2000 px a 288x512) e arriva in basso
        (riga >= 230: piedi entro pochi metri), e si misura in PIXEL quanto il suo bordo interno va verso il centro (px/s, ultimi 1,5 s).
        -> lista dict(lato, bordo_px, banda_px, v_px, eta_s, nel_corridoio)"""
        R = self.R; o = R.o
        mac = o.lut[classi]; vul = np.isin(mac, [o.nomi.index(q) for q in ("persona", "bici", "animale")]).astype(np.uint8)
        nanc = np.all(~np.isfinite(Z), axis=0)
        bande = {}
        if nanc[0]:
            bande["sx"] = int(np.argmin(nanc)) * 8
        if nanc[-1]:
            bande["dx"] = W_IN - int(np.argmin(nanc[::-1])) * 8
        out = []
        st_ = getattr(self, "_cieca", {})
        if bande:
            n, lab, stt, _ = self.R.cv2.connectedComponentsWithStats(vul, connectivity=8)
            # colonna (512 px) del bordo del corridoio a 2,5 m: oltre quella il bordo della persona e' "dentro il corridoio vicino"
            zc = MUSO + 2.5; xp = float(np.interp(zc, ZG, xc))
            col = lambda X: (o.cx + o.f * X / zc - o.x0) * o.sc
            for lato, b in bande.items():
                best = None
                for k in range(1, n):
                    x0, y0, w, h, a = stt[k]
                    if a < 2000 or y0 + h < 230:
                        continue
                    if (lato == "sx" and x0 < b) or (lato == "dx" and x0 + w > b):
                        if best is None or a > best[4]:
                            best = (x0, y0, w, h, a)
                if best is None:
                    continue
                bordo = best[0] + best[2] if lato == "sx" else best[0]
                h_ = [q for q in st_.get(lato, []) if t - q[0] <= 1.5] + [(t, bordo)]
                st_[lato] = h_
                v_px = 0.0
                if len(h_) >= 3 and h_[-1][0] - h_[0][0] >= 0.4:
                    tt = np.array([q[0] for q in h_]); xx = np.array([q[1] for q in h_], float)
                    v_px = float(np.polyfit(tt - tt[0], xx, 1)[0]) * (1 if lato == "sx" else -1)
                ced = col(xp - HW) if lato == "sx" else col(xp + HW)
                out.append(dict(lato=lato, bordo_px=int(bordo), banda_px=int(b), v_px=round(v_px, 1), eta_s=round(h_[-1][0] - h_[0][0], 2),
                                nel_corridoio=bool(bordo >= ced) if lato == "sx" else bool(bordo <= ced)))
        for lato in list(st_):
            if not any(q["lato"] == lato for q in out):
                st_[lato] = [q for q in st_[lato] if t - q[0] <= 0.6]
        self._cieca = st_
        return out

    def strisce_mem(self, t, v, sp):
        """strisce viste -> memoria; non viste (le persone sopra le coprono) -> portate avanti con l'odometro per 3 s (08/12 #6)."""
        m = getattr(self, "_strisce", None)
        # 10/12: quante volte le strisce sono state viste negli ultimi 3 s (X1 vuole la CONFERMA: viste in >= 2 fotogrammi)
        self._sv = [x for x in getattr(self, "_sv", []) if t - x <= 3.0] + ([t] if sp is not None else [])
        if sp is not None:
            self._strisce = dict(sp, t=t)
            return dict(sp, viste=len(self._sv))
        if m is None or t - m["t"] > 3.0:
            self._strisce = None
            return None
        dt = 0.2 if self.t_prec is None else t - self.t_prec
        m["d"] -= v * dt; m["d_lontano"] -= v * dt
        if m["d_lontano"] < -1.0:
            self._strisce = None
            return None
        return dict(d=round(m["d"], 2), d_lontano=round(m["d_lontano"], 2), memoria=True, px=m.get("px", 0), viste=len(self._sv))

    def chiudi(self):
        self.conta["salti"] = self.T.salti; self.conta["linee_scartate"] = self.conta_linee
        self.conta["classe_cambi_misurati"] = self.T.cambi_grezzi; self.conta["classe_cambi_tenuti"] = self.T.cambi_tenuti
        return self.conta



def ricca_di(sess):
    """08/12: ASMILE_RICCA=<tag> -> ricca_<sess>_<tag>.npz (stessa stereo e stessi fotogrammi, classi di una COPIA della
    segmentazione, rigioca_copia_seg.py). Senza: la catena di bordo vera (round4 c1 INT8)."""
    t = os.environ.get("ASMILE_RICCA", "")
    return os.path.join(V5.RUN, f"ricca_{sess}{('_' + t) if t else ''}.npz")


def gira(sess, lr=False, corr="NUOVO", ferma=True):
    testa, fot, ev, tf, _, _, Xvero = V5.leggi(sess)
    R0 = np.load(ricca_di(sess))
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
