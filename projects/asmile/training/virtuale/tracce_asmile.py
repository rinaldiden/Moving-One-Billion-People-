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


def sigma_z(z):
    return 0.15 + z * z / 120.0


class Tracce:
    def __init__(self):
        self.tr, self.nid, self.salti, self.s, self.t = [], 0, 0, 0.0, None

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
                zp = tr["z"] - (v - tr["vp"]) * dt; xp = tr["x"] + tr["vx"] * dt - tr["z"] * math.radians(yaw_dps) * dt   # nostra imbardata (+ destra)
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
            tr["h"] = [q for q in tr["h"] if t - q[0] <= 1.5] + [(t, b["z"] + self.s)]
            self._vp_robusta(tr)
            self._scrivi(b, tr, t, muso)
        for bi, b in enumerate(blobs):
            if bi in usati_b:
                continue
            if b.pop("_salto", False):
                self.salti += 1; b["salto"] = True
            g = GRUPPO[b["cat"]]
            tr = dict(id=self.nid, g=g, z=b["z"], x=b["x"], vp=0.0, vx=0.0, t=t, t0=t, n=1, d_primo=b["z"] - muso, da_lato=b["zona"] != "dentro",
                      h=[(t, b["z"] + self.s)], vp_r=0.0, vp_sig=9.0)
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
    def _scrivi(b, tr, t, muso):
        b.update(id=tr["id"], eta_s=round(t - tr["t0"], 2), n=tr["n"], d_primo=round(tr["d_primo"], 2), da_lato=tr["da_lato"],
                 vp=round(tr.get("vp_r", 0.0), 2), vp_sig=round(tr.get("vp_sig", 9.0), 2), vx=round(tr["vx"], 2), d_filtrata=round(tr["z"] - muso, 2))
