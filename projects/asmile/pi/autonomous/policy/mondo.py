"""mondo.py — World Model / Scene Representation (voce 01/12): dai blob della percezione (avoid_collision/percezione.py:
d, xr0, xr1, h, classe, conf, fonte) a una scena: oggetti tracciati (vc, vx, eta'), categoria (alto/basso/vulnerabile/...),
TTC, collisione prevista sull'orizzonte, rischio; corridoio libero 1,5-4 m con margini e velocita' di collasso;
stop line e strisce; confidenza della zona critica. Il tracking e' quello di avoid (Tracce), non un altro."""
import copy
import os
import sys
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))
AUT = os.path.abspath(os.path.join(HERE, ".."))
if AUT not in sys.path:
    sys.path.insert(0, AUT)
from avoid_collision.decisione import Tracce   # noqa: E402
from policy import regole as R                 # noqa: E402


class Mondo:
    def __init__(self, P):
        self.P = P
        self.tracce = Tracce(finestra_s=1.0)
        self.visto = {}                               # traccia -> t prima vista
        self.storia_l = deque()                       # (t, larghezza libera) per la velocita' di collasso

    def aggiorna(self, t, v, blobs, conf_zona=1.0, cieco=False):
        P, mezzo = self.P, self.P["corridoio"]["mezzo_corridoio_m"]
        bl = [] if cieco else copy.deepcopy(list(blobs))
        if not cieco:
            self.tracce.aggiorna(t, bl)
        ogg = []
        for b in bl:
            o = dict(d=float(b["d"]), xr0=float(b["xr0"]), xr1=float(b["xr1"]), h=b.get("h"), classe=b.get("classe"),
                     fonte=b.get("fonte", "stereo"), conf=b.get("conf"), vc=b.get("vc"), vx=b.get("vx") or 0.0,
                     traccia=b.get("traccia"))
            tid = o["traccia"]
            self.visto.setdefault(tid, t)
            o["eta_s"] = t - self.visto[tid]
            o["cat"] = R.categoria(o["classe"], o["fonte"], o["h"], P)
            m_cl = mezzo + P["classi"]["margine_dentro_extra_m"].get(o["cat"], 0.0)   # regola 3: persona/animale entrano prima
            o["dentro"] = o["d"] > 0 and o["xr0"] <= m_cl and o["xr1"] >= -m_cl
            o["ttc"] = R.ttc(o, v)
            o["collide"], o["t_coll"], o["dlat"] = R.collisione_prevista(o, v, mezzo, P)
            o["rischio"] = round(R.rischio(o, v, P), 3) if (o["dentro"] or o["collide"]) else round(0.5 * R.rischio(o, v, P), 3)
            ogg.append(o)
        # l'eta' vive finche' la TRACCIA esiste (Tracce la tiene 1 s): un fotogramma senza l'oggetto non riazzera la conferma
        # (banco virtuale 01/12: col 10% di buchi la conferma ripartiva da capo e la frenata arrivava tardi)
        if not cieco:
            esistenti = {tr["id"] for tr in self.tracce.tr}
            self.visto = {k: tv for k, tv in self.visto.items() if k in esistenti}
        larg, msx, mdx = R.corridoio_libero(ogg, P)
        lv, msv, mdv = R.corridoio_libero(ogg, P, P["corridoio"]["varco_zona_m"])     # varco 0-8 m (redteam 04/12)
        self.storia_l.append((t, larg))
        while len(self.storia_l) > 2 and self.storia_l[0][0] < t - 1.0:
            self.storia_l.popleft()
        (t0, l0), (t1, l1) = self.storia_l[0], self.storia_l[-1]
        collasso = (l1 - l0) / (t1 - t0) if t1 - t0 >= 0.3 else 0.0
        minacce = [o for o in ogg if o["cat"] != "segnaletica" and (o["dentro"] or o["collide"])]
        crit = min(minacce, key=lambda o: o["d"] / max(R.v_rel(o, v), 0.3), default=None)
        stop = min((o for o in ogg if o["fonte"] == "stop" or (o["classe"] or "").lower() == "stop line"),
                   key=lambda o: o["d"], default=None)
        strisce = min((o for o in ogg if any(k in (o["classe"] or "").lower() for k in ("crosswalk", "strisce"))),
                      key=lambda o: o["d"], default=None)
        A = P["angolo_cieco"]
        cieco_lat = any(o["cat"] in ("statico_alto", "veicolo") and not o["dentro"] and o["fonte"] != "sfondo"
                        and (o["h"] or 0) >= A["h_min_m"] and 0 < o["d"] < A["entro_m"] and o["dlat"] < A["gap_lato_m"]
                        for o in ogg)
        return dict(t=t, v=v, angolo_cieco=cieco_lat, cieco=cieco, conf=0.0 if cieco else float(conf_zona), oggetti=ogg, minacce=minacce,
                    critico=crit, larghezza=round(larg, 2), margine_sx=round(msx, 2), margine_dx=round(mdx, 2),
                    larghezza_varco=round(lv, 2), margine_sx_varco=round(msv, 2), margine_dx_varco=round(mdv, 2),
                    collasso_ms=round(collasso, 2), rischio_max=max((o["rischio"] for o in ogg), default=0.0),
                    stop=stop, strisce=strisce)
