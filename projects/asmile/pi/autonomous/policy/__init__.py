"""policy — Deterministic Policy Layer di asmile (voce di Daniele 01/12 notte).

  Percezione (DDRNet + depth + tracking)      avoid_collision/percezione.py -> blob
        |
  World Model (corridoio, oggetti, TTC, rischio)   mondo.py
        |
  Policy deterministica (regole pure + state machine)   regole.py + stati.py   <- qui vivono le regole
        |
  Controllori (speed_limiter_v3: freno a rampa; VESC sterzo)   NON toccati: la policy esce con v_obiettivo, a_voluta, sterzo_bias

Parametri: config/policy_<unita>.json (+ profili_frenata di soglie_attuazione_<unita>.json). OMBRA di default (D017)."""
