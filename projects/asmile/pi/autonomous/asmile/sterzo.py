"""sterzo — v1.2.2 (10/12 sera, Daniele: «prepara anche la parte di sterzata in base alla visione e alle regole»).

Funzioni PURE (niente hardware, niente I/O): la correzione di sterzo che Asmile v1.2 sceglie (regole_asmile: B1-B4, B3, P1,
V2, V3, S8 -> sterzo_lato 'sx'|'dx' e sterzo_m = METRI di spostamento laterale della bici, 0..0,5, B4 fino a 1) diventa un
PICCOLO ANGOLO DI MANUBRIO rispetto alla posizione attuale, con tetto. L'azionamento lo fa pi/steering/sterzo_asmile.py con lo
script provato il 10/12 (sterzo_fluido_001_1a5.py), senza toccarne guadagni e soglie.

Conversione (cinematica, la stessa del corridoio: k = tan(rapporto_ruota_colonna x angolo_manubrio) / passo):
  - spostarsi di m metri entro L metri con un arco: m = k L^2 / 2  ->  k = 2 m / L^2
  - L = max(L_MIN, v x T_MANOVRA): la correzione si fa in ~1,5 s di strada, mai su meno di 2,5 m (la distanza di S8)
  - tetto 1, ACCELERAZIONE LATERALE: k <= A_LAT_MAX / v^2 (1,0 m/s2, sotto il p90 di Daniele in curva 1,31)
  - tetto 2, GRADI: mai piu' di TETTO_GRADI di manubrio per correzione (vedi sotto), e mai piu' di TETTO_DURO anche da config
Esempi (r 0,55, passo 1,15): 0,30 m a 14 km/h -> ~2 gradi; 0,50 m a 9 km/h -> ~5 gradi; 0,50 m a 5 km/h -> tetto 6 gradi.

PERCHE' 6 GRADI DI MANUBRIO: le regole chiedono correzioni LEGGERE (STERZO_MAX 0,5 m); alle velocita' normali (3-4 m/s) la
cinematica da' 1-3 gradi, il tetto serve solo piano o se una regola chiede troppo (B4 fino a 1 m). 6 gradi = 13% della mezza corsa
(46 gradi per lato), ~614 passi encoder, ~0,3 s alla velocita' provata (20 gradi/s di manubrio): Daniele lo tiene con una mano e
lo script molla da solo se lui fa forza (BLOCCATO). A 15 km/h 6 gradi darebbero ~1 m/s2 laterale: e' il limite anche per il tetto 1.
"""
import math
import os

VERSIONE = "1.2.11"

TETTO_GRADI = 20.0         # gradi di MANUBRIO per correzione (rispetto alla posizione all'inizio della correzione). v1.2.7 D029.2: 6 -> 8; v1.2.10 D047: 8 -> 20
TETTO_DURO = 20.0          # nemmeno il config puo' andare oltre (D047, Daniele 19/12: «non piu' 8 gradi ma 20 gradi di rotazione»)
A_LAT_MAX = 1.0            # m/s2
L_MIN = 2.5                # m
T_MANOVRA = 1.5            # s
# v1.2.11 (D051, Daniele 19/12: «Asmile comanda la velocita' della sterzata, <= 20 gradi/s, piu' bassa quando basta a spostare la
# traiettoria»): la correzione si fa in T_MANOVRA di strada; il manubrio deve arrivare all'angolo entro FRAZ_ARRIVO di quel tempo (con
# una rampa lineare fino all'angolo in T/4 lo spostamento laterale e' ~77 % di quello dell'arco pieno; a 20 gradi/s per 6,5 gradi la
# rampa e' gia' 0,33 s = T/4,6: stessa resa di oggi, ma piu' dolce sulle correzioni piccole).
VEL_MAX = 20.0             # gradi di manubrio/s: tetto DURO (lo stesso del servizio, sterzo_vel_d041.VMAX_DURO)
VEL_MIN = 6.0              # gradi/s: sotto, la corsa diventa lunga quanto la manovra (2 gradi a 6 gradi/s = 0,33 s)
FRAZ_ARRIVO = 0.25         # frazione di T_MANOVRA entro cui il manubrio arriva all'angolo
GRADI_MIN = 0.5            # sotto mezzo grado di manubrio non si aziona (rumore delle regole, gioco della cinghia)
ENC_PER_MANUBRIO = 2.25    # encoder AMT22 sull'uscita della 1:5: 2,25 gradi di encoder per grado di manubrio (puleggia 20 -> 45)
CPR = 16384
PASSI_PER_GRADO = CPR / 360.0 * ENC_PER_MANUBRIO     # 102,4 passi encoder per grado di manubrio


def gradi_da_correzione(lato, metri, v, rapporto=0.55, passo=1.15, tetto=TETTO_GRADI):
    """-> dict(gradi (>=0, gia' col tetto), gradi_cinematica, L, k, limitato_da, segno (+1 = verso DX)). Nessuna correzione = gradi 0."""
    tetto = min(float(tetto), TETTO_DURO)
    if lato not in ("sx", "dx") or metri is None or metri <= 0 or v is None or v <= 0:
        return dict(gradi=0.0, gradi_cinematica=0.0, L=None, k=0.0, limitato_da=None, segno=0)
    L = max(L_MIN, v * T_MANOVRA)
    k = 2.0 * float(metri) / (L * L)
    limitato = None
    k_lat = A_LAT_MAX / (v * v)
    if k > k_lat:
        k, limitato = k_lat, "a_lat"
    g = math.degrees(math.atan(k * passo)) / rapporto
    g_cin = math.degrees(math.atan(2.0 * float(metri) / (L * L) * passo)) / rapporto
    if g > tetto:
        g, limitato = tetto, "tetto_gradi"
    return dict(gradi=round(g, 2), gradi_cinematica=round(g_cin, 2), L=round(L, 2), k=round(k, 4), limitato_da=limitato,
                segno=1 if lato == "dx" else -1)


def velocita_sterzata(gradi, urgente=False, t_manovra=T_MANOVRA, vmin=VEL_MIN, vmax=VEL_MAX):
    """v1.2.11 (D051): gradi di manubrio/s con cui Asmile vuole la correzione: gradi / (FRAZ_ARRIVO x T_MANOVRA), fra vmin e vmax;
    urgente = vmax. MAI oltre VEL_MAX (anche se config chiedesse di piu'). None se non c'e' correzione."""
    vmax = min(float(vmax), VEL_MAX)
    vmin = min(max(0.5, float(vmin)), vmax)
    if gradi is None or not gradi > 0:
        return None
    if urgente:
        return round(vmax, 1)
    return round(min(vmax, max(vmin, float(gradi) / (FRAZ_ARRIVO * float(t_manovra)))), 1)


def passi(gradi):
    return int(round(gradi * PASSI_PER_GRADO))


def canale_predefinito():
    """socket del servizio sterzo: /run/asmile (tmpfs, cartella di asmile se ombra_giro l'ha creata) o /dev/shm."""
    return "/run/asmile/sterzo.sock" if os.access("/run/asmile", os.W_OK) else "/dev/shm/asmile_sterzo.sock"


class Canale:
    """Asmile -> servizio sterzo: un datagramma JSON per messaggio, socket Unix, MAI bloccante (se il servizio non c'e' il
    messaggio si perde e si conta: per lo sterzo il silenzio = corrente a zero)."""
    def __init__(self, path):
        import socket
        self.path, self.persi, self.inviati = path, 0, 0
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM); self.s.setblocking(False)

    def invia(self, d):
        import json
        try:
            self.s.sendto(json.dumps(d, separators=(",", ":")).encode(), self.path); self.inviati += 1
        except OSError:
            self.persi += 1
