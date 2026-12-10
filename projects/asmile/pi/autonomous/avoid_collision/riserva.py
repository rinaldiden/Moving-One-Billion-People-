"""riserva.py — RIDONDANZA 2 (LIVELLO 3): il limiter e' morto mentre avoid_collision chiede di frenare.
Oggi il master, se il limiter muore, RILASCIA il freno (24/11, giusto quando nessuno chiede di frenare). Con una richiesta
di avoid_collision aperta (FRENATA/EMERGENZA/stretto, comanda=true, messaggio giovane) il master chiama frena_di_riserva():
prende il lock di GPIO12, frena con la STESSA logica del limiter (attuazione.FrenoDecel: velocita' e decel, rampa come in
officina, tetto 50) leggendo la velocita' dall'encoder ruota del sensor_hub, finche' la bici e' a v_obiettivo o la richiesta
cade; poi rilascia a rampa e libera il pin. Ogni passo nel registro unico (chi=master).
Niente anti-impuntata qui (sta nel limiter, che e' morto): per questo la riserva non supera mai riserva_tetto_deg."""
import json
import os
import time

from .attuazione import FrenoDecel, richiesta_valida

AVOID = "/run/asmile/avoid_collision.json"
HUB = "/dev/shm/asmile_hub.json"
FILE_COMANDA_OK = "/data/asmile_comanda_ok"
RISERVA_TETTO_DEG = 35.0          # senza anti-impuntata: sotto la fascia dove sono state viste le impuntate
DURATA_MAX_S = 15.0


def _leggi(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def serve_riserva(cfg_avoid, ora=time.monotonic, file_ok=FILE_COMANDA_OK):
    """True se c'e' una richiesta di frenata di avoid_collision che COMANDA, giovane (entro 2 battiti)."""
    m = _leggi(AVOID)
    vivo, comanda, liv = richiesta_valida(m, ora(), 2 * cfg_avoid["battito_max_s"])
    # 10/12: interruttore UNICO del freno di Asmile (/data/asmile_comanda_ok), lo stesso che controllano Asmile e il limiter
    return comanda and liv in ("frenata", "emergenza", "stretto") and (file_ok is None or os.path.exists(file_ok))


def frena_di_riserva(cfg_avoid, m_per_count, crea_servo, rampa_servo, chiudi_servo, leggi_angolo, scrivi_angolo,
                     lock_fn, registro=None, ora=time.monotonic, dormi=time.sleep, file_ok=FILE_COMANDA_OK):
    """Frena finche' serve. Primitive servo/lock passate dal master (le sue, gia' provate). Ritorna True se ha frenato."""
    try:
        lock = lock_fn()
    except Exception as e:
        if registro:
            registro.scrivi("errore", motivo=f"riserva: GPIO12 occupato ({e!r})")
        return False
    fd, servo = FrenoDecel(cfg_avoid), None
    t0 = ora(); ang = leggi_angolo(None) or 0.0
    cum_prec = t_prec = None; v_f = a_f = 0.0; n_v = 0; fatto = False
    try:
        servo = crea_servo()
        if registro:
            registro.scrivi("livello_morto", chi_morto="speed_limiter", azione="riserva del master", angolo=ang)
        while ora() - t0 < DURATA_MAX_S:
            h = _leggi(HUB); m = _leggi(AVOID)
            try:
                t = int(h["t_ms"]) / 1000.0; cum = int(float(h["enc_wheel_cum"]))
            except (TypeError, KeyError, ValueError):
                dormi(0.02); continue
            if cum_prec is None or t <= t_prec:          # serve una seconda lettura per la velocita'
                if cum_prec is None:
                    cum_prec, t_prec = cum, t
                dormi(0.02); continue
            v = abs(cum - cum_prec) * m_per_count / (t - t_prec)
            if n_v == 0:
                v_f = v
            v_prec = v_f
            v_f += min(1.0, (t - t_prec) / 0.3) * (v - v_f)
            a_f += min(1.0, (t - t_prec) / 0.3) * ((v_f - v_prec) / (t - t_prec) - a_f)
            cum_prec, t_prec, n_v = cum, t, n_v + 1
            # 10/12 (asmile-sicurezza): l'interruttore si rilegge anche DURANTE la riserva: tolto = si rilascia subito
            if file_ok is not None and not os.path.exists(file_ok):
                if registro:
                    registro.scrivi("riserva_interrotta", motivo="interruttore %s tolto" % file_ok)
                break
            vivo, comanda, liv = richiesta_valida(m, ora(), 2 * cfg_avoid["battito_max_s"])
            if vivo and comanda and liv in ("frenata", "emergenza", "stretto"):
                v_ob, a_vol = m.get("v_obiettivo"), m.get("a_voluta")
            elif not vivo:                      # anche avoid muto: passo d'uomo con la decel della frenata (come livello 2)
                v_ob, a_vol = cfg_avoid["visione_persa_v_max_ms"], cfg_avoid["visione_persa_decel_ms2"]
            else:
                break                           # avoid vivo dice libero: si rilascia
            r = fd.passo(v_f, -a_f, ang, 0.02, v_ob, a_vol)
            if r is None:
                break
            nuovo = min(r[0], RISERVA_TETTO_DEG)
            ang = ang + max(-r[2] * 0.02, min(r[1] * 0.02, nuovo - ang))
            servo.pwm(ang); fatto = True
            if registro:
                registro.scrivi("riserva", v=round(v_f, 3), dec=round(-a_f, 3), angolo=round(ang, 1), fase=fd.fase, liv=liv)
            dormi(0.02)
    finally:
        try:
            if servo is not None:
                chiudi_servo(servo, 0.5, da=ang)
        finally:
            scrivi_angolo(0.0)
            lock.close()
            if registro:
                registro.scrivi("stop", azione="riserva finita, freno rilasciato a rampa", durata_s=round(ora() - t0, 2))
    return fatto
