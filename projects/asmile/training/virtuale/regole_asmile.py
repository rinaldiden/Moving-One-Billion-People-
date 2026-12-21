#!/usr/bin/env python3
"""regole_asmile.py (Asmile v1.2.3 UNITO, 14/12; era regole_asmile_v1_2_3.py) — CANDIDATO v1.2.3 (14/12) del LIVELLO REGOLE: COPIA di training/virtuale/regole_asmile.py (v1.2.2, file
attivo NON toccato) con le regole di Daniele dal giro comandato 11/12 (training/virtuale/regole_da_daniele_giro_1112.md):
  R1 sterzo: muri da entrambi i lati -> centro fra i due; niente margine -> niente sterzo e rallenta; nessuna correzione porta la bici
     sotto il margine dal muro dell'altro lato; niente correzioni alternate sx/dx (isteresi 1,5 s, in dopo()); B1/B4 solo entro
     1,5 x spazio di frenata.
  R2 freno: frenata TENUTA (dopo(): almeno 1,5 s, rilascio 0,5 s dopo che la causa e' sparita), emergenza E3 se con la decel misurata
     lo spazio d'arresto supera la distanza libera (2 passi oltre la frenata dolce piena, o decel sotto quella che serve per 0,6 s);
     O2: paletto/transenna/palo dentro la sagoma della bici entro lo spazio di frenata = frena anche sul bordo, se lo sterzo non fa in
     tempo a spostare la bici; muro di lato parallelo (sul bordo, non al centro) = non tiene il freno. B3 "si sta curvando" con muro
     entro lo spazio di frenata: provato "frena", rompe le correzioni 5/6/7/10 del 05/12 -> resta come la v1.2.2 (da decidere con
     Daniele); la sua frenata "fino a fermi" ora e' tenuta.
  R4 macchine: V3 veicolo che viene contro = frena fino a fermi (+ a destra se c'e' margine), emergenza se non basta; PV persona +
     veicolo nel corridoio = emergenza; IC incrocio cieco fra i muri = rallenta (IN PROVA).
ASMILE_REGOLE=v12e (o precedenti) rifa' esattamente la v1.2.2 anche da questa copia (controllo).
---- testo della v1.2.2 ----
regole_asmile.py — LIVELLO REGOLE DETERMINISTICO di Asmile (PROPOSTA, copia in training/: pi/ NON toccato).
Daniele 05/12 (22 correzioni sul video 03/12 11:42): "regole deterministiche che dicono al modello cosa fare, in nanosecondi di
lettura e azionamento". La rete VEDE (segmentazione, distanza stereo, corridoio); queste regole DECIDONO.

Due funzioni PURE (niente rete, niente I/O, niente stato: stessi ingressi -> stessa uscita), solo confronti e qualche moltiplicazione:
  filtra(o, st)  -> (conta: bool, id_regola)      un oggetto tracciato e' da considerare? (filtri F*, in ordine)
  decidi(st)     -> dict(azione, decel, sterzo_lato, sterzo_m, regola, motivo)
Azioni (gravita' crescente): niente < allerta < sterzo_correzione < rallenta < frena_dolce < stop_linea < emergenza.
Vince l'azione piu' grave; a parita' la regola che viene prima in TABELLA. La correzione di sterzo si somma a rallenta/frena_dolce.

STATO st (dict):
  v (m/s ruota), k (1/m curvatura dell'encoder), dk (1/m per m, dove va la curvatura), dsterzo_dps (variazione dell'encoder),
  oggetti: lista di dict (uno per traccia, da tracce_asmile.py):
     id, classe, cat (vulnerabile|veicolo|statico|struttura|vetro), d (m dalla punta del muso), xr0/xr1 (m, bordi rispetto al centro
     del corridoio a quella distanza, + destra), h_top (m sopra il piano strada), alto_fis (m), largo_fis (m), tocca_fondo (bool),
     occlusione_ok (bool: la strada vista SOTTO l'oggetto non e' piu' lontana di quanto dice la stereo), frac_muro (0..1),
     eta_s (da quanto e' seguita), n (misure coerenti), d_primo (distanza alla prima misura), vp (m/s velocita' propria lungo il
     percorso, + = va nel nostro verso), vx (m/s laterale, + destra), da_lato (bool: la traccia e' nata fuori dal corridoio),
     salti (misure scartate perche' la distanza saltava)
  linea_stop: None | dict(d, viste (su ultime 3), ignora (bool: gia' fermi 2 s davanti a questa linea))
  varco: None | dict(larghezza (m), d (m), conferme (n))
  ferma: bool (ferma_asmile.BiciFerma: bici ferma = nessun azionamento, regola Z0, correzione 26)
  margini: (sx, dx) m fra il bordo del corridoio e il muro/oggetto piu' vicino di lato a 1,5-4 m (None = niente)
Fonti dei numeri: training/freno/regole_da_daniele.json (stop, veicolo, persona, varchi, curve), margini_guide_daniele.json,
config/soglie_attuazione_001.json (profili frenata/emergenza, firmati 30/11), agents/rapporti/correzioni_daniele_114254/README.md.
"""
import math, os

# ------------------------------------------------------------------------------------------------ numeri (ognuno con la fonte)
P = dict(
    HW=0.65,                  # mezzo corridoio 1,30 m (C1, regola di Daniele)
    MEZZO_BICI=0.55,          # sagoma 1,10 m
    H_TERRA=0.30,             # F1: oggetto con la cima <= 0,30 m dal piano strada = A TERRA (tombini, porfido, sassi, vetri, macchie)
                              #     (#3, #7, #9, #13; cella di 8 px a 5 m = 0,07 m; rumore stereo sul piano ~0,1 m a 5 m)
    GRANDI=("animale", "fioriera", "palo", "paletto", "cono", "bidone", "barriera", "cancello", "panchina", "lampione"),   # #9 classi grandi note
    LARGO_MIN=dict(vulnerabile=0.12, veicolo=0.30),   # F3: largo fisico minimo plausibile (m) = pixel * Z / f
    ALTO_MIN_PERSONA=0.8,     # F8 (#16): una persona intera ha la cima >= 0,8 m dal piano strada (se non e' tagliata dal fondo)
    ANIMALE_LARGO_MAX=1.6,    # F7 (#20): un animale non e' piu' largo di 1,6 m (un muretto si')
    FRAC_MURO_ANIMALE=0.30,   # F7: animale attaccato a un muro per >= 30% del contorno e fermo = muretto
    MATURO_N=5, MATURO_S=1.0,   # F3/F4 non toccano una traccia matura (>= 5 misure coerenti, seguita >= 1 s)
    D_VICINO=1.5,             # F5 (#16, #17, #21): sotto 1,5 m un oggetto vero ci arriva da una traccia piu' lontana o da un lato
    D_GUAINA=1.0,             # F6 (R10): < 1 m davanti, sospeso (non tocca il fondo), in moto = guaina/manubrio
    N_CONF=2, ETA_CONF_S=0.3,     # F10: almeno 2 misure coerenti in 0,3 s per agire (a bordo 15 fps: 5 fotogrammi)
    N_EMERG=3, ETA_EMERG_S=0.4,   # E1: per l'emergenza almeno 3 misure coerenti in 0,4 s (S1: distanza coerente e confermata)
    P_PERSONA=0.45,           # #21: una persona che entra nel corridoio di almeno 0,45 m conta come "nel corridoio" (frenata dolce)
    P_BORDO=0.45,             # B*: un oggetto che entra nel corridoio meno di 0,45 m da un lato e' "sul bordo" (#2, #10, #11, #13)
    STERZO_MARGINE=0.10,      # correzione = quanto entra + 0,10 m (Daniele dagli oggetti tiene ~0,6-0,7 m dal bordo bici: margini_guide)
    V_STERZO_MIN=1.0,         # 14/12 sterzo al contrario (§5.2): sotto 1,0 m/s (3,6 km/h) nessuna richiesta di sterzo (manovre a mano, persona davanti alla bici); il freno resta
    S8_K_MAX=0.15,            # 14/12 sterzo al contrario (§5.3): S8 giudica il margine solo con curva leggera (|k| <= 0,15 1/m): su un corridoio curvo il muro esterno risulta vicino dalla parte sbagliata
    STERZO_MAX=0.50,          # correzione leggera: mai piu' di 0,5 m di spostamento laterale
    SCANSO_MAX=1.0, SCANSO_D_MIN=4.0,   # B4: passare di lato a un fermo spostandosi fino a 1 m, solo se e' ad almeno 4 m
    # frenata (profili firmati 30/11 in soglie_attuazione_001.json + numeri di Daniele 05/12)
    T_LAT=1.2,                # latenza percezione + comando -> decel (profilo 'frenata')
    T_LAT_IN_FRENATA=0.3,     # se si sta GIA' frenando (decel misurata dalla ruota >= 0,3 m/s2) resta solo l'aumento della pinza
    A_INIZIO=0.68,            # Daniele: comincia a frenare quando la decel necessaria arriva a 0,68 m/s2 (stop, n 17)
    A_PICCO=1.6,              # Daniele: picco p90 1,6 m/s2; oltre la frenata dolce non basta -> emergenza (S5)
    A_EMERG=2.5,              # emergenza: morde di piu' (S5); servo comunque <= 50 gradi (S6, lo limita lo speed_limiter)
    C_FERMI=1.0,              # cuscinetto davanti a un ostacolo fermo (profilo frenata)
    D_MOBILI=3.0,             # persone/veicoli: fermi ad almeno 3 m (Daniele 04/12 "teniamo min 3 metri")
    D_RES_STOP=0.05,          # STOP (Daniele 06/12): "mi fermo pochi cm prima della linea con le RUOTE" (piu' visuale sull'incrocio). Ruote
                              # anteriori ~0,05 m dietro la punta del muso (camera sopra l'asse anteriore [presunto], muso 0,30 m davanti alla
                              # camera): fermi con la punta del muso a 0,05 m dalla linea = ruote ~0,10 m prima (NON VERIFICATO col metro).
                              # Il "1-2 m oltre" dei dati era la stima della linea (SAM 3, anche lontano e col cartello): con la linea vista da
                              # Asmile e l'odometro il residuo e' -0,2 m in mediana (n 4, da -1,7 a +0,8: training/virtuale/geometria_stop.json)
    T_LAT_STOP=0.6,           # STOP: la linea si vede presto, il comando parte subito; resta la latenza dell'attuatore (~0,6 s)
    V_ALLONTANA=0.3,          # R3: va come noi o si allontana se v - vp <= 0,3 m/s
    GAP_MIN_M=2.0, GAP_MIN_S=1.0,  # R3 rete: anche se va come noi, sotto max(2 m, 1 s) si frena
    TTC_PERSONA=1.5, TTC_VEICOLO=1.3,   # Daniele (regole_da_daniele): inizio frenata per TTC
    CUTIN_VX=0.4, CUTIN_T=2.0, CUTIN_ETA=0.6, CUTIN_VX_PERSONA=0.6,   # C6/#18: taglia la traiettoria solo con vx >= 0,4 m/s verso il corridoio, entro 2 s
    VP_ETA_S=1.0, VP_N=5,     # R3: la velocita' propria di una traccia vale solo se seguita >= 1 s con >= 5 misure (prima = ferma)
    VP_ETA_VEICOLO_S=2.0,     # #15, #17: un veicolo e' FERMO finche' il suo moto non e' confermato per 2 s (la stereo oltre 8 m "accorcia"
                              # la distanza mentre ci si avvicina: un'auto parcheggiata sembrava venirci contro a 4 m/s)
    MURO_ETA_S=1.0,           # S2: un muro davanti conta solo se resta nel corridoio >= 1 s e dentro lo spazio di frenata dolce
    K_GIRA=0.05, DSTERZO_GIRA=5.0,   # #5, #6, #14: "si sta curvando" = curvatura dell'encoder >= 0,05 1/m (raggio <= 20 m) o encoder che ruota >= 5 gradi/s
    LONTANO_X_SF=1.5,         # #4, #8: oggetto fermo oltre 1,5 x lo spazio di frenata = al massimo ALLERTA
    VARCO_STOP=1.10, VARCO_STRETTO=1.30,      # C3
    V_VARCO=[[1.10, 2.57], [1.30, 2.84], [1.60, 3.87], [2.0, 3.5], [3.0, 4.03]],   # Daniele: velocita' nel varco (m/s) per larghezza
                              # (regole_da_daniele 'stretto': p50 sotto 1,30 m, p75 sopra: piu' veloci di 3 Daniele su 4 = troppo)
    D_F3=3.0, D_F4=4.0, D_F8=5.0,   # F3/F4/F8 solo vicino (dove stanno i falsi vicini della stereo): lontano il piano strada (pitch) non e' abbastanza preciso (giri della sera: persone vere a 9-10 m tolte;
                              # F3 lontano toglieva pezzi di auto vere confermate dal maestro)
    P5_GAP=0.30,              # P5: persona/bici a lato a meno di 0,30 m dal corridoio (0,40 m dal bordo bici) che si avvicina (sera 09:20: 0,16 m
                              # Daniele frena; #18: 0,44 m Daniele dice 'fuori dal corridoio')
    VARCO_CONF=2,             # varco confermato: visto in 2 degli ultimi 3 fotogrammi (06/12: 3 di fila perdeva i varchi che sfarfallano, sera 07:13)
    V_CONTRO=2.0,             # P6: chi viene CONTRO a lato piu' veloce di 2,0 m/s (vp - 2 sigma, 7 km/h: corre o pedala) non e' un pedone che cammina (1-1,5 m/s)
    GAP_CONTRO=1.0, TTC_CONTRO=2.5,     # P6: entro 1 m dal corridoio e tempo all'incrocio d / (v - vp) <= 2,5 s (sera 171330 09:20: 1,3 s)
    PASSO_LIBERO=0.10,        # B4 (06/12, #15): si passa di lato se fra l'ostacolo e il prossimo c'e' posto per la SAGOMA (1,10 m) + 0,10 m per
                              # lato = varco >= 1,30 m (regola di Daniele: "rallentiamo solo se il corridoio e' veramente stretto e non ci passiamo")
    A_RALLENTA=0.5,           # rallenta: decel media di Daniele (0,41-0,5 m/s2)
    B3_FINESTRA_S=1.2,        # D020 (14/12): B3 giudicata NEL TEMPO: finestra di storia del muro in curva
    B3_N_MIN=3,               # D020: almeno 3 fotogrammi di fila col muro dentro il corridoio CURVO
    B3_DURATA_MIN_S=0.6,      # D020: ... per almeno 0,6 s
    B3_CHIUSURA_FRAZ=0.35,    # D020: il muro si avvicina davvero: distanza che cala di almeno 35% di v x dt (e >= B3_CHIUSURA_ABS m/s)
    B3_CHIUSURA_ABS=0.15,
    K_CURVA=0.12,             # curva vera: |k| >= 0,12 1/m (raggio <= 8 m; soglia del corridoio nuovo, corridoio_curva.py)
    A_LAT=1.31,               # curva: v_max = sqrt(A_LAT / |k|) (Daniele p90, n 3199)
    V_MAX=15 / 3.6,           # S7: sopra 15 km/h si riporta a 15
    S7_TOLL=0.5 / 3.6,        # 08/12 (Daniele E, 171444 00:51.3 f770: "anche RALLENTA S7 qui e' un disaccordo", Daniele a 15,0 km/h): S7 scatta
                              # sopra 15,5 km/h (0,5 km/h = rumore della ruota a 5 Hz), non a 15,0
    MARGINE_BASE=0.30, MARGINE_PER_MS=0.05,   # S8: margine laterale minimo = 0,30 + 0,05 * v (m)
    # ---- 06/12 sera (Daniele, regole nuove generali) -------------------------------------------------------------------------
    # C6 SUPER IMPORTANTE: persona/bici/veicolo A LATO (o che sta entrando) col bordo verso il corridoio che si muove DA SOLO verso di
    # noi (velocita' laterale PROPRIA del bordo, tolta la nostra imbardata col braccio di 1,15 m: tracce_asmile.py), misurata >= 0,6 s
    C6_ETA=0.6,               # traccia seguita almeno 0,6 s (come P4)
    C6_VX=0.20,               # il bordo verso il corridoio va verso di noi a >= 0,20 m/s anche togliendo 2 sigma (un pedone che
                              # attraversa 1-1,5 m/s, un camion che svolta 0,5-1 m/s; un'auto parcheggiata ~0 +- 0,1)
    C6_FASCIA=1.35,           # si tengono d'occhio fino a 1,35 m dal bordo del corridoio (tutta la fascia guardata ai lati)
    C6_T_MARGINE=0.5,         # "entra prima che passiamo": tempo d'ingresso <= nostro tempo d'arrivo + 0,5 s
    C6_N=2,                   # si agisce solo se il moto verso di noi e' misurato in >= 2 fotogrammi nell'ultimo secondo (uno solo = rumore)
    C6_RICORDA_S=1.0,         # una traccia vista entrare resta "che entra" per 1 s se e' ancora dentro o a <= 0,3 m (la misura del bordo
                              # sfarfalla: 151327 07:54-07:56 rallenta / allerta a fotogrammi alterni)
    C6_T_RALLENTA=6.0,
    C6_D_MIN_VEICOLO=5.0,     # sotto 5 m il bordo di un'auto a lato non e' affidabile (esce dall'immagine): 173452 02:33-02:48 auto
                              # parcheggiate "entravano" a 0,4-1,6 m/s, tutte a 1,6-4,7 m -> li' solo tenuto d'occhio (frena P4/E1 se si muove davvero)
    # C6 per una PERSONA che entra: le regole delle persone (frena_dolce come P1, rallenta solo entro 1,5 x spazio di frenata);
    # per un VEICOLO: frena_dolce come P2, rallenta se ci arriviamo entro 6 s        # entrato/entra prima di noi e ci arriviamo entro 6 s -> rallenta (151327 07:54: camion a 12 m a 8 km/h)
    # PERSONE DAVANTI (06/12): si passa di lato se c'e' margine sicuro; in STRADA mai a destra della persona; su MARCIAPIEDE (pista
    # ciclabile: la segmentazione non ha la classe, vale come strada) da entrambi i lati se dall'altra parte non arriva nessuno
    SORPASSO_LIBERO=0.50,     # margine dal bordo del corridoio = 0,60 m dal bordo bici (Daniele dagli 'altri' tiene 0,61-0,72 m in
                              # mediana a 4-14 km/h: margini_guide_daniele.json)
    SORPASSO_MAX=1.5,         # spostamento laterale massimo per un sorpasso (B4 per i fermi resta 1 m)
    SORPASSO_D_MIN=3.5,       # si sorpassa solo se la persona e' ancora oltre 3,5 m (poi si e' gia' di lato o si frena)
    CONTRO_D_EXTRA=8.0,       # "nessuno dall'altra parte": niente persona/veicolo che viene contro entro d + 8 m sul lato del sorpasso
    D_RES_PERSONA=2.5,        # frenata per una persona: fermi a 2,5 m (Daniele D_residua persona 2,52, regole_da_daniele)
    A_PERSONA=1.6,            # persona ferma o che va piano nel nostro verso, lontana: solo ALLERTA finche' la decel per fermarsi a 2,5 m
                              # non arriva alla frenata piena di Daniele (1,6) o il TTC a 1,5 s (Daniele inizia a ~7 m, regole_da_daniele)
    # ---- 08/12 (Daniele, 7 correzioni sul video v1.1 di session_20261207_165941; registro training/virtuale/registro_correzioni_video.md)
    STRADA_TOLL=0.15,         # #5 (02:31.1 f2266): lo sterzo correttivo sposta il corridoio SOLO dove la segmentazione vede STRADA (strada, segni
                              # a terra) per tutta la larghezza spostata, con 0,15 m di tolleranza; mai verso muretto/ostacolo
    D_CONO=5.0, C6_FASCIA_CONO=6.0, D_SOLO_CORRIDOIO=10.0,   # #2 (01:18.4 f1176): sotto 5 m C6 guarda tutto il cono dell'immagine; 5-10 m la
                              # fascia di 1,35 m; oltre 10 m solo chi e' gia' nel corridoio (studia_ingressi.py)
    ATTRAVERSA_VX=0.40,       # #6 (02:43.3 f2450): persona/bici DENTRO il corridoio che lo attraversa (velocita' laterale propria verso l'altro lato
                              # >= 0,40 m/s tolti 2 sigma, seguita >= 0,6 s): conta come al centro (frena per fermarsi a 2,5 m), niente sorpasso
    C7_ETA=0.4, C7_V_PX=15.0,   # C (171444 00:35.6): zona cieca della stereo (prime ~14 colonne di celle a sinistra): persona/bici grande (>= 2000 px
                              # a 288x512) che arriva in basso (riga >= 230) = VICINA (senza distanza: due camere sempre); il suo bordo interno
                              # va verso il centro >= 15 px/s (512 px di larghezza) da >= 0,4 s -> rallenta; bordo oltre il bordo del corridoio a
                              # 2,5 m E entra -> frena_dolce (0,68); altrimenti allerta (ferma accanto a noi: 165941 01:50.2, 02:47.6)
    X1_D_MAX=15.0, X1_LAT=2.5,   # #6: STRISCE PEDONALI a <= 15 m con una persona/bici sopra (fra 2 m prima e 1,5 m oltre le strisce: chi ci sta sopra copre
                              # il bordo vicino e la stima sul piano e' lunga; strisce non viste: memoria 3 s con l'odometro; entro 2,5 m
                              # dal corridoio) che non se ne sta andando: precedenza (fermi 0,5 m prima delle strisce; rallenta se ci arriviamo
                              # entro 6 s, come C6 per i veicoli)
    V3_D_MAX=30.0, V3_VP=-1.5, V3_N=5, V3_ETA=1.0, VIA_STRETTA=5.0, V3_V=2.84,   # #7 (02:38.3 f2374): veicolo che viene CONTRO (moto proprio
                              # verso di noi oltre 1,5 m/s, traccia di 5 misure in 1 s, in 2 fotogrammi di fila) davanti fino a 30 m (oltre 15 m:
                              # veicoli_lontani, nel corridoio + 0,3 m; vicino: nel corridoio e moto confermato a 2 sigma), in una via
                              # piu' stretta di 5 m (strada vista a 3-8 m): rallenta a 10,2 km/h (velocita' di Daniele in un passaggio da
                              # 1,30 m) e accosta a DESTRA lasciando dal bordo il margine S8
    D_LINEA_LONTANO=3.5,      # 06/12 (#25): una linea di stop vale (anche in memoria) solo se e' stata CONFERMATA almeno una volta a
                              # >= 3,5 m (una linea vera si vede da lontano; 151327 07:55 'riga' nata a 2,8 m sotto un camion = non c'e')
    # 09/12 (Daniele, v1.1e "insegna alla regola la linea di stop a terra", 165941 01:14.4 f1116 / 171444 00:56.3 f845): la classe
    # 'linea di stop a terra' della segmentazione vale come STOP (L1, senza chiedere l'incrocio) solo se sul PIANO STRADA e' una riga
    # TRASVERSALE alla nostra direzione (nel riferimento del corridoio: larga di lato >= LS_LARGO e >= LS_RAPP x la profondita', profonda
    # <= LS_PROF (riga + scritta STOP), bordo lontano inclinato <= LS_ANGOLO dalla perpendicolare; distanza = quella del bordo lontano), DENTRO il corridoio (allungato di LS_DESTRA verso destra: la nostra corsia) per >= LS_DENTRO, a MUSO+0,5..LS_D_MAX m con distanza STEREO d'accordo col
    # piano; poi le conferme di sempre (ferma nel mondo in 3 dei 5 ultimi fotogrammi = ~0,6-1 s a 5 Hz, vista una volta a >= 3,5 m),
    # frenata progressiva L1 (decel necessaria per fermare il muso a 0,05 m dalla linea, da 0,68 a 1,6 m/s2, latenza 0,6 s).
    LS_LARGO=0.8, LS_PROF=3.5, LS_RAPP=0.6, LS_ANGOLO=35.0, LS_DENTRO=0.3, LS_DESTRA=0.5, LS_D_MAX=15.0, LS_PX_MIN=25,
    # 09/12 (Daniele: tronchi 171444 00:22.6 f339 e muretto di notte 165941 02:29.7 f2246 letti come VEICOLO): un 'veicolo' vicino
    # (< VF_D m) vale come veicolo solo se la stereo ne conferma la FORMA: largo >= VF_LARGO m o con la cima >= VF_ALTO m dal piano
    # strada, o tagliato dal bordo della stereo/immagine (se ne vede solo un pezzo), o col moto proprio confermato (>= 2 s, |vp| - 2 sigma
    # >= 0,5 m/s, oppure di lato verso il corridoio come C6: >= 0,6 s, 0,20 m/s tolti 2 sigma). Altrimenti NON sparisce: diventa un ostacolo fermo con le regole del MURO ('struttura': E1/O1 se resta davanti
    # >= 1 s e non in curva), classe 'ostacolo (non auto: forma)'.
    VF_D=8.0, VF_LARGO=0.8, VF_ALTO=1.2,
    # 10/12 (v1.2 corretta, 173452 05:01.7 'veicolo': auto coi fari di notte nella via stretta). Il voto della macchia mobile (correzione 3
    # v1.1c: vulnerabili >= 30% -> tutto persona/bici, per prudenza) chiama 'bici 12,5 m' un'auto i cui fari la rete dipinge passeggino/moto;
    # come persona/bici resta "tenuta d'occhio" (P1 frena solo a 1,6 m/s2) e il veicolo non fa scattare niente. MACCHIA MISTA: votata
    # persona/bici ma con celle 'veicolo' >= MISTO_Q, larga da auto (largo_tot >= MISTO_LARGO m) e ad almeno MISTO_D m, al CENTRO del
    # corridoio -> resta persona/bici (classe, sorpasso vietato) e vale ANCHE la frenata del veicolo (P2: fermi a 3 m, dalla decel 0,68 o
    # TTC 1,3 s). Prudenza nei due versi (30% come il voto della correzione 3; 173452 05:01.2: 41% veicolo, larga 1,73 m). Sotto 5 m le macchie miste sono pezzetti (0,05-0,6 m) che restano alle regole di sempre.
    MISTO_Q=0.30, MISTO_LARGO=1.0, MISTO_D=5.0,
    # 10/12 (v1.2 corretta, X1 ristretta: 9 frenate in piu' nuove sui 5 giri, guardate una per una sui fotogrammi, 8 false e 1 dubbia):
    # X1 vale solo per PERSONA/BICI (non 'animale': 114254 07:17.7 fioriera); una traccia MATURA (>= VP_N misure in >= VP_ETA_S s) vale
    # solo se ATTRAVERSA davvero (velocita' laterale propria >= X1_VX tolti 2 sigma, o entra nel corridoio come C6): chi sta fermo accanto
    # a noi (114254 06:58.3, 11 s ferma) o cammina lungo la via (171330 09:46.0, 151327 06:34.0, 07:12.2) lo guardano P1/P3/P5/C6; e le
    # strisce devono essere CONFERMATE: viste in >= X1_VISTE fotogrammi negli ultimi 3 s (la stessa conferma "2 fotogrammi" di F10 e del
    # varco; non dipende dalla distanza). 10/12 sera, VETO di asmile-regressione: la soglia fissa di 200 px (prima versione) rendeva X1
    # cieca oltre 8-10 m (i pixel calano con la distanza) ed era tarata sugli stessi giri: tolta. Area metrica e "bande" misurate e
    # scartate: non separano vere e false (strisce vere vicine viste in parte 0,14-0,5 m2, riflessi lontani 2-6 m2)
    X1_VX=0.20, X1_VISTE=2,
    # 10/12 mattina (v12d, risposte di Daniele ai casi 105 e 106 del 10/12, decisioni_daniele.jsonl): «a 12 m non si frena (in base alla
    # velocita') - e il corridoio deve seguire bene la dinamica della bici; ci sono le regole per frenare / stare allerta in base alla
    # distanza dei segmenti nel corridoio o appena di lato che sono in movimento verso il corridoio» (106, persona a 12 m che va verso
    # sinistra, 11 km/h) e «NO ... deve stare allerta, c'erano persone e il passaggio era stretto, quindi rallentare dolce se serve»
    # (105, riflessi di notte presi per strisce). X1 non ha piu' una soglia sua: le strisce danno la PRECEDENZA, ma chi frena/allerta
    # lo decidono distanza e tempo come per le persone:
    #  - conta solo chi e' NEL corridoio, o appena di lato (fascia di C6 per distanza: < 5 m il cono, 5-10 m 1,35 m, oltre 10 m nessuna)
    #    e si MUOVE verso il corridoio (bordo verso di noi >= C6_VX tolti 2 sigma) ed entra prima che arriviamo (+0,5 s);
    #    tutti gli altri sulle strisce entro X1_LAT: solo ALLERTA (tenuti d'occhio);
    #  - chi e' nel corridoio e lo sta lasciando (velocita' di lato >= X1_VX tolti 2 sigma) ed e' fuori di X1_ESCE m oltre il bordo
    #    prima che arriviamo noi (+0,5 s): solo ALLERTA (106: esce a sinistra prima che arriviamo);
    #  - nel corridoio con la traccia GIOVANE (< 5 misure / < 1 s: il moto non e' ancora misurato; 105 e 106 erano tracce di 0,4-0,6 s):
    #    come P1 per una persona nel corridoio, frena_dolce solo quando la decel per fermarsi 0,5 m prima delle strisce arriva a 1,6 o il
    #    TTC a 1,5 s; entro 10 m (D_SOLO_CORRIDOIO) e strisce entro 6 s "rallenta dolce" (105: «rallentare dolce se serve»; #6 165941
    #    02:43.3 persone che attraversano a 5-6 m viste a pezzi); oltre 10 m solo allerta (106: «a 12 m non si frena»);
    #  - nel corridoio col moto di lato MISURATO (>= 0,6 s, >= X1_VX tolti 2 sigma: attraversa) che resta sulla nostra strada, o di lato
    #    che entra (sopra): PRECEDENZA come nella v1.2 del 10/12 notte (tieni il buono, #6 165941 02:43.3): frena_dolce quando la decel
    #    per fermarsi 0,5 m prima delle strisce arriva a 0,68, rallenta se ci arriviamo entro 6 s, se no allerta
    X1_ESCE=0.30,
    # 10/12 (v12e, Daniele: «deve riconoscere lo stop a terra! c'e' scritto e linea perpendicolare», caso 101 171330 07:57.9): la
    # SCRITTA "STOP" a terra la segmentazione la dipinge 'linea di stop a terra' a LETTERE SEPARATE (ognuna stretta di lato 0,2-0,8 m e
    # lunga 0,3-1,6 m lungo la via): linea_stop_terra le guardava una per una e le scartava tutte per la forma ("forma"), e la riga di
    # arresto vera (dipinta 'freccia a terra' / segnaletica) oltre 8 m e' troppo sottile per riga_trasversale (>= 200 px) -> L1 partiva
    # 1,5 s DOPO Daniele (a 5,6 m). SCRITTA: le macchie della classe alla stessa distanza (+-SC_DZ dalla mediana) prese INSIEME, larghe
    # di lato >= SC_LARGO, profonde <= SC_PROF (le strisce pedonali sono bande lunghe 2,5-4 m), dentro il corridoio come la linea,
    # distanza stereo d'accordo col piano. La RIGA di arresto si cerca OLTRE la scritta (da +SC_RIGA_MIN a +SC_RIGA_MAX m dal suo bordo
    # lontano): righe del piano con segni a terra (linee/freccia/stop) davanti alla scritta (da SC_RIGA_SX m a sinistra a 0,5 m a destra
    # di lei, nel riferimento della camera: oltre la linea il corridoio puo' girare) per >= SC_RIGA_LARGO m. Distanza della linea = la
    # riga. La scritta SENZA riga non vale (155957 28:47: pezzi rossi sotto un furgone nel vicolo). Poi le conferme di sempre (ferma
    # nel mondo 3 su 5, vista una volta a >= 3,5 m, niente strisce pedonali).
    SC_DZ=2.0, SC_LARGO=1.0, SC_PROF=2.5, SC_PX_MIN=60, SC_RIGA_MIN=0.5, SC_RIGA_MAX=6.0, SC_RIGA_LARGO=0.8, SC_RIGA_SX=2.5,
    # ---- 14/12 v1.2.3 (Daniele, 37 risposte sui video del giro comandato 11/12) --------------------------------------------------
    B_ENTRO_SF=1.5,           # R1 (B4 su muri a 8-14 m, 9020 9023 9024 9032 9044): B1/B4 spostano solo entro 1,5 x spazio di frenata
    STERZO_ISTERESI_S=1.5,    # R1 (S8 che salta sx/dx, 9000 9019 9022): niente correzione dal lato opposto entro 1,5 s dall'ultima
    TIENI_MIN_S=1.5,          # R2 (9006 9017 9021 9024 9044): la frenata dolce resta almeno 1,5 s (a bordo il 98% delle richieste durava
    TIENI_RILASCIO_S=0.5,     #    un ciclo e il freno non arrivava mai a 35 gradi, dove la pinza morde) e si molla 0,5 s dopo che la causa
                              #    (lo stesso oggetto nel corridoio entro lo spazio di frenata, o il varco) non c'e' piu'
    ESC_T_MIN_S=1.1,          # R2 emergenza E3: giudicata dopo 1,1 s di freno tenuto (rampa del limiter 50 gradi/s fino a 25 e 16,7/s fino a
                              #    35: prima la pinza non morde e la decel misurata non dice niente)
    ESC_MARGINE=0.5,          #    fermi ad almeno 0,5 m dall'ostacolo
    PALETTI=("paletto", "palo", "cono", "barriera", "bidone", "cancello", "lampione", "fioriera", "panchina", "ringhiera", "griglia",
             "catena", "cartello stradale", "ostacolo"),     # R2/R5 O2: ostacoli stretti fissi (9017, 9021, 9024: paletti; 9044: transenna)
    V3_VP_FERMA=-1.0,
    # 14/12 sera, risposte di Daniele alle emergenze nuove (9600-9604):
    SG_T=1.0, SG_A_MIN=0.3,          # 9601/9602 SEGUI chi precede: distanza da tenere = distanza minima (2,5 m persona, 3 m veicolo) + 1,0 s x v;
                                     # se per arrivarci alla sua velocita' serve >= 0,3 m/s2: rallenta (sotto 0,68) o frena dolce
    PV_D_VEICOLO_1412=6.0,           # 9604: PV solo se il veicolo e' entro 6 m (persona 2,1 m + veicolo 13,4 m = troppo: rallentare/sterzare)
    E3_VX_MIN=0.2,
    E3_SALTO_MS=1.5, E3_SALTO_BLOCCO_S=0.6,                 # 9601/9605: distanza che cala piu' di (v + 1,5 m/s) x dt = salto della stereo, non E3                   # 9600: niente E3 se la causa esce dal corridoio di lato (|vx| - 2 sigma >= 0,2 m/s) prima che ci arriviamo                # 14/12 sera (9502/9505): un veicolo DI LATO "viene contro" solo se vp + 2 sigma < -1,0 m/s per 2 s
    O2_A_LAT=1.0, O2_T_STERZO=0.4,   # O2: si frena per il paletto solo se lo sterzo (<= 1 m/s2 di lato, parte dopo 0,4 s) non sposta in tempo
    ESC_T_SOTTO_S=0.6,        # E3: la decel misurata resta sotto quella che serve (e chiesta) per 0,6 s -> emergenza
    PV_D_VEICOLO=15.0,        # R4 PV (9026): persona nella sagoma entro lo spazio di frenata + veicolo nel corridoio entro 15 m = emergenza
    IC_MURO=1.0, IC_D=(5.0, 8.0, 11.0),   # R4 IC (9032, IN PROVA): muri a < 1 m dal corridoio da entrambi i lati e la strada che si apre di
                              #    lato a 5-11 m (incrocio(), come per le linee di stop) = incrocio cieco: rallenta a 10 km/h
    # ---- 15/12 v1.2.7 (D028: note di Daniele sul video del giro 14/12 18:13; cause 1, 2, 3 approvate) -------------------------
    T_REAZ=0.9,               # D028.1 tempi di reazione MISURATI al giro 18:13: foto -> limiter 0,18 s (p95 0,24) + comando -> morso del servo
                              #   0,54 s in mediana (fino a 0,7 dal servo a 0 gradi): ~0,7-0,9 s prima che il freno morda
    A_FRENO_VERO=1.3,         # D028.1 decel che il freno di Asmile da' davvero a 45-50 gradi (giro 18:13: 1,3-1,6 m/s2): spazio d'arresto vero
    D_VICINO_V127=2.0,        # D028 / causa 3: entro 2 m, nel corridoio o a <= FASCIA_VICINO dal suo bordo, i filtri F3/F4/F7/F8 non scartano
                              #   e F10 si accontenta di 2 misure (18:19:06 persone a 0,6-1,7 m tolte da F3/F4/F8/F10; 18:14:47 muro tolto F10/F4)
    FASCIA_VICINO=0.30,
    E4_V_MIN=0.4,             # E4 da 1,4 km/h (ripartenza 18:19:06: 0,5 -> 2,3 km/h); sotto, a mano o fermi, niente emergenza
    E4_VX=0.25, E4_VX_VEICOLO=0.40, E4_N_PERSONA=3, E4_VX_KALMAN=0.40, E4_ANTICIPO=0.5, E4_VR_MIN=0.3,   # E4: chi CONVERGE vicino (vedi TABELLA)
    D_DRITTO=2.0,             # D028.2 O3: muro/ostacolo DRITTO davanti (nel percorso a curvatura costante) entro 2 m in moto = frena subito
    RADDRIZZA_FRAZ=0.6,       # D028.2 18:22:49: curvatura scesa sotto il 60% del massimo dell'ultimo secondo = sto raddrizzando, non curvo
    K_STABILE_S=0.5,          # D028.4: curva TENUTA = |k| >= K_CURVA, stesso verso, da >= 0,5 s (la curvatura che tengo su tutta la frenata)
    TIENI_RILASCIO_V127=0.1,  # D028.4: la frenata tenuta resta SOLO finche' la causa e' nel corridoio; sparita -> si molla al primo fotogramma senza
    P1_LONTANA_D=12.0,        # D028.6 (9901): persona al centro a 8-12 m: rallenta e passa piano a lato
    C6_VX_CENTRO=0.15,        # D028.4 18:25:34: C6 vuole che si sposti tutto l'oggetto (centro, tolti 2 sigma), non solo il bordo che vedo
    # ---- 15/12 v1.2.7 D031 (risposte di Daniele 9950-9954) ----------------------------------------------------------------------
    E4_N_MONDO=3, E4_N_MONDO_VEICOLO=4,   # D031.3 (9952): E4/C6/P4 col moto proprio VERO (tracce_asmile._mondo: tolti ruota, giroscopio,
    E4_V_PROPRIO=0.30,        #   sterzo) su almeno 3 misure (veicolo 4); al centro serve che l'oggetto si muova DAVVERO (>= 0,3 m/s tolta 1 sigma):
    E4_SALTO=1.8, E4_SALTO_VEICOLO=12.0,   # D031.3: una traccia che fra due misure di fila 'corre' oltre 1,8 m/s (persona/bici; veicolo 12) ha
                              #   SALTATO da un oggetto a un altro (14:35:06: bici parcheggiate in fila, 1,9 m/s; le persone che entrano alle
                              #   14:48:48 1,2 m/s): il suo moto non vale per E4 (C6 e P4 restano coi loro 2 sigma)
    E4_K_SIG=1.0,             #   E4 (emergenza vicina) toglie 1 sigma alla pendenza ROBUSTA (Theil-Sen) e vuole che entri anche il BORDO verso di noi;
                              #   con 2 sigma le persone che entrano a 1,3-1,8 m dell'11/12 14:48:48 (9951 «emergenza giusta») non passavano piu'.
                              #   C6 e P4 (frena dolce) restano a 2 sigma
                              #   una bici/auto/persona ferma non converge mai (ci arriviamo noi: lo decidono E1/O1/O3/SG/P1/P3)
    A_PROP_MIN=0.8, A_PROP_MAX=1.5,   # D031.4 (9953): frenata PROPORZIONALE come Daniele (giri 11/12 e 14/12: 0,8-1,5 m/s2) se il tempo c'e'
    D_RES_E4=1.0,             # D031.4: chi converge si lascia ad almeno 1 m (il suo moto non e' prevedibile); entro 2 m resta EMERGENZA (D028.1)
    CC_D=(0.8, 4.5),          # D031.1 (9950): in curva, muri/auto ACCANTO al corridoio curvo fra 0,8 e 4,5 m: se c'e' spazio per passare niente
                              #   frenata, lo sterzo tiene il corridoio e la distanza dai lati (dentro i limiti di sterzo.py: 8 gradi, D029)
    PC_MARGINE=1.0,           # D031.6 (b) capo: PRE-CARICA del freno (senza frenare) con un ostacolo nel corridoio entro spazio di frenata + 1 m
    # ---- 16/12 v1.2.8 (D037.1 + D038.4/5: margini scelti dal maestro, tenuta laterale, freno se lo sterzo non c'e', mancati del 16/12) ----
    # MARGINI dal bordo della BICI (sagoma 1,10 m), misurati sui giri 16/12 10:29, 14/12 18:13, 11/12 (rigioco di bordo, in moto, curva
    # leggera, muri/auto/paletti a 1,5-4 m: 2296 misure): Daniele tiene p25/p50 = 0,12/0,22 m a 2-3 m/s e 0,14/0,26 m a 3-4 m/s. Il vecchio
    # minimo 0,30 + 0,05 v (0,40-0,50 m) era SOPRA la mediana di Daniele: S8 chiedeva di continuo e mollava subito (corse di 0,4 s).
    MARGINE_BASE_V128=0.20, MARGINE_PER_MS_V128=0.03,   # minimo = 0,20 + 0,03 v (0,26 m a 2 m/s, 0,29 a 3, 0,32 a 4): sotto, si corregge
    MARGINE_COMODO=0.15,      # comodo = minimo + 0,15 m: la correzione resta TENUTA finche' il margine non torna qui (per 0,4 s)
    TENUTA_LAT_MAX_S=3.0, TENUTA_LAT_OK_S=0.4, TENUTA_LAT_PERSO_S=0.6,   # al massimo 3 s; margine non piu' misurato per 0,6 s = mollo
    GRADI_MIN_V128=3.0, GRADI_MAX_V128=8.0, GRADI_PIENI_M=0.30,          # gradi di manubrio proporzionali al margine che manca fino al
                              #   comodo: 3 gradi appena sotto, 8 quando ne mancano >= 0,30 m (8 = tetto D029 di sterzo.py)
    MARGINE_DURO=0.10,        # senza sterzo (non disponibile) o senza spazio: sotto 0,10 m dal bordo bici si FRENA (tenuta), sopra si rallenta
    TIENI_RILASCIO_V128=0.3,  # 16/12 spigolo 10:33:57: il muro arriva a pezzi che nascono e muoiono; la frenata resta finche' QUALUNQUE
                              #   ostacolo resta nel corridoio (curvo) entro lo spazio di frenata, e un buco di un fotogramma (< 0,3 s) non la molla
    B3_BUCO_S=0.4,
    B3_SUBITO_D=3.2,          # v1.2.8c: B3 "frena fino a fermi" senza aspettare il giudizio nel tempo solo entro 3,2 m (14/12 16:39:22: 3,0 m, Daniele frena a 2,8 m/s2)
    O1_MURO_RALLENTA_D=4.0, O1_MURO_RALLENTA_A=1.3, O1_MURO_RALLENTA_DMAX=8.0,   # oltre 8 m resta com'era (frenata dolce se serve)   # v1.2.8c: muro al centro oltre 4 m e decel necessaria < 1,3: rallenta, non frena
    # ---- 16/12 sera v1.2.8b (giro 15:25, Daniele: «ha sterzato troppo a lungo e non sempre nella direzione corretta») ----
    # Correzioni di Daniele misurate (training/virtuale/durata_correzioni_daniele.py, 16/12 10:29 + 15:25, 35 correzioni >= 1,5 gradi):
    # intera ~0,5 s (p50), a meta' picco 0,34 s (p90 0,48). La tenuta fino al COMODO per 0,4 s (max 3 s) teneva 1-2,7 s e, col margine
    # "non misurato", restava aperta su un lato vecchio: 4 corse su 38 col manubrio dalla parte opposta (22, 28, 30, 32).
    ISTERESI_LAT_V128B=0.05,  # la correzione molla appena il margine e' >= minimo + 0,05 m (niente attesa)
    TENUTA_LAT_MAX_V128B=1.0, # oltre 1 s solo se l'ostacolo e' ANCORA misurato sotto il minimo (resta); tetto duro 3 s
    TENUTA_LAT_DURA_V128B=3.0,
    TENUTA_LAT_PERSO_V128B=0.3,   # margine del lato protetto non misurato per 0,3 s = mollo (prima 0,6)
    # ---- 19/12 sera v1.2.11 (lavoro REGOLE, giro 19/12 18:05 di notte + giri di giorno; prima/dopo: training/virtuale/esame_v1_2_11.py) ----
    MARGINE_BASE_V1211=0.30,  # 13 (D052 «piu' margine allo sterzo, comincia a correggere prima»): S8/CC intervengono sotto 0,30 + 0,03 v (0,36 m
                              #   a 2 m/s; prima 0,20 + 0,03 v). Il minimo DURO (vie strette = stare al centro, mai sterzare verso il muro
                              #   dell'altro lato: R1 14/12) resta 0,20 + 0,03 v (margine_duro)
    GRADI_MIN_V1211=4.0, GRADI_MAX_V1211=12.0,   # 13: gradi della correzione di margine 4-12 (prima 3-8; tetto sterzo 20 gradi D047/D051)
    PC_N=2, PC_ETA=0.4,       # 15 precarica SOLO con un ostacolo vicino NEL TEMPO: nel corridoio in >= 2 fotogrammi di fila (o seguito >= 0,4 s
                              #   nel percorso curvo) e che si avvicina (tempo all'arrivo <= PC_T_S)
    PC_T_S=3.0,
    O1V_A=0.30,               # 4/12: veicolo FERMO al centro (traccia confermata, >= 3 misure in 0,6 s): rallenta gia' con decel per restare a 3 m
                              #   >= 0,30 (Daniele all'auto ferma 245 s: ~0,5 m/s2 da 10 m), frena da 0,68 come sempre (O1)
    O1V_N=3, O1V_ETA=0.6,
    D020_GIRA=os.environ.get("ASMILE_D020_GIRA", "0") == "1",   # 12: seconda storia D020 con |k| >= K_GIRA (solo rallenta): PROVATA
                              #   e TOLTA (esame 19/12: niente sulla notte, +7/+5/+14 "rallenta" B3 di giorno)
    B1V=os.environ.get("ASMILE_B1V", "0") == "1",               # 4: veicolo fermo sul bordo entro 1,5 x sf: rallenta: PROVATA e
                              #   TOLTA (esame 19/12: furgone uguale, +7 "rallenta" B1 di giorno al giro 16:37)
    VT=os.environ.get("ASMILE_VT", "1") == "1",
    # 5 STOP (lavoro STOP v1.2.11, Daniele 19/12 «lo STOP va preso a ~10 m»): la L1 frena SOLO da decel necessaria 0,68 (A_INIZIO, di
    #   Daniele: NON cambia) = 4,5-5,6 m a 8-11 km/h; la seg vede lo STOP gia' a 12-15 m. Con la STESSA linea confermata della L1 (stesse
    #   condizioni: piano strada, ferma nel mondo 3 di 5, viste >= 2, non ignorata) entro STOP_RALL_D m e decel necessaria >= STOP_RALL_A_MIN
    #   (sotto: alla nostra velocita' ci si ferma prima della linea anche senza: niente rallenta, se no ci fermeremmo lontano dalla linea)
    #   -> RALLENTA dolce a STOP_RALL_A (pinza in contatto, v cala), poi la L1 come oggi. ASMILE_STOP_RALL=0 = come il lavoro REGOLE.
    STOP_RALL=os.environ.get("ASMILE_STOP_RALL", "1") == "1",
    STOP_RALL_D=12.0, STOP_RALL_A=0.30, STOP_RALL_A_MIN=0.20,
    STOP_RALL_A_TIENI=0.10,   #   gia' frenando (pinza in contatto): il rallenta resta fino a decel necessaria 0,10 (simulazione a giro chiuso:
                              #   senza, a 7,6 km/h la pinza si apre e la L1 riparte con la latenza: fermo 0,4-0,5 m piu' avanti)
    VT_D_MIN=4.0, VT_MAX=1.0,   # 4 (furgone 135 s): un VEICOLO a >= 4 m che non si muove di lato da solo tiene il bordo verso il corridoio piu'
                              #   interno visto negli ultimi 1,5 s (fisso nel mondo; al massimo 1 m piu' in dentro): asmile_nuovo.tieni_dentro
    O2_SAGOMA_DENTRO=0.15,    # O2 nella sagoma sul bordo: l'ostacolo entra nella sagoma di >= 0,15 m (diritto E sull'arco). Spigolo 10:33:57: 0,30 m;
                              #   muri accanto, falsi (16/12 3051, 14/12 16585, 11/12 1666/1820): 0,0-0,1 m            # D020 nel tempo: un fotogramma senza il muro non azzera la sua storia
)
# 09/12: ASMILE_REGOLE=v11c -> regole come la v1.1c (senza linea a terra trasversale e senza forma del veicolo), per il confronto prima/dopo
# 10/12: ASMILE_REGOLE=v11e -> la v1.2 com'era fissata il 09/12 sera (senza macchia mista e senza X1 ristretta); default v12c = v1.2 corretta
# 10/12 mattina: ASMILE_REGOLE=v12c -> la v1.2 corretta del 10/12 notte (32/74/6); default v12d = X1 a tempo/distanza (casi 105, 106)
REGOLE = os.environ.get("ASMILE_REGOLE", "v123")
V11E = REGOLE != "v11c"
V12C = REGOLE not in ("v11c", "v11e")
V12D = REGOLE not in ("v11c", "v11e", "v12c")
V12E = REGOLE not in ("v11c", "v11e", "v12c", "v12d")       # 10/12: scritta STOP + riga di arresto (SC_*); v12d = senza
V123 = REGOLE not in ("v11c", "v11e", "v12c", "v12d", "v12e")
# 14/12 sera, risposte di Daniele ai dubbi della v1.2.3 (risposte_daniele_session_20261211_143045.jsonl 9501-9505): ASMILE_REGOLE=v123a =
# il candidato v1.2.3 com'era prima di queste risposte (per il confronto); default = con le risposte.
D1412 = V123 and REGOLE != "v123a"   # 14/12: regole di Daniele dal giro comandato 11/12 (v12e = la v1.2.2)
# 15/12 v1.2.7 (D028): ASMILE_REGOLE=v126 = le regole della v1.2.6 (quella del giro 18:13), per il prima/dopo sullo stesso albero
V127 = D1412 and REGOLE != "v126"
# 15/12 D031 (risposte 9950-9954): ASMILE_REGOLE=v127a = la v1.2.7 com'era prima di D031 (per il prima/dopo)
V127B = V127 and REGOLE != "v127a"
# 16/12 v1.2.8 (D038): ASMILE_REGOLE=v127 = la v1.2.7 com'era nel deploy del 16/12 (per il prima/dopo sullo stesso albero)
V128 = V127B and REGOLE != "v127"
# 16/12 sera v1.2.8b: ASMILE_REGOLE=v128 = la v1.2.8 del giro 15:25 (tenuta fino al comodo, max 3 s, niente cambio di lato)
V128B = V128 and REGOLE != "v128"
# 16/12 sera v1.2.8c (giri 16:37 e 16:42, Daniele: «quasi eccessivo col freno in curva e in altre occasioni»): ASMILE_REGOLE=v128b = la
# v1.2.8b dei due giri. Cambia: (1) B3 "niente passaggio: frena fino a fermi" SUBITO solo entro B3_SUBITO_D (3,2 m); piu' lontano rallenta
# e la frenata vera la decide il giudizio nel tempo (D020, dopo(): resta nel corridoio curvo E si avvicina); (2) O1 su un MURO al centro
# oltre O1_MURO_RALLENTA_D (4 m) con decel necessaria < 1,3: rallenta (la via che gira, D028.3 «rallentare prima della curva»), poi frena
# entro 4 m (o se serve di piu'). Persone, veicoli, paletti, stop, varchi, O2/O3/E*/SG invariati.
V128C = V128B and REGOLE != "v128b"
# 19/12 v1.2.10 (D050 permanente, D048): ASMILE_REGOLE=v129 = la v1.2.9 del giro 19/12 14:46 (per il prima/dopo). Cambia: (1) D050, Daniele
# «se non c'e' lo sterzo rallenti o freni dove c'e' bisogno e necessita' con avoid, non freni quando avrebbe sterzato»: la regola SN non
# frena e non rallenta piu', toglie solo la sterzata; restano le frenate delle altre regole e di avoid collision; (2) D048 + emergenze
# false del 19/12 (tombini, canaletta, riflessi): vedi oggetto_basso_vero() e la tabella (OB).
V1210 = V128C and REGOLE != "v129"
# 19/12 sera v1.2.11 (lavoro REGOLE): ASMILE_REGOLE=v1210 = la v1.2.10 (per il prima/dopo sullo stesso albero). Cambia: (4) veicolo fermo
# tenuto "dentro" nel tempo e giudicato intero (asmile_nuovo), rallenta da decel 0,30 (O1V); (12) D020 nel tempo anche con la curvatura
# che sfarfalla (|k| >= K_GIRA, non solo >= K_CURVA) e rallenta gia' fino a 1,5 x spazio di frenata; (13) margine laterale di intervento
# piu' largo e gradi 4-12; (15) precarica solo con ostacolo vicino nel tempo. Vedi P (V1211) e prove_v1_2_11/regole/ESITO
# (5, lavoro STOP) linea di STOP confermata entro 12 m: rallenta dolce 0,30 prima della frenata L1 (P STOP_RALL*, prove_v1_2_11/stop/)
V1211 = V1210 and REGOLE != "v1210"
# 21/12 sera v1.2.12 (lavoro GUIDA del maestro, D055 D058 D060 + frenate evitabili + albero D020): ASMILE_REGOLE=v1211 = la v1.2.11 installata
# (per il prima/dopo). Lo strato e' in guida_v1212.py, chiamato alla fine di dopo(). Rigioco: training/virtuale/v1_2_12_guida/
V1212 = V1211 and REGOLE != "v1211"


def margine_min(v):
    """margine laterale minimo dal bordo della bici (m) a velocita' v: v1.2.8 0,20 + 0,03 v (dai giri di Daniele), prima 0,30 + 0,05 v.
    v1.2.11 (13, D052): margine di INTERVENTO 0,30 + 0,03 v (si comincia a correggere prima); il minimo duro e' margine_duro()."""
    if V1211:
        return P["MARGINE_BASE_V1211"] + P["MARGINE_PER_MS_V128"] * v
    return margine_duro(v)


def margine_duro(v):
    """v1.2.11: il minimo DURO dal bordo della bici (vie strette = centro, mai sterzare verso il muro dell'altro lato) = margine_min della v1.2.10."""
    if V128:
        return P["MARGINE_BASE_V128"] + P["MARGINE_PER_MS_V128"] * v
    return P["MARGINE_BASE"] + P["MARGINE_PER_MS"] * v


def obiettivo_margine(mmin):
    """margine a cui la correzione laterale porta e dove MOLLA: v1.2.8b minimo + 0,05 (correzione breve); v1.2.8 comodo = minimo + 0,15."""
    if V128B:
        return mmin + P["ISTERESI_LAT_V128B"]
    return mmin + (P["MARGINE_COMODO"] if V128 else 0.0)


def gradi_margine(manca):
    """v1.2.8: gradi di manubrio per una correzione di margine, proporzionali a quanto manca al margine COMODO (3-8)."""
    f = min(max(manca, 0.0) / P["GRADI_PIENI_M"], 1.0)
    g0, g1 = (P["GRADI_MIN_V1211"], P["GRADI_MAX_V1211"]) if V1211 else (P["GRADI_MIN_V128"], P["GRADI_MAX_V128"])
    return round(g0 + (g1 - g0) * f, 1)

GRAVITA = {"niente": 0, "allerta": 1, "sterzo_correzione": 2, "rallenta": 3, "frena_dolce": 4, "stop_linea": 5, "emergenza": 6}

# TABELLA delle regole in ordine di priorita' (id, condizione, azione, fonte) — la stessa che sta in REGOLE_DANIELE_dal_maestro_20261205.md
TABELLA = [
    ("Z0", "bici FERMA (ferma_asmile.py: ruota ~0 + IMU a riposo + GPS ~0 + scena ferma, almeno 2 fonti tutte d'accordo da 0,4 s; se una fonte dice 'in moto' valgono le regole normali)", "nessun azionamento (niente freno, emergenza, sterzo): si registra cosa avrebbe fatto", "#26 (Daniele 06/12)"),
    ("F1", "cima dell'oggetto <= 0,30 m dal piano strada e classe non grande nota", "non e' ostacolo", "R1, #3, #7, #9, #13"),
    ("F2", "vetro/vetrina piu' piccolo di 1 m x 1 m (vetro a terra, riflesso)", "non e' ostacolo", "#7, #13, #19"),
    ("F3", "(sotto 3 m, traccia NON matura) largo fisico dell'oggetto INTERO (pixel x distanza stereo / f) sotto il minimo della classe (persona 0,12 m, veicolo 0,30 m)", "falso (distanza sbagliata)", "#16, #17, #21; 06/12 controllo a occhio delle persone/auto vere tolte"),
    ("F4", "(sotto 4 m, traccia NON matura) occlusione impossibile: sotto l'oggetto si vede strada piu' lontana di 1,6 x la sua distanza stereo + 0,5 m", "falso (stereo vicino finto: luci, vetri)", "#12, #13, #16, #17, #19, #21; 06/12 idem"),
    ("F5", "oggetto a < 1,5 m in moto (> 0,5 m/s) che non arriva da una traccia piu' lontana ne' da un lato", "falso vicino", "#16, #17, #21"),
    ("F6", "< 1 m davanti, sospeso (non tocca il fondo immagine), in moto", "guaina/manubrio", "R10"),
    ("F7", "animale largo > 1,6 m, o attaccato a un muro (>= 30% del contorno) e fermo", "falso (muretto)", "#20"),
    ("F8", "(sotto 5 m) persona con la cima sotto 0,8 m dal piano strada e non tagliata dal fondo immagine", "falso (persona a terra)", "#16"),
    ("F11", "sotto 1,5 m, cima sotto 1,2 m, seguito >= 1 s e va alla NOSTRA velocita' (entro 0,8 m/s): viaggia con la camera", "pezzo della bici/riflesso, non ostacolo", "rigioco 08/12 (165941 01:26.6, 02:22.4, 02:50.4)"),
    ("VF", "09/12 v1.1e: 'veicolo' a meno di 8 m largo < 0,8 m E con la cima < 1,2 m dal piano strada, non tagliato dal bordo della stereo, senza moto proprio confermato (lungo la via >= 2 s e |vp| - 2 sigma >= 0,5 m/s, o di lato verso il corridoio come C6)", "non e' un veicolo: ostacolo fermo con le regole del MURO (struttura: E1/O1 solo se resta davanti >= 1 s), classe 'ostacolo (non auto: forma)'", "Daniele 08/12: tronchi 171444 00:22.6 f339, muretto di notte 165941 02:29.7 f2246"),
    ("F10", "traccia con meno di 2 misure coerenti in 0,3 s", "al massimo allerta", "S1, #17"),
    ("E1", "oggetto confermato (3 misure, 0,4 s, e al centro del corridoio negli ultimi 3 fotogrammi) nella sagoma, non scansabile (08/12 #4: un FERMO ad almeno 4 m con un passaggio verso strada libera passa a B4, sterzo), e la frenata dolce non basta (decel necessaria > 1,6 m/s2 con latenza 1,2 s, 0,3 s se Asmile sta gia' frenando); un MURO solo se resta >= 1 s, non in curva e lo sterzo non gira via", "EMERGENZA", "S1, S2, S5, R9, #21 (06/12)"),
    ("E2", "dopo una curva (|k| >= 0,12 negli ultimi 2 s) lo sterzo e' dritto e un muro resta al CENTRO del corridoio da >= 1 s, la frenata dolce non basta", "EMERGENZA (dritti contro il muro a meta' curva)", "#6"),
    ("E3", "14/12 v1.2.3: frenata dolce TENUTA da almeno 1,1 s per un ostacolo che resta nel corridoio: con la decel MISURATA lo spazio d'arresto (0,3 s + v^2/2a) supera la distanza libera - 0,5 m", "EMERGENZA", "R2 Daniele 14/12 (9006: 'frena dolce seriamente e poi in emergenza quando non si arresta entro una certa distanza') | 14/12 sera Daniele 9600/9602: chiusura RELATIVA per chi si muove, niente E3 per un varco (V1) ne' per chi esce di lato prima che arriviamo"),
    ("E4", "15/12 v1.2.7: persona/bici/veicolo che CONVERGE nel corridoio vicino: dentro la sagoma e ci chiudiamo sopra, o di lato a <= 0,30 m che entra (>= 0,25 m/s persona, >= 0,40 m/s veicolo con 3 misure) prima che passiamo; entro lo spazio d'arresto VERO (0,9 s di reazione misurata + v^2 / 2 x 1,3 m/s2 + 0,5 m) + 0,5 m, o entro 2 m, anche a passo d'uomo e in ripartenza; bastano 2 misure", "EMERGENZA", "D028.1 Daniele 15/12 (18:19:06 persone vicine: emergenza; 18:21:06 auto che entra: emergenza ma valuta i tempi di reazione; 18:21:50 per poco la metto sotto)"),
    ("E4P", "15/12 D031.4 (9953): E4 quando il tempo c'e': oltre 2 m e la decel per fermarsi 1 m prima (0,9 s di reazione) sta nelle frenate di Daniele (<= 1,5 m/s2)", "frena_dolce proporzionale 0,8-1,5 m/s2 (se non basta, E4 al fotogramma dopo)", "D031.4 Daniele 15/12"),
    ("PV", "14/12 v1.2.3: persona/bici dentro la sagoma della bici entro lo spazio di frenata E un veicolo nel corridoio entro 15 m, e serve frenare (decel per fermarsi a 1 m >= 0,68)", "EMERGENZA", "R4 Daniele 14/12 (9026: 'emergenza! dritti contro una persona e una macchina') | 14/12 sera Daniele 9604: solo col veicolo entro 6 m (persona 2,1 + veicolo 13,4 m = bastava rallentare/sterzare)"),
    ("SG", "14/12 sera: chi PRECEDE nel corridoio (persona o veicolo con velocita' propria dalla traccia): distanza da tenere = 2,5 m persona / 3 m veicolo + 1,0 s x v; se per scendere alla sua velocita' prima di quella distanza serve >= 0,3 m/s2", "rallenta (sotto 0,68) o frena dolce tenuta finche' e' nel corridoio; esce dal corridoio = si molla; niente emergenza propria (E3 la guarda con la chiusura relativa)", "Daniele 14/12 9601 (persona che cammina: devo frenare), 9602 (seguire chi precede, poi accelero io)"),
    ("B3", "muro al centro ma si sta curvando (curvatura encoder >= 0,05 1/m o encoder che ruota >= 5 gradi/s): il muro davanti e' la curva. Oltre lo spazio di frenata: allerta; dentro: sterzo piano verso dove si gira, + rallenta dolce se piu' veloci di 10 km/h; se non c'e' nessun passaggio e ormai ci si ferma appena: frena fino a fermi", "allerta / sterzo / rallenta + sterzo / frena_dolce fino a fermi; mai emergenza", "#5, #6, #14 + decisione di Daniele 06/12 (freno + sterzo) | 14/12 sera Daniele 9503: dentro lo spazio di frenata anche in curva FRENA (fino a fermi) + sterzo piano, prevale su 05/12 #5 #6 #7 #10"),
    ("L1", "cartello STOP (08/12 #4: solo se a un INCROCIO alla sua distanza o con una linea/riga vista negli ultimi 3 s; un cartello da solo, es. senso unico letto come stop, no), o (09/12 v1.1e) LINEA DI STOP A TERRA della segmentazione trasversale alla nostra direzione (bordo lontano entro 35 gradi dalla perpendicolare, larga di lato >= 0,8 m e >= 0,6 x la profondita', profonda <= 3,5 m con la scritta, dentro il corridoio allungato di 0,5 m a destra per >= 0,3 m, distanza stereo d'accordo col piano, a <= 15 m: vale senza incrocio), o linea di STOP / scritta STOP / riga bianca larga e STRETTA trasversale alla via che NON sia una striscia pedonale (bande parallele lunghe >= 2 m) e stia a un INCROCIO (oltre la linea la strada si apre di lato) o con un cartello STOP visto negli ultimi 3 s; ferma nel mondo (odometro + distanza) in 3 degli ultimi 5 fotogrammi; decel necessaria per fermare la punta del muso a 0,05 m dalla linea (ruote pochi cm prima) >= 0,68; linea raggiunta = non conta piu'", "stop_linea con decel = necessaria (0,68-1,6), fino a fermi", "R8, #12, #22, regola stop di Daniele (05/12 e 06/12)"),
    ("V1", "varco confermato < 1,10 m", "frena_dolce fino a fermi prima del varco", "C3"),
    ("P1", "persona/bici/animale nel corridoio (al centro o dentro >= 0,45 m, o dentro e lo ATTRAVERSA >= 0,40 m/s verso l'altro lato: 08/12 #6), che non va come noi: se c'e' margine per passare (0,60 m dal bordo bici, spostandosi <= 1,5 m, persona oltre 3,5 m; in STRADA solo a sinistra della persona, mai a destra; su MARCIAPIEDE da entrambi i lati se dall'altra parte non viene nessuno) -> sorpassa rallentando prima; altrimenti lontana = allerta (tenuta d'occhio) e frena_dolce solo quando la decel per fermarsi a 2,5 m arriva a 1,6 o TTC <= 1,5 s (Daniele); sul BORDO senza posto dall'altra parte e non taglia verso il centro: rallenta e passa piano", "rallenta + sterzo (sorpasso) / allerta / frena_dolce / rallenta", "R3, R9, #21, #16, #23 (06/12)"),
    ("P2", "veicolo (anche fermo: si resta a 3 m) al CENTRO del corridoio che non va come noi, decel necessaria per restare a 3 m >= 0,68 (o TTC <= 1,3 s); 10/12 v1.2 corretta: anche la MACCHIA MISTA (votata persona/bici ma con >= 30% di celle veicolo, larga >= 1,0 m, ad almeno 5 m)", "frena_dolce", "R3, R9, C2; 173452 05:01.7 (auto coi fari di notte)"),
    ("P3", "chi ci precede va come noi o si allontana ma e' sotto max(2 m, 1 s)", "frena_dolce", "R3 rete"),
    ("P4", "persona (vx >= 0,6 m/s verso di noi) o veicolo col moto confermato (non parcheggiato) FUORI dal corridoio che ci entra, seguito 0,6 s, prima che ci passiamo (< 2 s)", "frena_dolce", "C6, #18; 06/12 auto parcheggiate (sera 173452 02:33-02:51)"),
    ("C7", "persona/bici VICINA nella zona senza stereo (bordi dell'immagine visti da una camera sola: macchia >= 2000 px che arriva in basso), senza stimare la distanza", "frena_dolce se entra e il suo bordo e' nel corridoio a 2,5 m / rallenta se il bordo va verso il centro >= 15 px/s da 0,4 s / allerta", "C video v1.1 171444 00:35.6 (Daniele 08/12)"),
    ("X1", "STRISCE PEDONALI a <= 15 m con persona/bici sopra (2 m prima - 1,5 m oltre le strisce, entro 2,5 m dal corridoio) che non se ne sta gia' andando", "frena_dolce per fermarsi 0,5 m prima delle strisce (decel >= 0,68) / rallenta (ci arriviamo entro 6 s) / allerta", "#6 video v1.1 165941 02:43.3 (Daniele 08/12: persone che attraversano davanti vanno prese); 10/12 v1.2 corretta: solo persona/bici, strisce viste in >= 2 fotogrammi negli ultimi 3 s, una traccia matura solo se attraversa (>= 0,20 m/s di lato tolti 2 sigma); 10/12 mattina v12d (casi 105/106 di Daniele): a tempo/distanza come le persone, di lato solo chi entra prima di noi, chi esce dal corridoio prima che arriviamo = allerta, traccia giovane = frena solo a 1,6 / TTC 1,5 s, rallenta dolce entro 10 m, oltre allerta"),
    ("V3", "veicolo che viene CONTRO (moto proprio verso di noi > 1,5 m/s, traccia di 5 misure in 1 s, 2 fotogrammi di fila) DAVANTI fino a 30 m (oltre 15 m nel corridoio + 0,3 m; vicino nel corridoio e confermato a 2 sigma), e la via e' piu' stretta di 5 m (strada vista dalla segmentazione a 3-8 m)", "rallenta a 10 km/h + sterzo a DESTRA (accosta, margine S8 dal bordo strada)", "#7 video v1.1 165941 02:38.3 (Daniele 08/12) | 14/12 sera Daniele 9502/9505: veicolo DI LATO senza moto contro confermato (2 s, vp+2sigma < -1 m/s) = fermo = niente (prevale su 05/12 #17)"),
    ("C6", "persona/bici/veicolo A LATO o che sta entrando, seguito >= 0,6 s, col bordo verso il corridoio che si muove DA SOLO verso di noi (velocita' laterale propria >= 0,20 m/s tolti 2 sigma e la nostra imbardata col braccio 1,15 m): tempo d'ingresso stimato; se e' gia' dentro o entra prima che passiamo (+0,5 s): come una persona/veicolo nel corridoio (frena_dolce se decel per fermarsi a 3 m >= 0,68 o TTC di Daniele), rallenta se ci arriviamo entro 6 s; altrimenti tenuto d'occhio", "frena_dolce / rallenta / allerta 'da tenere d'occhio'", "C6 (Daniele 05/12 e 06/12 SUPER IMPORTANTE), #18, #25 (151327 07:55 camion); 08/12 #2: quanto si guarda di lato dipende dalla distanza: sotto 5 m tutto il cono dell'immagine, 5-10 m 1,35 m, oltre 10 m solo il corridoio"),
    ("O2", "14/12 v1.2.3: paletto/palo/transenna/cono/bidone (ostacolo fisso stretto, non muro) DENTRO la sagoma della bici (1,10 m) anche sul bordo del corridoio, confermato, entro lo spazio di frenata", "frena_dolce (fermi a 1 m) + sterzo dal lato libero se c'e'", "R2/R5 Daniele 14/12 (9017, 9021, 9024 paletti; 9044 transenna) | 14/12 sera Daniele 9501: FRENA SEMPRE (anche se lo sterzo farebbe in tempo), prevale su 05/12 #11"),
    ("O3", "15/12 v1.2.7: muro/ostacolo fermo DENTRO la sagoma (1,10 m) sul percorso a curvatura costante, entro 2 m, in moto (> 0,3 m/s), confermato in 2 misure: niente attesa di 1 s, niente 'lontano'; se sto raddrizzando il manubrio non e' una curva", "frena_dolce fino a fermi a 0,5 m (emergenza se la dolce non basta coi tempi veri)", "D028.2 Daniele 15/12 (18:14:57 muro, 18:22:19 grata, 18:22:49 dritti contro il muro)"),
    ("AC", "15/12 v1.2.7: in curva TENUTA (|k| >= 0,12 da 0,5 s) un ostacolo fermo (auto parcheggiata, paletto, muro) che e' FUORI dal percorso a curvatura costante: accanto, il corridoio passa", "niente frenata: al massimo rallenta (sopra 10 km/h, dentro lo spazio di frenata) e tieni la direzione", "D028.4 Daniele 15/12 (18:25:25 auto parcheggiate, 18:21:34 fra i paletti, 18:18:07, 18:19:16)"),
    ("O1", "ostacolo fermo al CENTRO del corridoio (non in curva coerente), decel necessaria per fermarsi a 1 m >= 0,68; se e' un MURO solo se resta >= 1 s ed e' dentro lo spazio di frenata dolce", "frena_dolce", "R9, S2, #4"),
    ("V2", "varco 1,10-3,0 m e piu' veloci di Daniele in quel varco (sotto 1,30 m: 9,3 km/h; sopra: la velocita' che Daniele supera solo 1 volta su 4)", "rallenta + centra con lo sterzo", "C3, #9, #15, #19, stretto"),
    ("IC", "14/12 v1.2.3 IN PROVA: via fra i muri (muri a < 1 m dal corridoio da entrambi i lati) e la strada che si apre di lato a 5-11 m (incrocio): incrocio cieco", "rallenta a 10 km/h", "R4 Daniele 14/12 (9032: 'incrocio cieco. deve capirlo e rallentare')"),
    ("P5", "persona/bici FUORI dal corridoio ma a meno di 0,30 m dal bordo, che si avvicina, entro lo spazio di frenata", "rallenta", "R9 (giro sera 09:20)"),
    ("P6", "persona/bici/veicolo a lato, entro 1 m dal corridoio, che viene CONTRO piu' veloce di 2 m/s (corre o pedala, misura ridotta di 2 sigma) e si incrocia entro 2,5 s", "rallenta", "06/12 (sera 171330 09:20)"),
    ("C1", "curva: v > sqrt(1,31 / |k|)", "rallenta", "curve di Daniele (a_lat p90 1,31)"),
    ("S7", "v > 15 km/h (+0,5 km/h di tolleranza della ruota, 08/12)", "rallenta", "S7; 08/12 E 171444 00:51.3"),
    ("B1", "oggetto (anche muro, veicolo fermo, palo) sul BORDO: entra < 0,45 m da un lato e dall'altro lato c'e' spazio", "sterzo_correzione dal lato libero (+ rallenta se varco < 1,6 m)", "R5, R6, #2, #10, #11, #13, #15, #17"),
    ("B4", "(08/12 #5: ogni spostamento laterale B1/B3/B4/S8/V2/sorpasso solo verso STRADA vista per tutta la larghezza del corridoio spostato, mai verso il muretto) ostacolo FERMO al centro (anche auto il cui moto non e' confermato da 2 s) ad almeno 4 m e a lato c'e' un varco >= 1,30 m (sagoma 1,10 + 0,10 per lato; 1,10-1,30 = stretto) spostandosi <= 1 m", "sterzo verso il passaggio (+ rallenta alla velocita' di Daniele in quel varco se non e' un muro ed e' entro 1,5 x spazio di frenata), non frena", "R6, #9, #10, #15, #17 (06/12: varco di Daniele)"),
    ("B2", "in curva coerente (|k| >= 0,12) muro/oggetto fermo nel corridoio ma non al centro", "sterzo_correzione, niente freno", "#6, #14"),
    ("S8", "margine laterale dal muro sotto 0,30 + 0,05 v", "sterzo_correzione via dal muro", "S8"),
    ("CC", "15/12 D031.1 (9950): in curva, muri/auto/ostacoli fermi ACCANTO al percorso a curvatura costante fra 0,8 e 4,5 m: se la bici (1,10 m) ci passa, niente frenata per loro; se un lato e' sotto il margine (0,30 + 0,05 v), sterzo verso il centro del passaggio (max 0,5 m; 8 gradi li tiene sterzo.py)", "sterzo_correzione (niente freno)", "D031.1 Daniele 15/12"),
    ("PC", "15/12 D031.6 (b): ostacolo contato nel corridoio (o nel percorso curvo) entro spazio di frenata + 1 m, in moto", "solo PRE-CARICA del freno (sotto il morso, non frena)", "D031.6 capo"),
    ("SN", "16/12 v1.2.8 (D038.4): lo sterzo NON e' disponibile (ombra, encoder non valido, canale spento) e una regola chiedeva di passare di lato a un ostacolo entro lo spazio di frenata, o il margine dal bordo bici e' sotto 0,10 m", "frena_dolce (fermi 1 m prima; tenuta finche' l'ostacolo resta), se no rallenta", "D038.4 Daniele 16/12 (paletto 10:38:12: sterzo in ombra, Asmile non ha frenato); dalla v1.2.10 TOLTA (D050 19/12): senza sterzo solo allerta, frenano le altre regole e avoid collision"),
    ("A1", "oggetto confermato nel corridoio, lontano (oltre 1,5 x spazio di frenata) o senza direzione netta contro", "allerta", "R7, #4, #8"),
    ("A2", "persona/veicolo a lato, fuori dal corridoio, entro 1 m dal bordo", "allerta (tenuto d'occhio)", "C6, #13, #18"),
]
_ORDINE = {r[0]: i for i, r in enumerate(TABELLA)}


def _interp(tab, x):
    if x <= tab[0][0]:
        return tab[0][1]
    for (x0, y0), (x1, y1) in zip(tab, tab[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return tab[-1][1]


def a_necessaria(v_chiusura, d_libera, t_lat):
    """decel per fermarsi (o portare a zero la velocita' di chiusura) in d_libera m, dopo t_lat s a velocita' costante."""
    if v_chiusura <= 0.05:
        return 0.0
    s = d_libera - v_chiusura * t_lat
    return math.inf if s <= 0.05 else v_chiusura * v_chiusura / (2 * s)


def spazio_frenata(v):
    return v * P["T_LAT"] + v * v / (2 * 1.1) + P["C_FERMI"]


def cen_lato(o):
    """-1 se l'oggetto sta a sinistra del centro del corridoio, +1 a destra."""
    return -1.0 if (o["xr0"] + o["xr1"]) < 0 else 1.0


def penetrazione(o):
    """(quanto entra nel corridoio dal lato da cui viene, lato da cui viene -1 sx / +1 dx); quanto <= 0 = fuori."""
    hw = P["HW"]
    p_sx, p_dx = o["xr1"] + hw, hw - o["xr0"]
    if p_sx <= 0 or p_dx <= 0:
        return min(p_sx, p_dx), (-1 if p_sx <= 0 else 1)
    return (p_sx, -1) if p_sx <= p_dx else (p_dx, 1)


def _segui(best, o, d, v, vr, d_min, tl, nome):
    """14/12 sera SG (Daniele 9601 «andavo dritto contro una persona che camminava, devo frenare», 9602 «le cam devono capire distanza e
    velocita' di chi mi precede e rallentarmi se necessario; se il corridoio esce dal bersaglio ... posso accelerare»): chi precede nel
    corridoio si segue a una distanza che cresce con la velocita' (d_min + SG_T x v). Se per scendere alla SUA velocita' (vr = velocita' di
    chiusura dalla traccia) prima di quella distanza serve >= SG_A_MIN: rallenta (sotto A_INIZIO) o frena dolce (tenuta finche' e' nel
    corridoio: quando esce, dopo() molla). Niente emergenza propria: la chiusura e' relativa, E3 la guarda relativa."""
    gap = d_min + P["SG_T"] * v
    a = a_necessaria(vr, d - gap, tl)
    if a < P["SG_A_MIN"]:
        return best
    if a < P["A_INIZIO"]:
        return _proponi(best, "rallenta", "SG", f"{nome} davanti a {d:.1f} m, chiudo a {vr:.1f} m/s: tengo {gap:.1f} m (decel {a:.2f})",
                        max(a, P["A_RALLENTA"]), oid=o.get("id"))
    return _proponi(best, "frena_dolce", "SG", f"{nome} davanti a {d:.1f} m, chiudo a {vr:.1f} m/s: tengo {gap:.1f} m (decel {min(a, P['A_PICCO']):.2f})",
                    min(a, P["A_PICCO"]), oid=o.get("id"))


def sterzo_in_tempo(v, d, quanto):
    """14/12 v1.2.3 (O2): lo sterzo fa in tempo a spostare la bici di 'quanto' m prima di arrivare a d? accelerazione laterale <= 1 m/s2
    (asmile/sterzo.py), 0,4 s prima che la corsa parta (servizio sterzo + rampa). 05/12 #11 paletto a 4,8 m: si'; 9017 a 2,3 m: no."""
    t = d / max(v, 0.3) - P["O2_T_STERZO"]
    return t > 0 and 0.5 * P["O2_A_LAT"] * t * t >= quanto


def strada_ok(st, d, a, b):
    """08/12 (#5): il corridoio spostato [a, b] (m rispetto al centro del corridoio, + destra) a distanza d sta sulla STRADA vista dalla
    segmentazione (st['strada'] = [(z, sx, dx)]: fin dove la strada continua a sx/dx del centro del corridoio, per fasce di distanza)?
    Senza la misura (strada non vista) -> True (come prima)."""
    S = st.get("strada")
    if not S:
        return True
    z, sx, dx = min(S, key=lambda q: abs(q[0] - d))
    return a >= -sx - P["STRADA_TOLL"] and b <= dx + P["STRADA_TOLL"]


def sposta_ok(st, d, lato_m):
    """lo spostamento laterale lato_m (m, + destra) del corridoio 1,30 m resta sulla strada vista a distanza d? (#5)"""
    return strada_ok(st, d, lato_m - P["HW"], lato_m + P["HW"])


# ------------------------------------------------------------------------------------------------ 15/12 v1.2.7 (D028)
def nel_corridoio(o, fascia=0.0):
    """l'oggetto tocca il corridoio 1,30 m allargato di 'fascia' per lato?"""
    return o["xr1"] >= -P["HW"] - fascia and o["xr0"] <= P["HW"] + fascia


def vicino_v127(o):
    """D028 (causa 3): entro 2 m e nel corridoio (o a <= 0,30 m dal bordo): qui i filtri non scartano cio' contro cui si collide."""
    return V127 and o["d"] <= P["D_VICINO_V127"] and nel_corridoio(o, P["FASCIA_VICINO"])


def arco(o):
    """(xa0, xa1): bordi dell'oggetto rispetto al percorso a CURVATURA COSTANTE (quella che tengo, D028.4: su tutta la distanza di
    frenata), calcolati dalla catena (CatenaV1: xa0/xa1 dai bordi in camera); senza -> i bordi rispetto al corridoio di bordo."""
    return o.get("xa0", o["xr0"]), o.get("xa1", o["xr1"])


def in_sagoma_arco(o, mezzo=None):
    mezzo = P["MEZZO_BICI"] if mezzo is None else mezzo
    a0, a1 = arco(o)
    return a1 >= -mezzo and a0 <= mezzo


def spazio_arresto_vero(v):
    """D028.1: spazio per fermarsi coi tempi VERI di Asmile (0,9 s dalla foto al morso + decel del freno a 45-50 gradi) + 0,5 m."""
    return v * P["T_REAZ"] + v * v / (2 * P["A_FRENO_VERO"]) + P["ESC_MARGINE"]


def girando_v127(st):
    """D028.2 (18:22:49, 18:14:57): 'si sta curvando' solo se la curvatura c'e' e NON sta tornando al dritto (manubrio che si raddrizza
    col muro al centro = muro DRITTO). k_max_1s = |k| massimo dell'ultimo secondo (CatenaV1)."""
    k, km = abs(st.get("k", 0.0)), st.get("k_max_1s", abs(st.get("k", 0.0)))
    raddrizza = km >= P["K_GIRA"] and k <= P["RADDRIZZA_FRAZ"] * km
    curva = k >= P["K_GIRA"] or abs(st.get("dsterzo_dps", 0.0)) >= P["DSTERZO_GIRA"]
    return curva and not raddrizza


def curva_tenuta(st):
    """D028.4: curva tenuta da >= 0,5 s (CatenaV1 mette k_stabile: curvatura con |k| >= K_CURVA e stesso verso da 0,5 s, se no None)."""
    return V127 and st.get("k_stabile") is not None


# ------------------------------------------------------------------------------------------------ filtri F*
def filtra(o, st):
    """-> (conta, id_regola). conta=False: l'oggetto non entra nelle decisioni (il motivo va nel registro e nel video)."""
    cat, cl, v = o["cat"], o.get("classe", ""), st["v"]
    grande = cl in P["GRANDI"] or cat in ("vulnerabile", "veicolo")
    if o["h_top"] <= P["H_TERRA"] and not grande:
        return False, "F1"
    if cat == "vetro" and (o["largo_fis"] < 1.0 or o["alto_fis"] < 1.0):
        return False, "F2"
    # F3/F4 (06/12, controllo a occhio di 16 delle 125 persone/auto tolte e confermate dal maestro: 16 su 16 VERE, es. persona col
    # bambino in braccio ferma davanti a 1,4 m, ciclista a 3,5 m, auto a 3 m): una traccia MATURA (>= 5 misure coerenti in >= 1 s, la
    # distanza non e' saltata) e' un oggetto vero seguito nel tempo: F3/F4 servono solo per i blob NUOVI vicini (i falsi delle
    # correzioni 16, 17, 21 nascono di colpo a 0,6-1,2 m senza storia)
    maturo = o["n"] >= P["MATURO_N"] and o["eta_s"] >= P["MATURO_S"]
    vic = vicino_v127(o)                                      # 15/12 v1.2.7 (D028, causa 3): entro 2 m nel corridoio F3/F4/F7/F8 non scartano
    maturo = maturo or vic
    if cat in P["LARGO_MIN"] and o.get("largo_tot", o["largo_fis"]) < P["LARGO_MIN"][cat] and not o["tocca_fondo"] and o["d"] < P["D_F3"] and not maturo:
        return False, "F3"
    if not o["occlusione_ok"] and o["d"] < P["D_F4"] and not maturo:
        return False, "F4"
    if o["d"] < P["D_VICINO"] and v > 0.5 and not o["da_lato"] and o["d_primo"] - o["d"] < 0.5:
        return False, "F5"                                    # (16/12: provato a non applicarlo alle persone vicine: l'OMBRA di Daniele sul muro a 0,6 m diventava emergenza, 14/12 16341)
    if o["d"] < P["D_GUAINA"] and v > 0.5 and not o["tocca_fondo"]:
        return False, "F6"
    fermo = o["eta_s"] < P["VP_ETA_S"] or abs(o["vp"]) - 2 * o.get("vp_sig", 0.0) < 0.3
    if cl == "animale" and not vic and (o["largo_fis"] > P["ANIMALE_LARGO_MAX"] or (o["frac_muro"] >= P["FRAC_MURO_ANIMALE"] and fermo)):
        return False, "F7"
    # 15/12 v1.2.7 (D028, 18:19:06): una persona VICINA ha la testa fuori dall'immagine (tagliata in alto): sembra bassa, non e' a terra
    if cl == "persona" and o["h_top"] < P["ALTO_MIN_PERSONA"] and not o["tocca_fondo"] and o["d"] < P["D_F8"] \
            and not (V127 and (vic or o.get("tocca_cima"))):
        return False, "F8"
    # F11 (08/12, rigioco v1.1 corretta 165941 01:26.6/02:22.4/02:50.4: "veicolo 1,0-1,6 m al centro" seguito per 1-2 s alla NOSTRA
    # velocita'): sotto 1,5 m, basso (cima < 1,2 m), seguito >= 1 s e la distanza non cambia (va come noi entro 0,8 m/s) = un pezzo della
    # bici (manubrio, ruota, guaina) o un riflesso che viaggia con la camera, non un ostacolo. Una persona/bici vera davanti a noi a 1 m
    # alla nostra velocita' ha la cima sopra 1,2 m (e P3 la tiene comunque se la cima e' alta).
    if o["d"] < P["D_VICINO"] and v > 0.5 and o["h_top"] < 1.2 and o["eta_s"] >= 1.0 and abs(o["vp"] - v) <= 0.8:
        return False, "F11"
    if vic:                                                   # D028: entro 2 m nel corridoio bastano 2 misure coerenti (niente attesa di 0,3 s)
        if V128 and cat == "vulnerabile":
            return True, None                                 # 16/12 10:33:12 (D038.5): entro 2 m una PERSONA non si scarta, basta 1 misura
        return (True, None) if o["n"] >= P["N_CONF"] else (False, "F10")
    if o["n"] < P["N_CONF"] or o["eta_s"] < P["ETA_CONF_S"]:
        return False, "F10"
    return True, None


def pc_nel_tempo(o, v, k):
    """v1.2.11 (15, Daniele 19/12: precarica nel 47 % del tempo in marcia): la pre-carica vale solo per un ostacolo VICINO NEL TEMPO:
    al CENTRO del corridoio in >= PC_N fotogrammi di fila (n_centro dalla catena), o nel percorso curvo (in curva) seguito >= PC_ETA s con
    >= PC_N misure, e ci arriviamo entro PC_T_S (d / v). Chi sta solo sul bordo non la accende (decidono B1/S8/O2)."""
    if o["d"] / max(v, 0.3) > P["PC_T_S"]:
        return False
    if o.get("n_centro", 0) >= P["PC_N"]:
        return True                                                   # al centro del corridoio in >= 2 fotogrammi di fila
    return ("xa0" in o and abs(k) >= P["K_GIRA"] and in_sagoma_arco(o, P["HW"]) and o["n"] >= P["PC_N"] and o["eta_s"] >= P["PC_ETA"])


# ------------------------------------------------------------------------------------------------ decisione
def _proponi(best, azione, regola, motivo, decel=0.0, sterzo=None, oid=None):
    g = GRAVITA[azione]
    if best is None or g > GRAVITA[best["azione"]] or (g == GRAVITA[best["azione"]] and _ORDINE[regola] < _ORDINE[best["regola"]]):
        best = dict(azione=azione, decel=round(decel, 2), regola=regola, motivo=motivo, sterzo_lato=None, sterzo_m=0.0, oid=oid)
        if sterzo:
            best["sterzo_lato"], best["sterzo_m"] = sterzo
    elif sterzo and best["sterzo_lato"] is None and g <= GRAVITA[best["azione"]]:
        best["sterzo_lato"], best["sterzo_m"] = sterzo
        best["motivo"] += f" + sterzo {sterzo[0]} {sterzo[1]:.2f} m ({regola})"
    return best


def _lato_libero(o, lato_da, st, contati):
    """dall'altro lato del corridoio (rispetto a da dove entra o) c'e' spazio per spostarsi di 'quanto'? niente altro oggetto
    contato che entra da quel lato a +-3 m di distanza, e il margine dal muro di quel lato (se c'e') basta."""
    q, _ = penetrazione(o); serve = q + P["STERZO_MARGINE"]
    for b in contati:
        if b is o or abs(b["d"] - o["d"]) > 3.0:
            continue
        qb, lb = penetrazione(b)
        if lb == -lato_da and qb > -serve:
            return False
    m = st.get("margini") or (None, None)
    mm = m[1] if lato_da < 0 else m[0]
    return mm is None or mm >= serve


def scanso(o, contati, st, libero=None, strada=True):
    """spostamento laterale (m, + destra) che porta il corridoio 1,30 m fuori da o con 0,10 m di margine, dalla parte dove fra o e
    il prossimo oggetto/muro (a +-3 m di distanza) c'e' posto per tutto il corridoio; None se non c'e' o serve piu' di SCANSO_MAX."""
    hw = P["MEZZO_BICI"] + (P["PASSO_LIBERO"] if libero is None else libero)   # 06/12 (#15): varco di Daniele (sagoma 1,10 + 0,10 per lato = 1,30 m)
    opz = []
    for lato in (1, -1):
        sposta = (o["xr1"] + hw) if lato > 0 else (o["xr0"] - hw)
        if abs(sposta) > P["SCANSO_MAX"]:
            continue
        a, b = sposta - hw, sposta + hw
        if any(q is not o and abs(q["d"] - o["d"]) < 3.0 and q["xr1"] >= a and q["xr0"] <= b for q in contati):
            continue
        m = st.get("margini") or (None, None)
        mm = m[1] if lato > 0 else m[0]
        if mm is not None and mm + P["HW"] < abs(sposta) + hw:
            continue
        if strada and not strada_ok(st, o["d"], a, b):               # 08/12 (#5): mai verso il muretto, solo verso strada vista
            continue
        opz.append((abs(sposta), sposta))
    return min(opz)[1] if opz else None


def verso_centro_mondo(o, lato, ksig=2.0):
    """D031.3: velocita' VERA verso il centro del corridoio (m/s, tolti 2 sigma) di un oggetto a lato (lato -1 sx / +1 dx): la piu' bassa fra
    quella del CENTRO e quella del BORDO verso di noi (una traccia che salta fra due bici ferme vicine sposta il centro, non il bordo)."""
    vc = -lato * o.get("vm_lat", 0.0) - ksig * o.get("vm_lat_sig", 9.0)
    kb = "vm_lat0" if lato > 0 else "vm_lat1"                       # a destra il bordo verso di noi e' il sinistro (0)
    if kb in o:
        vc = min(vc, -lato * o.get(kb, 0.0) - ksig * o.get(kb + "_sig", 9.0))
    return vc


def c6_moto(o):
    """C6: (v_verso, sigma, gap) del bordo dell'oggetto rivolto al corridoio. v_verso > 0 = il bordo va verso il centro del corridoio
    (velocita' laterale PROPRIA, gia' senza la nostra imbardata: tracce_asmile.py); gap = distanza dal bordo del corridoio (<= 0 dentro)."""
    hw = P["HW"]
    if o["xr0"] + o["xr1"] >= 0:                                     # a destra: il bordo interno e' il sinistro (x0), entra se cala
        return -o.get("vx0", 0.0), o.get("sx0", 9.0), o["xr0"] - hw
    return o.get("vx1", 0.0), o.get("sx1", 9.0), -hw - o["xr1"]


def sorpasso(o, contati, st):
    """06/12 (#23, Daniele): spostamento laterale (m, + destra) per passare una persona con 0,60 m dal bordo bici, fino a 1,5 m.
    In STRADA solo a sinistra della persona (mai sorpasso a destra); su MARCIAPIEDE da entrambi i lati. Dal lato del sorpasso non
    deve venire nessuno contro (persona/veicolo con moto proprio verso di noi entro d + 8 m) ne' esserci altro a +-3 m."""
    hw = P["MEZZO_BICI"] + P["SORPASSO_LIBERO"]
    lati = (1, -1) if st.get("fondo") == "marciapiede" else (-1,)
    m = st.get("margini") or (None, None)
    opz = []
    for lato in lati:
        sposta = (o["xr1"] + hw) if lato > 0 else (o["xr0"] - hw)
        if (sposta > 0) != (lato > 0) and abs(sposta) > 0.05:
            sposta = 0.0                                             # gia' di lato a sufficienza: basta tenere la linea
        if abs(sposta) > P["SORPASSO_MAX"]:
            continue
        a, b = sposta - hw, sposta + hw
        bloccato = False
        for q in contati:
            if q is o or not (q["xr1"] >= a and q["xr0"] <= b):
                continue
            if abs(q["d"] - o["d"]) < 3.0:
                bloccato = True; break
            if q["cat"] in ("vulnerabile", "veicolo") and o["d"] <= q["d"] <= o["d"] + P["CONTRO_D_EXTRA"] and q["vp"] + 2 * q.get("vp_sig", 0.0) < -0.5:
                bloccato = True; break                               # qualcuno viene contro dall'altra parte
        if bloccato:
            continue
        mm = m[1] if lato > 0 else m[0]
        if mm is not None and mm + P["HW"] < abs(sposta) + hw:
            continue
        if not strada_ok(st, o["d"], a, b):                          # 08/12 (#5)
            continue
        opz.append((abs(sposta), sposta))
    return min(opz)[1] if opz else None


def _b3(best, o, d, k, sf, v, tl, contati, st, nome):
    """B3 (#5, #6, #14 + decisione di Daniele 06/12 "dipende: rallenti dolce e sterzata piano ok; se invece conviene fermarsi del tutto
    rallenta fino a fermarsi"): muro davanti mentre si sta curvando = la curva, mai emergenza. Lontano (oltre lo spazio di frenata):
    allerta. Dentro lo spazio di frenata: se dal lato verso cui si gira c'e' posto -> rallenta dolce + sterzo piano verso il lato
    libero; se non c'e' posto (fermarsi conviene) -> frena dolce fino a fermarsi a 1 m."""
    if d > sf:
        return _proponi(best, "allerta", "B3", f"{nome} davanti ma si sta curvando (k {k:+.2f})")
    lato = 1 if k > 0 else -1                                        # verso cui si gira (+ destra)
    # 14/12 v1.2.3: provato "frena dentro lo spazio di frenata anche in curva" (R2): sul giro delle correzioni 114254 rompe le correzioni
    # 5, 6, 7, 10 di Daniele del 05/12 (muro davanti in curva a 4-10 m = la curva: sterzo/rallenta) -> tolto, da decidere con Daniele.
    # Restano: la frenata "fino a fermi" di B3 quando non c'e' passaggio ora e' TENUTA (dopo()) e puo' diventare emergenza E3.
    # B3 resta come approvato il 06/12 (correzioni 5, 6, 14 di 114254): in curva la strada vista dritta davanti non dice dove si
    # passa (il controllo 'strada vista' del #5 08/12 qui toglieva il passaggio e faceva frenare fino a fermi in curva)
    sp = scanso(o, contati, st, strada=False)
    # 14/12 sterzo al contrario (§5.1, 6 casi su 27): il lato dello sterzo e' quello del PASSAGGIO LIBERO (segno di sp), non quello della curva in corso;
    # senza passaggio (sp None) nessuno sterzo: si rallenta/frena (D020, frenata nel tempo in dopo())
    if D1412:
        # D026 (Daniele 14/12 sera): «Asmile non deve voler andare da una parte: deve guardare il corridoio e da li' capire cosa fare». Il lato dello sterzo e' ALLONTANARSI
        # dall'ostacolo rispetto al corridoio CURVO (ostacolo a destra del centro del corridoio -> sterza a sinistra), non il passaggio libero lontano (14:33:50: il muro e'
        # a destra del corridoio curvo, Asmile doveva andare a SINISTRA). Se da quel lato non c'e' posto (sposta_ok) nessuno sterzo.
        xc = k * d * d / 2.0
        rel = 0.5 * (o["xr0"] + o["xr1"]) - xc
        lato_via = -1 if rel > 0 else 1                                 # + = destra: via dall'ostacolo
        sm_via = P["STERZO_MAX"]
        if abs(rel) < 0.05 or not sposta_ok(st, d, lato_via * sm_via):
            st_b3 = None; lato_txt = None
        else:
            st_b3 = (("dx" if lato_via > 0 else "sx"), sm_via); lato_txt = st_b3[0]
    else:
        sm = min(abs(sp), P["STERZO_MAX"]) if (sp is not None and (sp > 0) == (lato > 0)) else P["STERZO_MAX"]
        st_b3 = ("dx" if lato > 0 else "sx", sm); lato_txt = st_b3[0]
    # 14/12 dopo il giro con la v1.2.3 (Daniele: «non e' che in curva devi frenare a vacca»): frenava in ogni curva (15 frenate B3 su 34
    # in movimento) perche' in curva il muro davanti c'e' sempre. TOLTO il frena-in-curva della 9503: si frena solo se la curva porta
    # davvero contro il muro, cioe' nessun passaggio dal lato verso cui si gira e ci si ferma appena (ramo sotto, come il 06/12).
    if D1412 and False:
        # 14/12 sera (Daniele 9503 «frenare se il muro e' dentro lo spazio di frenata ... se durante una curva ci sto andando contro»;
        # prevale sulle correzioni 5, 6, 7, 10 del 05/12): muro al centro dentro lo spazio di frenata anche in curva = frena dolce fino
        # a fermi a 1 m, con lo sterzo piano verso dove si gira (tenuta e, se non basta, E3 come ogni frenata)
        a = a_necessaria(v, d - P["C_FERMI"], tl)
        return _proponi(best, "frena_dolce", "B3", f"{nome} davanti in curva dentro lo spazio di frenata ({d:.1f} <= {sf:.1f} m): frena",
                        min(max(a, P["A_INIZIO"]), P["A_PICCO"]), st_b3, oid=o.get("id"))
    if V127 and sp is None and not in_sagoma_arco(o) and scanso(o, contati, st, 0.0, strada=False) is None and d - P["C_FERMI"] <= v * tl + v * v / (2 * P["A_PICCO"]):
        # D028.3 (18:18:07 «piu' che rallentarmi mi ha fermato, e in ritardo»): se il percorso a curvatura costante NON porta contro
        # l'ostacolo (la curva lo allontana) niente "frena fino a fermi": rallenta; se RESTA nel corridoio curvo e si avvicina, dopo()
        # frena (D020). Se invece l'arco ci porta dritti contro (16:39:22, Daniele frena a 2,8 m/s2) si frena come sempre
        return _proponi(best, "rallenta", "B3", f"{nome} davanti in curva, niente passaggio: rallenta (frena se resta nel corridoio curvo e si avvicina)", P["A_RALLENTA"])
    if sp is None and scanso(o, contati, st, 0.0, strada=False) is None and d - P["C_FERMI"] <= v * tl + v * v / (2 * P["A_PICCO"]):
        if V128C and d > P["B3_SUBITO_D"]:
            # v1.2.8c (giri 16/12 16:39:15, 16:40:17, 16:44:22: vicolo che curva, muro "nell'arco" a 4,5-5 m, Daniele faceva la curva bene):
            # un fotogramma nell'arco non basta per fermare la bici. Rallenta; se RESTA nel corridoio curvo e si avvicina frena dopo() (D020)
            return _proponi(best, "rallenta", "B3", f"{nome} {d:.1f} m davanti in curva, niente passaggio: rallenta (frena se resta nel corridoio "
                            f"curvo e si avvicina, D020)", P["A_RALLENTA"], st_b3)
        # conviene fermarsi del tutto: nessun passaggio di lato e ormai ci si ferma appena con la frenata piena di Daniele
        a = a_necessaria(v, d - P["C_FERMI"], tl)
        return _proponi(best, "frena_dolce", "B3", f"{nome} davanti in curva, niente passaggio: frena fino a fermi", min(max(a, P["A_INIZIO"]), P["A_PICCO"]), oid=o.get("id"))
    if v > _interp(P["V_VARCO"], 1.30) + 0.1:                        # piu' veloci di Daniele in un passaggio da 1,30 m (10 km/h): rallenta dolce
        return _proponi(best, "rallenta", "B3", f"{nome} davanti in curva: rallenta dolce" + (f" e sterza piano {lato_txt} (passaggio)" if lato_txt else ", nessun passaggio: niente sterzo"),
                        P["A_RALLENTA"], st_b3)
    if st_b3 is None:
        return _proponi(best, "allerta", "B3", f"{nome} davanti in curva, nessun passaggio libero: niente sterzo (frena se resta nel corridoio curvo e si avvicina)")
    return _proponi(best, "sterzo_correzione", "B3", f"{nome} davanti in curva: sterza piano {lato_txt} (passaggio)", sterzo=st_b3)


def _e4(o, v, vp, st=None):
    """15/12 v1.2.7 E4 (D028.1): persona/bici/veicolo che CONVERGE nel corridoio vicino -> motivo (str) se e' emergenza, se no None.
    Tempi veri (Daniele 18:21:06 «valuta i tempi di reazione rispetto ai tempi di frenata»): si chiude a vr, per fermarsi servono
    spazio_arresto_vero(vr); l'emergenza parte entro quello + 0,5 m, e comunque entro 2 m (18:19:06: persone a 0,6-1,7 m in ripartenza)."""
    d = o["d"]
    vr = max(v - vp, 0.0)
    s_rel = spazio_arresto_vero(vr)
    if V127B:
        # D031.4: E4 guarda fin dove serve la frenata NORMALE di Daniele (0,9 s + v^2 / 2 x 0,8 m/s2, fermi 1 m prima): oltre lo spazio
        # dell'emergenza decide decidi() se basta la frenata proporzionale (E4P) o serve l'emergenza
        s_rel = vr * P["T_REAZ"] + vr * vr / (2 * P["A_PROP_MIN"]) + P["D_RES_E4"]
    lim = max(P["D_VICINO_V127"], s_rel + P["E4_ANTICIPO"])
    if d > lim:
        return None
    # storia credibile (come F5, rigioco 11/12: 'persona 1,8 m al centro' nata dal nulla a 12 km/h): arriva da piu' lontano o da un lato
    if not (o.get("da_lato") or o.get("d_primo", d) - d >= 0.5):
        return None
    veic = o["cat"] == "veicolo"
    if veic and not (o["n"] >= P["N_EMERG"] and o["eta_s"] >= P["ETA_EMERG_S"]):
        return None                                                  # veicolo: sempre la conferma dell'emergenza (auto parcheggiate vicine)
    if V127B:
        # D031.3 (9952): solo il moto proprio VERO (nel mondo), su abbastanza misure. Fermo (o non misurabile) = non converge mai
        pers_vicina = o.get("classe") == "persona" and d <= P["D_VICINO_V127"] and o["n"] >= P["E4_N_PERSONA"] \
            and abs(o.get("vx", 0.0)) >= P["E4_VX_KALMAN"]             # 15/12 sera: persona vicina che si muove (Kalman), vedi sotto
        if not pers_vicina:
            if o.get("vm_n", 0) < (P["E4_N_MONDO_VEICOLO"] if veic else P["E4_N_MONDO"]) or \
                    o.get("vm_salto", 0.0) > (P["E4_SALTO_VEICOLO"] if veic else P["E4_SALTO"]):
                return None
            vml, sl_ = o.get("vm_lat", 0.0), o.get("vm_lat_sig", 9.0)
            vmo, so_ = o.get("vm_lon", 0.0), o.get("vm_lon_sig", 9.0)
            if max(abs(vml) - P["E4_K_SIG"] * sl_, -vmo - P["E4_K_SIG"] * so_) < P["E4_V_PROPRIO"]:
                return None
    q, _ = penetrazione(o)
    if in_sagoma_arco(o) and q >= P["P_BORDO"]:
        # gia' al centro della nostra strada: emergenza solo se coi tempi veri non ci si ferma piu' prima di lei (+0,5 m); oltre 2 m
        # con la conferma dell'emergenza di sempre (3 misure in 0,4 s), entro 2 m bastano 2 misure
        # oltre 2 m al centro decide E1 come sempre (rigioco 11/12: auto/persone 'al centro' a 5-6 m a 10 km/h = corridoio/distanza, non
        # convergenza); entro 2 m: al centro in 2 fotogrammi di fila e tenuta anche al fotogramma prima (come l'emergenza E1)
        tp = (st or {}).get("tenuti_prima")
        conf = d <= P["D_VICINO_V127"] and o.get("n_centro", 99) >= 2 and (tp is None or o.get("id") in tp)
        # (16/12: provata la conferma alla prima misura per una persona entro 2 m: l'ombra di Daniele sul muro faceva emergenza, 14/12 16344/16382.
        #  Resta la v1.2.7: 2 fotogrammi al centro; alla prima misura frenano P1/SG, filtra non la scarta piu')
        if conf and vr >= P["E4_VR_MIN"] and d <= s_rel + P["E4_ANTICIPO"]:
            return f"al centro a {d:.1f} m, chiudo a {vr:.1f} m/s: arresto {'normale' if V127B else 'vero'} {s_rel:.1f} m"
        return None
    lato = cen_lato(o)                                               # sul bordo o di lato: entra nella sagoma prima che passiamo?
    gap = (o["xr0"] - P["MEZZO_BICI"]) if lato > 0 else (-P["MEZZO_BICI"] - o["xr1"])
    if gap > P["HW"] - P["MEZZO_BICI"] + P["FASCIA_VICINO"] or (d > P["D_VICINO_V127"] and not (o["n"] >= P["N_EMERG"] and o["eta_s"] >= P["ETA_EMERG_S"])):
        return None
    # moto di lato verso il centro: MISURATO (pendenza su >= 0,6 s del centro dell'oggetto, tolti 2 sigma: un'auto parcheggiata a cui
    # passo accanto non si sposta) oppure, solo per persona/bici, il Kalman della traccia giovane (>= 0,4 m/s, 3 misure: chi attraversa)
    vxt = 0.0
    if V127B:
        vxt = verso_centro_mondo(o, lato, P["E4_K_SIG"])              # D031.3: verso il centro, nel mondo (pendenza robusta), tolta 1 sigma
    elif o["eta_s"] >= P["C6_ETA"]:
        vxt = -lato * o.get("vx_p", 0.0) - 2 * o.get("vx_psig", 9.0)
    if (not V127B or (o.get("classe") == "persona" and d <= P["D_VICINO_V127"])) and not veic and o["n"] >= P["E4_N_PERSONA"]:
        # 15/12 sera (rigioco 18:13, D028.1 18:19:06 «persone che entrano molto vicine: emergenza»): per una PERSONA entro 2 m resta anche
        # il Kalman della traccia giovane (come stamattina): col solo moto nel mondo le persone delle 18:19:06 non facevano piu' E4.
        # Le bici ferme (9952) restano fuori: vale solo per la classe persona
        vxt = max(vxt, -lato * o.get("vx", 0.0) if -lato * o.get("vx", 0.0) >= P["E4_VX_KALMAN"] else 0.0)
    if vxt < (P["E4_VX_VEICOLO"] if veic else P["E4_VX"]):
        return None
    t_in, t_arr = max(gap, 0.0) / vxt, d / max(v, 0.1)
    if t_in <= t_arr + P["C6_T_MARGINE"]:
        return f"entra da {'dx' if lato > 0 else 'sx'} a {vxt:.1f} m/s fra {t_in:.1f} s, arriviamo fra {t_arr:.1f} s (arresto {'normale' if V127B else 'vero'} {s_rel:.1f} m)"
    return None


def _cc(best, contati, st, v, k):
    """D031.1 (9950, 11/12 14:46:27 «doveva centrare 001 nel corridoio corretto»): in CURVA, muri/auto/ostacoli fermi ACCANTO al percorso a
    curvatura costante (bordi xa0/xa1 rispetto all'arco) fra CC_D[0] e CC_D[1] m. Se la bici (1,10 m) ci passa (spostandosi al massimo di
    STERZO_MAX): niente frenata per loro (una frena_dolce per uno di loro diventa 'rallenta'); se un lato e' sotto il margine di S8
    (0,30 + 0,05 v) lo sterzo chiede di andare verso il centro del passaggio (i gradi li limita sterzo.py: 8, D029). Un ostacolo a cavallo
    del centro dell'arco = niente passaggio: decidono le regole di sempre. -> (best, ids degli oggetti accanto se c'e' passaggio, se no ())."""
    if v < P["V_STERZO_MIN"] or not (curva_tenuta(st) or abs(k) >= P["K_CURVA"]):
        return best, ()
    gap = {-1: None, 1: None}; ids = []
    for o in contati:
        if o["cat"] == "vulnerabile" or "xa0" not in o or not (P["CC_D"][0] <= o["d"] <= P["CC_D"][1]):
            continue
        a0, a1 = arco(o)
        if a0 < 0.0 < a1:
            return best, ()                                          # a cavallo del percorso: niente passaggio di lato
        lato = 1 if a0 >= 0.0 else -1
        g = (a0 - P["MEZZO_BICI"]) if lato > 0 else (-P["MEZZO_BICI"] - a1)   # dal bordo della BICI (sagoma 1,10 m)
        if g > 1.0:
            continue                                                 # lontano dal percorso: non conta
        gap[lato] = g if gap[lato] is None else min(gap[lato], g)
        ids.append(o.get("id"))
    gs, gd = gap[-1], gap[1]
    if gs is None and gd is None:
        return best, ()
    mmin = margine_min(v)
    if gs is not None and gd is not None:
        if gs + gd < 0.0:
            return best, ()                                          # la bici non ci sta: decidono le regole di sempre
        sp = 0.5 * (gd - gs) if min(gs, gd) < mmin else 0.0          # + = destra: al centro del passaggio
    else:
        g = gs if gs is not None else gd
        lato = -1 if gs is not None else 1
        if g < -P["STERZO_MAX"]:
            return best, ()                                          # entra troppo: non si scansa con lo sterzo
        sp = -lato * (mmin - g) if g < mmin else 0.0                 # via dal lato vicino
    sp = math.copysign(min(abs(sp), P["STERZO_MAX"]), sp)
    if V128B and abs(sp) > 0.05:
        # v1.2.8b (14/12 16340, rigioco): CC vede solo gli ostacoli sull'arco; se il lato verso cui sterzerebbe ha un muro MISURATO
        # (margini di S8) sotto il minimo, niente sterzo di CC: mai verso il muro
        mg = st.get("margini") or (None, None)
        verso = mg[0] if sp < 0 else mg[1]
        if verso is not None and verso + P["HW"] - P["MEZZO_BICI"] < margine_duro(v):
            sp = 0.0
    if best is None:
        best = dict(azione="niente", decel=0.0, regola="-", motivo="libero", sterzo_lato=None, sterzo_m=0.0, oid=None)
    txt = f"curva, accanto sx {'-' if gs is None else f'{gs:.2f}'} dx {'-' if gd is None else f'{gd:.2f}'} m dal bordo bici: c'e' passaggio"
    if best["azione"] == "frena_dolce" and best.get("oid") in ids:
        best.update(azione="rallenta", decel=P["A_RALLENTA"], motivo=best["motivo"] + f" | CC: {txt}, niente frenata (D031.1)")
    if abs(sp) > 0.05:
        # 15/12 sera, Daniele: «in questa v1.2.7 metti tutte le sterzate, poi ti dico io»: lo sterzo di CC e' ATTIVO (8 gradi / 35 A li tiene sterzo.py)
        best["sterzo_lato"], best["sterzo_m"] = ("dx" if sp > 0 else "sx"), round(abs(sp), 2)
        best["sterzo_da"] = "CC"
        if V128:                                                     # v1.2.8: gradi dal margine che manca al comodo, lato protetto
            gmin = min(g for g in (gs, gd) if g is not None)
            best["sterzo_gradi"] = gradi_margine(obiettivo_margine(mmin) - gmin)
            best["s8_lato"] = "sx" if (gd is None or (gs is not None and gs <= gd)) else "dx"
        if best["azione"] in ("niente", "allerta"):
            best.update(azione="sterzo_correzione", regola="CC", motivo=f"{txt}: sterza {best['sterzo_lato']} {abs(sp):.2f} m (margine {mmin:.2f})")
        else:
            best["motivo"] += f" + sterzo {best['sterzo_lato']} {abs(sp):.2f} m (CC: {txt})"
    return best, tuple(ids)


def _dentro_sagoma(o):
    """quanto l'oggetto entra nella sagoma della bici (m): il minimo fra bordi in camera e bordi sull'arco (curvatura costante)."""
    def q(a0, a1):
        return min(a1 + P["MEZZO_BICI"], P["MEZZO_BICI"] - a0) if (a1 + P["MEZZO_BICI"] > 0 and P["MEZZO_BICI"] - a0 > 0) else 0.0
    a0, a1 = arco(o)
    return min(q(o["xr0"], o["xr1"]), q(a0, a1))


def _senza_sterzo(best, contati, mbs, st, v, tl):
    """16/12 v1.2.8 SN (D038.4): lo sterzo NON e' disponibile (ombra, encoder non valido, canale spento) ma una regola chiedeva di
    passare di lato. Ostacolo nel corridoio (o nel percorso curvo) entro lo spazio di frenata -> frena_dolce fermi a 1 m (tenuta in
    dopo() finche' resta); fino a 1,5 x lo spazio di frenata -> rallenta. Margine laterale sotto MARGINE_DURO -> frena_dolce; sotto il
    minimo -> rallenta. Lo sterzo si toglie sempre."""
    sf = spazio_frenata(v)
    motivo = best["motivo"] + f" | sterzo non disponibile ({st.get('sterzo_motivo') or 'ombra'})"
    lato, sm = best["sterzo_lato"], best["sterzo_m"]
    best = dict(best, sterzo_lato=None, sterzo_m=0.0, sterzo_gradi=None, s8_lato=None)
    if V1210:                       # D050 (19/12, permanente): una sterzata non fatta non diventa una frenata
        if best["azione"] == "sterzo_correzione":
            best.update(azione="allerta", motivo=motivo)
        else:
            best["motivo"] = motivo
        return best
    vicino = None
    for o in contati:
        if o["d"] > P["B_ENTRO_SF"] * sf:
            continue
        dentro = penetrazione(o)[0] > 0 or ("xa0" in o and in_sagoma_arco(o, P["HW"]))
        if dentro and (vicino is None or o["d"] < vicino["d"]):
            vicino = o
    if vicino is not None and vicino["d"] <= sf:
        a = a_necessaria(v, vicino["d"] - P["C_FERMI"], tl)
        if GRAVITA[best["azione"]] < GRAVITA["frena_dolce"]:
            best.update(azione="frena_dolce", regola="SN", decel=round(min(max(a, P["A_INIZIO"]), P["A_PICCO"]), 2), oid=vicino.get("id"),
                        motivo=f"{vicino.get('classe', vicino['cat'])} {vicino['d']:.1f} m nel corridoio: era sterzo {lato} {sm:.2f} m, " + motivo)
        return best
    mb = min((x for x in mbs if x is not None), default=None)
    if mb is not None and mb < P["MARGINE_DURO"] and GRAVITA[best["azione"]] < GRAVITA["frena_dolce"]:
        best.update(azione="frena_dolce", regola="SN", decel=P["A_INIZIO"], oid=None,
                    motivo=f"margine {mb:.2f} m < {P['MARGINE_DURO']:.2f} senza sterzo: frena | " + motivo)
    elif GRAVITA[best["azione"]] < GRAVITA["rallenta"] and (vicino is not None or (mb is not None and mb < margine_min(v))):
        best.update(azione="rallenta", regola="SN", decel=P["A_RALLENTA"], motivo="senza sterzo: rallenta | " + motivo)
    elif best["azione"] == "sterzo_correzione":
        best.update(azione="allerta", motivo=motivo)
    else:
        best["motivo"] = motivo
    return best


def decidi(st):
    """-> dict(azione, decel, sterzo_lato ('sx'|'dx'|None), sterzo_m, regola, motivo)."""
    v, k = st["v"], st.get("k", 0.0)
    # latenza: 1,2 s da fermi col freno aperto; 0,3 s (solo l'aumento della pinza) se si sta GIA' frenando: decel misurata dalla ruota
    # >= 0,3 m/s2, oppure (06/12, #21) Asmile al passo prima stava gia' frenando (rallenta / frena_dolce / stop: pinza gia' in contatto)
    tl = P["T_LAT_IN_FRENATA"] if (st.get("a_mis", 0.0) >= 0.3 or st.get("frenando")) else P["T_LAT"]
    in_curva = abs(k) >= P["K_CURVA"]
    best = None
    occhio = []                                                       # C6: oggetti "da tenere d'occhio" (per il registro e il video)
    contati, scartati = [], []
    for o in st.get("oggetti", ()):
        ok, rid = filtra(o, st)
        if ok and V127 and o.get("classe") == "animale" and vicino_v127(o) and \
                (o["largo_fis"] > P["ANIMALE_LARGO_MAX"] or o.get("frac_muro", 0.0) >= P["FRAC_MURO_ANIMALE"]):
            o = dict(o, cat="struttura", classe="muro (letto animale)")    # D028 18:14:47: pezzo di muro vicino al centro, non un animale
        (contati if ok else scartati).append(o if ok else (o, rid))
    # L1: STOP
    L = st.get("linea_stop")
    if L and not L.get("ignora") and L["viste"] >= 2 and v > 0.3:
        a = a_necessaria(v, L["d"] - P["D_RES_STOP"], P["T_LAT_STOP"])
        if a >= P["A_INIZIO"]:
            best = _proponi(best, "stop_linea", "L1", f"STOP a {L['d']:.1f} m: decel {min(a, P['A_PICCO']):.2f}", min(a, P["A_PICCO"]))
        elif V1211 and P["STOP_RALL"] and L["d"] <= P["STOP_RALL_D"] and \
                a >= (P["STOP_RALL_A_TIENI"] if st.get("frenando") else P["STOP_RALL_A_MIN"]):
            # 5 (v1.2.11 STOP): linea confermata entro 12 m, la frenata L1 non serve ancora (decel < 0,68): rallenta dolce da adesso
            best = _proponi(best, "rallenta", "L1", f"STOP a {L['d']:.1f} m: rallenta (decel necessaria {a:.2f} < {P['A_INIZIO']:.2f})",
                            P["STOP_RALL_A"])
    # V1/V2: varco
    W = st.get("varco")
    if W and W.get("conferme", 0) >= P["VARCO_CONF"] and v > 0.3:
        w = W["larghezza"]
        if w < P["VARCO_STOP"] and V127 and in_curva and W["d"] > P["D_DRITTO"]:
            # D028.3 (18:19:16): in curva il "varco stretto" e' spesso il muro della curva: rallenta; se il muro resta nel corridoio curvo
            # e si avvicina frena B3 (dopo(), nel tempo); entro 2 m frena O3
            best = _proponi(best, "rallenta", "V1", f"varco {w:.2f} m < 1,10 a {W['d']:.1f} m in curva: rallenta (il muro lo giudica B3 nel tempo)", P["A_RALLENTA"])
        elif w < P["VARCO_STOP"]:
            a = a_necessaria(v, W["d"] - P["C_FERMI"], tl)
            if a >= P["A_INIZIO"] or W["d"] < spazio_frenata(v):
                best = _proponi(best, "frena_dolce", "V1", f"varco {w:.2f} m < 1,10 a {W['d']:.1f} m", min(max(a, P["A_INIZIO"]), P["A_PICCO"]))
        elif w < P["V_VARCO"][-1][0] and v > _interp(P["V_VARCO"], w) + 0.1:
            best = _proponi(best, "rallenta", "V2", f"varco {w:.2f} m a {W['d']:.1f} m: a {_interp(P['V_VARCO'], w) * 3.6:.0f} km/h",
                            P["A_RALLENTA"], (("dx" if W.get("centro", 0) > 0 else "sx"), min(abs(W.get("centro", 0)), P["STERZO_MAX"]))
                            if abs(W.get("centro", 0)) > 0.05 and sposta_ok(st, W["d"], math.copysign(min(abs(W.get("centro", 0)), P["STERZO_MAX"]), W.get("centro", 0))) else None)
    sf = spazio_frenata(v)
    for o in contati:
        q, lato = penetrazione(o)
        cat, d = o["cat"], o["d"]
        mobile = cat in ("vulnerabile", "veicolo")
        # 06/12 (#15): un veicolo il cui moto NON e' confermato (seguito < 2 s, o fermo) e' un ostacolo FERMO: si passa di lato se il
        # varco e' >= 1,30 m (B4), si rallenta per passare piano, si frena solo se non ci si passa (O1, fermi a 3 m)
        veic_fermo = cat == "veicolo" and (o["eta_s"] < P["VP_ETA_VEICOLO_S"] or abs(o["vp"]) - 2 * o.get("vp_sig", 0.0) < 0.5)
        if veic_fermo:
            mobile = False
        # 06/12 (#21): si sta GIA' frenando per questo oggetto -> resta solo la latenza dell'aumento della pinza
        tl_o = P["T_LAT_IN_FRENATA"] if o.get("id") in st.get("frena_per", ()) else tl
        dentro = q > 0
        centrale = dentro and q >= P["P_BORDO"]
        sagoma = o["xr0"] <= P["MEZZO_BICI"] and o["xr1"] >= -P["MEZZO_BICI"]
        vp = 0.0                                                    # moto proprio: solo da traccia matura, ridotto di 2 sigma
        if cat in ("vulnerabile", "veicolo") and o["eta_s"] >= (P["VP_ETA_VEICOLO_S"] if cat == "veicolo" else P["VP_ETA_S"]) and o["n"] >= P["VP_N"]:
            vp = math.copysign(max(abs(o["vp"]) - 2 * o.get("vp_sig", 0.0), 0.0), o["vp"])
        vr = max(v - vp, 0.0)                                       # velocita' di chiusura (fermi: la nostra)
        conf_e = o["n"] >= P["N_EMERG"] and o["eta_s"] >= P["ETA_EMERG_S"] and o.get("n_centro", 99) >= P["N_EMERG"]
        nome = f"{o.get('classe', cat)} {d:.1f} m"
        if V127 and cat in ("vulnerabile", "veicolo") and v >= P["E4_V_MIN"]:
            m4 = _e4(o, v, vp, st)
            if m4:
                if V127B and d > P["D_VICINO_V127"]:
                    # D031.4 (9953): se il tempo al contatto lo permette, frenata PROPORZIONALE come Daniele (0,8-1,5 m/s2), fermi ad
                    # almeno 1 m da chi converge con 0,9 s di reazione vera; emergenza solo se la frenata normale non basta. Entro 2 m resta
                    # EMERGENZA (D028.1 «persone molto vicine: emergenza»). Ogni fotogramma si rifa' il conto: se non basta piu', E4 emergenza
                    a4 = a_necessaria(max(v - vp, 0.0), d - P["D_RES_E4"], P["T_REAZ"])
                    if a4 <= P["A_PROP_MAX"]:
                        a4p = min(max(a4, P["A_PROP_MIN"]), P["A_PROP_MAX"])
                        best = _proponi(best, "frena_dolce", "E4P", f"{nome} converge: {m4} | c'e' tempo: frenata proporzionale {a4p:.2f} m/s2 (serve {a4:.2f})",
                                        a4p, oid=o.get("id"))
                        continue
                best = _proponi(best, "emergenza", "E4", f"{nome} converge: {m4}", P["A_EMERG"], oid=o.get("id"))
                continue
        # C6 (06/12 SUPER IMPORTANTE): a lato o che sta entrando, col bordo verso il corridoio che si muove DA SOLO verso di noi
        entra_c6 = False
        veic_mosso = cat == "veicolo" and o["eta_s"] >= P["VP_ETA_VEICOLO_S"] and abs(o["vp"]) - 2 * o.get("vp_sig", 0.0) >= 0.5
        if cat in ("vulnerabile", "veicolo") and o["eta_s"] >= P["C6_ETA"]:
            v_in, sg_in, gap_in = c6_moto(o)
            n_prima = st.get("c6_n", {}).get(o.get("id"), 0)            # misure "verso di noi" nell'ultimo secondo (fotogrammi prima)
            if V127B:
                # D031.3: il moto verso il corridoio e' quello VERO del centro dell'oggetto nel mondo (tolti ruota, giroscopio, sterzo),
                # non quello del bordo visto in camera; con meno di 3 misure (veicolo 4) non e' misurato
                verso_c = 1.0 if (o["xr0"] + o["xr1"]) < 0 else -1.0
                v_in, sg_in = verso_centro_mondo(o, -verso_c), 0.0         # gia' tolti 2 sigma (centro e bordo verso di noi)
                if o.get("vm_n", 0) < (P["E4_N_MONDO_VEICOLO"] if cat == "veicolo" else P["E4_N_MONDO"]):
                    v_in = -9.0
            misurato = v_in - 2 * sg_in >= P["C6_VX"]
            if V127 and not V127B and misurato:
                # D028.4 (18:25:34): il bordo di un'auto parcheggiata "entra" mentre le passo accanto: deve spostarsi TUTTO l'oggetto
                verso_c = 1.0 if (o["xr0"] + o["xr1"]) < 0 else -1.0
                misurato = verso_c * o.get("vx_p", 0.0) - 2 * o.get("vx_psig", 9.0) >= P["C6_VX_CENTRO"]
            ricorda = n_prima >= P["C6_N"] and gap_in <= 0.3              # entrato da poco (1 s): resta "che entra"
            fascia = P["C6_FASCIA_CONO"] if d < P["D_CONO"] else (P["C6_FASCIA"] if d <= P["D_SOLO_CORRIDOIO"] else 0.0)   # 08/12 (#2)
            if (misurato or ricorda) and gap_in <= fascia:
                v_in = max(v_in, 0.0)
                t_in = max(gap_in, 0.0) / max(v_in, 1e-3)
                t_arr = d / max(v, 0.3)
                entra_c6 = (gap_in <= 0.0 or t_in <= t_arr + P["C6_T_MARGINE"]) and (n_prima + misurato >= P["C6_N"])
                occhio.append(dict(id=o.get("id"), t_in=round(t_in, 1), v_in=round(v_in, 2), gap=round(gap_in, 2), entra=entra_c6, d=d, misurato=misurato))
                if entra_c6 and cat == "vulnerabile" and gap_in <= 0.0:
                    pass                                              # persona gia' nel corridoio: decide P1 (sorpasso / passa piano / frena)
                elif entra_c6 and cat == "veicolo" and not veic_mosso and (V127 or d < P["C6_D_MIN_VEICOLO"] or (veic_fermo and o.get("largo_tot", 0.0) >= 1.0)):
                    # 08/12 (114254 05:51.7 correzione 17): anche oltre 5 m, un'auto il cui moto lungo la via NON e' confermato (seguita
                    # < 2 s o ferma, come P4 e B4) e larga da auto (>= 1,0 m: un "veicolo" stretto 0,4-0,7 m che entra e' spesso una
                    # persona/bici scambiata, 173452 01:55.9) "entra" di lato solo perche' ci giriamo noi: tenuta d'occhio, niente freno
                    best = _proponi(best, "allerta", "C6", f"{nome} da tenere d'occhio" + (" (vicino: bordo non affidabile)" if d < P["C6_D_MIN_VEICOLO"] else " (ferma: si muove solo di lato)"))
                elif entra_c6 and v > 0.3:
                    vrc = max(v - max(vp, 0.0), 0.0)
                    pers = cat == "vulnerabile"
                    a = a_necessaria(vrc, d - (P["D_RES_PERSONA"] if pers else P["D_MOBILI"]), tl_o)
                    ttc = d / vrc if vrc > 0.05 else math.inf
                    ttc_s = P["TTC_PERSONA"] if pers else P["TTC_VEICOLO"]
                    cosa = "dentro il corridoio" if gap_in <= 0 else f"entra fra {t_in:.1f} s"
                    if a >= (P["A_PERSONA"] if pers else P["A_INIZIO"]) or ttc <= ttc_s:
                        best = _proponi(best, "frena_dolce", "C6", f"{nome} si muove verso di noi ({v_in:.1f} m/s di lato), {cosa}",
                                        min(max(a, P["A_INIZIO"]), P["A_PICCO"]), oid=o.get("id"))
                    elif (d <= P["LONTANO_X_SF"] * sf) if pers else (d / max(v, 0.3) <= P["C6_T_RALLENTA"]):
                        best = _proponi(best, "rallenta", "C6", f"{nome} si muove verso di noi ({v_in:.1f} m/s di lato), {cosa}", P["A_RALLENTA"])
                    else:
                        best = _proponi(best, "allerta", "C6", f"{nome} da tenere d'occhio: {cosa}")
                else:
                    best = _proponi(best, "allerta", "C6", f"{nome} da tenere d'occhio: entra fra {t_in:.1f} s")
        if entra_c6:
            mobile = True                                             # si sta muovendo: non e' un ostacolo fermo da scansare (B4)
        if V127 and not mobile and v > 0.3 and d <= P["D_DRITTO"] and centrale and in_sagoma_arco(o) \
                and abs(k) < P["K_GIRA"] and not girando_v127(st):
            # O3 (D028.2): muro/ostacolo fermo DRITTO davanti (non sto curvando, o sto raddrizzando) al centro della sagoma entro 2 m:
            # frena subito (niente "fermo da 1 s", niente "lontano"); frenata dolce piena se serve: l'emergenza la fanno E1/E3 come sempre
            a = a_necessaria(v, d - P["ESC_MARGINE"], P["T_REAZ"])
            best = _proponi(best, "frena_dolce", "O3", f"{nome} dritto davanti entro {P['D_DRITTO']:.0f} m: frena (decel {min(max(a, P['A_INIZIO']), P['A_PICCO']):.2f})",
                            min(max(a, P["A_INIZIO"]), P["A_PICCO"]), oid=o.get("id"))
            continue
        if curva_tenuta(st) and not entra_c6 and not in_sagoma_arco(o, P["HW"]):
            # AC (D028.4): curva tenuta e l'oggetto e' FUORI dal percorso a curvatura costante: accanto (auto parcheggiate, paletti,
            # muro esterno). Niente frenata: al massimo rallenta un poco e tieni la direzione
            if d <= sf and v > _interp(P["V_VARCO"], 1.30) + 0.1:
                best = _proponi(best, "rallenta", "AC", f"{nome} accanto alla curva (k {k:+.2f}): il corridoio passa, rallenta", P["A_RALLENTA"])
            else:
                best = _proponi(best, "allerta", "AC", f"{nome} accanto alla curva (k {k:+.2f}): il corridoio passa")
            continue
        if not dentro:
            # P4 taglia la traiettoria / A2 tenuto d'occhio
            if cat in ("vulnerabile", "veicolo") and o["eta_s"] >= P["CUTIN_ETA"]:
                verso = -lato                                       # da sx (lato -1) entra andando a destra (vx > 0)
                vx = o["vx"] * verso
                if V127B:                                           # D031.3: moto VERO nel mondo, tolti 2 sigma (non il Kalman apparente)
                    vx = verso_centro_mondo(o, lato)
                gap = -q
                # 06/12 (sera 173452 02:33-02:51, 12 frenate in piu'): un'auto PARCHEGGIATA a lato "si avvicina" di lato solo perche' ci
                # spostiamo noi verso di lei: un veicolo taglia la strada solo se il suo moto e' confermato; una persona solo se il moto
                # laterale supera anche quello apparente dovuto al nostro (0,6 m/s)
                taglia_ok = (not veic_fermo) if cat == "veicolo" else (vx >= (P["CUTIN_VX"] if V127B else P["CUTIN_VX_PERSONA"]))
                if vx >= P["CUTIN_VX"] and vr > 0.3 and taglia_ok:
                    t_in, t_arr = gap / vx, d / vr
                    if t_in <= P["CUTIN_T"] and abs(t_in - t_arr) <= 1.0:
                        best = _proponi(best, "frena_dolce", "P4", f"{nome} entra nel corridoio fra {t_in:.1f} s", P["A_INIZIO"])
                        continue
                if cat == "vulnerabile" and gap < P["P5_GAP"] and vr > 0.3 and d <= sf:
                    best = _proponi(best, "rallenta", "P5", f"{nome} a lato a {gap:.2f} m dal corridoio", P["A_RALLENTA"])
                    continue
                # P6 (06/12, sera 171330 09:20): ciclista/veicolo che viene CONTRO a lato, vicino al corridoio, e si incrocia presto
                if vp <= -P["V_CONTRO"] and gap < P["GAP_CONTRO"] and vr > 0.3 and d / vr <= P["TTC_CONTRO"]:
                    best = _proponi(best, "rallenta", "P6", f"{nome} viene contro a lato ({-vp:.1f} m/s) a {gap:.2f} m dal corridoio", P["A_RALLENTA"])
                    continue
                if gap < 1.0:
                    best = _proponi(best, "allerta", "A2", f"{nome} a lato")
            continue
        # E1 / E2: emergenza solo se serve davvero. 08/12 (#4, f2246 'collisione con muri 4.8 m' falsa): un FERMO (muro, auto ferma,
        # palo) ad almeno 4 m con un passaggio verso STRADA vista e' "scansabile" (E1 lo dice da sempre): decide B4 (sterzo)
        scansabile = (not mobile or abs(vp) < 0.5) and not entra_c6 and d >= P["SCANSO_D_MIN"] and scanso(o, contati, st) is not None
        if sagoma and centrale and conf_e and not scansabile:
            a_dolce = a_necessaria(max(v - max(vp, -2.0), 0.0), d - 0.5, tl_o)   # evitare la collisione: fermi a 0,5 m
            # 10/12 (v1.2 corretta, 151327 08:39.2): l'EMERGENZA vuole l'oggetto TENUTO anche al fotogramma prima. Un oggetto che 0,2 s
            # prima un filtro dava per falso (F4: stereo vicino finto sul fianco di un furgone in curva stretta) frena con O1/P2 (fino a
            # 1,6 m/s2), non con l'emergenza; se resta, al passo dopo e' tenuto due volte di fila e l'emergenza parte
            tp = st.get("tenuti_prima")
            gia_tenuto = not V12C or tp is None or o.get("id") in tp
            if a_dolce > P["A_PICCO"] and gia_tenuto:
                if (cat != "struttura" and not V127) or (V127 and (mobile or (cat != "struttura" and not girando_v127(st)))):
                    best = _proponi(best, "emergenza", "E1", f"collisione con {nome}: dolce non basta ({a_dolce:.1f})", P["A_EMERG"], oid=o.get("id"))
                    continue
                curva_in_corso = in_curva or abs(k) >= P["K_GIRA"] or abs(st.get("dsterzo_dps", 0.0)) >= P["DSTERZO_GIRA"]
                if V127:
                    curva_in_corso = girando_v127(st)                  # D028.2: manubrio che torna dritto col muro al centro = muro dritto
                if o["eta_s"] >= P["MURO_ETA_S"] and not curva_in_corso:
                    rid = "E2" if st.get("k_recente", 0.0) >= P["K_CURVA"] else "E1"
                    best = _proponi(best, "emergenza", rid, ("meta' curva dritti contro " if rid == "E2" else "collisione con ") + f"{nome}", P["A_EMERG"], oid=o.get("id"))
                    continue
                if curva_in_corso:                            # #5, #6, #14: si sta curvando -> il muro davanti e' la curva: mai emergenza
                    best = _b3(best, o, d, k, sf, v, tl, contati, st, nome)
                    continue
        bloccato = dentro and not centrale and mobile and not _lato_libero(o, lato, st, contati)   # persona/auto sul bordo e niente posto dall'altra parte
        # 08/12 (#6, f2450 persone sulle strisce): dentro il corridoio e lo ATTRAVERSA verso l'altro lato -> come al centro
        vxp, vxs = o.get("vx_p", 0.0), o.get("vx_psig", 9.0)
        attraversa = (cat == "vulnerabile" and o["eta_s"] >= P["C6_ETA"] and abs(vxp) - 2 * vxs >= P["ATTRAVERSA_VX"]
                      and (vxp > 0) == (lato < 0))
        forte = centrale or (cat == "vulnerabile" and q >= P["P_PERSONA"]) or attraversa
        # 06/12 (#16): persona sul BORDO (entra < 0,45 m), che non taglia verso il centro, senza posto dall'altra parte: si passa PIANO
        # (rallenta), non si frena; si frena solo se e' gia' a 3 m + 0,5 (distanza di Daniele dietro una persona)
        # 08/12: "taglia verso il centro" con la velocita' laterale ROBUSTA (pendenza su 1,5 s tolti 2 sigma, come C6/attraversa), non col
        # Kalman a guadagni fissi che sfarfalla (114254 05:47.6 correzione 16: persona sul bordo 0,28 m frenata a 6,6 m per un vx di rumore)
        taglia = mobile and o["eta_s"] >= P["CUTIN_ETA"] and (vxp * (-lato) - 2 * vxs) >= P["CUTIN_VX"]
        if mobile and not forte and (bloccato or o.get("id") in st.get("frena_per", ())) and not taglia and d > P["D_MOBILI"] + 0.5:
            best = _proponi(best, "rallenta", "P1", f"{nome} sul bordo, niente posto di lato: passa piano", P["A_RALLENTA"], oid=o.get("id"))
            continue
        if mobile and (forte or bloccato or o.get("id") in st.get("frena_per", ())):
            if vr <= P["V_ALLONTANA"] and o["eta_s"] >= P["VP_ETA_S"]:
                if d < max(P["GAP_MIN_M"], v * P["GAP_MIN_S"]):
                    best = _proponi(best, "frena_dolce", "P3", f"{nome} davanti troppo vicino", P["A_INIZIO"])
                else:
                    best = _proponi(best, "allerta", "A1", f"{nome} va come noi")
                continue
            if cat == "vulnerabile" and not entra_c6:
                if attraversa:
                    vr = max(v, 0.0)                                  # attraversa: la sua velocita' lungo la via non ci aiuta
                # 06/12 (#23): persona davanti. Margine per passare -> sorpasso rallentando prima (in strada mai a destra); se no:
                # lontana = tenuta d'occhio, frenata dolce solo quando serve (fermi a 2,5 m con la frenata piena, o TTC di Daniele)
                sp = sorpasso(o, contati, st) if (d >= P["SORPASSO_D_MIN"] and not attraversa) else None
                if sp is not None:
                    vv = _interp(P["V_VARCO"], 1.30)
                    frena = v > vv + 0.1 and d <= P["LONTANO_X_SF"] * sf
                    lato_s = "dx" if sp > 0 else "sx"
                    best = _proponi(best, "rallenta" if frena else ("sterzo_correzione" if abs(sp) > 0.05 else "allerta"), "P1",
                                    f"{nome} davanti: sorpassa a {lato_s} ({st.get('fondo', 'strada')}) sposta {abs(sp):.2f} m",
                                    P["A_RALLENTA"] if frena else 0.0, (lato_s, abs(sp)) if abs(sp) > 0.05 else None)
                    continue
                if D1412 and not attraversa and vr > 0.05:
                    best = _segui(best, o, d, v, vr, P["D_RES_PERSONA"], tl_o, nome)
                a = a_necessaria(vr, d - P["D_RES_PERSONA"], tl_o)
                ttc = d / vr if vr > 0.05 else math.inf
                gia = o.get("id") in st.get("frena_per", ())
                # attraversa davanti (08/12 #6): si frena come Daniele per lasciarla passare appena la decel arriva a 0,68 (non 1,6:
                # quella e' per chi cammina nel nostro verso e si puo' sorpassare)
                if a >= P["A_PERSONA"] or ttc <= P["TTC_PERSONA"] or ((gia or attraversa) and a >= P["A_INIZIO"]):
                    best = _proponi(best, "frena_dolce", "P1", f"{nome} nel corridoio: decel {min(max(a, P['A_INIZIO']), P['A_PICCO']):.2f}",
                                    min(max(a, P["A_INIZIO"]), P["A_PICCO"]), oid=o.get("id"))
                elif V127 and centrale and d <= P["P1_LONTANA_D"] and v > _interp(P["V_VARCO"], 1.30) + 0.1:
                    # D028.6 (9901): persona al centro lontana: rallenta e passale piano a lato
                    best = _proponi(best, "rallenta", "P1", f"{nome} al centro: rallenta e passa piano a lato", P["A_RALLENTA"])
                else:
                    best = _proponi(best, "allerta", "P1", f"{nome} nel corridoio: tenuta d'occhio")
                continue
            if D1412 and vr > 0.05:
                best = _segui(best, o, d, v, vr, P["D_MOBILI"], tl_o, nome)
            a = a_necessaria(vr, d - P["D_MOBILI"], tl_o)
            ttc = d / vr if vr > 0.05 else math.inf
            ttc_s = P["TTC_PERSONA"] if cat == "vulnerabile" else P["TTC_VEICOLO"]
            if a >= P["A_INIZIO"] or ttc <= ttc_s:
                rid = "P1" if cat == "vulnerabile" else "P2"
                best = _proponi(best, "frena_dolce", rid, f"{nome} nel corridoio: decel {min(max(a, P['A_INIZIO']), P['A_PICCO']):.2f}",
                                min(max(a, P["A_INIZIO"]), P["A_PICCO"]), oid=o.get("id"))
            else:
                best = _proponi(best, "allerta", "A1", f"{nome} nel corridoio, lontano")
            continue
        if not centrale:
            # B1 / B2: sul bordo -> correzione di sterzo leggera dal lato libero, niente freno
            quanto = min(q + P["STERZO_MARGINE"], P["STERZO_MAX"])
            libero_b = _lato_libero(o, lato, st, contati) and sposta_ok(st, d, quanto if lato < 0 else -quanto)
            if V123 and not mobile and cat == "statico" and o.get("classe") in P["PALETTI"] and sagoma and d <= sf \
                    and o["n"] >= P["N_EMERG"] and o["eta_s"] >= P["ETA_EMERG_S"] \
                    and (D1412 or not libero_b or not sterzo_in_tempo(v, d, quanto)):
                # 14/12 sera (Daniele 9501 «frenare sempre», prevale sul 05/12 #11): paletto davanti nel corridoio = frena SEMPRE, anche
                # se lo sterzo farebbe in tempo; lo sterzo dal lato libero resta come aiuto
                # 14/12 (R2/R5 O2, 9017 9021 9024 9044): un paletto/transenna DENTRO la sagoma della bici entro lo spazio di frenata: lo
                # sterzo da solo (0,1-0,5 m a 2-3 m) non basta e la posizione laterale col corridoio storto non e' sicura -> frena dolce
                # (fermi a 1 m), + sterzo dal lato libero se c'e'
                a = a_necessaria(v, d - P["C_FERMI"], tl_o)
                best = _proponi(best, "frena_dolce", "O2", f"{nome} dentro la sagoma sul bordo {'sx' if lato < 0 else 'dx'}: frena",
                                min(max(a, P["A_INIZIO"]), P["A_PICCO"]), ("dx" if lato < 0 else "sx", quanto) if libero_b else None, oid=o.get("id"))
                continue
            if V128 and not mobile and sagoma and _dentro_sagoma(o) >= P["O2_SAGOMA_DENTRO"] and d <= spazio_arresto_vero(v) and v > 0.5 \
                    and o["h_top"] >= 0.5 and (d <= P["D_VICINO_V127"] or (o["n"] >= P["N_EMERG"] and o["eta_s"] >= P["ETA_EMERG_S"])) \
                    and (not libero_b or not sterzo_in_tempo(v, d, quanto)):
                # 16/12 spigolo 10:33:57 (D020.2 «se non c'e' margine per sterzare: frenare»; D038.5): ostacolo fermo DENTRO la sagoma della
                # bici sul bordo, entro lo spazio d'arresto vero, e lo sterzo non lo sposta in tempo -> FRENA (tenuta finche' resta nel
                # corridoio) e sterza dal lato libero se c'e'
                a = a_necessaria(v, d - P["ESC_MARGINE"], tl_o)
                best = _proponi(best, "frena_dolce", "O2", f"{nome} dentro la sagoma sul bordo {'sx' if lato < 0 else 'dx'}: lo sterzo non basta, frena",
                                min(max(a, P["A_INIZIO"]), P["A_PICCO"]), ("dx" if lato < 0 else "sx", quanto) if libero_b else None, oid=o.get("id"))
                continue
            if V123 and d > P["B_ENTRO_SF"] * sf:
                # 14/12 (R1): oltre 1,5 x lo spazio di frenata non si sposta (muri lontani 8-14 m: la via che gira)
                best = _proponi(best, "allerta", "B1", f"{nome} sul bordo {'sx' if lato < 0 else 'dx'}, lontano ({d:.1f} m > 1,5 x {sf:.1f}): niente sterzo")
                continue
            if V1211 and P["B1V"] and cat == "veicolo" and not mobile and d <= P["LONTANO_X_SF"] * sf and v > _interp(P["V_VARCO"], 1.30) + 0.1:
                # 4 (furgone fermo 135 s): veicolo FERMO sul bordo entro 1,5 x spazio di frenata, piu' veloci di 10 km/h: si passa piano
                # (rallenta, come B4 per i veicoli al centro) e si sterza dal lato libero se c'e'
                best = _proponi(best, "rallenta", "B1", f"{nome} fermo sul bordo {'sx' if lato < 0 else 'dx'}: rallenta" +
                                (f" e sterza {quanto:.2f} m" if libero_b else ", niente spazio di lato"), P["A_RALLENTA"],
                                ("dx" if lato < 0 else "sx", quanto) if libero_b else None, oid=o.get("id"))
            elif libero_b:
                rid = "B2" if (in_curva and not mobile) else "B1"
                best = _proponi(best, "sterzo_correzione", rid, f"{nome} sul bordo {'sx' if lato < 0 else 'dx'}: sterzo {quanto:.2f} m",
                                sterzo=("dx" if lato < 0 else "sx", quanto))
            else:
                best = _proponi(best, "allerta", "A1", f"{nome} sul bordo, niente spazio dall'altro lato")
            continue
        # B4 (R6, #15, #17): fermo al centro ma c'e' un passaggio libero a lato -> passa di lato con lo sterzo (+ rallenta se vicino e
        # non e' un muro: i muri lontani al centro sono la via che gira, #4)
        if (not mobile or abs(vp) < 0.5) and not entra_c6:
            sp = scanso(o, contati, st); stretto = False
            if sp is None and cat != "struttura":
                sp = scanso(o, contati, st, 0.0); stretto = sp is not None   # 06/12 (#15): varco 1,10-1,30 m: ci si passa, PIANO
            if sp is not None and d >= P["SCANSO_D_MIN"] and (not V123 or d <= P["B_ENTRO_SF"] * sf):     # 14/12 (R1): entro 1,5 x sf
                if V128 and d <= sf and o.get("classe") in P["PALETTI"]:
                    # 16/12 10:38:12 (D038.5, 9501 «paletto: frena sempre»): paletto al centro dentro lo spazio di frenata, o sterzo che non
                    # sposta in tempo -> FRENA (fermi a 1 m) e sterza insieme verso il passaggio
                    a = a_necessaria(v, d - P["C_FERMI"], tl_o)
                    best = _proponi(best, "frena_dolce", "O2", f"{nome} al centro, passaggio a {'dx' if sp > 0 else 'sx'}: frena e sterza "
                                    f"({'paletto' if o.get('classe') in P['PALETTI'] else 'lo sterzo non basta'})",
                                    min(max(a, P["A_INIZIO"]), P["A_PICCO"]), ("dx" if sp > 0 else "sx", abs(sp)), oid=o.get("id"))
                    continue
                vv = _interp(P["V_VARCO"], 1.10 if stretto else 1.30)
                frena = v > vv + 0.1 and cat != "struttura" and d <= P["LONTANO_X_SF"] * sf
                best = _proponi(best, "rallenta" if frena else "sterzo_correzione", "B4",
                                f"{nome} al centro, passaggio a {'dx' if sp > 0 else 'sx'}: sposta {abs(sp):.2f} m",
                                P["A_RALLENTA"] if frena else 0.0, ("dx" if sp > 0 else "sx", abs(sp)))
                continue
        # fermo al centro del corridoio
        o1v = V1211 and cat == "veicolo" and not mobile and o["n"] >= P["O1V_N"] and o["eta_s"] >= P["O1V_ETA"]
        if o1v and girando_v127(st) and o.get("n_centro", 0) < P["O1V_N"]:
            o1v = False                                               # 12: in curva vale solo se RESTA al centro del corridoio curvo (3 fotogrammi di fila)
        if V127 and not o1v:
            if (cat == "struttura" or not mobile) and girando_v127(st):     # D020.4/D028.3: ogni ostacolo fermo in curva si giudica nel tempo
                best = _b3(best, o, d, k, sf, v, tl, contati, st, nome)
                continue
        elif cat == "struttura" and (in_curva or abs(k) >= P["K_GIRA"] or abs(st.get("dsterzo_dps", 0.0)) >= P["DSTERZO_GIRA"]):
            best = _b3(best, o, d, k, sf, v, tl, contati, st, nome)
            continue
        if o1v:
            # 4/12 (giro 19/12 18:05: furgone 135 s, auto ferma 245 s): veicolo FERMO al centro, traccia confermata: si rallenta gia' quando
            # per restare a 3 m serve >= 0,30 m/s2 (Daniele ~0,5 da 10 m), si frena da 0,68 (O1) anche oltre 1,5 x lo spazio di frenata
            a = a_necessaria(v, d - P["D_MOBILI"], tl)
            if a >= P["A_INIZIO"]:
                best = _proponi(best, "frena_dolce", "O1", f"{nome} fermo al centro: decel {min(a, P['A_PICCO']):.2f}", min(max(a, P["A_INIZIO"]), P["A_PICCO"]), oid=o.get("id"))
            elif a >= P["O1V_A"]:
                best = _proponi(best, "rallenta", "O1", f"{nome} fermo al centro: rallenta (decel per restare a 3 m {a:.2f})", P["A_RALLENTA"], oid=o.get("id"))
            else:
                best = _proponi(best, "allerta", "A1", f"{nome} fermo al centro" + (" lontano" if d > P["LONTANO_X_SF"] * sf else ""))
            continue
        if d > P["LONTANO_X_SF"] * sf:
            best = _proponi(best, "allerta", "A1", f"{nome} lontano")
            continue
        if cat == "struttura" and (d > sf or o["eta_s"] < P["MURO_ETA_S"]):
            best = _proponi(best, "allerta", "A1", f"{nome} davanti: muro non ancora contro (S2)")
            continue
        a = a_necessaria(v, d - (P["D_MOBILI"] if cat == "veicolo" else P["C_FERMI"]), tl)   # dietro un'auto ferma: 3 m (Daniele 04/12)
        if a >= P["A_INIZIO"] and V128C and cat == "struttura" and P["O1_MURO_RALLENTA_D"] < d <= P["O1_MURO_RALLENTA_DMAX"] \
                and a < P["O1_MURO_RALLENTA_A"]:
            # v1.2.8c (giri 16/12 16:39:09, 16:39:28, 16:40:15: muro in fondo alla via a 6-7 m, Daniele gira senza frenare): rallenta;
            # entro 4 m (o se la decel che serve sale a 1,3) frena come prima, O3 entro 2 m resta
            best = _proponi(best, "rallenta", "O1", f"{nome} al centro a {d:.1f} m: rallenta (decel per fermarsi {a:.2f}; frena entro "
                            f"{P['O1_MURO_RALLENTA_D']:.0f} m)", P["A_RALLENTA"], oid=o.get("id"))
        elif a >= P["A_INIZIO"]:
            best = _proponi(best, "frena_dolce", "O1", f"{nome} al centro: decel {min(a, P['A_PICCO']):.2f}", min(max(a, P["A_INIZIO"]), P["A_PICCO"]), oid=o.get("id"))
        else:
            best = _proponi(best, "allerta", "A1", f"{nome} al centro")
    # C7 (08/12, Daniele C 171444 00:35.6): persona/bici VICINA nella zona cieca della stereo (una camera sola: niente distanza)
    for q in st.get("cieca") or ():
        nome = f"persona vicina a {q['lato']} (zona senza stereo)"
        entra = q["eta_s"] >= P["C7_ETA"] and q["v_px"] >= P["C7_V_PX"]
        if v > 0.3 and q["nel_corridoio"] and entra:
            best = _proponi(best, "frena_dolce", "C7", f"{nome}: entra ({q['v_px']:.0f} px/s) e il suo bordo e' nel corridoio a 2,5 m", P["A_INIZIO"])
        elif v > 0.3 and entra:
            best = _proponi(best, "rallenta", "C7", f"{nome} che entra ({q['v_px']:.0f} px/s verso il centro): rallenta pronta", P["A_RALLENTA"])
        else:
            best = _proponi(best, "allerta", "C7", f"{nome}: tenuta d'occhio")
    # X1 (08/12, #6 f2450): persone sulle STRISCE davanti -> precedenza: fermi prima delle strisce (o a 2,5 m dalla persona)
    SP = st.get("strisce")
    if SP and v > 0.3 and SP["d"] <= P["X1_D_MAX"]:
        for o in contati:
            if o["cat"] != "vulnerabile" or not (SP["d"] - 2.0 <= o["d"] <= SP["d_lontano"] + 1.5):
                continue
            if o["xr1"] < -P["HW"] - P["X1_LAT"] or o["xr0"] > P["HW"] + P["X1_LAT"]:
                continue
            v_in, sg_in, gap_in = c6_moto(o)
            if gap_in > 0 and o["eta_s"] >= P["C6_ETA"] and v_in + 2 * sg_in < -P["C6_VX"]:
                continue                                              # fuori dal corridoio e se ne va: ha gia' attraversato
            if V12C:                                                  # 10/12 X1 ristretta (vedi X1_VX, X1_VISTE)
                if o.get("classe") not in ("persona", "bici") or SP.get("viste", P["X1_VISTE"]) < P["X1_VISTE"]:
                    continue
                if o["n"] >= P["VP_N"] and o["eta_s"] >= P["VP_ETA_S"] and \
                        abs(o.get("vx_p", 0.0)) - 2 * o.get("vx_psig", 9.0) < P["X1_VX"] and v_in - 2 * sg_in < P["C6_VX"]:
                    continue                                          # seguita bene e NON attraversa: ferma o lungo la via
            fermo_a = SP["d"] - 0.5 if SP["d"] >= 1.0 else o["d"] - P["D_RES_PERSONA"]
            a = a_necessaria(v, fermo_a, tl)
            nome = f"{o.get('classe', 'persona')} {o['d']:.1f} m sulle strisce ({SP['d']:.1f} m)"
            if V12D:                                                  # 10/12 mattina: X1 a tempo/distanza (vedi X1_ESCE)
                t_arr = o["d"] / max(v, 0.3)
                if gap_in > 0:                                        # di lato: conta solo se si muove verso il corridoio ed entra prima di noi
                    fascia = P["C6_FASCIA_CONO"] if o["d"] < P["D_CONO"] else (P["C6_FASCIA"] if o["d"] <= P["D_SOLO_CORRIDOIO"] else 0.0)
                    vv = v_in - 2 * sg_in
                    if not (o["eta_s"] >= P["C6_ETA"] and vv >= P["C6_VX"] and gap_in <= fascia and gap_in / vv <= t_arr + P["C6_T_MARGINE"]):
                        best = _proponi(best, "allerta", "X1", f"{nome}: di lato, tenuta d'occhio")
                        continue
                else:                                                 # dentro: il suo moto di lato e' misurato?
                    vxp, vxs = o.get("vx_p", 0.0), o.get("vx_psig", 9.0)
                    vv = abs(vxp) - 2 * vxs
                    if o["eta_s"] >= P["C6_ETA"] and vv >= P["X1_VX"]:    # attraversa (come P1/C6: >= 0,6 s): lo lascia prima che arriviamo?
                        manca = (P["HW"] + P["X1_ESCE"] - o["xr0"]) if vxp > 0 else (o["xr1"] + P["HW"] + P["X1_ESCE"])
                        if manca / vv + P["C6_T_MARGINE"] <= t_arr:
                            best = _proponi(best, "allerta", "X1", f"{nome}: esce a {'dx' if vxp > 0 else 'sx'} fra {manca / vv:.1f} s, "
                                            f"arriviamo fra {t_arr:.1f} s: tenuta d'occhio")
                            continue
                    else:                                             # traccia GIOVANE, moto di lato non ancora misurato (105/106):
                        ttc = fermo_a / max(v, 0.05)                  # come P1 per una persona nel corridoio: frena solo a 1,6 o TTC 1,5 s
                        if a >= P["A_PERSONA"] or ttc <= P["TTC_PERSONA"]:
                            best = _proponi(best, "frena_dolce", "X1", f"{nome}: vicina, fermi prima delle strisce (decel {min(a, P['A_PICCO']):.2f})",
                                            min(max(a, P["A_INIZIO"]), P["A_PICCO"]), oid=o.get("id"))
                        elif o["d"] <= P["D_SOLO_CORRIDOIO"] and SP["d"] / max(v, 0.3) <= P["C6_T_RALLENTA"]:
                            best = _proponi(best, "rallenta", "X1", f"{nome}: appena vista, rallenta dolce", P["A_RALLENTA"])
                        else:
                            best = _proponi(best, "allerta", "X1", f"{nome}: appena vista (moto non ancora misurato), tenuta d'occhio")
                        continue
                if a >= P["A_INIZIO"]:
                    best = _proponi(best, "frena_dolce", "X1", f"{nome}: precedenza, fermi prima delle strisce (decel {min(a, P['A_PICCO']):.2f})",
                                    min(max(a, P["A_INIZIO"]), P["A_PICCO"]), oid=o.get("id"))
                elif SP["d"] / max(v, 0.3) <= P["C6_T_RALLENTA"]:
                    best = _proponi(best, "rallenta", "X1", f"{nome}: precedenza, rallenta", P["A_RALLENTA"])
                else:
                    best = _proponi(best, "allerta", "X1", f"{nome}: tenuta d'occhio")
                continue
            if a >= P["A_INIZIO"]:
                best = _proponi(best, "frena_dolce", "X1", f"{nome}: precedenza, fermi prima delle strisce", min(max(a, P["A_INIZIO"]), P["A_PICCO"]), oid=o.get("id"))
            elif SP["d"] / max(v, 0.3) <= P["C6_T_RALLENTA"]:
                best = _proponi(best, "rallenta", "X1", f"{nome}: precedenza, rallenta", P["A_RALLENTA"])
            else:
                best = _proponi(best, "allerta", "X1", f"{nome}: tenuta d'occhio")
    # MISTO (10/12, v1.2 corretta, 173452 05:01.7): macchia persona/bici in parte veicolo, larga da auto -> anche la frenata del veicolo (P2)
    if V12C and v > 0.3:
        for o in contati:
            if o["cat"] != "vulnerabile" or o.get("q_veicolo", 0.0) < P["MISTO_Q"] or o["d"] < P["MISTO_D"] \
                    or o.get("largo_tot", o["largo_fis"]) < P["MISTO_LARGO"]:
                continue
            q, _ = penetrazione(o)
            if q < P["P_BORDO"] or not (o["xr0"] <= P["MEZZO_BICI"] and o["xr1"] >= -P["MEZZO_BICI"]):
                continue
            tl_o = P["T_LAT_IN_FRENATA"] if o.get("id") in st.get("frena_per", ()) else tl
            a = a_necessaria(v, o["d"] - P["D_MOBILI"], tl_o)
            if a >= P["A_INIZIO"] or o["d"] / v <= P["TTC_VEICOLO"]:
                best = _proponi(best, "frena_dolce", "P2", f"{o.get('classe', 'macchia')} {o['d']:.1f} m mista con veicolo ({o['q_veicolo']:.0%}) al "
                                f"centro: frena come per un veicolo, decel {min(max(a, P['A_INIZIO']), P['A_PICCO']):.2f}",
                                min(max(a, P["A_INIZIO"]), P["A_PICCO"]), oid=o.get("id"))
    # V3 (08/12, #7 f2374): veicolo che viene CONTRO in una via stretta -> rallenta e accosta a destra (come Daniele)
    v3_ids = set()
    S = [q for q in (st.get("strada") or ()) if 3.0 <= q[0] <= 8.0]
    larga = min((q[1] + q[2] for q in S), default=None)
    if larga is not None and larga < P["VIA_STRETTA"] and v > 0.3:
        prima = st.get("v3_prima", ())
        for o in list(st.get("lontani") or ()) + contati:
            if o["cat"] != "veicolo" or o["d"] > P["V3_D_MAX"] or o["n"] < P["V3_N"] or o["eta_s"] < P["V3_ETA"] or o["vp"] > P["V3_VP"]:
                continue
            lont = o.get("zona") == "lontano"
            if lont and abs(o["x"] - o.get("xc", 0.0)) > P["HW"] + 0.3:
                continue                                              # lontano: solo nel corridoio (+0,3 m): le auto parcheggiate a lato no
            if not lont and (o["xr0"] > P["HW"] or o["xr1"] < -P["HW"] or o["vp"] + 2 * o.get("vp_sig", 9.0) > -0.5):
                continue                                              # vicino: nel corridoio e moto contro confermato (2 sigma)
            di_lato = (abs(o["x"] - o.get("xc", 0.0)) > P["HW"] - P["P_BORDO"]) if ("xr0" not in o) else (penetrazione(o)[0] < P["P_BORDO"])
            if D1412 and di_lato and not (o["eta_s"] >= P["VP_ETA_VEICOLO_S"]
                                                                   and o["vp"] + 2 * o.get("vp_sig", 9.0) < P["V3_VP_FERMA"]):
                # 14/12 sera (Daniele 9502 «niente se e' ferma e di lato», 9505 «vedi se si muove nei fotogrammi e se e' a lato o nel
                # corridoio»; prevale sul 05/12 #17): veicolo DI LATO (entra nel corridoio meno di 0,45 m) il cui moto verso di noi non e'
                # confermato forte (2 s di traccia e velocita' propria + 2 sigma sotto -1,0 m/s) = fermo/parcheggiato: niente.
                # Nel corridoio (entra >= 0,45 m) fermo = ostacolo: lo frenano O1/P2 come sempre; in moto verso di noi = V3 qui sotto.
                continue
            key = ("L" if lont else "V", o.get("id"))
            v3_ids.add(key)
            if key not in prima:
                continue                                              # deve valere in 2 fotogrammi di fila (la stereo a 20 m sbaglia di +-2 m)
            mmin = P["MARGINE_BASE"] + P["MARGINE_PER_MS"] * v
            dxm = min(q[2] for q in S)
            sp = min(dxm - P["HW"] - (mmin - (P["HW"] - P["MEZZO_BICI"])), P["STERZO_MAX"])   # bordo bici a mmin dal bordo strada destro
            ster = ("dx", round(sp, 2)) if sp > 0.05 else None
            nome = f"veicolo {o['d']:.1f} m"
            if V123 and o["eta_s"] >= P["VP_ETA_VEICOLO_S"]:
                # 14/12 (R4, 9043 9009): «una macchina che viene contro: si frena e ci si ferma; se c'e' margine ci si sposta a dx».
                # Fermi prima del punto d'incontro (lasciando 3 m). Solo col moto CONFERMATO da 2 s (come VP_ETA_VEICOLO_S: la stereo
                # oltre 8 m accorcia la distanza e un'auto parcheggiata sembra venire contro, 05/12 #17); prima resta il V3 di sempre
                # (rallenta + accosta). Niente emergenza propria: se non basta la fanno E1/E3 (provata: 3 emergenze false sui 7 giri)
                vc = v + max(-o["vp"], 0.0)
                d_inc = max(o["d"] - P["D_MOBILI"], 0.3) * v / max(vc, 0.1)
                a = a_necessaria(v, d_inc, tl)
                if True:                                              # emergenza solo da E1/E3 (05/12 #17: auto parcheggiata "contro")
                    best = _proponi(best, "frena_dolce", "V3", f"{nome} viene contro ({-o['vp']:.1f} m/s) in via stretta {larga:.1f} m: frena fino a fermi" +
                                    (" e accosta a dx" if ster else ""), min(max(a, P["A_INIZIO"]), P["A_PICCO"]), ster, oid=o.get("id"))
                break
            if v > P["V3_V"] + 0.1:
                best = _proponi(best, "rallenta", "V3", f"{nome} viene contro ({-o['vp']:.1f} m/s) in via stretta {larga:.1f} m: rallenta e accosta a dx",
                                P["A_RALLENTA"], ster)
            elif ster:
                best = _proponi(best, "sterzo_correzione", "V3", f"{nome} viene contro in via stretta {larga:.1f} m: accosta a dx", sterzo=ster)
            break
    # 14/12 v1.2.3 PV (R4, 9026): persona dentro la sagoma entro lo spazio di frenata + un veicolo nel corridoio = emergenza
    if V123 and v > 0.5:
        pers = [o for o in contati if o["cat"] == "vulnerabile" and penetrazione(o)[0] >= P["P_BORDO"] and o["d"] <= sf
                and o["n"] >= P["N_EMERG"] and o["eta_s"] >= P["ETA_EMERG_S"] and o.get("n_centro", 99) >= P["N_EMERG"]]
        veic = [o for o in contati if o["cat"] == "veicolo" and penetrazione(o)[0] > 0
                and o["d"] <= (P["PV_D_VEICOLO_1412"] if D1412 else P["PV_D_VEICOLO"])
                and o["n"] >= P["N_EMERG"] and o["eta_s"] >= P["ETA_EMERG_S"]]
        if pers and veic:
            pp = min(pers, key=lambda o: o["d"]); vv_ = min(veic, key=lambda o: o["d"])
            # il veicolo DIETRO la persona (9026: persona a 2 m, auto a 19 m); un 'veicolo' a 1-2 m davanti alla persona e' un'altra cosa
            if vv_["d"] >= pp["d"] and a_necessaria(v, pp["d"] - 1.0, tl) >= P["A_INIZIO"]:
                best = _proponi(best, "emergenza", "PV", f"{pp.get('classe', 'persona')} {pp['d']:.1f} m e veicolo {vv_['d']:.1f} m nel corridoio",
                                P["A_EMERG"], oid=pp.get("id"))
    # 14/12 v1.2.3 IC (R4, 9032, IN PROVA): incrocio cieco fra i muri -> rallenta a 10 km/h
    ic = st.get("incrocio_cieco")
    if V123 and ic is not None and v > _interp(P["V_VARCO"], 1.30) + 0.1:
        best = _proponi(best, "rallenta", "IC", f"incrocio cieco a {ic:.1f} m fra i muri: rallenta a {_interp(P['V_VARCO'], 1.30) * 3.6:.0f} km/h", P["A_RALLENTA"])
    # C1 / S7 velocita'
    if in_curva and v > math.sqrt(P["A_LAT"] / abs(k)) + 0.1:
        best = _proponi(best, "rallenta", "C1", f"curva raggio {1 / abs(k):.1f} m: max {math.sqrt(P['A_LAT'] / abs(k)) * 3.6:.0f} km/h", P["A_RALLENTA"])
    if v > P["V_MAX"] + P["S7_TOLL"]:
        best = _proponi(best, "rallenta", "S7", "sopra 15 km/h", P["A_RALLENTA"])
    # S8 margine dal muro
    m = st.get("margini") or (None, None)
    mmin = margine_min(v); mduro = margine_duro(v)                    # v1.2.11: intervento piu' largo, minimo duro com'era
    mbs = [None if mm is None else mm + P["HW"] - P["MEZZO_BICI"] for mm in m]   # margini dal bordo della BICI (sx, dx)
    niente_sterzo = None
    s8_curva_forte = D1412 and abs(st.get("k", 0.0)) > P["S8_K_MAX"]        # 14/12 sterzo al contrario (§5.3)
    if s8_curva_forte:
        pass
    elif V123 and mbs[0] is not None and mbs[1] is not None:
        # 14/12 (R1, 9000 9001 9002 9019 9022 9025 9028 9029): muri da ENTRAMBI i lati -> l'obiettivo e' il CENTRO fra i due, mai il
        # margine da un lato solo (S8 saltava sx/dx e spingeva verso l'altro muro). Se il centro non lascia il margine: niente sterzo,
        # rallenta alla velocita' di Daniele per quella larghezza.
        spazio = mbs[0] + mbs[1]
        if spazio < 2 * mduro:
            larg = spazio + 2 * P["MEZZO_BICI"]
            niente_sterzo = f"via stretta {larg:.2f} m (sx {mbs[0]:.2f} dx {mbs[1]:.2f}): niente sterzo"
            vv = _interp(P["V_VARCO"], max(larg, P["V_VARCO"][0][0]))
            if v > vv + 0.1:
                best = _proponi(best, "rallenta", "S8", niente_sterzo + f", rallenta a {vv * 3.6:.0f} km/h", P["A_RALLENTA"])
        else:
            sp = 0.5 * (mbs[1] - mbs[0])                                      # + = il centro sta a destra
            if min(mbs) < mmin and abs(sp) > 0.05 and sposta_ok(st, 2.5, math.copysign(min(abs(sp), P["STERZO_MAX"]), sp)):
                best = _proponi(best, "sterzo_correzione", "S8", f"centro fra i muri (sx {mbs[0]:.2f} dx {mbs[1]:.2f}): sposta {abs(sp):.2f} m",
                                sterzo=("dx" if sp > 0 else "sx", min(abs(sp), P["STERZO_MAX"])))
                if V128 and best["regola"] == "S8":
                    best["sterzo_gradi"] = gradi_margine(obiettivo_margine(mmin) - min(mbs))
                    best["s8_lato"] = "sx" if mbs[0] < mbs[1] else "dx"                    # lato protetto (il muro piu' vicino)
    else:
        for lato, mb in (("sx", mbs[0]), ("dx", mbs[1])):
            if mb is not None and (0 <= mb or V128) and mb < mmin and \
                    sposta_ok(st, 2.5, (1 if lato == "sx" else -1) * min(mmin - mb, P["STERZO_MAX"])):
                # v1.2.8: anche un margine NEGATIVO (il bordo dell'oggetto e' gia' dentro la sagoma) chiede di allontanarsi (spigolo 10:33:57)
                best = _proponi(best, "sterzo_correzione", "S8", f"margine {lato} {mb:.2f} m < {mmin:.2f}",
                                sterzo=("dx" if lato == "sx" else "sx", min(obiettivo_margine(mmin) - mb, P["STERZO_MAX"])))
                if V128 and best["regola"] == "S8":
                    best["sterzo_gradi"] = gradi_margine(obiettivo_margine(mmin) - mb)
                    best["s8_lato"] = lato
    if V123 and best is not None and best.get("sterzo_lato") and best["azione"] != "emergenza":
        # 14/12 (R1): NESSUNA correzione (B1/B3/B4/S8/V2/V3/sorpasso) puo' portare la bici sotto il margine dal muro del lato verso cui
        # sterza; senza posto (niente_sterzo) lo sterzo si toglie del tutto
        ml = mbs[1] if best["sterzo_lato"] == "dx" else mbs[0]
        tolto = None
        if niente_sterzo:
            tolto = niente_sterzo
        elif ml is not None and ml - mduro <= 0.05:
            tolto = f"muro {best['sterzo_lato']} a {ml:.2f} m dal bordo bici (margine {mduro:.2f})"
        elif ml is not None and best["sterzo_m"] > ml - mduro:
            best["sterzo_m"] = round(ml - mduro, 2); best["motivo"] += f" | sterzo ridotto a {best['sterzo_m']:.2f} m (muro {best['sterzo_lato']})"
        if tolto:
            best["motivo"] += f" | sterzo tolto: {tolto}"; best["sterzo_lato"], best["sterzo_m"] = None, 0.0
            if best["azione"] == "sterzo_correzione":
                best["azione"] = "allerta"
    cc_ids = ()
    if V127B:
        best, cc_ids = _cc(best, contati, st, v, k)
    if V128 and best is not None and best.get("sterzo_lato") and not st.get("sterzo_ok", True) and best["azione"] not in ("emergenza", "stop_linea"):
        best = _senza_sterzo(best, contati, mbs, st, v, tl)
    if D1412 and best is not None and best.get("sterzo_lato") and v < P["V_STERZO_MIN"]:
        # 14/12 sterzo al contrario (§5.2, 8 casi su 27): a passo d'uomo (< 1 m/s) le richieste di sterzo vengono da manovre/bici a mano/persona davanti alla bici
        best["motivo"] += " | sterzo tolto: passo d'uomo"; best["sterzo_lato"], best["sterzo_m"] = None, 0.0
        if best["azione"] == "sterzo_correzione":
            best["azione"] = "allerta"
    if best is None:
        best = dict(azione="niente", decel=0.0, regola="-", motivo="libero", sterzo_lato=None, sterzo_m=0.0, oid=None)
    if cc_ids:
        best["cc_ids"] = cc_ids
    if V127B and v > 0.5:
        # PC (D031.6 b, decisione del capo): ostacolo CONTATO nel corridoio (o nel percorso a curvatura costante) entro lo spazio di
        # frenata + 1 m: il limiter porta il freno al punto di attesa (contatto - 3 gradi, SOTTO il morso) senza frenare, cosi' una
        # frenata che arriva dopo non parte dal servo a 0 (giro 18:13: 14 frenate su 57 partite da 0)
        lim_pc = spazio_frenata(v) + P["PC_MARGINE"]
        for o in sorted(contati, key=lambda q: q["d"]):
            if o["d"] > lim_pc:
                break
            if V1211 and not pc_nel_tempo(o, v, k):
                continue                                              # 15: solo un ostacolo vicino NEL TEMPO
            if penetrazione(o)[0] > 0 or ("xa0" in o and abs(k) >= P["K_GIRA"] and in_sagoma_arco(o, P["HW"])):
                best["precarica"] = True
                best["precarica_motivo"] = f"PC: {o.get('classe', o['cat'])} {o['d']:.1f} m nel corridoio entro {lim_pc:.1f} m"
                break
    # Z0 (#26, Daniele 06/12): bici FERMA = nessun azionamento. Decisa da ferma_asmile.BiciFerma (fonti tutte d'accordo); l'azione che
    # le regole avrebbero preso resta nel registro (senza_ferma) per vederla nei video e nei confronti
    if st.get("ferma"):
        prima = dict(azione=best["azione"], regola=best["regola"], motivo=best["motivo"])
        best = dict(azione="niente", decel=0.0, regola="Z0", oid=None, sterzo_lato=None, sterzo_m=0.0,
                    motivo="bici ferma: nessun azionamento" + ("" if prima["azione"] == "niente" else f" (sarebbe {prima['azione']} [{prima['regola']}])"),
                    senza_ferma=prima)
    best["scartati"] = [(o.get("id"), rid) for o, rid in scartati]
    best["v3_ids"] = v3_ids
    best["occhio"] = occhio
    return best


# ------------------------------------------------------------------------------------------------ 14/12 v1.2.3: strato con memoria
# decidi() resta PURA (stessi ingressi -> stessa uscita). Le regole di Daniele 14/12 che dipendono dal tempo stanno qui, chiamate dalla
# catena (asmile_nuovo_v1_2_3.CatenaV1.fotogramma) subito dopo decidi(), con una memoria per giro (memoria_nuova()):
#   TENUTA (R2)     frena_dolce/emergenza per un ostacolo -> resta frena_dolce almeno TIENI_MIN_S e finche' la causa c'e', poi si molla
#                   TIENI_RILASCIO_S dopo che la causa e' sparita. Causa = lo stesso oggetto (id della traccia) contato dai filtri, dentro
#                   il corridoio (un MURO solo se al centro: il muro di lato parallelo non tiene il freno) entro 1,5 x spazio di frenata;
#                   per V1 il varco < 1,10 m ancora confermato. Bici ferma (Z0) o sotto 0,3 m/s: si molla.
#   EMERGENZA E3    freno tenuto da >= ESC_T_MIN_S: con la decel MISURATA (pendenza della velocita' sugli ultimi 0,8 s; nel rigioco a
#                   giro aperto anche la decel che darebbe il freno di Asmile, st['a_freno_proprio']) lo spazio d'arresto supera la
#                   distanza libera dall'oggetto - 0,5 m -> emergenza.
#   ISTERESI (R1)   nessuna correzione di sterzo dal lato OPPOSTO all'ultima entro STERZO_ISTERESI_S (S8 che saltava sx/dx).
FRENI_TENUTI = ("frena_dolce", "emergenza")


def b3_nel_corridoio_curvo(o, k):
    """D020: il muro e' dentro il corridoio CURVO (arco di raggio 1/k, mezza larghezza HW) alla sua distanza? centro dell'arco a distanza d: x = k d^2 / 2."""
    if V127 and "xa0" in o:                                          # D028.4: percorso a curvatura costante (bordi gia' rispetto all'arco)
        return in_sagoma_arco(o, P["HW"])
    xc = k * o["d"] * o["d"] / 2.0
    return o["xr1"] >= xc - P["HW"] and o["xr0"] <= xc + P["HW"]


def _b3_candidato(st):
    """(muro piu' vicino della struttura che sta nel corridoio curvo, con k) oppure None."""
    k = st.get("k", 0.0)
    best = None
    for o in st.get("oggetti", ()):
        if not filtra(o, st)[0] or o["d"] < 0.3:                  # D020 (Daniele): muro O ALTRO ostacolo, qualunque segmento contro cui si puo' collidere
            continue
        if b3_nel_corridoio_curvo(o, k) and (best is None or o["d"] < best["d"]):
            best = o
    return best


def memoria_nuova():
    return dict(b3=[], att=False, t0=None, t_causa=None, oid=None, regola=None, motivo="", decel=0.0, d=None, storia_v=[],
                st_lato=None, st_t=-99.0, lat=None)


def _ostacolo_nel_corridoio(st, sf):
    """v1.2.8 (spigolo 10:33:57): il piu' vicino fra gli ostacoli (qualunque id: il muro arriva a pezzi) che stanno nel corridoio (curvo:
    bordi rispetto all'arco) entro 1,5 x spazio di frenata. Contano anche i pezzi entro 2 m con una sola misura (F10 non li toglie qui)."""
    best = None
    for o in st.get("oggetti", ()):
        ok, rid = filtra(o, st)
        if not ok and not (rid == "F10" and o["d"] <= P["D_VICINO_V127"]):
            continue
        if o["d"] < 0.3 or o["d"] > sf or o["cat"] not in ("struttura", "statico") or o["h_top"] < 0.5:
            continue
        dentro = in_sagoma_arco(o) if "xa0" in o else (o["xr0"] <= P["MEZZO_BICI"] and o["xr1"] >= -P["MEZZO_BICI"])
        if dentro and (best is None or o["d"] < best["d"]):
            best = o
    return best


def _causa(st, mem, sf):
    """(c'e' ancora, distanza) della causa della frenata tenuta."""
    if V128 and mem["oid"] != "varco" and mem.get("regola") in ("B3", "O2", "O3", "SN"):
        # 16/12 spigolo: la causa e' "un ostacolo resta nel corridoio", non l'id della traccia (che nasce e muore a ogni pezzo di muro)
        ok, d = _causa_v127(st, mem, sf)
        if ok:
            return ok, d
        o = _ostacolo_nel_corridoio(st, sf)
        mem["o_causa"] = o
        return (o is not None), (None if o is None else o["d"])
    return _causa_v127(st, mem, sf)


def _causa_v127(st, mem, sf):
    if mem["oid"] == "varco":
        W = st.get("varco")
        ok = bool(W and W.get("conferme", 0) >= P["VARCO_CONF"] and W["larghezza"] < P["VARCO_STOP"])
        return ok, (W["d"] if ok else None)
    if mem["oid"] is None:
        return False, None
    for o in st.get("oggetti", ()):
        if o.get("id") != mem["oid"]:
            continue
        if D1412 and mem.get("regola") == "B3":      # D020: la causa dura finche' il muro resta nel corridoio CURVO (esce = e' la curva)
            ok = filtra(o, st)[0] and b3_nel_corridoio_curvo(o, st.get("k", 0.0)) and o["d"] <= P["LONTANO_X_SF"] * spazio_frenata(max(st["v"], 0.3))
            mem["o_causa"] = o if ok else None
            return ok, (o["d"] if ok else None)
        if not filtra(o, st)[0]:
            return False, None
        q, _ = penetrazione(o)
        lim = P["P_BORDO"] if o["cat"] == "struttura" else 0.0              # muro: solo se al centro (di lato parallelo = niente)
        sagoma = o["xr0"] <= P["MEZZO_BICI"] and o["xr1"] >= -P["MEZZO_BICI"]
        ok = q > lim and (sagoma or o["cat"] == "struttura") and o["d"] <= P["LONTANO_X_SF"] * sf
        mem["o_causa"] = o if ok else None
        return ok, (o["d"] if ok else None)
    return False, None


def _d020_storia(st, mem, chiave, k_min, t, v, dec):
    """D020: storia (ultimi B3_FINESTRA_S) dell'ostacolo piu' vicino nel corridoio CURVO con |k| >= k_min -> (cand, pericolo, chiusura, dt, h).
    pericolo = c'e' da >= B3_N_MIN fotogrammi / B3_DURATA_MIN_S e si avvicina davvero (non per un salto della stereo, v1.2.11)."""
    cand = _b3_candidato(st) if abs(st.get("k", 0.0)) >= k_min else None
    h = [q for q in mem.setdefault(chiave, []) if t - q[0] <= P["B3_FINESTRA_S"]]
    if cand is not None:
        h.append((t, cand["d"], cand.get("id")))
    elif not (V128 and h and t - h[-1][0] <= P["B3_BUCO_S"]):       # v1.2.8: un fotogramma senza il muro non azzera la storia
        h = []                                                      # il muro non e' piu' nel corridoio curvo (o curva finita): storia azzerata
    mem[chiave] = h
    pericolo, chiusura, dt = False, 0.0, 0.0
    if cand is not None and len(h) >= P["B3_N_MIN"] and h[-1][0] - h[0][0] >= P["B3_DURATA_MIN_S"]:
        dt = h[-1][0] - h[0][0]
        chiusura = (h[0][1] - h[-1][1]) / dt                        # m/s: quanto l'ostacolo si avvicina davvero (non solo perche' avanzo)
        pericolo = chiusura >= max(P["B3_CHIUSURA_FRAZ"] * v, P["B3_CHIUSURA_ABS"])
        if V1211 and chiusura > v + P["E3_SALTO_MS"]:
            pericolo = False                                        # 12: si avvicina piu' veloce di quanto possiamo: salto della stereo
    if V127B and cand is not None and cand.get("id") in dec.get("cc_ids", ()):
        pericolo = False                                            # D031.1: e' accanto e la bici ci passa (CC): niente frenata
    return cand, pericolo, chiusura, dt, h


def dopo(dec, st, mem):
    """-> la decisione dopo tenuta, emergenza E3 e isteresi dello sterzo (vedi sopra). Senza V123: dec invariata."""
    if not V123:
        return dec
    t, v = st.get("t"), st["v"]
    if t is None:
        return dec
    if V1212:
        raw = dict(dec)
        dec = _dopo_v1211(dec, st, mem, t, v)
        import guida_v1212 as _G
        if "v1212" not in mem:
            mem["v1212"] = _G.memoria_nuova()
        if "tenuti" in st:
            st12 = st
        else:                                    # tenuti dai filtri + i pezzi scartati SOLO da F10 (una misura): li conferma la zona (D064.1)
            fz = [(o, filtra(o, st)) for o in st.get("oggetti") or []]
            st12 = dict(st, tenuti=[o for o, f in fz if f[0]], f10=[o for o, f in fz if not f[0] and f[1] == "F10"],
                        f5=[o for o, f in fz if not f[0] and f[1] == "F5"],      # D067: pezzi F5 confermati dalla zona
                        oggetti_tutti=st.get("oggetti") or [])                  # D069: il semaforo presente (anche scartato dai filtri)
        return _G.correggi(dec, st12, mem["v1212"], raw)
    return _dopo_v1211(dec, st, mem, t, v)


def _dopo_v1211(dec, st, mem, t, v):
    """dopo() della v1.2.11, invariato (tenuta, E3, D020, D025, tenuta laterale, isteresi)."""
    sv = [(tt, vv) for tt, vv in mem["storia_v"] if t - tt <= 0.8] + [(t, v)]
    mem["storia_v"] = sv
    a_mis = 0.0
    if len(sv) >= 3 and sv[-1][0] - sv[0][0] >= 0.4:
        tt = [q[0] - sv[0][0] for q in sv]; vv = [q[1] for q in sv]
        n = len(tt); mt, mv = sum(tt) / n, sum(vv) / n
        den = sum((x - mt) ** 2 for x in tt)
        a_mis = max(-(sum((x - mt) * (y - mv) for x, y in zip(tt, vv)) / den), 0.0) if den > 0 else 0.0
    a_eff = max(a_mis, st.get("a_freno_proprio") or 0.0)
    dec = dict(dec)
    if D1412 and v >= 0.3 and not st.get("ferma") and dec.get("regola") != "Z0":
        # D020 (Daniele 14/12 sera, episodi 9000-9007): in curva il muro si giudica NEL TEMPO rispetto al corridoio CURVO. Esce dal corridoio mentre
        # giro = e' la curva, niente frenata. RESTA nel corridoio curvo e si AVVICINA (distanza che cala su piu' fotogrammi, dentro lo spazio di
        # frenata) = frenare, anche in curva, fino a fermi; poi la frenata e' TENUTA dal meccanismo di sempre finche' il muro resta nel corridoio curvo.
        sf3 = spazio_frenata(v)
        cand, pericolo_curvo, chiusura, dt, h = _d020_storia(st, mem, "b3", P["K_CURVA"], t, v, dec)
        curva_vera = True
        if V1211 and P["D020_GIRA"]:
            # 12 (v1.2.11): una seconda storia con la curvatura che SFARFALLA (|k| >= K_GIRA, auto ferma 245 s: k +-0,05-0,10, mai >= 0,12):
            # se RESTA nel corridoio curvo e si avvicina -> solo RALLENTA (la frenata resta alla storia con la curva vera, come la v1.2.10)
            cand_g, per_g, chi_g, dt_g, h_g = _d020_storia(st, mem, "b3g", P["K_GIRA"], t, v, dec)
            if not pericolo_curvo and per_g:
                cand, pericolo_curvo, chiusura, dt, h, curva_vera = cand_g, per_g, chi_g, dt_g, h_g, False
        if pericolo_curvo and cand["d"] <= sf3 and GRAVITA[dec["azione"]] < GRAVITA["frena_dolce"] and curva_vera:   # regola GENERALE per qualunque ostacolo nel corridoio (D026: niente eccezioni per classe)

            a3 = a_necessaria(v, cand["d"] - P["C_FERMI"], P["T_LAT_IN_FRENATA"] if (st.get("a_mis", 0.0) >= 0.3 or st.get("frenando")) else P["T_LAT"])
            if cand["d"] <= 0.5 * sf3:                                  # D026 (9803 «hai frenato poco, devi frenare meglio»): ostacolo vicino = decel fino al picco
                a3 = P["A_PICCO"]
            dec.update(azione="frena_dolce", decel=round(min(max(a3, P["A_INIZIO"]), P["A_PICCO"]), 2), regola="B3", oid=cand.get("id"),
                       motivo=f"{cand.get('classe') or cand.get('cat') or 'ostacolo'} {cand['d']:.1f} m RESTA nel corridoio curvo e si avvicina ({chiusura:.2f} m/s su {dt:.1f} s, {len(h)} fotogrammi, k {st.get('k', 0.0):+.2f}) dentro lo spazio di frenata ({cand['d']:.1f} <= {sf3:.1f} m): frena fino a fermi (D020)")
        elif V1211 and pericolo_curvo and cand["d"] <= P["LONTANO_X_SF"] * sf3 and GRAVITA[dec["azione"]] < GRAVITA["rallenta"] \
                and (cand["d"] > sf3 or not curva_vera):
            # 12 (giro 19/12 18:05, auto ferma 243-250 s «davanti ma si sta curvando» mai frenata): RESTA nel corridoio curvo e si avvicina
            # oltre lo spazio di frenata (fino a 1,5 x): rallenta dolce gia' adesso; dentro lo spazio di frenata frena (sopra)
            dec.update(azione="rallenta", decel=P["A_RALLENTA"], regola="B3", oid=cand.get("id"),
                       motivo=f"{cand.get('classe') or cand.get('cat') or 'ostacolo'} {cand['d']:.1f} m RESTA nel corridoio curvo e si avvicina ({chiusura:.2f} m/s su {dt:.1f} s, k {st.get('k', 0.0):+.2f}): rallenta (D020, frena entro {sf3:.1f} m) | prima: {dec.get('motivo', '')[:80]}")
        # D025 (Daniele 14/12 sera, giro 16:38: «le correzioni allo sterzo mi sembravano poche e quelle in curva inutili: stavo facendo la curva bene»):
        # in curva (|k| >= K_CURVA) NESSUNA correzione di sterzo (S8, B1, B2, B3, B4, SG, O1, O2...) se il corridoio curvo non porta contro un ostacolo che
        # RESTA nel corridoio e si avvicina entro il doppio dello spazio di frenata (stessa logica nel tempo della D020); altrimenti si corregge. Il freno non cambia.
        if abs(st.get("k", 0.0)) >= P["K_CURVA"] and dec.get("sterzo_lato") and dec["azione"] != "emergenza" \
                and not (pericolo_curvo and cand["d"] <= 2.0 * sf3) and not (V127B and dec.get("sterzo_da") == "CC"):   # D031.1: CC resta
            dec["motivo"] = dec.get("motivo", "") + " | sterzo tolto in curva: il corridoio curvo non porta contro un ostacolo (D025)"
            dec["sterzo_lato"], dec["sterzo_m"] = None, 0.0
            if dec["azione"] == "sterzo_correzione":
                dec["azione"] = "allerta"
    if st.get("ferma") or v < 0.3 or dec.get("regola") == "Z0":
        mem["att"] = False
    else:
        sf = spazio_frenata(v)
        if dec["azione"] in FRENI_TENUTI:
            oid = dec.get("oid") if dec.get("oid") is not None else ("varco" if dec.get("regola") == "V1" else None)
            if not mem["att"]:
                mem["t0"] = t
            mem.update(att=True, t_causa=t, oid=oid, regola=dec["regola"], motivo=dec["motivo"], decel=max(dec.get("decel") or 0.0, P["A_INIZIO"]))
        elif mem["att"] and (dec.get("regola") in ("B1", "B2", "B4") or (dec.get("regola") == "P1" and dec.get("sterzo_lato"))
                             or (V127B and mem.get("oid") in dec.get("cc_ids", ()))):     # D031.1: passaggio di lato in curva
            mem["att"] = False                                         # passaggio di lato trovato (05/12 #17: si passa l'auto ferma)
        elif mem["att"]:
            ok, d = _causa(st, mem, sf)
            if ok:
                mem["t_causa"] = t; mem["d"] = d
            tiene = (t - mem["t_causa"] < (P["TIENI_RILASCIO_V128"] if V128 else P["TIENI_RILASCIO_V127"])) if V127 else \
                (t - mem["t0"] < P["TIENI_MIN_S"] or t - mem["t_causa"] < P["TIENI_RILASCIO_S"])   # D028.4: solo finche' la causa c'e'
            if tiene:
                a = mem["decel"]
                if ok and d is not None:
                    a = max(a, min(max(a_necessaria(v, d - P["C_FERMI"], P["T_LAT_IN_FRENATA"]), P["A_INIZIO"]), P["A_PICCO"]))
                if GRAVITA[dec["azione"]] < GRAVITA["frena_dolce"]:
                    dec.update(azione="frena_dolce", decel=round(a, 2), regola=mem["regola"], oid=mem["oid"], tenuta=True,
                               motivo=f"{mem['motivo']} (tenuta {t - mem['t0']:.1f} s" + ("" if ok else ", causa sparita") + f") | prima: {dec['motivo']}")
            else:
                mem["att"] = False
        e3 = False
        if mem["att"] and dec["azione"] == "frena_dolce" and t - mem["t0"] >= P["ESC_T_MIN_S"]:
            mem["o_causa"] = None
            ok, d = (_causa_v127 if V128 else _causa)(st, mem, sf)     # v1.2.8: l'emergenza E3 solo sulla causa vera, non sui pezzi
            vc = v                                                     # velocita' di chiusura
            if D1412 and ok and mem["oid"] == "varco":
                ok = False                                             # 9600: un varco stretto si passa piano o si sterza, mai E3
            o = mem.get("o_causa") if D1412 else None
            if ok and o is not None and o.get("cat") in ("vulnerabile", "veicolo"):
                # 9600/9601/9605: persona o veicolo appena vista (traccia < 1 s) o distanza che SALTA (si avvicina piu' veloce di quanto
                # possiamo chiudere: 3,0 -> 1,2 m in 0,2 s) = misura da confermare: frenata dolce tenuta si', emergenza E3 no
                dp, tp = mem.get("e3_d"), mem.get("e3_t")
                salto = (dp is not None and t > tp and t - tp <= 0.6                   # anche se cambia la traccia (9605: 3,0 m -> 1,2 m nuova)
                         and (dp - d) > (v + P["E3_SALTO_MS"]) * (t - tp))
                mem["e3_d"], mem["e3_t"], mem["e3_oid"] = d, t, mem["oid"]
                if salto:
                    mem["e3_blocco"] = t + P["E3_SALTO_BLOCCO_S"]           # la distanza nuova va confermata per 0,6 s
                if o.get("eta_s", 0) < P["VP_ETA_S"] or salto or t < mem.get("e3_blocco", -1.0):
                    ok = False
            if ok and o is not None and o.get("cat") in ("vulnerabile", "veicolo") and o.get("eta_s", 0) >= P["VP_ETA_S"]:
                vp = math.copysign(max(abs(o["vp"]) - 2 * o.get("vp_sig", 0.0), 0.0), o["vp"])
                vc = max(v - vp, 0.0)                                  # 9602: chi precede e cammina -> chiusura relativa, non la nostra v
                vx, vxs = o.get("vx_p", 0.0), o.get("vx_psig", 9.0)
                if penetrazione(o)[0] < P["P_BORDO"]:
                    ok = False                                         # 9600: persona sul bordo / che sta entrando: rallenta e sterza, mai E3
                elif abs(vx) - 2 * vxs >= P["E3_VX_MIN"]:                # 9600: esce di lato prima che arriviamo -> niente E3
                    fuori = (P["HW"] - o["xr0"]) if vx > 0 else (o["xr1"] + P["HW"])
                    if fuori / max(abs(vx) - 2 * vxs, 0.05) < d / max(vc, 0.1):
                        ok = False
            if D1412 and not (ok and d is not None):
                mem["n_oltre"], mem["t_sotto"] = 0, None               # 9601/9605: niente contatori vecchi (un salto della distanza = E3)
            if ok and d is not None:
                s_arr = vc * P["T_LAT_IN_FRENATA"] + vc * vc / (2 * max(a_eff, 0.05))
                a_serve = a_necessaria(vc, d - P["ESC_MARGINE"], P["T_LAT_IN_FRENATA"])
                if s_arr > d - P["ESC_MARGINE"] and (a_serve > P["A_PICCO"] or a_eff < 0.8 * a_serve):
                    # con la decel misurata non ci si ferma: emergenza se nemmeno la frenata dolce piena basta (2 passi di fila), o se la
                    # decel misurata resta sotto quella che serve da ESC_T_SOTTO_S (il freno chiesto non la da')
                    mem["n_oltre"] = mem.get("n_oltre", 0) + 1 if a_serve > P["A_PICCO"] else 0
                    mem["t_sotto"] = mem.get("t_sotto") or t
                    e3 = mem["n_oltre"] >= 2 or t - mem["t_sotto"] >= P["ESC_T_SOTTO_S"]
                else:
                    mem["n_oltre"], mem["t_sotto"] = 0, None
                if e3:
                    mem["n_oltre"], mem["t_sotto"] = 0, None
                    dec.update(azione="emergenza", regola="E3", decel=P["A_EMERG"],
                               motivo=f"freno tenuto {t - mem['t0']:.1f} s: con la decel misurata {a_eff:.2f} m/s2 si ferma in {s_arr:.1f} m, "
                                      f"libero {max(d - P['ESC_MARGINE'], 0.0):.1f} m, serve {min(a_serve, 9.9):.2f} ({mem['motivo'][:60]})")
        if not mem["att"]:
            mem["n_oltre"], mem["t_sotto"] = 0, None
    if V128:
        dec = _tenuta_laterale(dec, st, mem, t, v)
    lato = dec.get("sterzo_lato")
    if lato:
        urgente = V128B and dec.get("s8_lato") == mem["st_lato"]      # v1.2.8b (giro 15:25 corsa 22): la nuova correzione PROTEGGE il
        #   lato verso cui si stava sterzando (muro misurato sotto il minimo proprio da quella parte): vince subito, mai verso il muro
        if mem["st_lato"] and lato != mem["st_lato"] and t - mem["st_t"] < P["STERZO_ISTERESI_S"] and dec["azione"] != "emergenza" \
                and not urgente:
            dec["motivo"] += f" | sterzo {lato} tolto: {mem['st_lato']} {t - mem['st_t']:.1f} s fa (isteresi)"
            dec["sterzo_lato"], dec["sterzo_m"] = None, 0.0
            if dec["azione"] == "sterzo_correzione":
                dec["azione"] = "allerta"
        else:
            mem["st_lato"], mem["st_t"] = lato, t
    dec["a_mis_v123"] = round(a_mis, 2)
    return dec


def _tenuta_laterale(dec, st, mem, t, v):
    """16/12 v1.2.8 (D037.1, D038.4): una correzione di margine (S8, CC, B1, B2) resta TENUTA finche' il margine dal lato protetto non torna
    al COMODO (minimo + 0,15 m) per 0,4 s, al massimo 3 s; gradi proporzionali al margine che manca (3-8); niente cambio di lato a meta'
    (la correzione opposta si scarta finche' questa e' aperta); margine non piu' misurato per 0,6 s = si molla. Freno ed emergenza
    prevalgono; senza sterzo (sterzo_ok False) la tenuta non parte (frena SN in decidi)."""
    if V128B:
        return _tenuta_breve(dec, st, mem, t, v)
    lat = mem.get("lat")
    mb_lato = None
    m = st.get("margini") or (None, None)
    mbs = [None if x is None else x + P["HW"] - P["MEZZO_BICI"] for x in m]
    mmin = margine_min(v); comodo = mmin + P["MARGINE_COMODO"]
    if not st.get("sterzo_ok", True) or st.get("ferma") or v < P["V_STERZO_MIN"] or dec["azione"] == "emergenza":
        mem["lat"] = None
        return dec
    nuovo = dec.get("sterzo_lato") and dec.get("regola") in ("S8", "CC", "B1", "B2") or dec.get("sterzo_da") == "CC"
    if lat is None:
        if nuovo and dec.get("s8_lato") or (nuovo and dec.get("regola") in ("B1", "B2")):
            prot = dec.get("s8_lato") or ("sx" if dec["sterzo_lato"] == "dx" else "dx")
            mem["lat"] = dict(lato=dec["sterzo_lato"], prot=prot, t0=t, t_ok=None, t_mis=t, sm=dec.get("sterzo_m") or 0.0,
                              g=dec.get("sterzo_gradi"), regola=dec.get("regola"))
        return dec
    mb_lato = mbs[0] if lat["prot"] == "sx" else mbs[1]
    if mb_lato is not None:
        lat["t_mis"] = t
        if mb_lato >= comodo:
            lat["t_ok"] = lat["t_ok"] if lat["t_ok"] is not None else t
        else:
            lat["t_ok"] = None
            lat["g"] = gradi_margine(comodo - mb_lato)
    fine = (t - lat["t0"] >= P["TENUTA_LAT_MAX_S"] or (lat["t_ok"] is not None and t - lat["t_ok"] >= P["TENUTA_LAT_OK_S"])
            or t - lat["t_mis"] >= P["TENUTA_LAT_PERSO_S"])
    if fine:
        mem["lat"] = None
        return dec
    if dec.get("sterzo_lato") and dec["sterzo_lato"] != lat["lato"]:
        dec["motivo"] += f" | sterzo {dec['sterzo_lato']} tolto: correzione {lat['lato']} aperta (niente cambio di lato)"
        dec["sterzo_lato"], dec["sterzo_m"], dec["sterzo_gradi"] = None, 0.0, None
    if not dec.get("sterzo_lato"):
        dec["sterzo_lato"], dec["sterzo_m"], dec["sterzo_gradi"] = lat["lato"], lat["sm"], lat["g"]
        txt = f"tenuta laterale {lat['lato']} ({lat['regola']}, {t - lat['t0']:.1f} s): margine {lat['prot']} " + \
              ("non misurato" if mb_lato is None else f"{mb_lato:.2f} m") + f" < comodo {comodo:.2f}"
        if dec["azione"] in ("niente", "allerta"):
            dec.update(azione="sterzo_correzione", regola=lat["regola"], motivo=txt + " | prima: " + dec["motivo"])
        else:
            dec["motivo"] += " | " + txt
        dec["tenuta_lat"] = True
    elif lat["g"] is not None and dec.get("sterzo_gradi") is None:
        dec["sterzo_gradi"] = lat["g"]
    return dec


def _tenuta_breve(dec, st, mem, t, v):
    """16/12 sera v1.2.8b (giro 15:25: «troppo a lungo e non sempre nella direzione corretta»). Una correzione di MARGINE (S8, CC) con il
    lato protetto MISURATO resta finche' quel margine e' sotto minimo + 0,05 m e MOLLA appena ci arriva (niente attesa al comodo).
    Durata come Daniele: oltre 1 s solo se l'ultimo margine misurato e' ancora sotto il minimo (l'ostacolo resta), tetto 3 s; margine
    non misurato per 0,3 s = mollo. Mai B1/B2 (ostacoli davanti: decidono loro a ogni fotogramma). Mai verso un muro: se il lato verso
    cui si sterza e' misurato sotto il minimo, mollo. Una richiesta NUOVA dal lato opposto (misurata adesso) chiude la tenuta e vince."""
    lat = mem.get("lat")
    m = st.get("margini") or (None, None)
    mbs = [None if x is None else x + P["HW"] - P["MEZZO_BICI"] for x in m]
    mmin = margine_min(v); obiettivo = obiettivo_margine(mmin)
    if not st.get("sterzo_ok", True) or st.get("ferma") or v < P["V_STERZO_MIN"] or dec["azione"] == "emergenza":
        mem["lat"] = None
        return dec
    nuovo = dec.get("sterzo_lato") and (dec.get("regola") in ("S8", "CC") or dec.get("sterzo_da") == "CC") and dec.get("s8_lato")
    if nuovo and (lat is None or dec["sterzo_lato"] != lat["lato"]):
        prot = dec["s8_lato"]
        mp = mbs[0] if prot == "sx" else mbs[1]
        mem["lat"] = dict(lato=dec["sterzo_lato"], prot=prot, t0=t, t_mis=t, mb=mp, sm=dec.get("sterzo_m") or 0.0,
                          g=dec.get("sterzo_gradi"), regola=dec.get("regola") if dec.get("regola") in ("S8", "CC") else "CC")
        return dec
    if lat is None:
        return dec
    mb_lato = mbs[0] if lat["prot"] == "sx" else mbs[1]
    verso = mbs[0] if lat["lato"] == "sx" else mbs[1]
    if mb_lato is not None:
        lat["t_mis"] = t; lat["mb"] = mb_lato
        if mb_lato < obiettivo:
            lat["g"] = gradi_margine(obiettivo - mb_lato)
    durata = t - lat["t0"]
    fine = None
    if mb_lato is not None and mb_lato >= obiettivo:
        fine = "margine recuperato"
    elif t - lat["t_mis"] >= P["TENUTA_LAT_PERSO_V128B"]:
        fine = "margine non piu' misurato"
    elif durata >= P["TENUTA_LAT_DURA_V128B"]:
        fine = "tetto 3 s"
    elif durata >= P["TENUTA_LAT_MAX_V128B"] and not (lat["mb"] is not None and lat["mb"] < mmin):
        fine = "1 s e l'ostacolo non resta sotto il minimo"
    elif verso is not None and verso < margine_duro(v):
        fine = f"il lato {lat['lato']} e' a {verso:.2f} m: mai verso il muro"
    elif dec.get("sterzo_lato") and dec["sterzo_lato"] != lat["lato"]:
        fine = "richiesta nuova dall'altro lato"
    if fine:
        mem["lat"] = None
        dec["tenuta_fine"] = fine
        return dec
    if not dec.get("sterzo_lato"):
        dec["sterzo_lato"], dec["sterzo_m"], dec["sterzo_gradi"] = lat["lato"], lat["sm"], lat["g"]
        txt = f"tenuta breve {lat['lato']} ({lat['regola']}, {durata:.1f} s): margine {lat['prot']} " + \
              ("non misurato" if mb_lato is None else f"{mb_lato:.2f} m") + f" < {obiettivo:.2f}"
        if dec["azione"] in ("niente", "allerta"):
            dec.update(azione="sterzo_correzione", regola=lat["regola"], motivo=txt + " | prima: " + dec["motivo"])
        else:
            dec["motivo"] += " | " + txt
        dec["tenuta_lat"] = True
    elif lat["g"] is not None and dec.get("sterzo_gradi") is None:
        dec["sterzo_gradi"] = lat["g"]
    return dec


if __name__ == "__main__":
    import time
    o = dict(id=1, classe="persona", cat="vulnerabile", d=6.0, xr0=-0.2, xr1=0.2, h_top=1.6, alto_fis=1.5, largo_fis=0.5, tocca_fondo=False,
             occlusione_ok=True, frac_muro=0.0, eta_s=1.0, n=5, d_primo=12.0, vp=0.0, vx=0.0, da_lato=False, salti=0)
    st = dict(v=2.8, k=0.0, dk=0.0, dsterzo_dps=0.0, oggetti=[o, dict(o, id=2, classe="muri", cat="struttura", d=4.0, xr0=0.4, xr1=1.2)],
              linea_stop=None, varco=None, margini=(None, None))
    N = 20000; t0 = time.perf_counter()
    for _ in range(N):
        r = decidi(st)
    print(r, f"{(time.perf_counter() - t0) / N * 1e6:.1f} us/chiamata")
