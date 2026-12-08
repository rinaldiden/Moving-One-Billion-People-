#!/usr/bin/env python3
"""tracce_asmile.py — TRACCE con modello di moto per Asmile (PROPOSTA, copia: pi/ NON toccato). Correzioni 16, 17, 21 di Daniele
(05/12): "vede un segmento che si avvicina e lo stima giusto, poi vede un segmento nuovo a terra e lo segmenta come quello di prima
con un'altra distanza" -> una traccia seguita NON puo' saltare di distanza (6 m -> 0,6 m).

Per ogni traccia: distanza z, velocita' propria lungo il percorso vp (+ = va nel nostro verso), posizione laterale x e vx.
PREVISIONE (Kalman a guadagni fissi): z_prev = z - (v_nostra - vp) * dt, x_prev = x + vx * dt - z * imbardata * dt; per i FERMI (ostacoli, muri, vetri)
vp = 0 sempre: la distanza cala esattamente della nostra velocita' (ruota).
GATING: una misura si attacca a una traccia solo se |z - z_prev| <= 3 sigma_z + 0,3 m (sigma_z = 0,15 + z^2/120: errore stereo che
cresce col quadrato della distanza) e |x - x_prev| <= 0,5 + 0,08 z, e la classe e' compatibile (persona/bici/animale/veicolo fra loro: la
segmentazione li scambia; fermi fra loro). Altrimenti nasce una traccia NUOVA, senza la classe ne' la storia di quella vecchia: un blob a
terra a 0,6 m non eredita il "veicolo a 6 m". Se la traccia piu' vicina in laterale era della stessa classe ma la distanza saltava,
si conta un SALTO scartato (per il registro e il rapporto).
Uscita per ogni blob: id, eta_s, n (misure coerenti), d_primo (distanza alla nascita), da_lato (nata fuori dal corridoio), vp, vx,
z filtrata. Costo: O(blob x tracce), decine di microsecondi.
"""
import math

GRUPPO = {"vulnerabile": "mob", "veicolo": "mob", "statico": "fermo", "struttura": "fermo", "vetro": "fermo"}
VP_MAX = {"mob": 12.0, "fermo": 0.0}   # persona/bici/veicolo nello stesso gruppo: la segmentazione li scambia (ciclista = persona o bici)
ALFA, BETA, ALFA_X, BETA_X = 0.5, 0.25, 0.5, 0.2
PERDI_S = 0.6
# 06/12 (C6, Daniele "SUPER IMPORTANTE": segmenti a lato con velocita' PROPRIA, non il moto apparente dovuto a noi): girando, un punto
# FERMO si sposta di lato in camera di (z + L) * imbardata. Provato L = 1,15 m (passo di #001, camera sull'asse anteriore [presunto]):
# MISURATO PEGGIO di L = 0 (veicoli seguiti >= 1 s su 173452 e 114254: |vx| p90 0,60 vs 0,59 e 0,33 vs 0,31; segno dell'imbardata
# giusto: col segno opposto p90 1,05 / 0,84) -> L = 0.
L_LEVA = 0.0
# 08/12 (Daniele, video v1.1 165941 01:18.4 f1176, correzione 3): "gli oggetti in movimento cambiano classe tra fotogrammi
# (persona/uccello/ringhiera/macchina): Asmile deve essere certa di un segmento e non cambiarlo". La classe di una traccia e' un
# VOTO nel tempo con ISTERESI: ogni misura aggiunge 1 alla sua classe, i voti vecchi pesano x 0,85 a fotogramma (~1 s di memoria a
# 5 Hz). Si cambia classe solo se la nuova ha >= 1,5 x i voti di quella tenuta. Prudenza: se le classi VULNERABILI (persona, bici,
# animale) hanno >= 35% dei voti la traccia resta/diventa vulnerabile (una persona scambiata per auto e' peggio del contrario);
# torna veicolo solo sotto il 20%.
VOTO_DECAD, VOTO_CAMBIO, VULN_SU, VULN_GIU = 0.85, 1.5, 0.35, 0.20
VULN = ("persona", "bici", "animale")


def classe_votata(tr, misurata):
    """aggiorna i voti della traccia con la classe misurata (classe, cat) e ritorna la classe tenuta (classe, cat)."""
    v = tr.setdefault("voti", {})
    for k in v:
        v[k] *= VOTO_DECAD
    v[misurata] = v.get(misurata, 0.0) + 1.0
    tenuta = tr.get("cl", misurata)
    tot = sum(v.values()); vul = sum(w for (c, _), w in v.items() if c in VULN)
    cand = max(v, key=v.get)
    if tenuta[0] in VULN:
        if vul >= VULN_GIU * tot:
            cand = max((k for k in v if k[0] in VULN), key=v.get)
    elif vul >= VULN_SU * tot:
        cand = max((k for k in v if k[0] in VULN), key=v.get)
        tr["cl"] = cand
        return cand
    if cand != tenuta and (tenuta not in v or v[cand] >= VOTO_CAMBIO * v[tenuta] or (tenuta[0] in VULN and vul < VULN_GIU * tot)):
        tr["cl"] = cand
    else:
        tr["cl"] = tenuta
    return tr["cl"]


def sigma_z(z):
    return 0.15 + z * z / 120.0


class Tracce:
    def __init__(self):
        self.tr, self.nid, self.salti, self.s, self.t = [], 0, 0, 0.0, None
        self.cambi_grezzi = self.cambi_tenuti = 0             # 08/12: cambi di classe misurati / tenuti (voto + isteresi)

    def aggiorna(self, t, v, blobs, muso, yaw_dps=0.0):
        """blobs: dict con z (m dalla camera), x (m, centro laterale in camera), cat, zona. Aggiunge i campi della traccia."""
        if self.t is not None:
            self.s += v * max(t - self.t, 0.0)          # odometro: posizione "a terra" di un oggetto = z + s (ferma se e' fermo)
        self.t = t
        cand = []
        for bi, b in enumerate(blobs):
            g = GRUPPO[b["cat"]]
            for ti, tr in enumerate(self.tr):
                if tr["g"] != g:
                    continue
                dt = max(t - tr["t"], 1e-3)
                zp = tr["z"] - (v - tr["vp"]) * dt; xp = tr["x"] + tr["vx"] * dt - (tr["z"] + L_LEVA) * math.radians(yaw_dps) * dt   # nostra imbardata (+ destra), braccio 1,15 m
                gz = (3 * sigma_z(zp) + 0.3) if g != "fermo" else (2 * (0.1 + zp * zp / 200.0) + 0.2)   # i fermi non si muovono: gate stretto
                gx = 0.5 + 0.08 * zp
                rz, rx = b["z"] - zp, b["x"] - xp
                if abs(rx) <= gx:
                    if abs(rz) <= gz:
                        cand.append((abs(rz) / gz + abs(rx) / gx, bi, ti, zp, xp, dt))
                    else:
                        b.setdefault("_salto", True)
        cand.sort()
        usati_b, usati_t = set(), set()
        for c, bi, ti, zp, xp, dt in cand:
            if bi in usati_b or ti in usati_t:
                continue
            usati_b.add(bi); usati_t.add(ti)
            tr, b = self.tr[ti], blobs[bi]
            rz, rx = b["z"] - zp, b["x"] - xp
            tr["z"], tr["x"] = zp + ALFA * rz, xp + ALFA_X * rx
            vm = VP_MAX[tr["g"]]
            tr["vp"] = max(-vm, min(vm, tr["vp"] + BETA * rz / dt))
            tr["vx"] = max(-3.0, min(3.0, tr["vx"] + BETA_X * rx / dt)) if tr["g"] != "fermo" else 0.0
            tr["t"] = t; tr["n"] += 1
            mis = (b["classe"], b["cat"]); prima = tr.get("cl", mis)
            if mis != tr.get("ult", mis):
                self.cambi_grezzi += 1
            tr["ult"] = mis
            tenuta = classe_votata(tr, mis)
            if tenuta != prima:
                self.cambi_tenuti += 1
            b["classe_mis"] = b["classe"]; b["classe"], b["cat"] = tenuta
            tr["h"] = [q for q in tr["h"] if t - q[0] <= 1.5] + [(t, b["z"] + self.s)]
            # C6: posizione laterale "nel mondo" = x + quanto un punto fermo sarebbe scivolato di lato per la nostra imbardata
            tr["rot"] += (tr["z"] + L_LEVA) * math.radians(yaw_dps) * dt
            tr["hx"] = [q for q in tr["hx"] if t - q[0] <= 1.5] + [(t, b["x"] + tr["rot"])]
            for k in ("x0c", "x1c"):                       # bordi dell'oggetto in camera (il bordo verso il corridoio dice se ENTRA)
                if k in b:
                    tr["h" + k] = [q for q in tr.get("h" + k, []) if t - q[0] <= 1.5] + [(t, b[k] + tr["rot"])]
            self._vp_robusta(tr)
            tr["vx_r"], tr["vx_sig"] = self._pendenza_x(tr, tr["hx"])
            for k in ("x0c", "x1c"):
                tr["v" + k], tr["s" + k] = self._pendenza_x(tr, tr.get("h" + k, []))
            b.pop("_salto", None)
            self._scrivi(b, tr, t, muso)
        for bi, b in enumerate(blobs):
            if bi in usati_b:
                continue
            if b.pop("_salto", False):
                self.salti += 1; b["salto"] = True
            g = GRUPPO[b["cat"]]
            tr = dict(id=self.nid, g=g, z=b["z"], x=b["x"], vp=0.0, vx=0.0, t=t, t0=t, n=1, d_primo=b["z"] - muso, da_lato=b["zona"] != "dentro",
                      h=[(t, b["z"] + self.s)], vp_r=0.0, vp_sig=9.0, rot=0.0, hx=[(t, b["x"])], vx_r=0.0, vx_sig=9.0,
                      hx0c=[(t, b["x0c"])] if "x0c" in b else [], hx1c=[(t, b["x1c"])] if "x1c" in b else [],
                      voti={(b["classe"], b["cat"]): 1.0}, cl=(b["classe"], b["cat"]), ult=(b["classe"], b["cat"]))
            b["classe_mis"] = b["classe"]
            self.nid += 1; self.tr.append(tr); self._scrivi(b, tr, t, muso)
        self.tr = [tr for tr in self.tr if t - tr["t"] <= PERDI_S]
        return blobs

    @staticmethod
    def _vp_robusta(tr):
        """velocita' propria = pendenza di (z + odometro) sugli ultimi 1,5 s (minimi quadrati) e la sua incertezza: con la stereo a
        10 m (sigma ~1 m) in 1 s non si distingue un'auto ferma da una che viene piano -> vp_sig grande -> le regole la usano ridotta."""
        h = tr["h"]
        if len(h) < 4 or h[-1][0] - h[0][0] < 0.6 or tr["g"] == "fermo":
            tr["vp_r"], tr["vp_sig"] = 0.0, 9.0
            return
        ts = [q[0] for q in h]; ys = [q[1] for q in h]; n = len(h)
        mt, my = sum(ts) / n, sum(ys) / n
        sxx = sum((x - mt) ** 2 for x in ts); sxy = sum((x - mt) * (y - my) for x, y in zip(ts, ys))
        b = sxy / sxx; res = sum((y - my - b * (x - mt)) ** 2 for x, y in zip(ts, ys)) / max(n - 2, 1)
        sig = math.sqrt(max(res, sigma_z(tr["z"]) ** 2) / sxx)
        tr["vp_r"], tr["vp_sig"] = b, sig

    @staticmethod
    def _pendenza_x(tr, h):
        """C6: velocita' laterale PROPRIA = pendenza di (x + scivolamento dovuto alla nostra imbardata) sugli ultimi 1,5 s e la sua
        incertezza (errore laterale stereo ~ 0,05 + z * 0,01 m). Un oggetto fermo ha ~0; uno che entra nel corridoio no."""
        if len(h) < 4 or h[-1][0] - h[0][0] < 0.6 or tr["g"] == "fermo":
            return 0.0, 9.0
        ts = [q[0] for q in h]; ys = [q[1] for q in h]; n = len(h)
        mt, my = sum(ts) / n, sum(ys) / n
        sxx = sum((x - mt) ** 2 for x in ts); sxy = sum((x - mt) * (y - my) for x, y in zip(ts, ys))
        b = sxy / sxx; res = sum((y - my - b * (x - mt)) ** 2 for x, y in zip(ts, ys)) / max(n - 2, 1)
        sig = math.sqrt(max(res, (0.05 + 0.01 * tr["z"]) ** 2) / sxx)
        return b, sig

    @staticmethod
    def _scrivi(b, tr, t, muso):
        b.update(id=tr["id"], eta_s=round(t - tr["t0"], 2), n=tr["n"], d_primo=round(tr["d_primo"], 2), da_lato=tr["da_lato"],
                 vp=round(tr.get("vp_r", 0.0), 2), vp_sig=round(tr.get("vp_sig", 9.0), 2), vx=round(tr["vx"], 2), vx_p=round(tr.get("vx_r", 0.0), 2), vx_psig=round(tr.get("vx_sig", 9.0), 2),
                 vx0=round(tr.get("vx0c", 0.0), 2), sx0=round(tr.get("sx0c", 9.0), 2), vx1=round(tr.get("vx1c", 0.0), 2), sx1=round(tr.get("sx1c", 9.0), 2), d_filtrata=round(tr["z"] - muso, 2))
