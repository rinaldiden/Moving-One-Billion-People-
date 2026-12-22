#!/usr/bin/env python3
"""giudica_d071.py — i CRITERI della scaletta visione 22/12 (D071: cordolo e stop alla pari, al massimo +5% di ms sul Pi), scritti
in codice PRIMA di qualsiasi esame. File condiviso da due fronti:
  - STOP A TERRA  -> giudica_stop()     (asmile-bordo-snello, fronte stop)
  - CORDOLO       -> giudica_cordolo()  (fronte cordolo: la sua parte la scrive lui, qui sotto non si tocca)
Ogni funzione prende un dizionario di MISURE gia' fatte e restituisce dict(passa, criteri, verdetto). Nessuna misura qui dentro:
le misure le fanno gli script dei due fronti; il giudice non guarda i dati, guarda solo se i numeri stanno sopra le soglie.
"""
import datetime

# ==================================================================================================================== STOP
# Scritto 22/12 mattina (asmile-bordo-snello), PRIMA di ogni esame della Fase 0-2. Fonte: SCALETTA.md Fase 0 e D071.
#   S1 split per GIRO: nessuna riga di allenamento (testa, filtro, soglia) viene dal giorno del banco. Il banco e' il giro comandato
#      #001 dell'11/12 (session_20261211_143045, 10 stop veri corretti a mano + la zebratura 14:44:58); fuori anche il giro dello
#      stesso giorno 14:55 (session_20261211_145544: stesse strade) e i 506 fotogrammi corretti a mano (gruppi 'giro_<tratto>').
#      Il vecchio split per TRATTO (piega p1 su B,D,F misura A,C,E,G) NON vale piu'.
#      Anche la soglia della testa e del filtro si sceglie FUORI dal banco ('soglia_scelta_su' != 'banco').
#   S2 stop presi sul banco 11/12 >= 5 su 10 (preso = almeno 2 fotogrammi nella finestra [-3 s, +1 s] con >= 30% dei pixel stop
#      dell'etichetta coperti, come testa_stop_valuta.giro), misurati con UNA sola testa su tutti e 7 i tratti.
#   S3 zebratura 14:44:58 NON presa. Presa = almeno 2 fotogrammi nella finestra [-3 s, +1 s] con >= 150 px di stop nel corridoio
#      davanti. (La vecchia misura di testa_stop_valuta.giro contava solo i pixel dell'ETICHETTA, che sulla zebratura e' vuota:
#      non poteva mai dire "presa". Corretto qui, prima degli esami.)
#   S4 fotogrammi con stop falso davanti (>= 150 px nel corridoio fuori etichetta) sul banco fisso (658 fotogrammi #001) <= 4.
#   S5 se il filtro usa GPS/mappa (o qualunque informazione che il banco fisso non ha): fotogrammi con stop falso davanti sui
#      NEGATIVI dei giri #001 con GPS tenuti fuori (lascia-un-giorno-fuori) <= quelli di Asmile in uso sugli stessi fotogrammi.
#      Motivo: il banco fisso non ha GPS; un filtro che abbassa la soglia vicino agli incroci non verrebbe messo alla prova.
#   S6 ms: modello int8 sul Mac, 1 thread, p50 e p99 <= +5% di Asmile in uso (stima relativa; sul Pi solo in ombra dopo la firma).
#      Il filtro (codice fuori dalla rete) si misura a parte in microsecondi e si somma al p50/p99 della rete.
# Obiettivo D062 (si riporta, non decide): >= 7 su 10.
STOP_BANCO_SESSIONI = ("asmile-001/session_20261211_143045", "asmile-001/session_20261211_145544")
STOP_BANCO_GIORNO = "20261211"
STOP_PRESI_MIN = 5
STOP_SU = 10
STOP_FALSI_FISSO_MAX = 4
STOP_MS_MAX_REL = 1.05
STOP_OBIETTIVO_D062 = 7


def _fuga_banco(sessioni_allenamento):
    """righe di allenamento che vengono dal giorno del banco (#001 11/12) o dai fotogrammi corretti a mano del banco."""
    cattive = []
    for s in sessioni_allenamento:
        s = str(s)
        if s.startswith("giro_") or s in STOP_BANCO_SESSIONI:
            cattive.append(s)
        elif s.startswith("asmile-001/") and ("_" + STOP_BANCO_GIORNO + "_") in s:
            cattive.append(s)
    return cattive


def giudica_stop(m):
    """m = misure di UNA proposta (testa, testa+filtro, rete) sul fronte stop:
      nome, split ('giro'), sessioni_allenamento [lista 'unita/sessione' o gruppi], soglia_scelta_su ('set_lodo'|'prima'|...),
      presi (int su 10), zebratura_presa (bool), falsi_fisso (int),
      usa_gps (bool), falsi_gps (int, se usa_gps), falsi_gps_in_uso (int, se usa_gps),
      ms_rel_p50, ms_rel_p99 (rapporto con Asmile in uso; 1.0 = uguale), filtro_us_p99 (facoltativo, informazione)."""
    c = []
    fuga = _fuga_banco(m.get("sessioni_allenamento", []))
    c.append(dict(id="S1", cosa="split per giro, niente dal giorno del banco, soglia scelta fuori dal banco",
                  ok=m.get("split") == "giro" and not fuga and m.get("soglia_scelta_su") not in (None, "banco"),
                  valore=dict(split=m.get("split"), fuga=fuga[:5], soglia_scelta_su=m.get("soglia_scelta_su"))))
    c.append(dict(id="S2", cosa=f"stop presi sul banco 11/12 >= {STOP_PRESI_MIN}/{STOP_SU}",
                  ok=m.get("presi") is not None and m["presi"] >= STOP_PRESI_MIN, valore=m.get("presi"), soglia=STOP_PRESI_MIN))
    c.append(dict(id="S3", cosa="zebratura 14:44:58 non presa", ok=m.get("zebratura_presa") is False, valore=m.get("zebratura_presa")))
    c.append(dict(id="S4", cosa=f"fotogrammi con stop falso davanti, banco fisso <= {STOP_FALSI_FISSO_MAX}",
                  ok=m.get("falsi_fisso") is not None and m["falsi_fisso"] <= STOP_FALSI_FISSO_MAX, valore=m.get("falsi_fisso"),
                  soglia=STOP_FALSI_FISSO_MAX))
    if m.get("usa_gps"):
        ok5 = m.get("falsi_gps") is not None and m.get("falsi_gps_in_uso") is not None and m["falsi_gps"] <= m["falsi_gps_in_uso"]
        c.append(dict(id="S5", cosa="falsi sui giri #001 con GPS tenuti fuori <= Asmile in uso", ok=ok5,
                      valore=m.get("falsi_gps"), soglia=m.get("falsi_gps_in_uso")))
    p50, p99 = m.get("ms_rel_p50"), m.get("ms_rel_p99")
    c.append(dict(id="S6", cosa=f"ms Mac int8 1 thread p50 e p99 <= x{STOP_MS_MAX_REL} di Asmile in uso",
                  ok=p50 is not None and p99 is not None and p50 <= STOP_MS_MAX_REL and p99 <= STOP_MS_MAX_REL,
                  valore=(p50, p99), soglia=STOP_MS_MAX_REL, filtro_us_p99=m.get("filtro_us_p99")))
    passa = all(x["ok"] for x in c)
    no = [x["id"] for x in c if not x["ok"]]
    return dict(fronte="stop", nome=m.get("nome"), passa=passa, criteri=c,
                obiettivo_D062=dict(presi=m.get("presi"), su=STOP_SU, raggiunto=(m.get("presi") or 0) >= STOP_OBIETTIVO_D062),
                verdetto=("PASSA D071 stop: riga IN PROVA in V1_2_CANDIDATI.md, palla ad asmile-bordo-misura, poi rigioco e firma"
                          if passa else "NON passa D071 stop: " + ", ".join(no)),
                quando=datetime.datetime.now().isoformat(timespec="seconds"))


# ==================================================================================================================== CORDOLO
# (fronte cordolo: giudica_cordolo() la scrive il fronte cordolo, qui sotto. Il fronte stop non tocca questa parte.)
# Scritto 22/12 mattina (fronte cordolo, asmile-bordo-snello), PRIMA di ogni esame della Fase 1-3. Fonte: SCALETTA.md Fase 0, D071,
# metro di visione_passi12_20261222/passo1_metro.py (congelato il 22/12 alle 04:09, celle sx/dx x fasce di 0,5 m fra 1,5 e 6 m,
# bordo = 5o percentile di |x|, preso = errore <= 30 cm, tratti staccati da > 3 s, bootstrap per TRATTO 2000 volte).
# Le misure le fa metro_d071.py (stesso metro); qui solo le soglie.
#   RIFERIMENTO: etichetta del cordolo dalla STEREO FINE (FoundationStereo small 576x960, come passo1_etichetta.py) SENZA la classe
#      cordolo e il confine strada|salito di Asmile in uso fra i candidati ('fine_senza_uso'), sui fotogrammi d'esame (parchetto 21/12
#      430-660 s, 16/12 17:00, 19/12 notte; uno ogni due in ordine di tempo per sessione, lista congelata in esame_d071.json).
#      Con un altro riferimento il giudizio NON vale (K0).
#   K0bis (aggiunto 22/12 ~12:40, PRIMA delle etichette d'esame e di ogni candidata): a occhio la ricetta sbaglia molto nei vicoli di
#      sera (21/12 16:55: 5 positivi su 6 sbagliati). Per ogni gruppo d'esame guardo a occhio 12 fotogrammi con cordolo nel
#      riferimento (a caso, seme 0): se piu' di 1 su 3 e' sbagliato il gruppo esce dal metro (esame_occhio.json, 'esclusi'); K0 si
#      conta sui tratti rimasti.
#      Aggiunta 22/12 ~13:45 (prima di ogni candidata): per non spendere ore di stereo su un gruppo che esce, il controllo si fa sui
#      PRIMI 40 fotogrammi del gruppo in ordine di tempo (tutti i positivi): > 1/3 sbagliati = fuori e il resto non si etichetta.
#      16/12 17:00: 5 positivi su 28 fotogrammi, 5 sbagliati -> fuori. Al loro posto entra il 16/12 10:29 (giorno, gruppo di
#      controllo della rete intera, mai in allenamento), uno ogni due fotogrammi, con lo stesso controllo a occhio.
#   K0 metro valido: riferimento 'fine_senza_uso' e almeno 50 tratti con cordolo (i 59 della notte erano col riferimento di bordo;
#      sotto 50 = metro insufficiente, nessun verdetto).
#   K1 recall per tratto (1,5-6 m) >= in uso + 0,10, con l'intervallo al 95% della differenza tutto sopra zero; se c'e' il secondo
#      seme, ENTRAMBI i semi hanno differenza > 0 e la differenza meno il rumore fra i due semi (|diff s0 - diff s1|) resta > 0.
#   K2 errore laterale p90 (celle prese, 1,5-6 m) NON peggiore: peggiore = intervallo al 95% della differenza (candidata - in uso)
#      tutto sopra zero E differenza > 3 cm.
#   K3 cordoli inventati (fotogrammi con una cella della rete dove l'etichetta dice sicuro-non-cordolo) <= in uso.
#   K4 classi protette (valuta_rete.py contro il maestro a 61 classi, ogni gruppo d'esame): persona, veicolo, muri; 'persona di
#      notte' = persona sul 19/12 notte. Peggiore = intervallo al 95% tutto sotto zero E calo > max(0,02, rumore fra i due semi sulla
#      stessa classe e gruppo). Nessuna peggiore.
#   K5 ms: modello int8 nhwc_rs sul Mac, 1 thread, p50 e p99 <= x1,05 di Asmile in uso (stima relativa; il Pi solo in ombra dopo la
#      firma di Daniele).
#   Informazione (non decide): vecchio IoU cordolo del parchetto contro maestro E stereo (valuta_rete), recall 6-12 m, recall col
#      riferimento di bordo 'senza_uso' (72x128).
CORD_RIF = "fine_senza_uso"
CORD_TRATTI_MIN = 50
CORD_GUADAGNO = 0.10
CORD_P90_TOLL_CM = 3.0
CORD_PROTETTE = ("persona", "veicolo", "muri")
CORD_GRUPPO_NOTTE = "session_20261219_180454"
CORD_CALO_MIN = 0.02
CORD_MS_MAX_REL = 1.05


def giudica_cordolo(m):
    """m = misure di UNA candidata sul fronte cordolo (le prepara metro_d071.py misure()):
      nome, rif (str), n_tratti (int),
      recall (candidata), recall_uso, diff_recall, diff_ic95 [lo, hi], diff_recall_seme2 (facoltativo: l'altro seme, stessa ricetta),
      p90_cm, p90_uso_cm, p90_diff_ic95 [lo, hi], inventati, inventati_uso,
      protette: {gruppo: {classe: dict(nuova, in_uso, ic95 [lo, hi])}}, protette_seme2 (facoltativo, stessa forma),
      ms_rel_p50, ms_rel_p99, info (dict facoltativo: si riporta e basta)."""
    c = []
    c.append(dict(id="K0", cosa=f"metro valido: riferimento {CORD_RIF}, >= {CORD_TRATTI_MIN} tratti",
                  ok=m.get("rif") == CORD_RIF and (m.get("n_tratti") or 0) >= CORD_TRATTI_MIN,
                  valore=dict(rif=m.get("rif"), n_tratti=m.get("n_tratti"))))
    d, ic, d2 = m.get("diff_recall"), m.get("diff_ic95"), m.get("diff_recall_seme2")
    ok1 = d is not None and ic is not None and d >= CORD_GUADAGNO - 1e-9 and ic[0] > 0
    rumore = None
    if d2 is not None and d is not None:
        rumore = abs(d - d2)
        ok1 = ok1 and d2 > 0 and d - rumore > 0
    c.append(dict(id="K1", cosa=f"recall per tratto >= in uso + {CORD_GUADAGNO}, IC95 sopra zero, sopra il rumore dei semi",
                  ok=bool(ok1), valore=dict(recall=m.get("recall"), recall_uso=m.get("recall_uso"), diff=d, ic95=ic,
                                            diff_seme2=d2, rumore_semi=rumore)))
    p, pu, pic = m.get("p90_cm"), m.get("p90_uso_cm"), m.get("p90_diff_ic95")
    peggio2 = p is None or pu is None or pic is None or (pic[0] > 0 and (p - pu) > CORD_P90_TOLL_CM)
    c.append(dict(id="K2", cosa=f"errore laterale p90 non peggiore (IC95 sopra zero e > {CORD_P90_TOLL_CM} cm = peggiore)",
                  ok=not peggio2, valore=dict(p90_cm=p, p90_uso_cm=pu, ic95=pic)))
    iv, ivu = m.get("inventati"), m.get("inventati_uso")
    c.append(dict(id="K3", cosa="cordoli inventati <= in uso", ok=iv is not None and ivu is not None and iv <= ivu,
                  valore=(iv, ivu)))
    peggiori = []; P = m.get("protette") or {}; P2 = m.get("protette_seme2") or {}
    for g, cl in P.items():
        for n in CORD_PROTETTE:
            x = cl.get(n)
            if not x or x.get("nuova") is None or x.get("in_uso") is None:
                continue
            calo = x["nuova"] - x["in_uso"]; soglia = CORD_CALO_MIN
            y = (P2.get(g) or {}).get(n)
            if y and y.get("nuova") is not None:
                soglia = max(soglia, abs(x["nuova"] - y["nuova"]))
            if x.get("ic95") and x["ic95"][1] < 0 and calo < -soglia:
                peggiori.append(dict(gruppo=g, classe=("persona di notte" if n == "persona" and g == CORD_GRUPPO_NOTTE else n),
                                     in_uso=x["in_uso"], nuova=x["nuova"], ic95=x["ic95"], soglia=round(soglia, 3)))
    c.append(dict(id="K4", cosa="persona, veicolo, muri, persona di notte non peggiori oltre il rumore", ok=bool(P) and not peggiori,
                  valore=peggiori))
    p50, p99 = m.get("ms_rel_p50"), m.get("ms_rel_p99")
    c.append(dict(id="K5", cosa=f"ms Mac int8 1 thread p50 e p99 <= x{CORD_MS_MAX_REL} di Asmile in uso",
                  ok=p50 is not None and p99 is not None and p50 <= CORD_MS_MAX_REL and p99 <= CORD_MS_MAX_REL, valore=(p50, p99)))
    passa = all(x["ok"] for x in c)
    no = [x["id"] for x in c if not x["ok"]]
    return dict(fronte="cordolo", nome=m.get("nome"), passa=passa, criteri=c, info=m.get("info"),
                verdetto=("PASSA D071 cordolo: riga IN PROVA in V1_2_CANDIDATI.md, palla ad asmile-bordo-misura, poi rigioco e firma"
                          if passa else "NON passa D071 cordolo: " + ", ".join(no)),
                quando=datetime.datetime.now().isoformat(timespec="seconds"))
