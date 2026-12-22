#!/usr/bin/env python3
"""filtro_stop.py — FILTRO dei falsi stop della testa stop con informazioni che NON vengono dalla rete (D071 Fase 1.3, 0 ms di rete).
Codice leggero, solo numpy + cv2, nessuna rete, nessun file aperto per fotogramma: si porta a bordo cosi' com'e'.
Comparto 1 (segmentazione: decide QUALI pixel stop escono dalla visione). La regola L1 della guida (comparto 7) non si tocca:
se un giorno il filtro va a bordo, la guida riceve la stessa maschera stop di oggi, solo piu' pulita.

Ingresso per fotogramma (tutto quello che il Pi ha gia'):
  classi  (288x512 uint8) uscita classi di Asmile in uso (33 linea di stop, 11 cartello)
  stop_p  (288x512 float, o None) probabilita' della testa stop
  grigio  (288x512 uint8) ingresso della rete
  gps     dict(lat, lon, hdop, eta_s) o None    (NEO-M10 di #001; None = niente GPS: il termine mappa e' NEUTRO)
  semaforo dict(stato, eta_s) o None            (StatoPerGuida di semaforo_maestro; None = neutro)
Uscita: maschera stop filtrata (bool 288x512) + perche'.

Regole (ordine fisso):
  1. SOGLIA della testa: alta ovunque; bassa SOLO se il GPS e' buono (hdop <= 3, eta <= 3 s) e la bici e' entro R_INCROCIO di un
     incrocio o R_STOP di uno stop/precedenza della mappa libera (osm_stop_tirano.json). Senza GPS: soglia alta.
  2. PETTINE (strisce pedonali / zebratura): >= 3 barre chiare piene e parallele intorno alla maschera = strisce, si tolgono.
     SPENTO di default: misurato il 22/12 sui fotogrammi (vedi REGISTRO bordo_snello) NON distingue: sul selciato di Tirano
     toglie tanti stop veri quanti falsi (v3: 97 positivi su 178 contro 111 negativi su 335); anche la vista dall'alto del maestro
     per fotogramma, senza tempo, toglie 8/179 veri contro 4/56 falsi. Resta qui solo come prova scartata.
  3. PERSISTENZA: lo stop esce solo se c'era anche in almeno 1 dei 2 fotogrammi prima (2 su 3).
     Se i fotogrammi prima non ci sono (inizio), la persistenza non blocca (si conta solo verso piu' falsi, mai verso meno).
  4. D069: semaforo VERDE visto (o ricordato) da meno di SEM_VERDE_S -> nessuno stop.
"""
import json, math, os
import numpy as np, cv2

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
OSM = os.path.join(ASM, "training", "perception_pipeline", "stop", "osm_stop_tirano.json")
H, W = 288, 512
COR = np.zeros((H, W), np.uint8); cv2.fillPoly(COR, [np.array([[96, 287], [416, 287], [296, 150], [216, 150]], np.int32)], 1); COR = COR > 0

SOGLIA_ALTA = 0.99
SOGLIA_BASSA = 0.90
R_INCROCIO = 35.0          # m (bench 11/12: i 10 stop veri stanno a 9-28 m da un incrocio OSM; GPS +-5 m)
R_STOP = 40.0
HDOP_MAX, GPS_ETA_MAX = 3.0, 3.0
SEM_VERDE_S = 12.0
PX_MIN_COR = 150           # stesso "stop davanti" dei banchi
PX_MIN_CART = 30
RIEMP_BARRA = 0.75       # barra pedonale piena; lettere S/T/O/P 0,5-0,65 (maestro: scritta vera 0,59)


class Mappa:
    """punti della mappa in metri locali (piano tangente): ricerca del piu' vicino in numpy, ~10 us su 700 punti."""
    def __init__(self, path=OSM):
        d = json.load(open(path))
        self.lat0 = (d["bbox"]["minlat"] + d["bbox"]["maxlat"]) / 2; self.lon0 = (d["bbox"]["minlon"] + d["bbox"]["maxlon"]) / 2
        self.k = math.cos(math.radians(self.lat0))
        self.inc = self._xy([(s["lat"], s["lon"]) for s in d["incroci"]])
        self.stp = self._xy([(s["lat"], s["lon"]) for s in d["segnali"] if s["tipo"] in ("stop", "give_way")])

    def _xy(self, ll):
        a = np.array(ll, np.float64).reshape(-1, 2)
        return np.stack([np.radians(a[:, 1] - self.lon0) * self.k * 6371000, np.radians(a[:, 0] - self.lat0) * 6371000], 1)

    def distanze(self, lat, lon):
        p = self._xy([(lat, lon)])[0]
        di = float(np.sqrt(((self.inc - p) ** 2).sum(1)).min()) if len(self.inc) else 1e9
        ds = float(np.sqrt(((self.stp - p) ** 2).sum(1)).min()) if len(self.stp) else 1e9
        return di, ds


def pettine(grigio, maschera):
    """True se sotto/intorno alla maschera stop ci sono STRISCE PEDONALI / zebratura: >= 3 barre chiare PIENE (riempimento del
    rettangolo ruotato >= RIEMP_BARRA), allungate, PARALLELE (entro 12 gradi), affiancate o impilate (le pedonali viste di fronte
    sono barre affiancate; attraversate di lato sono barre orizzontali impilate, uguali a tre linee di stop). La scritta STOP a
    terra ha lettere poco piene (S, T, O e P col buco: 0,5-0,65): resta; una linea di stop e' UNA barra. Stessa idea del maestro
    (stop_maestro.classifica_vernice: una striscia con >= 2 compagne parallele non e' una linea di stop), qui sull'immagine
    512x288 senza stereo. Costo: soglia locale + componenti connesse su una banda di righe (~0,1-1 ms in Python sul Mac)."""
    ys = np.nonzero(maschera.any(1))[0]
    ys = ys[ys >= 140]                                               # solo strada (sotto l'orizzonte)
    if len(ys) < 2:
        return False
    xs = np.nonzero(maschera[ys].any(0))[0]
    y0, y1 = max(140, ys.min() - 40), min(H, ys.max() + 41)
    x0, x1 = max(0, xs.min() - 80), min(W, xs.max() + 81)
    b = grigio[y0:y1, x0:x1]
    fondo = cv2.blur(b, (41, 15))
    chiaro = ((b.astype(np.int16) - fondo) > 22).astype(np.uint8)
    chiaro = cv2.morphologyEx(chiaro, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    k, L, st, _ = cv2.connectedComponentsWithStats(chiaro, connectivity=8)
    barre = []
    for i in range(1, k):
        x, y, w, h, a = st[i]
        if a < 60 or max(w, h) < 12:
            continue
        cs, _ = cv2.findContours((L[y:y + h, x:x + w] == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        (_, _), (rw, rh), ang = cv2.minAreaRect(max(cs, key=cv2.contourArea))
        if min(rw, rh) < 2 or max(rw, rh) < 2.5 * min(rw, rh):
            continue                                                 # una barra e' allungata
        if a / max(rw * rh, 1.0) >= RIEMP_BARRA:
            barre.append((ang if rw >= rh else ang + 90.0) % 180.0)
    if len(barre) < 3:
        return False
    for t in barre:
        if sum(1 for u in barre if min(abs(t - u), 180 - abs(t - u)) < 12) >= 3:
            return True
    return False


class FiltroStop:
    def __init__(self, mappa=None, soglia_alta=SOGLIA_ALTA, soglia_bassa=SOGLIA_BASSA, persistenza=True, usa_pettine=False,
                 usa_mappa=True, usa_semaforo=True):
        self.mappa = mappa if mappa is not None else (Mappa() if usa_mappa else None)
        self.sa, self.sb = soglia_alta, soglia_bassa
        self.persistenza, self.usa_pettine, self.usa_mappa, self.usa_semaforo = persistenza, usa_pettine, usa_mappa, usa_semaforo
        self.storia = []                                             # candidati dei fotogrammi prima (True/False)

    def azzera(self):
        self.storia = []

    def soglia(self, gps):
        if not self.usa_mappa or gps is None or self.mappa is None:
            return self.sa, "senza GPS: soglia alta"
        if gps.get("hdop", 99) > HDOP_MAX or gps.get("eta_s", 99) > GPS_ETA_MAX:
            return self.sa, "GPS debole: soglia alta"
        di, ds = self.mappa.distanze(gps["lat"], gps["lon"])
        if di <= R_INCROCIO or ds <= R_STOP:
            return self.sb, f"vicino a incrocio {di:.0f} m / stop {ds:.0f} m: soglia bassa"
        return self.sa, f"lontano da incroci ({di:.0f} m): soglia alta"

    def passo(self, classi, stop_p, grigio, gps=None, semaforo=None):
        so, perche = self.soglia(gps)
        m = np.isin(classi, (33, 11))
        if callable(stop_p):                                         # (banchi: probabilita' gia' salvata in forma rada)
            m = m | stop_p(so)
        elif stop_p is not None:
            m = m | (stop_p > so)
        motivi = [perche]
        if self.usa_pettine and m.any():
            lin = m & (classi != 11)
            if pettine(grigio, lin):
                m = m & (classi == 11); motivi.append("pettine: strisce pedonali/zebratura")
        cand = int((m & COR).sum()) >= PX_MIN_COR or int((m & (classi == 11)).sum()) >= PX_MIN_CART
        esce = cand
        if self.persistenza and cand and len(self.storia) >= 2 and not any(self.storia[-2:]):
            esce = False; motivi.append("persistenza: non c'era nei 2 fotogrammi prima")
        self.storia = (self.storia + [cand])[-2:]
        if self.usa_semaforo and esce and semaforo and semaforo.get("stato") == "verde" and semaforo.get("eta_s", 99) <= SEM_VERDE_S:
            esce = False; motivi.append("D069: semaforo verde")
        return (m if esce else np.zeros_like(m)), dict(stop=esce, candidato=cand, soglia=so, motivi=motivi)
