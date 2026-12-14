#!/usr/bin/env python3
"""regole_asmile_v1_2_3.py — CANDIDATO v1.2.3 (14/12) del LIVELLO REGOLE: COPIA di training/virtuale/regole_asmile.py (v1.2.2, file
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
    O2_A_LAT=1.0, O2_T_STERZO=0.4,   # O2: si frena per il paletto solo se lo sterzo (<= 1 m/s2 di lato, parte dopo 0,4 s) non sposta in tempo
    ESC_T_SOTTO_S=0.6,        # E3: la decel misurata resta sotto quella che serve (e chiesta) per 0,6 s -> emergenza
    PV_D_VEICOLO=15.0,        # R4 PV (9026): persona nella sagoma entro lo spazio di frenata + veicolo nel corridoio entro 15 m = emergenza
    IC_MURO=1.0, IC_D=(5.0, 8.0, 11.0),   # R4 IC (9032, IN PROVA): muri a < 1 m dal corridoio da entrambi i lati e la strada che si apre di
                              #    lato a 5-11 m (incrocio(), come per le linee di stop) = incrocio cieco: rallenta a 10 km/h
)
# 09/12: ASMILE_REGOLE=v11c -> regole come la v1.1c (senza linea a terra trasversale e senza forma del veicolo), per il confronto prima/dopo
# 10/12: ASMILE_REGOLE=v11e -> la v1.2 com'era fissata il 09/12 sera (senza macchia mista e senza X1 ristretta); default v12c = v1.2 corretta
# 10/12 mattina: ASMILE_REGOLE=v12c -> la v1.2 corretta del 10/12 notte (32/74/6); default v12d = X1 a tempo/distanza (casi 105, 106)
REGOLE = os.environ.get("ASMILE_REGOLE", "v123")
V11E = REGOLE != "v11c"
V12C = REGOLE not in ("v11c", "v11e")
V12D = REGOLE not in ("v11c", "v11e", "v12c")
V12E = REGOLE not in ("v11c", "v11e", "v12c", "v12d")       # 10/12: scritta STOP + riga di arresto (SC_*); v12d = senza
V123 = REGOLE not in ("v11c", "v11e", "v12c", "v12d", "v12e")   # 14/12: regole di Daniele dal giro comandato 11/12 (v12e = la v1.2.2)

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
    ("E3", "14/12 v1.2.3: frenata dolce TENUTA da almeno 1,1 s per un ostacolo che resta nel corridoio: con la decel MISURATA lo spazio d'arresto (0,3 s + v^2/2a) supera la distanza libera - 0,5 m", "EMERGENZA", "R2 Daniele 14/12 (9006: 'frena dolce seriamente e poi in emergenza quando non si arresta entro una certa distanza')"),
    ("PV", "14/12 v1.2.3: persona/bici dentro la sagoma della bici entro lo spazio di frenata E un veicolo nel corridoio entro 15 m, e serve frenare (decel per fermarsi a 1 m >= 0,68)", "EMERGENZA", "R4 Daniele 14/12 (9026: 'emergenza! dritti contro una persona e una macchina')"),
    ("B3", "muro al centro ma si sta curvando (curvatura encoder >= 0,05 1/m o encoder che ruota >= 5 gradi/s): il muro davanti e' la curva. Oltre lo spazio di frenata: allerta; dentro: sterzo piano verso dove si gira, + rallenta dolce se piu' veloci di 10 km/h; se non c'e' nessun passaggio e ormai ci si ferma appena: frena fino a fermi", "allerta / sterzo / rallenta + sterzo / frena_dolce fino a fermi; mai emergenza", "#5, #6, #14 + decisione di Daniele 06/12 (freno + sterzo)"),
    ("L1", "cartello STOP (08/12 #4: solo se a un INCROCIO alla sua distanza o con una linea/riga vista negli ultimi 3 s; un cartello da solo, es. senso unico letto come stop, no), o (09/12 v1.1e) LINEA DI STOP A TERRA della segmentazione trasversale alla nostra direzione (bordo lontano entro 35 gradi dalla perpendicolare, larga di lato >= 0,8 m e >= 0,6 x la profondita', profonda <= 3,5 m con la scritta, dentro il corridoio allungato di 0,5 m a destra per >= 0,3 m, distanza stereo d'accordo col piano, a <= 15 m: vale senza incrocio), o linea di STOP / scritta STOP / riga bianca larga e STRETTA trasversale alla via che NON sia una striscia pedonale (bande parallele lunghe >= 2 m) e stia a un INCROCIO (oltre la linea la strada si apre di lato) o con un cartello STOP visto negli ultimi 3 s; ferma nel mondo (odometro + distanza) in 3 degli ultimi 5 fotogrammi; decel necessaria per fermare la punta del muso a 0,05 m dalla linea (ruote pochi cm prima) >= 0,68; linea raggiunta = non conta piu'", "stop_linea con decel = necessaria (0,68-1,6), fino a fermi", "R8, #12, #22, regola stop di Daniele (05/12 e 06/12)"),
    ("V1", "varco confermato < 1,10 m", "frena_dolce fino a fermi prima del varco", "C3"),
    ("P1", "persona/bici/animale nel corridoio (al centro o dentro >= 0,45 m, o dentro e lo ATTRAVERSA >= 0,40 m/s verso l'altro lato: 08/12 #6), che non va come noi: se c'e' margine per passare (0,60 m dal bordo bici, spostandosi <= 1,5 m, persona oltre 3,5 m; in STRADA solo a sinistra della persona, mai a destra; su MARCIAPIEDE da entrambi i lati se dall'altra parte non viene nessuno) -> sorpassa rallentando prima; altrimenti lontana = allerta (tenuta d'occhio) e frena_dolce solo quando la decel per fermarsi a 2,5 m arriva a 1,6 o TTC <= 1,5 s (Daniele); sul BORDO senza posto dall'altra parte e non taglia verso il centro: rallenta e passa piano", "rallenta + sterzo (sorpasso) / allerta / frena_dolce / rallenta", "R3, R9, #21, #16, #23 (06/12)"),
    ("P2", "veicolo (anche fermo: si resta a 3 m) al CENTRO del corridoio che non va come noi, decel necessaria per restare a 3 m >= 0,68 (o TTC <= 1,3 s); 10/12 v1.2 corretta: anche la MACCHIA MISTA (votata persona/bici ma con >= 30% di celle veicolo, larga >= 1,0 m, ad almeno 5 m)", "frena_dolce", "R3, R9, C2; 173452 05:01.7 (auto coi fari di notte)"),
    ("P3", "chi ci precede va come noi o si allontana ma e' sotto max(2 m, 1 s)", "frena_dolce", "R3 rete"),
    ("P4", "persona (vx >= 0,6 m/s verso di noi) o veicolo col moto confermato (non parcheggiato) FUORI dal corridoio che ci entra, seguito 0,6 s, prima che ci passiamo (< 2 s)", "frena_dolce", "C6, #18; 06/12 auto parcheggiate (sera 173452 02:33-02:51)"),
    ("C7", "persona/bici VICINA nella zona senza stereo (bordi dell'immagine visti da una camera sola: macchia >= 2000 px che arriva in basso), senza stimare la distanza", "frena_dolce se entra e il suo bordo e' nel corridoio a 2,5 m / rallenta se il bordo va verso il centro >= 15 px/s da 0,4 s / allerta", "C video v1.1 171444 00:35.6 (Daniele 08/12)"),
    ("X1", "STRISCE PEDONALI a <= 15 m con persona/bici sopra (2 m prima - 1,5 m oltre le strisce, entro 2,5 m dal corridoio) che non se ne sta gia' andando", "frena_dolce per fermarsi 0,5 m prima delle strisce (decel >= 0,68) / rallenta (ci arriviamo entro 6 s) / allerta", "#6 video v1.1 165941 02:43.3 (Daniele 08/12: persone che attraversano davanti vanno prese); 10/12 v1.2 corretta: solo persona/bici, strisce viste in >= 2 fotogrammi negli ultimi 3 s, una traccia matura solo se attraversa (>= 0,20 m/s di lato tolti 2 sigma); 10/12 mattina v12d (casi 105/106 di Daniele): a tempo/distanza come le persone, di lato solo chi entra prima di noi, chi esce dal corridoio prima che arriviamo = allerta, traccia giovane = frena solo a 1,6 / TTC 1,5 s, rallenta dolce entro 10 m, oltre allerta"),
    ("V3", "veicolo che viene CONTRO (moto proprio verso di noi > 1,5 m/s, traccia di 5 misure in 1 s, 2 fotogrammi di fila) DAVANTI fino a 30 m (oltre 15 m nel corridoio + 0,3 m; vicino nel corridoio e confermato a 2 sigma), e la via e' piu' stretta di 5 m (strada vista dalla segmentazione a 3-8 m)", "rallenta a 10 km/h + sterzo a DESTRA (accosta, margine S8 dal bordo strada)", "#7 video v1.1 165941 02:38.3 (Daniele 08/12)"),
    ("C6", "persona/bici/veicolo A LATO o che sta entrando, seguito >= 0,6 s, col bordo verso il corridoio che si muove DA SOLO verso di noi (velocita' laterale propria >= 0,20 m/s tolti 2 sigma e la nostra imbardata col braccio 1,15 m): tempo d'ingresso stimato; se e' gia' dentro o entra prima che passiamo (+0,5 s): come una persona/veicolo nel corridoio (frena_dolce se decel per fermarsi a 3 m >= 0,68 o TTC di Daniele), rallenta se ci arriviamo entro 6 s; altrimenti tenuto d'occhio", "frena_dolce / rallenta / allerta 'da tenere d'occhio'", "C6 (Daniele 05/12 e 06/12 SUPER IMPORTANTE), #18, #25 (151327 07:55 camion); 08/12 #2: quanto si guarda di lato dipende dalla distanza: sotto 5 m tutto il cono dell'immagine, 5-10 m 1,35 m, oltre 10 m solo il corridoio"),
    ("O2", "14/12 v1.2.3: paletto/palo/transenna/cono/bidone (ostacolo fisso stretto, non muro) DENTRO la sagoma della bici (1,10 m) anche sul bordo del corridoio, confermato, entro lo spazio di frenata", "frena_dolce (fermi a 1 m) + sterzo dal lato libero se c'e'", "R2/R5 Daniele 14/12 (9017, 9021, 9024 paletti; 9044 transenna)"),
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
    if cat in P["LARGO_MIN"] and o.get("largo_tot", o["largo_fis"]) < P["LARGO_MIN"][cat] and not o["tocca_fondo"] and o["d"] < P["D_F3"] and not maturo:
        return False, "F3"
    if not o["occlusione_ok"] and o["d"] < P["D_F4"] and not maturo:
        return False, "F4"
    if o["d"] < P["D_VICINO"] and v > 0.5 and not o["da_lato"] and o["d_primo"] - o["d"] < 0.5:
        return False, "F5"
    if o["d"] < P["D_GUAINA"] and v > 0.5 and not o["tocca_fondo"]:
        return False, "F6"
    fermo = o["eta_s"] < P["VP_ETA_S"] or abs(o["vp"]) - 2 * o.get("vp_sig", 0.0) < 0.3
    if cl == "animale" and (o["largo_fis"] > P["ANIMALE_LARGO_MAX"] or (o["frac_muro"] >= P["FRAC_MURO_ANIMALE"] and fermo)):
        return False, "F7"
    if cl == "persona" and o["h_top"] < P["ALTO_MIN_PERSONA"] and not o["tocca_fondo"] and o["d"] < P["D_F8"]:
        return False, "F8"
    # F11 (08/12, rigioco v1.1 corretta 165941 01:26.6/02:22.4/02:50.4: "veicolo 1,0-1,6 m al centro" seguito per 1-2 s alla NOSTRA
    # velocita'): sotto 1,5 m, basso (cima < 1,2 m), seguito >= 1 s e la distanza non cambia (va come noi entro 0,8 m/s) = un pezzo della
    # bici (manubrio, ruota, guaina) o un riflesso che viaggia con la camera, non un ostacolo. Una persona/bici vera davanti a noi a 1 m
    # alla nostra velocita' ha la cima sopra 1,2 m (e P3 la tiene comunque se la cima e' alta).
    if o["d"] < P["D_VICINO"] and v > 0.5 and o["h_top"] < 1.2 and o["eta_s"] >= 1.0 and abs(o["vp"] - v) <= 0.8:
        return False, "F11"
    if o["n"] < P["N_CONF"] or o["eta_s"] < P["ETA_CONF_S"]:
        return False, "F10"
    return True, None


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
    sm = min(abs(sp), P["STERZO_MAX"]) if (sp is not None and (sp > 0) == (lato > 0)) else P["STERZO_MAX"]
    if sp is None and scanso(o, contati, st, 0.0, strada=False) is None and d - P["C_FERMI"] <= v * tl + v * v / (2 * P["A_PICCO"]):
        # conviene fermarsi del tutto: nessun passaggio di lato e ormai ci si ferma appena con la frenata piena di Daniele
        a = a_necessaria(v, d - P["C_FERMI"], tl)
        return _proponi(best, "frena_dolce", "B3", f"{nome} davanti in curva, niente passaggio: frena fino a fermi", min(max(a, P["A_INIZIO"]), P["A_PICCO"]), oid=o.get("id"))
    if v > _interp(P["V_VARCO"], 1.30) + 0.1:                        # piu' veloci di Daniele in un passaggio da 1,30 m (10 km/h): rallenta dolce
        return _proponi(best, "rallenta", "B3", f"{nome} davanti in curva: rallenta dolce e sterza piano {'dx' if lato > 0 else 'sx'}",
                        P["A_RALLENTA"], ("dx" if lato > 0 else "sx", sm))
    return _proponi(best, "sterzo_correzione", "B3", f"{nome} davanti in curva: sterza piano {'dx' if lato > 0 else 'sx'}",
                    sterzo=("dx" if lato > 0 else "sx", sm))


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
        (contati if ok else scartati).append(o if ok else (o, rid))
    # L1: STOP
    L = st.get("linea_stop")
    if L and not L.get("ignora") and L["viste"] >= 2 and v > 0.3:
        a = a_necessaria(v, L["d"] - P["D_RES_STOP"], P["T_LAT_STOP"])
        if a >= P["A_INIZIO"]:
            best = _proponi(best, "stop_linea", "L1", f"STOP a {L['d']:.1f} m: decel {min(a, P['A_PICCO']):.2f}", min(a, P["A_PICCO"]))
    # V1/V2: varco
    W = st.get("varco")
    if W and W.get("conferme", 0) >= P["VARCO_CONF"] and v > 0.3:
        w = W["larghezza"]
        if w < P["VARCO_STOP"]:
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
        # C6 (06/12 SUPER IMPORTANTE): a lato o che sta entrando, col bordo verso il corridoio che si muove DA SOLO verso di noi
        entra_c6 = False
        veic_mosso = cat == "veicolo" and o["eta_s"] >= P["VP_ETA_VEICOLO_S"] and abs(o["vp"]) - 2 * o.get("vp_sig", 0.0) >= 0.5
        if cat in ("vulnerabile", "veicolo") and o["eta_s"] >= P["C6_ETA"]:
            v_in, sg_in, gap_in = c6_moto(o)
            n_prima = st.get("c6_n", {}).get(o.get("id"), 0)            # misure "verso di noi" nell'ultimo secondo (fotogrammi prima)
            misurato = v_in - 2 * sg_in >= P["C6_VX"]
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
                elif entra_c6 and cat == "veicolo" and not veic_mosso and (d < P["C6_D_MIN_VEICOLO"] or (veic_fermo and o.get("largo_tot", 0.0) >= 1.0)):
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
        if not dentro:
            # P4 taglia la traiettoria / A2 tenuto d'occhio
            if cat in ("vulnerabile", "veicolo") and o["eta_s"] >= P["CUTIN_ETA"]:
                verso = -lato                                       # da sx (lato -1) entra andando a destra (vx > 0)
                vx = o["vx"] * verso
                gap = -q
                # 06/12 (sera 173452 02:33-02:51, 12 frenate in piu'): un'auto PARCHEGGIATA a lato "si avvicina" di lato solo perche' ci
                # spostiamo noi verso di lei: un veicolo taglia la strada solo se il suo moto e' confermato; una persona solo se il moto
                # laterale supera anche quello apparente dovuto al nostro (0,6 m/s)
                taglia_ok = (not veic_fermo) if cat == "veicolo" else vx >= P["CUTIN_VX_PERSONA"]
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
                if cat != "struttura":
                    best = _proponi(best, "emergenza", "E1", f"collisione con {nome}: dolce non basta ({a_dolce:.1f})", P["A_EMERG"], oid=o.get("id"))
                    continue
                curva_in_corso = in_curva or abs(k) >= P["K_GIRA"] or abs(st.get("dsterzo_dps", 0.0)) >= P["DSTERZO_GIRA"]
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
                a = a_necessaria(vr, d - P["D_RES_PERSONA"], tl_o)
                ttc = d / vr if vr > 0.05 else math.inf
                gia = o.get("id") in st.get("frena_per", ())
                # attraversa davanti (08/12 #6): si frena come Daniele per lasciarla passare appena la decel arriva a 0,68 (non 1,6:
                # quella e' per chi cammina nel nostro verso e si puo' sorpassare)
                if a >= P["A_PERSONA"] or ttc <= P["TTC_PERSONA"] or ((gia or attraversa) and a >= P["A_INIZIO"]):
                    best = _proponi(best, "frena_dolce", "P1", f"{nome} nel corridoio: decel {min(max(a, P['A_INIZIO']), P['A_PICCO']):.2f}",
                                    min(max(a, P["A_INIZIO"]), P["A_PICCO"]), oid=o.get("id"))
                else:
                    best = _proponi(best, "allerta", "P1", f"{nome} nel corridoio: tenuta d'occhio")
                continue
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
                    and o["n"] >= P["N_EMERG"] and o["eta_s"] >= P["ETA_EMERG_S"] and (not libero_b or not sterzo_in_tempo(v, d, quanto)):
                # 14/12 (R2/R5 O2, 9017 9021 9024 9044): un paletto/transenna DENTRO la sagoma della bici entro lo spazio di frenata: lo
                # sterzo da solo (0,1-0,5 m a 2-3 m) non basta e la posizione laterale col corridoio storto non e' sicura -> frena dolce
                # (fermi a 1 m), + sterzo dal lato libero se c'e'
                a = a_necessaria(v, d - P["C_FERMI"], tl_o)
                best = _proponi(best, "frena_dolce", "O2", f"{nome} dentro la sagoma sul bordo {'sx' if lato < 0 else 'dx'}: frena",
                                min(max(a, P["A_INIZIO"]), P["A_PICCO"]), ("dx" if lato < 0 else "sx", quanto) if libero_b else None, oid=o.get("id"))
                continue
            if V123 and d > P["B_ENTRO_SF"] * sf:
                # 14/12 (R1): oltre 1,5 x lo spazio di frenata non si sposta (muri lontani 8-14 m: la via che gira)
                best = _proponi(best, "allerta", "B1", f"{nome} sul bordo {'sx' if lato < 0 else 'dx'}, lontano ({d:.1f} m > 1,5 x {sf:.1f}): niente sterzo")
                continue
            if libero_b:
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
                vv = _interp(P["V_VARCO"], 1.10 if stretto else 1.30)
                frena = v > vv + 0.1 and cat != "struttura" and d <= P["LONTANO_X_SF"] * sf
                best = _proponi(best, "rallenta" if frena else "sterzo_correzione", "B4",
                                f"{nome} al centro, passaggio a {'dx' if sp > 0 else 'sx'}: sposta {abs(sp):.2f} m",
                                P["A_RALLENTA"] if frena else 0.0, ("dx" if sp > 0 else "sx", abs(sp)))
                continue
        # fermo al centro del corridoio
        if cat == "struttura" and (in_curva or abs(k) >= P["K_GIRA"] or abs(st.get("dsterzo_dps", 0.0)) >= P["DSTERZO_GIRA"]):
            best = _b3(best, o, d, k, sf, v, tl, contati, st, nome)
            continue
        if d > P["LONTANO_X_SF"] * sf:
            best = _proponi(best, "allerta", "A1", f"{nome} lontano")
            continue
        if cat == "struttura" and (d > sf or o["eta_s"] < P["MURO_ETA_S"]):
            best = _proponi(best, "allerta", "A1", f"{nome} davanti: muro non ancora contro (S2)")
            continue
        a = a_necessaria(v, d - (P["D_MOBILI"] if cat == "veicolo" else P["C_FERMI"]), tl)   # dietro un'auto ferma: 3 m (Daniele 04/12)
        if a >= P["A_INIZIO"]:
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
        veic = [o for o in contati if o["cat"] == "veicolo" and penetrazione(o)[0] > 0 and o["d"] <= P["PV_D_VEICOLO"]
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
    mmin = P["MARGINE_BASE"] + P["MARGINE_PER_MS"] * v
    mbs = [None if mm is None else mm + P["HW"] - P["MEZZO_BICI"] for mm in m]   # margini dal bordo della BICI (sx, dx)
    niente_sterzo = None
    if V123 and mbs[0] is not None and mbs[1] is not None:
        # 14/12 (R1, 9000 9001 9002 9019 9022 9025 9028 9029): muri da ENTRAMBI i lati -> l'obiettivo e' il CENTRO fra i due, mai il
        # margine da un lato solo (S8 saltava sx/dx e spingeva verso l'altro muro). Se il centro non lascia il margine: niente sterzo,
        # rallenta alla velocita' di Daniele per quella larghezza.
        spazio = mbs[0] + mbs[1]
        if spazio < 2 * mmin:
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
    else:
        for lato, mb in (("sx", mbs[0]), ("dx", mbs[1])):
            if mb is not None and 0 <= mb < mmin and sposta_ok(st, 2.5, (1 if lato == "sx" else -1) * min(mmin - mb, P["STERZO_MAX"])):
                best = _proponi(best, "sterzo_correzione", "S8", f"margine {lato} {mb:.2f} m < {mmin:.2f}",
                                sterzo=("dx" if lato == "sx" else "sx", min(mmin - mb, P["STERZO_MAX"])))
    if V123 and best is not None and best.get("sterzo_lato") and best["azione"] != "emergenza":
        # 14/12 (R1): NESSUNA correzione (B1/B3/B4/S8/V2/V3/sorpasso) puo' portare la bici sotto il margine dal muro del lato verso cui
        # sterza; senza posto (niente_sterzo) lo sterzo si toglie del tutto
        ml = mbs[1] if best["sterzo_lato"] == "dx" else mbs[0]
        tolto = None
        if niente_sterzo:
            tolto = niente_sterzo
        elif ml is not None and ml - mmin <= 0.05:
            tolto = f"muro {best['sterzo_lato']} a {ml:.2f} m dal bordo bici (margine {mmin:.2f})"
        elif ml is not None and best["sterzo_m"] > ml - mmin:
            best["sterzo_m"] = round(ml - mmin, 2); best["motivo"] += f" | sterzo ridotto a {best['sterzo_m']:.2f} m (muro {best['sterzo_lato']})"
        if tolto:
            best["motivo"] += f" | sterzo tolto: {tolto}"; best["sterzo_lato"], best["sterzo_m"] = None, 0.0
            if best["azione"] == "sterzo_correzione":
                best["azione"] = "allerta"
    if best is None:
        best = dict(azione="niente", decel=0.0, regola="-", motivo="libero", sterzo_lato=None, sterzo_m=0.0, oid=None)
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


def memoria_nuova():
    return dict(att=False, t0=None, t_causa=None, oid=None, regola=None, motivo="", decel=0.0, d=None, storia_v=[],
                st_lato=None, st_t=-99.0)


def _causa(st, mem, sf):
    """(c'e' ancora, distanza) della causa della frenata tenuta."""
    if mem["oid"] == "varco":
        W = st.get("varco")
        ok = bool(W and W.get("conferme", 0) >= P["VARCO_CONF"] and W["larghezza"] < P["VARCO_STOP"])
        return ok, (W["d"] if ok else None)
    if mem["oid"] is None:
        return False, None
    for o in st.get("oggetti", ()):
        if o.get("id") != mem["oid"]:
            continue
        if not filtra(o, st)[0]:
            return False, None
        q, _ = penetrazione(o)
        lim = P["P_BORDO"] if o["cat"] == "struttura" else 0.0              # muro: solo se al centro (di lato parallelo = niente)
        sagoma = o["xr0"] <= P["MEZZO_BICI"] and o["xr1"] >= -P["MEZZO_BICI"]
        ok = q > lim and (sagoma or o["cat"] == "struttura") and o["d"] <= P["LONTANO_X_SF"] * sf
        return ok, (o["d"] if ok else None)
    return False, None


def dopo(dec, st, mem):
    """-> la decisione dopo tenuta, emergenza E3 e isteresi dello sterzo (vedi sopra). Senza V123: dec invariata."""
    if not V123:
        return dec
    t, v = st.get("t"), st["v"]
    if t is None:
        return dec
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
    if st.get("ferma") or v < 0.3 or dec.get("regola") == "Z0":
        mem["att"] = False
    else:
        sf = spazio_frenata(v)
        if dec["azione"] in FRENI_TENUTI:
            oid = dec.get("oid") if dec.get("oid") is not None else ("varco" if dec.get("regola") == "V1" else None)
            if not mem["att"]:
                mem["t0"] = t
            mem.update(att=True, t_causa=t, oid=oid, regola=dec["regola"], motivo=dec["motivo"], decel=max(dec.get("decel") or 0.0, P["A_INIZIO"]))
        elif mem["att"] and (dec.get("regola") in ("B1", "B2", "B4") or (dec.get("regola") == "P1" and dec.get("sterzo_lato"))):
            mem["att"] = False                                         # passaggio di lato trovato (05/12 #17: si passa l'auto ferma)
        elif mem["att"]:
            ok, d = _causa(st, mem, sf)
            if ok:
                mem["t_causa"] = t; mem["d"] = d
            if t - mem["t0"] < P["TIENI_MIN_S"] or t - mem["t_causa"] < P["TIENI_RILASCIO_S"]:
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
            ok, d = _causa(st, mem, sf)
            if ok and d is not None:
                s_arr = v * P["T_LAT_IN_FRENATA"] + v * v / (2 * max(a_eff, 0.05))
                a_serve = a_necessaria(v, d - P["ESC_MARGINE"], P["T_LAT_IN_FRENATA"])
                if s_arr > d - P["ESC_MARGINE"] and (a_serve > P["A_PICCO"] or a_eff < 0.8 * a_serve):
                    # con la decel misurata non ci si ferma: emergenza se nemmeno la frenata dolce piena basta (2 passi di fila), o se la
                    # decel misurata resta sotto quella che serve da ESC_T_SOTTO_S (il freno chiesto non la da')
                    mem["n_oltre"] = mem.get("n_oltre", 0) + 1 if a_serve > P["A_PICCO"] else 0
                    mem["t_sotto"] = mem.get("t_sotto") or t
                    e3 = mem["n_oltre"] >= 2 or t - mem["t_sotto"] >= P["ESC_T_SOTTO_S"]
                else:
                    mem["n_oltre"], mem["t_sotto"] = 0, None
                if e3:
                    dec.update(azione="emergenza", regola="E3", decel=P["A_EMERG"],
                               motivo=f"freno tenuto {t - mem['t0']:.1f} s: con la decel misurata {a_eff:.2f} m/s2 si ferma in {s_arr:.1f} m, "
                                      f"libero {max(d - P['ESC_MARGINE'], 0.0):.1f} m, serve {min(a_serve, 9.9):.2f} ({mem['motivo'][:60]})")
        if not mem["att"]:
            mem["n_oltre"], mem["t_sotto"] = 0, None
    lato = dec.get("sterzo_lato")
    if lato:
        if mem["st_lato"] and lato != mem["st_lato"] and t - mem["st_t"] < P["STERZO_ISTERESI_S"] and dec["azione"] != "emergenza":
            dec["motivo"] += f" | sterzo {lato} tolto: {mem['st_lato']} {t - mem['st_t']:.1f} s fa (isteresi)"
            dec["sterzo_lato"], dec["sterzo_m"] = None, 0.0
            if dec["azione"] == "sterzo_correzione":
                dec["azione"] = "allerta"
        else:
            mem["st_lato"], mem["st_t"] = lato, t
    dec["a_mis_v123"] = round(a_mis, 2)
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
