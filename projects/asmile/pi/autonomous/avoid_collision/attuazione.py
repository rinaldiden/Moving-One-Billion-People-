"""attuazione.py — come si frena su una richiesta di avoid_collision. Lo usano il LIVELLO 2 (speed_limiter_v3, padrone
del servo) e il LIVELLO 3 (master_switch, se il limiter e' morto). Nessun import hardware.

Regola di Daniele (25/11): il servo lo comandano SOLO velocita' e decel. Rampa come in officina (VALIDA 25/11):
  - prepara: veloce fino a prepara_deg (25) a prepara_deg_s (50 gradi/s);
  - chiude a chiudi_deg_s (16.7) finche' la bici va sopra v_obiettivo e la decel misurata e' sotto a_voluta;
  - apre a apri_deg_s se la decel supera a_voluta + banda (mai sotto prepara finche' serve frenare);
  - tetto 50 gradi (linea rossa, anche qui), l'anti-impuntata del limiter resta SOPRA a tutto.
  - fine: v <= v_obiettivo + banda -> None (il chiamante rilascia con la sua rampa normale)."""

TETTO = 50.0


class FrenoDecel:
    def __init__(self, cfg):
        """cfg: sezione 'avoid_collision' di soglie_speed_limiter_v3.json (prepara_deg, prepara_deg_s, chiudi_deg_s,
        apri_deg_s, banda_v_kmh, banda_dec_ms2)."""
        self.c = cfg
        self.attivo = False
        self.fase = "-"

    def passo(self, v, dec, angolo, dt, v_obiettivo, a_voluta):
        """-> (target_deg, rate_su, rate_giu) oppure None se non serve frenare. v m/s, dec m/s2 (+ = rallenta)."""
        c = self.c
        if v is None or v_obiettivo is None or a_voluta is None:
            self.attivo, self.fase = False, "-"
            return None
        bv = c["banda_v_kmh"] / 3.6
        if v <= v_obiettivo + bv:
            self.attivo, self.fase = False, "arrivato"
            return None
        self.attivo = True
        bd = c["banda_dec_ms2"]
        if a_voluta <= 0.0:
            # PRONTO (30/11): solo la corsa a vuoto fino a prepara_deg (25, NON frena) con le stesse rampe; se si arriva da una
            # frenata scende a prepara con apri_deg_s. L'emergenza dopo parte da qui e chiude subito.
            if angolo < c["prepara_deg"]:
                nuovo, self.fase = min(c["prepara_deg"], angolo + c["prepara_deg_s"] * dt), "pronto"
            else:
                nuovo, self.fase = max(c["prepara_deg"], angolo - c["apri_deg_s"] * dt), "pronto"
            return min(TETTO, max(0.0, nuovo)), max(c["prepara_deg_s"], c["chiudi_deg_s"]), c["apri_deg_s"]
        if angolo < c["prepara_deg"]:
            nuovo, self.fase = min(c["prepara_deg"], angolo + c["prepara_deg_s"] * dt), "prepara"
        elif dec < a_voluta - bd:
            nuovo, self.fase = angolo + c["chiudi_deg_s"] * dt, "chiude"
        elif dec > a_voluta + bd:
            nuovo, self.fase = max(c["prepara_deg"], angolo - c["apri_deg_s"] * dt), "apre"
        else:
            nuovo, self.fase = angolo, "tiene"
        return min(TETTO, max(0.0, nuovo)), max(c["prepara_deg_s"], c["chiudi_deg_s"]), c["apri_deg_s"]


def richiesta_valida(msg, t_mono, battito_max_s):
    """messaggio di avoid_collision fresco (stesso orologio monotonic dell'host)? -> (vivo, comanda, livello)."""
    if not msg:
        return False, False, None
    try:
        vivo = 0.0 <= t_mono - float(msg["t_mono"]) <= battito_max_s
    except (KeyError, TypeError, ValueError):
        return False, False, None
    return vivo, bool(msg.get("comanda")) and vivo, msg.get("livello")
