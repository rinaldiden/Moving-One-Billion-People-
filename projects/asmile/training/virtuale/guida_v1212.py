#!/usr/bin/env python3
"""guida_v1212.py — Asmile v1.2.12, comparto 7 (REGOLE): lo strato di GUIDA chiesto da Daniele il 21/12 sera
(«il maestro deve apportare anche modifiche alla guida ... sterzate e frenate che si possono evitare»).

Gira DOPO regole_asmile.decidi() + dopo() (stessa memoria per giro, chiamato da regole_asmile.dopo() con V1212), sul Pi e nel rigioco.
Ingressi: la decisione di adesso (dec), quella prima della tenuta (raw), lo stato st delle regole (t, v, k, oggetti tenuti dai filtri F*,
ferma, sterzo_ok). Nessuna rete, nessun I/O: solo confronti e qualche moltiplicazione (~decine di microsecondi).

Cosa cambia (ognuna con la decisione di Daniele; ASMILE_REGOLE=v1211 rifa' esattamente la v1.2.11):
  D058  muri con piu' decisione: la correzione di margine (S8/CC/B1) ha gradi PROPORZIONALI al margine che manca e alla distanza del muro
        (cinematica: spostarsi di 'manca' metri prima di arrivare al muro), non 12 gradi fissi; parte PRIMA guardando il muro a 4-8 m
        (margine previsto sotto il minimo = correzione dolce gia' adesso); resta TENUTA finche' il margine del lato protetto torna sopra
        l'obiettivo (il lato si ricorda per 1 s: un fotogramma senza muro non molla), tetto 4 s.
  D073  (Daniele 22/12: «devono cominciare quando il muro si avvicina lateralmente per mantenere la distanza») la correzione dai muri
        parte quando il margine di un lato CALA nel tempo (>= 0,15 m/s e >= 0,12 m in 1 s, muro entro 1,2 m), anche sopra la soglia, e
        riporta alla distanza che c'era prima; il muro lontano (4-8 m) stretto conta solo se si avvicina di lato; la soglia minima resta.
  D060  niente ping-pong fra due muri: ogni lato si RICORDA per 1 s (dove era il muro); con muri da entrambi i lati si punta al CENTRO del
        varco e lo spostamento non supera META' dello spazio libero dall'altro lato (vale per tutte le correzioni laterali, anche
        B1/B3/B4/sorpasso); il lato opposto si corregge (entro 3 s) solo se il suo margine e' PEGGIORE di quello appena corretto.
  D055  gradi: fino a 45 sotto 8 km/h, 20 sopra (D051); la velocita' viene dalla ruota (st['v'] = encoder ruota).
  5     frenate evitabili: (a) una frenata per un ostacolo FISSO (muro, edificio, varco fra muri, alberi...) TENUTA con la causa sparita
        mentre le regole di adesso dicono che il corridoio passa (AC, CC, B1, B2, B4, B3 "si sta curvando"/"passaggio") si molla subito;
        (b) una frenata nuova per un ostacolo fisso subito dopo un fotogramma che diceva "il corridoio passa" aspetta UN fotogramma di
        conferma (pre-carica intanto), salvo ostacolo entro 1,2 m; (c) STOP: il "rallenta" della linea (decel necessaria bassa) non porta
        la bici sotto V_STOP_MIN (porta la velocita' obiettivo al limiter: niente fermate 3-6 m prima della linea, poi frena la L1);
        (d) STRISCE (X1): niente fermata se la persona e' fuori dal corridoio di almeno 0,30 m, oltre 2,5 m, e non si avvicina di lato.
  6     albero (D020): un oggetto DENTRO la sagoma a 0,6-2 m che RESTA (3 fotogrammi, >= 0,4 s) e si AVVICINA fa frenare fino a fermi anche
        se "si sta curvando" (B3) e anche sotto lo spazio di frenata di adesso.
  D072  STOP: la ruota anteriore si ferma APPENA PRIMA della linea (0,30 m, mai oltre, mai piu' di 1 m prima): punto di fermata fissato
        dalla linea confermata e portato avanti con l'encoder ruota, decel necessaria ricalcolata a ogni ciclo, impegnati fino a ruota
        ferma (il freno non si apre fra "rallenta" e frenata), <= 1,6 m/s2 (sostituisce 5(c) V_STOP_MIN; G['PF'] = False la rimette).
Frenate GIUSTE mai toccate: persone, bici, veicoli, animali, paletti/pali/transenne (O2), STOP (frenata L1), emergenze, D020 "RESTA".
"""
import math
import re

import regole_asmile as RA

VERSIONE = "1.2.12-guida"

# ------------------------------------------------------------------------------------------------ numeri (ognuno con la fonte)
G = dict(
    D_VICINO=(1.5, 4.0),      # margine "di adesso": muri/oggetti a lato a 1,5-4 m (come regole_asmile/asmile_nuovo, S8)
    LONTANO_MB_MIN=-0.25,     # D058 «prima»: un muro lontano piu' dentro di 0,25 m non e' un lato ma un ostacolo davanti (B1/B3/B4)
    D_LONTANO=(4.0, 8.0),     # D058 «prima»: il muro a 4-8 m da' il margine PREVISTO (si corregge dolce gia' adesso SOLO se si avvicina, D073)
    # ---- D073 (Daniele 22/12: «devono cominciare quando il muro si avvicina lateralmente per mantenere la distanza») ------------------
    AVV_S=1.0,                # D073: l'avvicinamento laterale si misura sull'ultimo 1 s di margini dello stesso lato (retta ai minimi quadrati)
    AVV_N=3, AVV_DUR=0.5,     #   almeno 3 misure in almeno 0,5 s (la stereo dei muri sfarfalla di 0,1-0,3 m fra fotogrammi: niente da 2 punti)
    AVV_VEL=0.15,             #   si avvicina = il margine cala di almeno 0,15 m/s ...
    AVV_CALO=0.12,            #   ... e di almeno 0,12 m dalla distanza che c'era (sotto e' rumore)
    AVV_VEL_MAX=1.0,          #   oltre 1 m/s non e' il muro che si avvicina ma un pezzo nuovo che entra in vista (spigolo in curva: 10:03 10,3 s,
                              #   11:34 312,1 s a ~2 m/s, Daniele non sterza): lo decidono le altre regole
    AVV_ENTRO=1.20,           #   solo muri entro 1,2 m dal bordo della bici (piu' lontano la bici non si tiene a un muro: si va per la strada)
    AVV_ANTICIPO_S=0.6,       #   lo spostamento recupera il calo + quanto il muro si avvicinera' ancora nella latenza dello sterzo (~0,6 s)
    MEM_S=2.0,                # D060/D058: un lato misurato si ricorda 2 s (giro 16:55 37-49 s: i due muri visti a fotogrammi alterni, buchi fino a 1,5 s)
    CENTRALE=0.30,            # oggetto che copre il centro (xr0 < -0,3 e xr1 > 0,3) = ostacolo, non un lato (come asmile_nuovo)
    TENUTA_MAX_S=4.0,         # D058 «tenuta finche' il margine torna sopra soglia»: tetto di sicurezza 4 s (prima 3 s, molla a 1 s)
    OPPOSTO_S=3.0,            # D060: «corse a lato alternato in meno di 3 s» = ping-pong; dentro 3 s il lato opposto solo se peggiore
    CENTRO_OK=0.05,           # D060: correzioni sotto 5 cm = niente sterzo
    CENTRO_BANDA=0.10,        # D060: fuori centro di meno di 10 cm = centrato (la stereo dei muri sfarfalla di 0,1-0,3 m fra fotogrammi)
    D_MURO=(0.8, 8.0), MURO_S=1.5,   # D060: muro di un lato = il margine piu' stretto visto a 0,8-8 m nell'ultimo 1,5 s
    A_LAT=1.31,               # D058: accelerazione laterale massima della correzione = p90 di Daniele in curva (regole_asmile A_LAT)
    GRADI_MIN=2.0,            # sotto 2 gradi di manubrio la correzione non sposta (gioco della cinghia); D058 parte da qui
    L_MIN=1.5,                # strada minima per la correzione (m): anche col muro vicino lo spostamento si fa in >= 1,5 m ...
    T_MIN_S=1.0, T_CHIUDE_S=1.0,              #   ... e in >= 1 s di strada (una correzione di Daniele dura ~0,5 s a meta' picco, intera ~1 s)
    RAPPORTO=0.55, PASSO=1.15,   # cinematica della bici (config/asmile_001.json, asmile/sterzo.py)
    V_LENTO=8.0 / 3.6,        # D055: sotto 8 km/h (ruota) fino a 45 gradi; sopra 20 (D051). Velocita' 20 gradi/s SEMPRE (D055.1, Daniele 22/12:
                              #   «la velocita' max e' 20° sec come per le sterzate normali»)
    TETTO_LENTO=45.0, TETTO=20.0, VEL_LENTO=20.0, VEL=20.0,
    D_CONF_MIN=1.2,           # 5(b): un ostacolo fisso entro 1,2 m frena subito, senza aspettare la conferma
    CONF_S=0.45,              # 5(b): "il fotogramma prima" = entro 0,45 s (le regole girano a ~5 Hz)
    V_STOP_MIN=1.2,           # 5(c): il rallenta della linea di STOP non scende sotto 1,2 m/s (4,3 km/h); poi la L1 frena fino alla linea
    SG_MENO=0.3, SG_VP_MIN=0.5,   # SG: si segue chi precede a (sua velocita' - 0,3 m/s); sotto 0,5 m/s e' fermo: fino a fermi come prima
    P5_ENTRA_MS=0.5,          # P5 frena solo se la Persona entra verso il centro a >= 0,5 m/s (10:03 1071,3 s: 1,2 m/s; le 12 inutili: < 0,4)
    D065_CONTATTO_M=1.0, D065_CONTATTO_S=1.0,   # D065: entro 1 m o 0,8 s dall'ostacolo la frenata resta sempre
    D065_LATERALE_M=0.8,      # D065 passaggi stretti (V1, O2 su muro sul bordo): la frenata resta solo entro 0,8 m
    CURVA_V_MIN=1.0, CURVA_DOPO_FERMO_S=2.0,   # la curvatura conta solo con la bici in moto (>= 1 m/s) e non entro 2 s da una ripartenza
    D065_K_CRESCE=0.03,       # D065: "entra nella curva" = |k| cresce di >= 0,03 1/m in 0,6 s
    D065_V_MANOVRA=5.0 / 3.6, # D065: sotto 5 km/h = manovra
    D065_V_PASSO=0.8,         # D065: "rallenta" porta al massimo a passo d'uomo (2,9 km/h), mai a fermi
    D065_LONTANO_D=3.5, D065_LONTANO_T=1.6,     # D065: muro/sfondo oltre max(3,5 m, 1,6 s): prima rallenta (da 3 m/s a 1,6 m/s2 con 0,3 s
                              #   di ritardo ci si ferma in 3,7 m: a 4,8 m c'e' ancora 1 m di cuscinetto)
    D065_PAL_D=3.5, D065_PAL_T=1.7,             # paletti/fioriere oltre max(3,5 m, 1,7 s): prima rallenta (10:03 1038,8 s: palo 4,3 m a 9,5 km/h
                              #   = 1,6 s, frenata giusta: subito dopo un'auto passa sulle strisce)
    V1_CONF_N=3, V1_CHIUSO_M=0.30, V1_T_S=1.5,   # varco < bici: frena se visto in 3 fotogrammi in 0,8 s (10:03 103,4 s: 4), o quasi chiuso
                              #   (< 0,30 m: 1340,5 s 5 cm), o vicino nel tempo (<= 1,5 s); se no prima rallenta
    VEICOLO_MOTO_VX=0.25, VEICOLO_MOTO_CHIUDE=0.3,   # veicolo "fermo" che si muove: di lato verso il corridoio >= 0,25 m/s, o la distanza
                              #   cala piu' in fretta di noi di >= 0,3 m/s (10:03 1041,9 s furgone che entra; 984-995 s auto in retromarcia)
    SEMAFORO_COMANDA=False,   # D063: la regola del semaforo resta in OMBRA finche' la testa del maestro (stato della lampada) non e' firmata
    SEMAFORO_CONFERME=2,      # D063: stato della lampada uguale in 2 fotogrammi
    SEM_D_MAX=25.0, SEM_RICORDA_S=12.0,   # D069: semaforo presente = visto negli ultimi 12 s entro 25 m
    SEM_DOPO_VERDE_S=10.0,
    INC_SEM_D=8.0, INC_SEM_S=20.0,        # D069: ripartiti col verde dopo l'attesa al semaforo: una "linea" entro 8 m vista nei primi 4 m e'
                              #   la stessa intersezione (10:03 829,7 s: le strisce a 3,8 m); lo STOP vero a 11,5 m (751 s) resta
    INC_LINEA_RAGGIUNTA_M=1.0,            # fermi ALLA linea = l'ultima L1 diceva <= 1 m
    INC_STRISCE_M=4.0, INC_STRISCE_D=6.0, # D069: ripartiti da una linea: nei primi 4 m una "linea" entro 6 m sono le strisce dopo la linea    # D069: "dopo il verde" = entro 10 s da quando la bici era quasi ferma col semaforo presente
    SEM_VA_VIA_FRAZ=0.0,      # il veicolo davanti "va via" solo se la sua distanza NON cala mentre noi avanziamo (piu' veloce di noi): mai per uno che si avvicina
    X1_GAP=0.30,              # 5(d): persona fuori dal corridoio di almeno 0,30 m (P5_GAP di regole_asmile) ...
    X1_D_MIN=2.5,             #   ... e oltre 2,5 m ...
    X1_VX=0.20,               #   ... che non si avvicina di lato (bordo verso il corridoio a meno di 0,20 m/s su >= 0,4 s)
    X1_ETA=0.4,
    ALB_D=(0.4, 2.0),         # 6: zona "vicino" dentro la sagoma 1,10 m (si frena con l'oggetto entro 2 m) ...
    ALB_N=3, ALB_DUR=0.35, ALB_FIN=1.2,   # (0,35 s: 16:55 190,9-191,3 s, muro letto "persona" in 3 fotogrammi in 0,39 s)   # 6: 3 fotogrammi di fila in 1,2 s, per almeno 0,4 s
    DAV_D_MAX=6.0,            # D064.1: ostacolo davanti giudicato fino allo spazio di frenata (al massimo 6 m; al 10:03 385 s: palo 2,8-3,5 m)
    DAV_MARGINE=0.10,         # D064.2: per uscirne ci si sposta di quanto entra + 0,10 m (come B1)
    DAV_D_SUBITO=1.0,         # entro 1 m frena sempre
    DAV_D_DECIDE=3.6, DAV_T_DECIDE=1.6,   # si decide solo vicino: entro 3,6 m e 1,6 s (albero 10:03 385 s: 2,8 m a 1,8 m/s = 1,5 s;
                              #   muro 16:55 86,6 s: 3,1 m a 1,9 m/s). Piu' lontano, nei 4 giri, 12 frenate nuove dove Daniele NON ha frenato
    DAV_BUCO_S=0.6,           # un fotogramma senza (buco <= 0,6 s) non azzera la storia (16:55 86,3 s: il muro davanti salta un fotogramma)
    DAV_D_CENTRO=2.5,         # D065: "copre il centro" frena solo entro 2,5 m (16:55 86,9 s a 2,1 m si'; 11:34 203,7/387,9/490,1 s a 3,0 m no:
                              #   Daniele gira prima, il muro esce dal corridoio vero)
    DAV_TIENI_S=0.6,          # la frenata B3V resta 0,6 s dopo l'ultimo fotogramma che la chiede (16:55 87,9 s: un fotogramma senza muro)
    DAV_PROTETTA_S=0.8,       # D065 non tocca una frenata che continua (entro 0,8 s) una frenata protetta (D067 3000032: 10:03 105,5 s
                              #   dopo il varco di 103,4 s Daniele non vuole la frenata in curva)
    DAV_ESCE=0.05,            # D064.1: se in 3 fotogrammi l'oggetto non esce dalla sagoma di almeno 5 cm, lo sterzo non ci porta fuori
    # ---- D072 (Daniele 22/12: «gli stop a cui ci fermiamo dobbiamo fermarci appena prima della linea!») -------------------------------
    D073=True,                # D073: correzioni dai muri quando il muro si AVVICINA di lato (False = come prima: solo soglia + muro lontano stretto)
    D074=True,                # D074.1 (Daniele 22/12 dopo il giro delle 16:00): angoli come la 1.2.12, si corregge la DURATA (False = come il 22/12)
    D074_APPR=0.10,           #   il lato "si avvicina" se il suo margine misurato cala di >= 0,10 m/s (retta sull'ultimo AVV_S, >= AVV_N misure)
    D074_MB_DURO=0.10,        #   sotto 0,10 m dal bordo bici (= fuori dal corridoio 1,30) si corregge anche andando dritti
    D074_DERIVA_S=0.6,        #   dopo il rilascio la bici va ancora 0,6 s col muso girato (Daniele raddrizza): conta nello spostamento
    D074_PSI_MAX=6.0,         #   muso girato al massimo 6 gradi rispetto all'inizio della correzione, poi molla. 22/12 sera (prova a GIRO CHIUSO,
                              #   v1_2_12_guida/giro_chiuso_sterzo.py): con 12 il muso girato porta il muro di 3 m davanti 0,4 m piu' vicino (2o vicolo
                              #   84,7-86,5 s); con 6: fotogrammi col muro oltre il bordo bici 16 -> 9 (Daniele 9, v1.2.11 15); soglie di margine invariate (D075.9)
    D074_BLOCCO_S=1.5,        #   dopo il rilascio lo stesso lato non riparte per 1,5 s, salvo muro sotto MB_DURO che si avvicina
    D075=True,                # D075 (Daniele 22/12 sera, muretto 188,2 s): la correzione via da un muro MISURATO fuori dal corridoio non la
                              #   toglie un muro ricordato dall'altro lato ne' il «lato appena protetto» (False = come D074.1)
    D075_FRENA_B3=True,       # D075.3: muro davanti mentre la bici gira per lo STERZO DI ASMILE (correzione in corso o finita da < 1 s),
    D075_CURVA_PROPRIA_S=3.0, #   dentro lo spazio di frenata ed entro 3,6 m: B3 frena (la curva non e' la strada); 3 s: al muretto la correzione finisce a
                              #   185,5 s ma il muso resta girato e la bici gira a sx fino a 188,2 s
    D075_VEICOLO_LONTANO=True,  # D075.4: veicolo FERMO lontano (oltre max(3,5 m, 1,6 s) + 3 m): prima rallenta, frena se resta (O1)
    PF=True,                  # D072: PUNTO DI FERMATA della linea di STOP (False = come la v1.2.12 del 21/12: _stop_linea)
    PF_RUOTA_OBIETTIVO=0.30,  # D072: ruota anteriore ferma 0,30 m prima della linea (mai oltre, mai piu' di 1 m prima)
    PF_RUOTA_DIETRO_MUSO=0.0, # la distanza della linea (L1) e' dalla PUNTA DEL MUSO = Z camera - 0,30 m (sporgenza_muso_cm misurata) e la
                              #   punta del muso E' il davanti della gomma anteriore (Daniele 22/12: «hai da cam a fine ruota ant - che e'
                              #   quella fa fede»): niente scarto fra muso e ruota -> muso/ruota fermi 0,30 m prima della linea
    PF_STIMA_VICINE=2.0,      # posizione della linea = mediana delle stime (odometro + d) viste entro 2 m dalla piu' vicina: da vicino la
                              #   distanza e' piu' giusta (10:03 1022-1031 s: a 5-9 m la linea "stava" a 9,2-10,5 m, da vicino a 12,0 m)
    PF_NUOVA_M=1.5,           # una stima che si scosta piu' di max(1,5 m, 25% d) da tutte quelle tenute = un'altra linea: si riparte da li'
    PF_RICORDA_S=10.0,        # linea non piu' vista (sotto la bici, coperta): il punto resta e si porta avanti con l'encoder ruota per 10 s
    PF_PASSATA_M=0.5,         # muso oltre la linea di 0,5 m = passata: il punto si chiude ...
    PF_PASSATA_IMPEGNATI_M=2.0,   # ... ma se si sta frenando per lo STOP si frena fino a fermi (entrare nell'incrocio lanciati e' peggio)
    PF_RIPARTE_V=0.3, PF_RIPARTE_M=2.0,   # quasi fermi vicino alla linea (<= 0,3 m/s entro 2 m) e Daniele riparte (+0,3 m/s): se si e' entro
                              #   1 m dal punto (o gia' oltre la linea) e' fatto e si molla (D068: ripartire lo decide Daniele); piu' lontano si
                              #   frena ancora fino alla linea (10:03 1031,9 s: 0,18 m/s a 1,3 m, Daniele riparte: frena alla linea, oltre no)
    PF_A_PROFILO=0.68,        # il "rallenta" non porta mai la bici sotto la velocita' da cui una frenata a 0,68 (A_INIZIO di Daniele)
                              #   finisce sul punto: v_profilo = sqrt(2 x 0,68 x strada libera); la frenata vera parte da 0,68 come oggi
    PF_A_TIENI=0.5,           # in frenata (impegnati) sotto 0,5 m/s2 necessari si passa a "rallenta" con v_obiettivo = v_profilo
                              #   (la richiesta stop_linea al limiter chiede almeno 0,5: la bici si fermerebbe corta)
    PF_A_MIN=0.30,            # impegnati: sotto 0,30 m/s2 (il minimo che il limiter da' al rallenta) necessari si arriva piano senza frenare (pinza pronta: pre-carica)
    PF_PASSO_S=1.0,           # "rallenta" = frena con la decel necessaria fino a v - a x 1 s (ricalcolata ogni ciclo, 0,2 s): non si apre
    PF_V_FINE=0.4, PF_FINE_M=0.35,  # ultimi cm: sotto 0,4 m/s ed entro 0,35 m dal punto: "fermati adesso" (0,5 m/s2) fino a ruota ferma
    PF_FERMI_V=0.1,           # ruota ferma (< 0,1 m/s dall'encoder): fermata fatta; entro 1 m dal punto = fermi ALLA linea
    PF_ALLA_LINEA_M=1.0,
    PF_V_RITARDO_S=0.25,      # sul Pi (senza conteggi): la v dell'encoder e' la media degli ultimi 0,5 s -> la strada integrata e' indietro di v x 0,25 s
)

# classi: chi NON e' un ostacolo fisso (le loro frenate non si toccano mai)
MOBILI = ("persona", "bici", "ciclista", "veicolo", "auto", "moto", "camion", "bus", "furgone", "animale", "cane", "gatto", "pedone")
PALETTI = ("paletto", "palo", "transenna", "cono", "bidone", "barriera", "colonnina", "dissuasore")    # O2: Daniele 9501 «frena sempre»
FRENI = ("frena_dolce", "stop_linea", "emergenza")
# 6: strutture LUNGHE (lato della via): in curva entrano nel corridoio dritto per forza; le giudica la D020 sul corridoio curvo (B3).
# Il rigioco dei 4 giri: con i muri dentro, 9 frenate nuove a passo d'uomo vicino ai muri (manovre di Daniele), senza 0 nuove sui muri.
LUNGHI = ("muri", "muro", "edifici", "vetr", "porta", "recinzione", "ringhiera", "siepe", "cancello", "griglia")
FRENI_E_RALL = FRENI + ("rallenta",)


def memoria_nuova():
    return dict(lati={"sx": None, "dx": None}, lontani={"sx": None, "dx": None}, ult=None, ten=None, passa_t=None, avv={},
                alb=[], ogg={}, att_conf=None, pf=None, odo=dict(s=0.0, t=None))


# ------------------------------------------------------------------------------------------------ D055: tetti per velocita'
def tetto_gradi(v):
    """D055: gradi di manubrio massimi a velocita' v (m/s, encoder ruota): 45 sotto 8 km/h, 20 sopra (D051). v ignota = 20."""
    return G["TETTO_LENTO"] if (v is not None and 0.0 <= v < G["V_LENTO"]) else G["TETTO"]


def tetto_vel(v):
    """D055.1: gradi di manubrio/s massimi: 20 a ogni velocita' (D051, Daniele 22/12). v ignota = 20."""
    return G["VEL_LENTO"] if (v is not None and 0.0 <= v < G["V_LENTO"]) else G["VEL"]


def gradi_cinematica(metri, L, v, tetto=None, chiude=True):
    """D058: gradi di manubrio per spostare la bici di 'metri' in L metri di strada (arco: m = k L^2 / 2), accelerazione laterale
    <= A_LAT, fra GRADI_MIN e il tetto D055. Cresce col margine che manca e quando il muro e' vicino; poco se il muro e' lontano."""
    if metri is None or metri <= 0 or v is None or v <= 0:
        return 0.0
    # D067 («troppo vicino: doveva correggere prima o di piu'»): la correzione si chiude in al massimo T_CHIUDE_S di strada, non sull'intera
    # distanza dal muro (10:03 37,5 s: muro a 3,4 m, 4 gradi erano pochi); mai sotto L_MIN / 1 s (quanto basta, niente rimbalzi)
    L = max(G["L_MIN"], min(L, v * G["T_CHIUDE_S"]) if chiude else L, v * G["T_MIN_S"])   # (chiude=False: D058 "prima", dolce)
    k = 2.0 * metri / (L * L)
    k = min(k, G["A_LAT"] / (v * v))
    g = math.degrees(math.atan(k * G["PASSO"])) / G["RAPPORTO"]
    return round(min(max(g, G["GRADI_MIN"]), tetto_gradi(v) if tetto is None else min(tetto, tetto_gradi(v))), 1)


# ------------------------------------------------------------------------------------------------ lati (D058, D060)
def _lati_adesso(tenuti):
    """-> (vicino, lontano): per lato {'sx'|'dx': (margine dal bordo bici m, d m)} il piu' stretto, dagli oggetti TENUTI."""
    vic, lon, tutti = {}, {}, {}
    hb = RA.P["MEZZO_BICI"]
    for b in tenuti:
        d = b.get("d")
        if d is None or not (0.3 <= d <= G["D_LONTANO"][1]):
            continue
        x0, x1 = b["xr0"], b["xr1"]
        if x0 < -G["CENTRALE"] and x1 > G["CENTRALE"]:
            continue                                              # al centro: ostacolo, non un lato
        cen = 0.5 * (x0 + x1)
        lato, mb = ("sx", -x1 - hb) if cen < 0 else ("dx", x0 - hb)
        dove = vic if G["D_VICINO"][0] <= d <= G["D_VICINO"][1] else (lon if d > G["D_VICINO"][1] else None)
        if dove is not None and (lato not in dove or mb < dove[lato][0]):
            dove[lato] = (mb, d)
        if G["D_MURO"][0] <= d and mb >= G["LONTANO_MB_MIN"] and (lato not in tutti or mb < tutti[lato][0]):
            tutti[lato] = (mb, d)                                 # D060: il muro di quel lato, a qualunque distanza 0,8-8 m
    return vic, lon, tutti


def _aggiorna_lati(mem, tenuti, t, v, margini=None):
    """memoria per lato: il margine vicino misurato resta valido MEM_S (e finche' la bici non ha passato il punto).
    margini = st['margini'] delle regole (dal bordo del corridoio, 1,5-4 m): se ci sono valgono come misura vicina di adesso."""
    vic, lon, tutti = _lati_adesso(tenuti)
    for i, lato in enumerate(("sx", "dx")):
        mm = (margini or (None, None))[i]
        if mm is not None:
            mb = mm + RA.P["HW"] - RA.P["MEZZO_BICI"]
            if lato not in vic or mb < vic[lato][0]:
                vic[lato] = (mb, vic[lato][1] if lato in vic else 2.5)
    for lato in ("sx", "dx"):
        if lato in vic:
            mem["lati"][lato] = dict(mb=vic[lato][0], d=vic[lato][1], t=t, v=v)
        if lato in lon:
            mem["lontani"][lato] = dict(mb=lon[lato][0], d=lon[lato][1], t=t, v=v)
        else:
            mem["lontani"][lato] = None                           # il lontano vale solo se visto adesso
    out = {}
    for lato in ("sx", "dx"):
        q = mem["lati"][lato]
        if q is not None and t - q["t"] > G["MEM_S"]:            # la via continua: il lato resta finche' non passa MEM_S
            mem["lati"][lato] = q = None
        out[lato] = q
    # D060: dove sono i muri dei due lati = il margine piu' stretto visto (0,8-8 m) nell'ultimo MURO_S (filtra lo sfarfallio della stereo)
    mu = {}
    for lato in ("sx", "dx"):
        h = [x for x in mem.setdefault("storia", {}).get(lato, []) if t - x[0] <= G["MURO_S"]]
        if lato in tutti:
            h.append((t,) + tutti[lato])
        if lato in vic:
            h.append((t,) + vic[lato])
        mem["storia"][lato] = h
        mu[lato] = min((x[1] for x in h), default=None)
    return out, vic, mem["lontani"], mu


def _avvicina(mem, chiave, t, mb):
    """D073: il muro di un lato si AVVICINA lateralmente? Storia dei margini misurati ADESSO (mai i ricordati) nell'ultimo AVV_S.
    -> (calo m/s > 0, distanza di prima = la piu' larga della finestra, margine adesso dalla retta) se si avvicina, altrimenti None."""
    h = [x for x in mem.setdefault("avv", {}).get(chiave, []) if t - x[0] <= G["AVV_S"]]
    if mb is not None:
        h.append((t, mb))
    mem["avv"][chiave] = h
    if len(h) < G["AVV_N"] or h[-1][0] - h[0][0] < G["AVV_DUR"] or mb is None:
        return None
    tm = sum(x[0] for x in h) / len(h); mm = sum(x[1] for x in h) / len(h)
    sxx = sum((x[0] - tm) ** 2 for x in h)
    pend = sum((x[0] - tm) * (x[1] - mm) for x in h) / sxx
    ora = mm + pend * (t - tm)
    prima = mm + pend * (h[0][0] - tm)
    if G["AVV_VEL"] <= -pend <= G["AVV_VEL_MAX"] and prima - ora >= G["AVV_CALO"] and ora < G["AVV_ENTRO"]:
        return (-pend, prima, ora)
    return None


def _pendenza(mem, chiave, t, mb):
    """D074: velocita' (m/s) con cui cambia il margine MISURATO ADESSO di un lato (retta sull'ultimo AVV_S); None = poche misure."""
    h = [x for x in mem.setdefault("pend", {}).get(chiave, []) if t - x[0] <= G["AVV_S"]]
    if mb is not None:
        h.append((t, mb))
    mem["pend"][chiave] = h
    if len(h) < G["AVV_N"] or h[-1][0] - h[0][0] < G["AVV_DUR"]:
        return None
    tm = sum(x[0] for x in h) / len(h); mm = sum(x[1] for x in h) / len(h)
    return sum((x[0] - tm) * (x[1] - mm) for x in h) / sum((x[0] - tm) ** 2 for x in h)


def _ep_avanza(mem, t, v):
    """D074: integra la correzione in corso con la cinematica della bici (gradi chiesti al ciclo prima): muso girato psi (gradi) e
    spostamento laterale y (m). -> motivo per mollare, o None."""
    ep = mem.get("ep")
    if ep is None:
        return None
    dt = max(0.0, min(t - ep["tl"], 0.5))
    k = math.tan(math.radians(ep["g"] * G["RAPPORTO"])) / G["PASSO"]
    ep["y"] += v * math.sin(math.radians(ep["psi"])) * dt
    ep["psi"] = min(89.0, ep["psi"] + math.degrees(v * k * dt))
    ep["tl"] = t
    previsto = ep["y"] + v * G["D074_DERIVA_S"] * math.sin(math.radians(ep["psi"]))
    if previsto >= ep["metri"]:
        return f"spostamento fatto ({previsto:.2f} m >= {ep['metri']:.2f})"
    if ep["psi"] >= G["D074_PSI_MAX"]:
        return f"muso girato {ep['psi']:.0f} gradi"
    if t - ep["t0"] >= G["TENUTA_MAX_S"]:
        return "tetto 4 s"
    return None


def _opposto(lato):
    return "dx" if lato == "sx" else "sx"


def _togli_sterzo(dec, perche):
    if dec.get("sterzo_lato"):
        dec["motivo"] = dec.get("motivo", "") + f" | sterzo tolto: {perche}"
    dec["sterzo_lato"], dec["sterzo_m"], dec["sterzo_gradi"] = None, 0.0, None
    if dec.get("azione") == "sterzo_correzione":
        dec["azione"] = "allerta"
    return dec


def _margine(dec, st, mem, t, v):
    """D058 + D060 sulle correzioni laterali. -> dec (copia). Memoria: lati (ricordati), lontani (conferma), ult (ultimo lato protetto
    da una correzione su muro VICINO), ten (tenuta D058)."""
    k = max(abs(st.get("k") or 0.0), abs(st.get("k_max_1s") or 0.0))   # curva tenuta nell'ultimo secondo: S8 non giudica (come §5.3)
    tenuti = st.get("tenuti") or []
    lati, vic, lon, muro = _aggiorna_lati(mem, tenuti, t, v, st.get("margini"))
    dec = dict(dec)
    if (dec.get("azione") == "emergenza" or st.get("ferma") or v < RA.P["V_STERZO_MIN"] or not st.get("sterzo_ok", True)
            or dec.get("regola") == "Z0" or k > RA.P["S8_K_MAX"]):
        mem["ten"] = None                                         # curva forte / passo d'uomo / niente sterzo: come la v1.2.11
        mem["ep"] = None
        return dec
    mmin, mduro = RA.margine_min(v), RA.margine_duro(v)
    obiettivo = RA.obiettivo_margine(mmin)
    m_of = {q: (None if lati[q] is None else lati[q]["mb"]) for q in ("sx", "dx")}
    d_of = {q: (None if lati[q] is None else lati[q]["d"]) for q in ("sx", "dx")}
    margine_regola = dec.get("regola") in ("S8", "CC", "B1") or bool(dec.get("tenuta_lat")) or dec.get("sterzo_da") == "CC"
    altra = dec.get("sterzo_lato") if (dec.get("sterzo_lato") and not margine_regola) else None
    # ultimo lato protetto (D060): vale 3 s dalla fine della correzione e solo finche' quel lato e' ancora stretto
    u = mem.get("ult")
    if u is not None:
        mu = m_of.get(u["prot"])
        if t - u["t"] >= G["OPPOSTO_S"] or (mu is not None and mu >= obiettivo):
            mem["ult"] = u = None
    # lookahead D058: muro a 4-8 m che arriva stretto, confermato in 2 fotogrammi di fila (non un pezzo che sfarfalla)
    conf = mem.setdefault("lon_conf", {})
    for q in ("sx", "dx"):
        x = lon.get(q)
        ok = x is not None and G["LONTANO_MB_MIN"] <= x["mb"] < mmin
        if G["D073"]:
            av = _avvicina(mem, "lon_" + q, t, None if x is None else x["mb"])
            ok = ok and av is not None                            # D073: il muro lontano stretto conta solo se si AVVICINA di lato
            conf[q] = (t, 2 if ok else 0)                         #   (l'avvicinamento si vede su >= 3 misure: vale gia' come conferma)
            continue
        prec = conf.get(q)
        conf[q] = (t, (prec[1] + 1) if (ok and prec is not None and t - prec[0] <= G["CONF_S"]) else (1 if ok else 0))
    cand, nota = None, None                                       # cand = (prot, lato, metri, L, perche, vicino)
    due = {q: (m_of[q] if muro.get(q) is None else (muro[q] if m_of[q] is None else min(m_of[q], muro[q]))) for q in ("sx", "dx")}
    mem["due"] = due
    mem["m_of"] = m_of
    # D074.1 («non deve sterzare fisso cosi' tanto ... fino a buttarmi dall'altra parte. c'e' da correggere la durata»; «se sto dritto non
    # interviene, in base al corridoio»): si corregge solo un lato che SI AVVICINA (o gia' fuori dal corridoio), e la correzione dura
    # quanto serve a spostare la bici dei metri chiesti all'inizio (cinematica), poi molla; lo stesso lato non riparte per BLOCCO_S.
    appr, blocco = {}, mem.setdefault("blocco", {})
    nota_ep = None
    if G["D074"]:
        for q in ("sx", "dx"):
            pq = _pendenza(mem, "d074_" + q, t, vic[q][0] if q in vic else None)
            appr[q] = pq is not None and pq <= -G["D074_APPR"]
        fine = _ep_avanza(mem, t, v)
        if fine:
            blocco[mem["ep"]["prot"]] = t
            nota_ep = f"correzione {mem['ep']['lato']} finita: {fine} (D074)"
            mem["ep"] = None

    def bloccato(q):
        return G["D074"] and blocco.get(q) is not None and t - blocco[q] < G["D074_BLOCCO_S"]

    def puo(q, m):
        """D074: il lato q (margine m) si puo' correggere adesso?"""
        if not G["D074"]:
            return True
        if bloccato(q):
            return m is not None and m < G["D074_MB_DURO"] and appr[q]
        return appr[q] or (m is not None and m < G["D074_MB_DURO"])
    adesso = {q: (vic[q][0] if q in vic else None) for q in ("sx", "dx")}   # D075: lati MISURATI adesso (non ricordati)
    if due["sx"] is not None and due["dx"] is not None:            # muri da ENTRAMBI i lati (adesso o ricordati): centro del varco
        # (D075: contare i lati ricordati solo 0,5 s per la «via stretta», provato il 22/12 sera, rimette il ping-pong del 21/12:
        # 1003 0 -> 5 serie; la memoria resta e al muretto frena D075.3)
        msx, mdx = due["sx"], due["dx"]
        if msx + mdx < 2 * mduro:
            nota = f"via stretta (sx {msx:.2f} dx {mdx:.2f}): centro, niente sterzo (D060)"
        else:
            sp = 0.5 * (mdx - msx)
            if min(msx, mdx) < mmin and abs(sp) > G["CENTRO_BANDA"] and not puo("sx" if sp > 0 else "dx", min(msx, mdx)):
                nota = f"fra i muri (sx {msx:.2f} dx {mdx:.2f}) senza avvicinarsi: il corridoio passa, niente sterzo (D074)"
            elif min(msx, mdx) < mmin and abs(sp) > G["CENTRO_BANDA"]:
                lato = "dx" if sp > 0 else "sx"
                prot = _opposto(lato)
                # verso il centro, ma solo quanto serve a riportare il lato stretto all'obiettivo (mai oltre il centro = meta' del libero)
                metri = min(abs(sp), obiettivo - min(msx, mdx), RA.P["STERZO_MAX"], max(due[lato], 0.0) / 2.0)
                cand = (prot, lato, metri, (d_of[prot] or 2.5) - 0.5,
                        f"centro fra i muri (sx {msx:.2f} dx {mdx:.2f}): sposta {metri:.2f} m (D060, max meta' del libero a {lato})", True)
            else:
                nota = f"centrato fra i muri (sx {msx:.2f} dx {mdx:.2f}) (D060)"
    else:
        best = None
        for prot in ("sx", "dx"):
            mv = m_of[prot]
            av = (_avvicina(mem, "vic_" + prot, t, vic[prot][0] if prot in vic else None) if G["D073"] else None)
            if av is not None and (mv is None or mv >= mmin) and puo(prot, mv):     # D073: il muro si avvicina di lato -> si tiene la distanza di prima
                calo, prima, ora = av
                manca = min(prima, G["AVV_ENTRO"]) - ora + calo * G["AVV_ANTICIPO_S"]
                if best is None or (not best[4] or manca > best[0]):
                    best = (manca, prot, (d_of[prot] or 2.5) - 0.5,
                            f"muro {prot} si avvicina di lato ({prima:.2f} -> {ora:.2f} m, {calo:.2f} m/s): tiene la distanza (D073)", True)
                    mem.setdefault("avv_obj", {})[prot] = min(prima, G["AVV_ENTRO"])
            if mv is not None and mv < mmin and puo(prot, mv):
                manca = obiettivo - mv
                if best is None or manca > best[0]:
                    best = (manca, prot, d_of[prot] - 0.5, f"margine {prot} {mv:.2f} m < {mmin:.2f}", True)
            x = lon.get(prot)
            if mv is None and x is not None and conf[prot][1] >= 2 and x["mb"] < mmin and not bloccato(prot):   # D058 «prima»
                manca = obiettivo - x["mb"]
                if best is None or (not best[4] and manca > best[0]):
                    if best is None or not best[4]:
                        best = (manca, prot, x["d"] - 0.5, f"margine previsto {prot} {x['mb']:.2f} m < {mmin:.2f} a {x['d']:.1f} m (D058 prima)", False)
        if best is not None:
            manca, prot, L, perche, vicino = best
            lato = _opposto(prot)
            metri = min(manca, RA.P["STERZO_MAX"])
            ml = due[lato] if due[lato] is not None else (lon[lato]["mb"] if lon.get(lato) else None)
            if ml is not None:                                    # D060: mai oltre meta' dello spazio libero dall'altro lato
                metri = min(metri, max(ml, 0.0) / 2.0)
            cand = (prot, lato, metri, L, perche, vicino)
    # D060: entro 3 s il lato opposto a quello appena protetto si corregge solo se il suo margine e' PEGGIORE
    if cand is not None and u is not None and cand[0] != u["prot"]:
        mp = m_of.get(cand[0])
        if mp is None or mp >= u["m"]:
            nota = (f"lato {cand[0]} ({'previsto' if mp is None else '%.2f m' % mp}) non peggiore del {u['prot']} appena protetto "
                    f"({u['m']:.2f} m): niente ping-pong (D060)")
            cand = None
    # D058 tenuta: senza una correzione nuova, la correzione aperta resta finche' il margine protetto torna sopra l'obiettivo (tetto 4 s)
    ep = mem.get("ep") if G["D074"] else None
    if G["D074"]:
        mem["ten"] = None                                         # D074: la tenuta la decide la durata (_ep_avanza), non il margine misurato
        if ep is not None and cand is not None and cand[0] != ep["prot"]:
            blocco[ep["prot"]] = t
            mem["ep"] = ep = None
        elif ep is not None and m_of.get(ep["prot"]) is not None and m_of[ep["prot"]] >= max(obiettivo, mem.get("avv_obj", {}).get(ep["prot"]) or 0.0):
            blocco[ep["prot"]] = t                                # margine gia' tornato: molla anche prima della fine prevista
            nota = nota or f"correzione {ep['lato']} finita: margine {ep['prot']} tornato (D074)"
            mem["ep"] = ep = None
        elif ep is not None:                                      # la correzione aperta continua con i metri e i gradi dell'inizio
            cand = (ep["prot"], ep["lato"], max(ep["metri"] - ep["y"], G["CENTRO_OK"]), ep["L"],
                    f"correzione {ep['lato']} in corso ({t - ep['t0']:.1f} s, muso {ep['psi']:.0f} gradi, {ep['y']:.2f}/{ep['metri']:.2f} m) (D074)",
                    ep["vicino"])
    if nota_ep and nota is None:
        nota = nota_ep
    ten = mem.get("ten")
    if ten is not None:
        mp = m_of.get(ten["prot"])
        fine = None
        if t - ten["t0"] >= G["TENUTA_MAX_S"]:
            fine = "tetto 4 s"
        elif mp is None:
            fine = "lato non piu' visto"
        elif mp >= max(obiettivo, ten.get("obj") or 0.0):
            fine = "margine tornato sopra l'obiettivo"
        elif nota is not None and "via stretta" in nota or (nota or "").startswith("centrato"):
            fine = "muri da entrambi i lati: decide il centro"
        elif cand is not None and cand[0] != ten["prot"]:
            fine = "correzione dall'altro lato (peggiore)"
        if fine:
            mem["ten"] = ten = None
        elif cand is None:
            metri = min(max(obiettivo, ten.get("obj") or 0.0) - mp, RA.P["STERZO_MAX"])
            mo = due.get(ten["lato"])
            if mo is not None:
                metri = min(metri, max(mo, 0.0) / 2.0)
            cand = (ten["prot"], ten["lato"], metri, d_of[ten["prot"]] - 0.5,
                    f"tenuta {ten['lato']} ({t - ten['t0']:.1f} s): margine {ten['prot']} {mp:.2f} m < {obiettivo:.2f} (D058)", True)
    # scrive
    if margine_regola and (cand is None or cand[2] < G["CENTRO_OK"] or altra is not None):
        dec = _togli_sterzo(dec, "rifatta da v1.2.12 (D058/D060)" + (f": {nota}" if nota else ""))
    if cand is not None and cand[2] >= G["CENTRO_OK"] and altra is None:
        prot, lato, metri, L, perche, vicino = cand
        g = gradi_cinematica(metri, L if L is not None else 1.0, v, chiude=vicino)   # D064.6: decide la situazione, fino ai 45 di D055
        if G["D074"]:
            ep = mem.get("ep")
            if ep is None:
                mem["ep"] = ep = dict(prot=prot, lato=lato, t0=t, tl=t, psi=0.0, y=0.0, metri=metri, L=L, vicino=vicino, g=g)
            else:
                g = ep["g"]                                       # stessi gradi per tutta la correzione (angoli della 1.2.12)
        dec.update(sterzo_lato=lato, sterzo_m=round(metri, 2), sterzo_gradi=g, s8_lato=prot, d058=True)
        if dec.get("azione") in ("niente", "allerta", "sterzo_correzione"):
            dec.update(azione="sterzo_correzione", regola="S8", motivo=perche + f": {g:.1f} gradi")
        else:
            dec["motivo"] = dec.get("motivo", "") + f" + sterzo {lato} {metri:.2f} m {g:.1f} gradi ({perche})"
        if vicino:
            mem["ult"] = dict(prot=prot, m=m_of[prot] if m_of[prot] is not None else 0.0, t=t)
            if mem.get("ten") is None or mem["ten"]["prot"] != prot:
                mem["ten"] = dict(prot=prot, lato=lato, t0=t)
            if "D073" in perche:                                  # D073: si tiene fino alla distanza che c'era prima dell'avvicinamento
                mem["ten"]["obj"] = mem.get("avv_obj", {}).get(prot)
    # D060 su TUTTE le altre correzioni laterali (B3, B4, sorpasso, V3, O1+sterzo...): meta' del libero, mai verso il lato appena protetto
    if altra is not None and dec.get("sterzo_lato"):
        # D075 (Daniele 22/12 sera, muretto: «doveva correggere quel poco che bastava per allontanarmi dal muro»; confronto
        # v1.2.11/v1.2.12, confronto_v11_v12_1222.py): a 188,2 s la B3 «sterza piano dx» via dal muretto sx MISURATO a 0,12 m era tolta
        # per un muro dx RICORDATO a 0,13 m («libero solo 0,13», poi «verso il lato appena protetto»). Se il muro da cui ci si allontana e'
        # misurato adesso fuori dal corridoio (< 0,10 m), contano solo i lati misurati adesso e il lato appena protetto non blocca.
        # (Togliere i lati ricordati ovunque, provato, rimette il ping-pong nei giri del 21/12: 1003 0 -> 2 serie, 1655 0 -> 2.)
        via_da = _opposto(dec["sterzo_lato"])
        urgente = G.get("D075") and adesso.get(via_da) is not None and adesso[via_da] < G["D074_MB_DURO"]
        ml = adesso.get(altra) if urgente else due.get(altra)
        if ml is not None:
            cap = max(ml, 0.0) / 2.0
            if cap < G["CENTRO_BANDA"]:
                dec = _togli_sterzo(dec, f"lato {altra} libero solo {ml:.2f} m (D060)")
            elif (dec.get("sterzo_m") or 0.0) > cap:
                dec["sterzo_m"] = round(cap, 2)
                dec["motivo"] = dec.get("motivo", "") + f" | sterzo ridotto a {cap:.2f} m: meta' del libero a {altra} (D060)"
        if dec.get("sterzo_lato") and u is not None and dec["sterzo_lato"] == u["prot"] and not urgente:
            dec = _togli_sterzo(dec, f"verso il lato {u['prot']} appena protetto (D060)")
    return dec


def _b3_curva_propria(dec, raw, st, mem, t, v):
    """D075.3 (Daniele 22/12, muretto 188 s: «doveva frenare per non farmelo prendere ... verifica meglio cos'e' successo e se sono state
    applicate regole. valuta se vanno riviste le regole»). B3 non frena un muro davanti «perche' si sta curvando»: la curva e' la strada
    (Daniele 14/12: «non e' che in curva devi frenare a vacca»). Ma al muretto la curva l'aveva fatta lo STERZO di Asmile (correzione sx
    184,2-187,2 s): il muro davanti non era la strada che gira, era dove Asmile portava la bici. Quindi: se la bici gira dalla parte di una
    correzione di Asmile in corso o finita da meno di 3 s (il muso resta girato), e il muro e' dentro lo spazio di frenata, B3 frena fino a fermi 0,5 m prima
    (lo sterzo di B3 resta: «se mi ha sterzato per evitare ... invece che frenare e' ok», la frenata si aggiunge solo qui)."""
    if not G.get("D075_FRENA_B3") or raw is None or raw.get("regola") != "B3" or dec.get("azione") in FRENI or v < 1.0:
        return dec
    rm = (raw.get("motivo") or "").lower()
    if "davanti" not in rm:
        return dec
    ep = mem.get("ep")
    lato = ep["lato"] if ep is not None else None
    if lato is None:
        fe = mem.get("ep_fine")
        if fe is not None and t - fe[1] <= G["D075_CURVA_PROPRIA_S"]:
            lato = fe[0]
    k = st.get("k") or 0.0
    if lato is None or abs(k) < RA.P["K_GIRA"] or (k > 0) != (lato == "dx"):
        return dec                                                # curva della strada (o di Daniele), non dello sterzo di Asmile
    d = _d_causa(rm)
    if d is None or d > min(RA.spazio_frenata(v), G["DAV_D_DECIDE"]):   # si decide solo vicino (entro 3,6 m, come D064.1): 21/12 11:34 532,9 s
        return dec                                                #   veicolo a 8,7 m in curva, Daniele non frena
    a = RA.a_necessaria(v, d - 0.5, RA.P["T_LAT"])
    out = dict(dec, azione="frena_dolce", regola="B3", decel=round(min(max(a, RA.P["A_INIZIO"]), RA.P["A_PICCO"]), 2), precarica=True)
    out["motivo"] = (f"{rm[:60]}: la curva la fa lo sterzo di Asmile ({lato}), muro a {d:.1f} m dentro lo spazio di frenata: "
                     f"frena fino a fermi (D075.3) | prima: {(dec.get('motivo') or '')[:50]}")
    return out


# ------------------------------------------------------------------------------------------------ freno (5, 6)
_RE_CLASSE = re.compile(r"^\s*([a-zà-ù() ]+?)\s+[-\d.]+\s*m\b")


def classe_causa(motivo):
    """classe dell'oggetto dalla decisione ('muri 2.8 m davanti ...' -> 'muri'; 'varco 0.21 m ...' -> 'varco')."""
    m = _RE_CLASSE.match((motivo or "").lower())
    return m.group(1).strip() if m else ""


def _d_causa(motivo):
    v = re.match(r"\s*varco [\d.]+ m < [\d,]+ a ([\d.]+) m", motivo or "")   # V1: 'varco 0.21 m < 1,10 a 2.4 m' -> 2.4 (la distanza, non la larghezza)
    if v:
        return float(v.group(1))
    m = re.search(r"([-\d.]+)\s*m\b", motivo or "")
    try:
        return float(m.group(1)) if m else None
    except ValueError:
        return None


def fissa(classe):
    """ostacolo FISSO (le sue frenate possono essere evitabili): muri, edifici, varchi fra muri, alberi... Mai mobili ne' paletti."""
    c = (classe or "").lower()
    if not c or any(w in c for w in MOBILI) or any(w in c for w in PALETTI):
        return False
    return True


def passa(raw):
    """la decisione di ADESSO (prima della tenuta) dice che il corridoio passa / c'e' un passaggio?"""
    if raw is None:
        return False
    r, m = raw.get("regola"), (raw.get("motivo") or "").lower()
    if raw.get("azione") in FRENI:
        return False
    if r in ("AC", "CC", "B1", "B2", "B4"):
        return True
    if r == "B3" and ("si sta curvando" in m or ("passaggio" in m and "niente passaggio" not in m and "nessun passaggio" not in m)):
        return True
    # nel rigioco dai registri la decisione di adesso arriva solo come testo ('| prima: ...'): stessi verdetti, letti dal testo
    return any(x in m for x in ("il corridoio passa", "c'e' passaggio", "si sta curvando", "passaggio a sx", "passaggio a dx",
                                "(passaggio)", "sul bordo sx: sterzo", "sul bordo dx: sterzo"))


def giusta(dec, v=None, k=0.0):
    """frenata PROTETTA (la v1.2.12 non la deve mai perdere). Dopo D065 (Daniele/maestro: «se non ho frenato c'era un motivo»):
    persone, bici, animali, veicoli in moto, STOP (L1), le regole delle persone, l'ostacolo davanti D064 (B3V), ogni contatto imminente
    (<= 1 m o <= 0,8 s), i paletti vicini (O2 entro max(3,5 m, 1,5 s), Daniele 9501), il muro dritto entro 2 m oltre 5 km/h (O3, D028.2)
    e il muro che RESTA nel corridoio curvo quando la bici NON sta girando (D020). Le altre frenate per cause fisse le giudica D065."""
    if dec.get("azione") not in FRENI:
        return False
    r, m = dec.get("regola"), (dec.get("motivo") or "").lower()
    if dec.get("azione") == "stop_linea" or r in ("L1", "E4", "E4P", "PV", "SG", "P1", "P2", "P3", "P4", "C6", "C7", "V3", "B3V"):
        return True
    c = classe_causa(m)
    if any(w in c for w in MOBILI) and not ("veicol" in c and "fermo" in m) or "collisione con persona" in m or "collisione con bici" in m:
        return True
    d = _d_causa(m)
    laterale = r == "O2" and any(w in c for w in LUNGHI) and "bordo" in m and (v is None or v >= G["D065_V_MANOVRA"])
    if r == "V1" or c == "varco":
        if "causa sparita" in m:
            return False                                          # varco non piu' visto: la tenuta si giudica con "il corridoio passa" (5a)
        return abs(k or 0.0) < RA.P["K_GIRA"] or (d is not None and d <= G["D065_LATERALE_M"])   # varco piu' stretto della bici (non in curva)
    if laterale:
        return d is not None and d <= G["D065_LATERALE_M"]        # passaggio stretto: protetta solo a contatto (D065)
    if d is not None and (d <= G["D065_CONTATTO_M"] or (v is not None and d / max(v, 0.3) <= G["D065_CONTATTO_S"])):
        return True
    vv = 9.9 if v is None else v
    if r == "O2" and (any(w in c for w in PALETTI) or "fioriera" in c) and d is not None and d <= max(G["D065_PAL_D"], G["D065_PAL_T"] * vv):
        return True
    if r == "O3":
        return True                                               # muro dritto entro 2 m (D028.2), anche piano (D067)
    km = re.search(r"k ([+-][\d.]+)\)", m)                      # la curvatura scritta dalla regola stessa (vale piu' del rigioco)
    if km:
        k = float(km.group(1))
    if "resta nel corridoio curvo" in m and abs(k or 0.0) < RA.P["K_GIRA"]:
        return True
    return False


def _davanti(dec, st, mem, t, v):
    """6 + D064.1-3 (Daniele 21/12 sera) — ostacolo DAVANTI, dentro la sagoma (1,10 m) del percorso:
    CONFERMA (anche i pezzi scartati dal filtro F10 = "una sola misura" e F5 = "vicino in moto senza storia": D067 16:55 191 s un muro
    a 0,6-1 m letto "persona" e scartato da F5; un palo/albero spezzato in tracce corte e' confermato se un oggetto
    dentro la sagoma c'e' in 3 fotogrammi in 1,2 s, buchi <= 0,45 s, per >= 0,4 s, e si avvicina). Muri/edifici solo se coprono il CENTRO.
    POI (D064.2-3: «sterzare si', frenare solo se il corridoio non passa»; D064.1: «deve frenare se sterzo contro un albero»):
      - FRENA fino a fermi se: copre il centro, o per uscirne servirebbe spostarsi piu' di 0,5 m, o dall'altra parte non c'e' posto, o
        la bici sta girando VERSO di lui (curvatura >= 0,05 1/m dalla sua parte), o e' entro 1 m;
      - altrimenti STERZA via (se nessun'altra regola sterza gia'), niente freno."""
    hb = RA.P["MEZZO_BICI"]
    sf = RA.spazio_frenata(v)
    d_max = min(max(G["ALB_D"][1], G["DAV_D_CENTRO"], sf), G["DAV_D_MAX"])   # almeno 2,5 m (muro davanti anche piano, D067 17:01 50 s)
    cand = None
    for b in list(st.get("tenuti") or []) + list(st.get("f10") or []) + list(st.get("f5") or []):
        d = b.get("d")
        if d is None or not (G["ALB_D"][0] <= d <= d_max + 0.6):
            continue
        x0, x1 = b["xr0"], b["xr1"]
        if not (x0 < hb and x1 > -hb):
            continue
        centrale = x0 < -G["CENTRALE"] and x1 > G["CENTRALE"]
        if any(w in (b.get("classe") or "") for w in LUNGHI) and not centrale:
            continue                                              # muri sul bordo: li giudicano D020/S8
        if cand is None or d < cand["d"]:
            pen = min(hb - x0, x1 + hb)                           # quanto entra nella sagoma dal lato piu' vicino
            via = "sx" if (x0 + x1) > 0 else "dx"                 # dove si va per uscirne
            cand = dict(d=d, cls=b.get("classe"), centrale=centrale, pen=pen, via=via, lato=_opposto(via))
    h = [q for q in mem["alb"] if t - q["t"] <= G["ALB_FIN"]]
    if cand is not None:
        if h and t - h[-1]["t"] > G["DAV_BUCO_S"]:
            h = []                                                # buco troppo lungo: la storia riparte
        h.append(dict(cand, t=t))
    mem["alb"] = h
    tb = mem.get("b3v")
    if tb is not None and t - tb["t"] <= G["DAV_TIENI_S"] and v >= 0.3 and not st.get("ferma") \
            and RA.GRAVITA.get(dec.get("azione"), 0) < RA.GRAVITA["frena_dolce"] and (cand is None or cand["d"] <= tb["d"] + 1.0):
        dec = dict(dec)                                           # tenuta breve della frenata B3V (un fotogramma senza l'ostacolo non molla)
        dec.update(azione="frena_dolce", regola="B3V", decel=tb["decel"], precarica=True,
                   motivo=f"{tb['motivo'][:110]} (tenuta {t - tb['t0']:.1f} s) | prima: {(dec.get('motivo') or '')[:60]}")
        return dec
    if cand is None or cand["d"] > d_max or st.get("ferma") or v < 0.3 or dec.get("regola") == "Z0":
        return dec
    if cand["d"] > G["DAV_D_DECIDE"] or (cand["d"] / max(v, 0.3) > G["DAV_T_DECIDE"]
                                          and not (cand["centrale"] and cand["d"] <= G["DAV_D_CENTRO"])):
        return dec                                                # (muro che copre il centro entro 2,5 m: si decide anche piano, D067 17:01 50 s)                                                # piu' lontano nel tempo: decidono le regole di sempre (O1/O2/B1/B4)
    if not (len(h) >= G["ALB_N"] and h[-1]["t"] - h[0]["t"] >= G["ALB_DUR"]):
        return dec
    dt = h[-1]["t"] - h[0]["t"]
    chiude = h[0]["d"] - h[-1]["d"]
    statico = not any(w in (cand["cls"] or "") for w in MOBILI)
    if not (chiude >= RA.P["B3_CHIUSURA_FRAZ"] * v * dt or (statico and chiude >= (-0.30 if cand["centrale"] else -0.10))):
        return dec
    k = st.get("k") or 0.0
    contro = (k >= RA.P["K_GIRA"] and cand["lato"] == "dx") or (k <= -RA.P["K_GIRA"] and cand["lato"] == "sx")
    via_contro = (k <= -RA.P["K_GIRA"] and cand["lato"] == "dx") or (k >= RA.P["K_GIRA"] and cand["lato"] == "sx")   # gira gia' via
    sposta = cand["pen"] + G["DAV_MARGINE"]
    altro = (mem.get("m_of") or {}).get(cand["via"])             # il lato libero misurato vicino (1,5-4 m), adesso o ricordato
    perche = None
    if via_contro and cand["d"] > G["DAV_D_SUBITO"]:
        perche = None                                             # la bici gira gia' verso il lato libero: e' la curva (D020/B3), niente
    elif cand["centrale"] and cand["d"] <= G["DAV_D_CENTRO"]:
        perche = "copre il centro"
    elif sposta > RA.P["STERZO_MAX"]:
        perche = f"per uscirne serve {sposta:.2f} m"
    elif altro is not None and altro < sposta:
        perche = f"a {cand['via']} solo {altro:.2f} m"
    elif contro:
        perche = f"la bici gira verso di lui (k {k:+.2f})"
    elif h[0]["pen"] >= G["DAV_ESCE"] and h[-1]["pen"] >= h[0]["pen"] - G["DAV_ESCE"] and v >= RA.P["V_STERZO_MIN"]:
        perche = f"la bici non ne esce (entra {h[0]['pen']:.2f} -> {h[-1]['pen']:.2f} m)"   # D064.1: si va contro l'albero
    elif cand["d"] <= G["DAV_D_SUBITO"]:
        perche = "entro 1 m"
    base = f"{cand['cls'] or 'ostacolo'} {cand['d']:.1f} m dentro la sagoma, resta ({len(h)} fotogrammi, {dt:.1f} s) e si avvicina ({chiude:+.2f} m)"
    dec = dict(dec)
    if perche and RA.GRAVITA.get(dec.get("azione"), 0) < RA.GRAVITA["frena_dolce"]:
        a = RA.a_necessaria(v, max(cand["d"] - 0.3, 0.05), RA.P["T_LAT_IN_FRENATA"])
        a = min(max(a, RA.P["A_INIZIO"]), RA.P["A_PICCO"])
        dec.update(azione="frena_dolce", regola="B3V", decel=round(a, 2), precarica=True,
                   motivo=f"{base}: {perche}, frena fino a fermi (D064) | prima: {(dec.get('motivo') or '')[:80]}")
        t0 = tb["t0"] if (tb is not None and t - tb["t"] <= 1.0) else t
        mem["b3v"] = dict(t=t, t0=t0, d=cand["d"], decel=dec["decel"], motivo=dec["motivo"])
    elif not perche and not via_contro and not dec.get("sterzo_lato") and RA.GRAVITA.get(dec.get("azione"), 0) <= RA.GRAVITA["sterzo_correzione"] \
            and v >= RA.P["V_STERZO_MIN"]:
        dec.update(azione="sterzo_correzione", regola="B3V", sterzo_lato=cand["via"], sterzo_m=round(sposta, 2),
                   sterzo_gradi=gradi_cinematica(sposta, cand["d"] - 0.3, v),
                   motivo=f"{base}: il corridoio passa a {cand['via']}, sterza {sposta:.2f} m, niente freno (D064.2)")
    return dec


def _x1(dec, st, mem, t, v):
    """5(d): strisce, persona fuori dal corridoio >= 0,30 m, oltre 2,5 m, che non si avvicina di lato -> allerta (niente fermata)."""
    if dec.get("regola") != "X1" or dec.get("azione") not in ("frena_dolce", "rallenta"):
        return dec
    d = _d_causa(dec.get("motivo"))
    if d is None or d <= G["X1_D_MIN"]:
        return dec
    hw = RA.P["HW"]
    pers = [b for b in (st.get("tenuti") or []) if "person" in (b.get("classe") or "") or "bici" in (b.get("classe") or "")]
    if not pers:
        return dec
    o = min(pers, key=lambda b: abs(b["d"] - d))
    if abs(o["d"] - d) > 1.0:
        return dec
    gap = (o["xr0"] - hw) if o["xr0"] >= 0 else ((-hw) - o["xr1"]) if o["xr1"] <= 0 else -1.0
    if gap < G["X1_GAP"]:
        return dec
    # si avvicina di lato? dalla traccia (vx) se c'e', se no dalla storia del bordo verso il corridoio
    lato = "dx" if o["xr0"] >= 0 else "sx"
    bordo = o["xr0"] if lato == "dx" else -o["xr1"]                # distanza del bordo dal centro (cala = entra)
    h = [q for q in mem["ogg"].get("x1", []) if t - q[0] <= 1.2 and q[2] == lato] + [(t, bordo, lato)]
    mem["ogg"]["x1"] = h
    vx = o.get("vx")
    entra = None
    if vx is not None:
        entra = (vx < -G["X1_VX"]) if lato == "dx" else (vx > G["X1_VX"])
    elif len(h) >= 2 and h[-1][0] - h[0][0] >= G["X1_ETA"]:
        entra = (h[0][1] - h[-1][1]) / (h[-1][0] - h[0][0]) >= G["X1_VX"]
    if entra is None or entra:
        return dec
    dec = dict(dec)
    dec.update(azione="allerta", decel=0.0, motivo=f"persona {o['d']:.1f} m sulle strisce ma di lato ({gap:.2f} m fuori dal corridoio) e non entra: "
                                                 f"tenuta d'occhio, niente fermata (X1 v1.2.12) | prima: {(dec.get('motivo') or '')[:80]}")
    return dec


def _conferma_fissi(dec, raw, st, mem, t, v):
    """5(a)(b): frenate per ostacoli fissi contraddette da "il corridoio passa"."""
    p = passa(raw)
    if p:
        mem["passa_t"] = t
    if dec.get("azione") != "frena_dolce" or giusta(dec):
        mem["att_conf"] = None
        return dec
    c = classe_causa(dec.get("motivo"))
    if not fissa(c):
        return dec
    # (a) frenata TENUTA con la causa sparita mentre adesso il corridoio passa: si molla (la decisione di adesso)
    if dec.get("tenuta") or "tenuta" in (dec.get("motivo") or ""):
        if "causa sparita" in (dec.get("motivo") or "") and p:
            nuovo = dict(raw)
            nuovo["motivo"] = (raw.get("motivo") or "") + f" | frenata tenuta ({c}) mollata: causa sparita e il corridoio passa (v1.2.12)"
            nuovo["mollata_v1212"] = True
            return nuovo
        return dec
    # (b) frenata NUOVA per un fisso subito dopo "il corridoio passa": un fotogramma di conferma (pre-carica intanto)
    d = _d_causa(dec.get("motivo"))
    if mem.get("passa_t") is not None and 0.0 < t - mem["passa_t"] <= G["CONF_S"] and not p and (d is None or d > G["D_CONF_MIN"]):
        if mem.get("att_conf") is None:
            mem["att_conf"] = t
            nuovo = dict(dec)
            nuovo.update(azione="allerta", decel=0.0, precarica=True, conferma_v1212=True,
                         motivo=f"attesa conferma: {(dec.get('motivo') or '')[:90]} (il fotogramma prima il corridoio passava, v1.2.12)")
            return nuovo
    mem["att_conf"] = None
    return dec


_RE_CHIUDO = re.compile(r"chiudo a ([\d.]+) m/s")
_RE_SG = re.compile(r"davanti a ([\d.]+) m.*tengo ([\d.]+) m")


def _segui(dec, mem, t, v):
    """SG chi ci precede (Daniele 9602 «seguire chi precede»; D064.4 «la persona stava andando come noi e si stava allontanando: mi
    rallenti e se mi avvicino troppo mi freni»; «con la signora dovevi fermarti»).
    La sua velocita' si MISURA dalla distanza nel tempo (pendenza su >= 0,8 s): la traccia a bordo spesso la crede ferma ('chiudo a' = v).
      - va almeno a 0,5 m/s (si allontana o va come noi): sopra la distanza da tenere = RALLENTA verso la sua velocita' - 0,3 m/s
        (niente fermata); sotto = frena dolce fino alla sua velocita' - 0,3;
      - non si allontana (ferma o viene verso di noi): come prima, fino a fermi."""
    if dec.get("regola") != "SG" or dec.get("azione") not in ("frena_dolce", "rallenta"):
        mem["sg"] = [q for q in mem.get("sg", []) if t - q[0] <= 0.8]
        return dec
    m = _RE_SG.search(dec.get("motivo") or "")
    if not m:
        return dec
    d, tengo = float(m.group(1)), float(m.group(2))
    h = [q for q in mem.get("sg", []) if t - q[0] <= 1.5 and abs(q[1] - d) < 2.0] + [(t, d, v)]
    mem["sg"] = h
    vp = None
    if len(h) >= 3 and h[-1][0] - h[0][0] >= 0.8:
        tt = [q[0] for q in h]; dd = [q[1] for q in h]; n = len(h)
        mt, md = sum(tt) / n, sum(dd) / n
        den = sum((x - mt) ** 2 for x in tt)
        if den > 0:
            dd_dt = sum((x - mt) * (y - md) for x, y in zip(tt, dd)) / den
            vp = sum(q[2] for q in h) / n + dd_dt                 # sua velocita' = nostra + variazione della distanza
    if vp is None:
        c = _RE_CHIUDO.search(dec.get("motivo") or "")
        vp = (v - float(c.group(1))) if c else None
    if vp is None or vp < G["SG_VP_MIN"]:
        return dec                                                # non si allontana: fino a fermi (D064.4 signora)
    dec = dict(dec)
    vo = max(vp - G["SG_MENO"], 0.0)
    dec["v_obiettivo_min"] = round(vo, 2)
    if d >= tengo:
        dec.update(azione="rallenta", decel=RA.P["A_RALLENTA"])
        dec["motivo"] = dec.get("motivo", "") + f" | va a {vp * 3.6:.1f} km/h: lo seguo rallentando a {vo * 3.6:.1f} km/h, niente freno (D064.4)"
    else:
        dec["motivo"] = dec.get("motivo", "") + f" | va a {vp * 3.6:.1f} km/h ma sono a {d:.1f} < {tengo:.1f} m: freno fino a {vo * 3.6:.1f} km/h (D064.4)"
    return dec


VERNICE = ("strisce", "segnaletica", "vernice", "linea", "tombino", "riga", "zebra")
# D065 (maestro, 16 casi "l'ostacolo non c'era"): strada, marciapiede, prato, vetro A TERRA (pave' bagnato, riflessi) non sono ostacoli
PIANI = ("strada", "marciapiede", "prato", "pave", "asfalto")
PIANI_VICINO = ("vetr", "gradino")            # "vetro"/"gradino": finti se lontani; vicino (<= 1 m) restano (D048 lo decide il resto)


def aggiorna_veicoli(st, mem, t, v):
    """storia dei veicoli tenuti (d, centro di lato): per dire se uno letto "fermo" si muove davvero."""
    h = [q for q in mem.get("veicoli", []) if t - q[0] <= 1.2]
    for b in st.get("tenuti") or []:
        if "veicol" in (b.get("classe") or "") and b.get("d") is not None and b["d"] <= 12.0:
            h.append((t, b["d"], 0.5 * (b["xr0"] + b["xr1"]), v))
    mem["veicoli"] = h


def veicolo_in_moto(mem, d):
    """il veicolo alla distanza d (quello piu' vicino a d adesso) si muove? distanza che cala piu' in fretta di noi, o che si sposta verso
    il corridoio di lato. Un veicolo con distanza che cala piu' della nostra velocita' non e' MAI fermo."""
    h = mem.get("veicoli", [])
    if d is None or not h:
        return False
    tn = max(q[0] for q in h)
    ora = [q for q in h if q[0] == tn and abs(q[1] - d) <= 1.0]
    if not ora:
        return False
    o = min(ora, key=lambda q: abs(q[1] - d))
    prima = [q for q in h if 0.4 <= tn - q[0] <= 1.2]
    if not prima:
        return False
    p = min(prima, key=lambda q: abs((q[1] - o[3] * (tn - q[0])) - o[1]) + abs(q[2] - o[2]))
    dt = tn - p[0]
    chiude = (p[1] - o[1]) / dt                                  # m/s di avvicinamento
    verso_centro = (abs(p[2]) - abs(o[2])) / dt                   # m/s verso il centro del corridoio
    return chiude - o[3] >= G["VEICOLO_MOTO_CHIUDE"] or verso_centro >= G["VEICOLO_MOTO_VX"]


def _manovra_dolce(dec, v):
    """D067 (lezione del maestro): «bici quasi ferma = frenata DOLCE, non frenata inutile». Sotto 5 km/h un'EMERGENZA diventa frenata
    dolce piena (1,6 m/s2) se non c'e' contatto (> 1 m); la frenata resta sempre."""
    if dec.get("azione") == "emergenza" and v < G["D065_V_MANOVRA"]:
        d = _d_causa(dec.get("motivo"))
        if d is None or d > G["D065_CONTATTO_M"]:
            dec = dict(dec)
            dec.update(azione="frena_dolce", decel=RA.P["A_PICCO"])
            dec["motivo"] = (dec.get("motivo") or "") + f" | bici quasi ferma ({v * 3.6:.1f} km/h): frenata dolce, non emergenza (D067)"
    return dec


def _persone_che_entrano(dec, st, mem, t, v):
    """P5 (persona/bici a meno di 0,30 m dal corridoio, entro lo spazio di frenata). D067 (3000034 «persone che entrano nel corridoio:
    devi frenare») + giudizio del maestro sulle 13 frenate nuove (1 giusta: 10:03 1071,3 s; 12 inutili):
      - FRENA solo se la Persona ENTRA davvero: il suo bordo verso di noi va verso il centro del corridoio a >= 0,5 m/s (storia >= 0,4 s,
        stesso lato, niente salti di traccia > 1 m);
      - ferma o di lato FUORI dalla sagoma della bici e non entra: niente (allerta);
      - altrimenti (sul bordo, stessa direzione): rallenta e segue, come la v1.2.11."""
    hw = RA.P["MEZZO_BICI"]
    pers = [b for b in (st.get("tenuti") or []) + (st.get("f10") or [])
            if any(w in (b.get("classe") or "") for w in ("person", "bici", "ciclist", "pedon", "anim"))]
    h = [q for q in mem.get("p5", []) if t - q[0] <= 1.2]
    for b in pers:
        lato = "dx" if (b["xr0"] + b["xr1"]) > 0 else "sx"
        bordo = b["xr0"] if lato == "dx" else -b["xr1"]            # distanza del bordo verso di noi dal centro (cala = entra)
        h.append((t, b["d"], lato, bordo))
    mem["p5"] = h
    if dec.get("regola") != "P5" or dec.get("azione") != "rallenta":
        return dec
    d = _d_causa(dec.get("motivo"))
    ora = [q for q in h if q[0] == t and (d is None or abs(q[1] - d) <= 1.0)]
    if not ora:
        return dec
    q = min(ora, key=lambda x: x[3])

    def stessa(x):                                                # stessa Persona: ferma (d cala con noi) o che va come noi (d uguale)
        return x[2] == q[2] and (abs(x[1] - q[1]) <= 1.0 or abs(x[1] - (q[1] + v * (t - x[0]))) <= 1.0)
    lontani = [x for x in h if 0.4 <= t - x[0] <= 1.2 and stessa(x)]
    vicini = [x for x in h if 0.1 <= t - x[0] < 0.4 and stessa(x)]
    entra = None
    if lontani and vicini:                                        # l'ingresso si vede in DUE intervalli di fila (niente salti di traccia)
        p = min(lontani, key=lambda x: abs(x[3] - q[3]))
        m = min(vicini, key=lambda x: abs(x[3] - q[3]))
        if p[3] >= m[3] >= q[3] and p[3] - q[3] <= 1.2:
            entra = (p[3] - q[3]) / (t - p[0])
    dec = dict(dec)
    if entra is not None and entra >= G["P5_ENTRA_MS"] and q[3] < hw:   # ...ed e' gia' dentro la sagoma della bici (nel percorso)
        dec.update(azione="frena_dolce", decel=max(RA.P["A_INIZIO"], dec.get("decel") or 0.0))
        dec["motivo"] = (dec.get("motivo") or "") + f" | la persona ENTRA ({entra:.1f} m/s verso il centro): frena (D067)"
    elif q[3] >= hw + 0.05 and (entra is None or entra < 0.2):
        dec.update(azione="allerta", decel=0.0)
        dec["motivo"] = (dec.get("motivo") or "") + " | di lato fuori dalla sagoma e non entra: niente (maestro, P5)"
    return dec


def storia_curvatura(st, mem, t, v):
    """curvatura misurata (giroscopio/ruota) degli ultimi 0,6 s, SOLO con la bici in moto (>= 1 m/s) e non entro 2 s da una ripartenza
    (maestro 21/12: il "percorso vero" continuava dopo le fermate). A ogni fotogramma, prima delle regole che la usano."""
    mo = mem.setdefault("moto", dict(t_fermo=None, t_riparte=-99.0))
    if v < 0.1:
        mo["t_fermo"] = mo["t_fermo"] if mo["t_fermo"] is not None else t
    elif v >= 0.15 and mo["t_fermo"] is not None:
        mo["t_fermo"], mo["t_riparte"] = None, t                  # ripartito dopo una fermata
    in_moto = v >= G["CURVA_V_MIN"] and mo["t_fermo"] is None and t - mo["t_riparte"] > G["CURVA_DOPO_FERMO_S"]
    hk = [q for q in mem.get("k_storia", []) if t - q[0] <= 0.6]
    mem["k_storia"] = hk + [(t, st.get("k") or 0.0)] if in_moto else []


def _d065(dec, st, mem, t, v):
    """D065 (maestro, 21/12 sera: 121 casi "Asmile frena, Daniele no" dei giri 11:34, 16:55, 17:01, «se non ho frenato c'era un motivo»).
    Solo frenate per cause FISSE (muri, edifici, griglie, varchi fra muri, sfondo, paletti lontani, veicoli FERMI in manovra); persone,
    bici, animali, veicoli in moto, STOP, emergenze per i mobili e tutto entro 1 m (contatto) non si toccano:
      (a) piano strada / vetro a terra / gradino lontano = non e' un ostacolo (16 casi);
      (b) [TOLTA, D067: Daniele «li' andava frenato»] bici quasi ferma in manovra;
      (c) in CURVA (la bici gira: |k| >= 0,05 e non sta raddrizzando) il muro davanti/di lato esce dal corridoio vero (D020, 57 casi):
          rallenta, non frena (frena B3V/O3 se resta proprio davanti entro 1 m);
      (d) muro/sfondo LONTANO (oltre max(3 m, 1,2 s)) e paletto oltre max(3,5 m, 1,5 s): prima rallenta, la frenata vera solo piu'
          vicino se resta (O1/O2 su sfondo, 34 casi);
      (e) varco stretto fra muri (V1): lo risolve lo sterzo (centro, D058/D060), al massimo rallenta (6 casi)."""
    az = dec.get("azione")
    if az not in FRENI or dec.get("regola") in ("L1", "SM", "O3"):
        return dec                                                # O3 muro dritto entro 2 m: sempre (D028.2; D067 3000036 «andava frenato»)
    if t - mem.get("protetta_t", -99.0) <= G["DAV_PROTETTA_S"]:
        return dec                                                # continua una frenata protetta (fino a fermi)
    mot = (dec.get("motivo") or "").lower()
    c = classe_causa(mot)
    d = _d_causa(mot)
    mobile = any(w in c for w in MOBILI) and not ("veicol" in c and "fermo" in mot)
    if "veicol" in c and veicolo_in_moto(mem, d):
        mobile = True                                             # letto "fermo" ma si muove (distanza/posizione nel tempo): mai causa fissa
    if mobile or "collisione con persona" in mot or "collisione con bici" in mot:
        return dec
    paletto = any(w in c for w in PALETTI) or "fioriera" in c
    laterale = dec.get("regola") == "O2" and any(w in c for w in LUNGHI) and "bordo" in mot and v >= G["D065_V_MANOVRA"]
    # (sotto 5 km/h il muro sul bordo dentro la sagoma si frena: D067 «bici quasi ferma: li' andava frenato», 16:55 237,7 s)
    if dec.get("regola") == "V1" or c == "varco":
        # varco piu' stretto della bici (1,10 m: V1 scatta solo cosi'): si FRENA (10:03 103,4 s angolo a 90 gradi, 1340,5 s vicolo a 5 cm);
        # D065 lo toglie solo se la bici entra in una curva o e' in manovra (sotto)
        laterale = False
    if laterale:                                                  # varco / muro sul bordo: si passa di lato (D058/D060), contatto solo vicino
        if d is not None and d <= G["D065_LATERALE_M"]:
            return dec
    elif d is not None and (d <= G["D065_CONTATTO_M"] or d / max(v, 0.3) <= G["D065_CONTATTO_S"]):
        return dec                                                # contatto imminente: resta
    # storia della curvatura (sta girando o raddrizzando?)
    # la bici sta DAVVERO girando PRIMA dell'ostacolo (maestro 21/12: il "percorso vero" continuava dopo le fermate, 20 "curva" sbagliate):
    # curvatura misurata (giroscopio/ruota) con la bici IN MOTO (>= 1 m/s), mai dopo una fermata recente; la curvatura scritta dalla
    # regola (sterzo) non basta: a bici quasi ferma il manubrio gira senza che la bici giri
    hk = mem.get("k_storia", [])                                  # aggiornata a OGNI fotogramma da storia_curvatura()
    k = hk[-1][1] if (hk and hk[-1][0] == t) else 0.0
    # entra nella curva: gira (|k| >= 0,05) e la curvatura CRESCE nello stesso verso (maestro D065 n. 2). A curvatura costante resta la
    # D020 di Daniele (muro che RESTA nel corridoio curvo e si avvicina = frena, 9503)
    gira = (abs(k) >= RA.P["K_GIRA"] and len(hk) >= 2 and hk[0][1] * k >= 0
            and abs(hk[-1][1]) >= abs(hk[0][1]) + G["D065_K_CRESCE"])
    perche, nuovo = None, None
    if any(w in c for w in PIANI) or (any(w in c for w in PIANI_VICINO) and (d is None or d > 1.0)):
        perche, nuovo = f"'{c}' non e' un ostacolo (piano/riflesso)", "allerta"
    # (b) "bici quasi ferma in manovra: niente frenata" TOLTA (D067: Daniele «no, li' andava frenato», 11:34 e 16:55)
    elif laterale:
        perche, nuovo = "passaggio stretto / muro sul bordo: tiene il centro col sterzo (D058/D060)", "rallenta"
    elif (dec.get("regola") == "V1" or c == "varco") and v >= G["D065_V_MANOVRA"]:
        wm = re.match(r"\s*varco ([-\d.]+) m", mot)
        largo = float(wm.group(1)) if wm else None
        hv = [q for q in mem.get("v1", []) if t - q <= 0.8] + [t]
        mem["v1"] = hv
        confermato = len(hv) >= G["V1_CONF_N"] or (largo is not None and largo < G["V1_CHIUSO_M"]) \
            or (d is not None and d / max(v, 0.3) <= G["V1_T_S"])
        if gira:
            perche, nuovo = f"varco in curva (k {k:+.2f}): il muro esce dal corridoio vero (D020)", "rallenta"
        elif not confermato:
            perche, nuovo = "varco stretto visto da poco: rallenta e tiene il centro, frena se resta (3 fotogrammi)", "rallenta"
    elif gira and not paletto and v >= G["D065_V_MANOVRA"]:           # (sotto 5 km/h si frena: D067)
        perche, nuovo = f"in curva (k {k:+.2f}): il muro esce dal corridoio vero (D020)", "rallenta"
    elif abs(k) >= RA.P["K_CURVA"] and len(hk) >= 2 and all(q[1] * k > 0 and abs(q[1]) >= RA.P["K_GIRA"] for q in hk) \
            and not paletto and not any(w in c for w in MOBILI) and v >= G["D065_V_MANOVRA"]:
        # D067: Daniele conferma il gruppo 11:34 "in curva il muro esce dal corridoio vero" (anche a curvatura costante): in curva si
        # rallenta, si frena solo a contatto (<= 1 m o <= 1 s, sopra)
        perche, nuovo = f"in curva (k {k:+.2f}): il muro esce dal corridoio vero (D020, D067)", "rallenta"
    elif d is not None and "veicol" not in c and d > (max(G["D065_PAL_D"], G["D065_PAL_T"] * v) if paletto else max(G["D065_LONTANO_D"], G["D065_LONTANO_T"] * v)):
        # (il veicolo fermo resta a O1: «si resta a 3 m», D_MOBILI)
        perche, nuovo = f"{c or 'ostacolo'} a {d:.1f} m, ancora lontano: prima rallenta", "rallenta"
    elif G.get("D075_VEICOLO_LONTANO") and d is not None and "veicol" in c and "fermo" in mot \
            and d > max(G["D065_LONTANO_D"], G["D065_LONTANO_T"] * v) + 3.0:
        # D075.4 (Daniele 22/12, auto parcheggiate 142-144 s: «inutile. erano distanti e poi il corridoio sterzava»): veicolo FERMO oltre
        # max(3,5 m, 1,6 s) + i 3 m da tenere: prima rallenta; la frenata O1 vera arriva piu' vicino se resta nel corridoio
        perche, nuovo = f"veicolo fermo a {d:.1f} m, ancora lontano: prima rallenta (D075.4)", "rallenta"
    if perche is None:
        return dec
    out = dict(dec)
    vmin = G["D065_V_PASSO"]
    if nuovo == "rallenta" and v > vmin + 0.1:
        out.update(azione="rallenta", decel=RA.P["A_RALLENTA"], v_obiettivo_min=max(vmin, out.get("v_obiettivo_min") or 0.0))
    else:
        out.update(azione="allerta", decel=0.0, precarica=True)
    out["d065"] = True
    out["motivo"] = f"{perche}: {out['azione']} (D065) | prima: {(dec.get('motivo') or '')[:90]}"
    return out


def _strisce_d061(dec, st):
    """D061 (Daniele 21/12 sera): le strisce sono VERNICE, mai un ostacolo. Niente frenata ne' fermata se sulle strisce non c'e' nessuno;
    si rallenta (o ci si ferma, X1) solo con una Persona sulle strisce o che sta per entrarci. Qui il controllo duro: una frenata o un
    rallenta la cui CAUSA e' vernice (classe dalla decisione) -> allerta. La linea di STOP (L1)
    non e' toccata: e' una regola di precedenza, non un ostacolo."""
    if dec.get("azione") not in FRENI_E_RALL or dec.get("regola") in ("L1",):
        return dec
    c = classe_causa(dec.get("motivo"))
    vern = any(w in c for w in VERNICE)
    if vern:
        # X1 senza persona NON si tocca qui: la X1 di bordo ha gia' la persona (anche vista nei fotogrammi prima: tenuta), il rigioco del
        # 21/12 ha 5 fotogrammi X1 giusti con la persona fuori dagli oggetti di adesso (10:09:19, 10:21:27, 11:40:08)
        dec = dict(dec)
        dec.update(azione="allerta", decel=0.0, motivo=f"strisce/vernice senza nessuno: niente frenata (D061) | prima: {(dec.get('motivo') or '')[:90]}")
    return dec


def semaforo(dec, st, v):
    """D063 (Daniele 21/12 sera): rosso o giallo = fermati alla linea, verde = passa con attenzione. Lo stato della lampada lo dara' una
    testa del maestro (non c'e' ancora): punto d'ingresso st['semaforo'] = dict(stato 'rosso'|'giallo'|'verde', d_linea m, conferme n).
    IN OMBRA finche' la testa non e' firmata (G['SEMAFORO_COMANDA'] False): la decisione si scrive in dec['semaforo_ombra'], l'azione non
    cambia. Giallo: se per fermarsi alla linea serve piu' del picco di Daniele (1,6 m/s2) si passa (come un automobilista)."""
    sm = st.get("semaforo")
    if not sm or sm.get("stato") not in ("rosso", "giallo", "verde") or (sm.get("conferme") or 0) < G["SEMAFORO_CONFERME"]:
        return dec
    d = sm.get("d_linea")
    if sm["stato"] == "verde" or d is None:
        prop = dict(azione="allerta", decel=0.0, regola="SM", motivo=f"semaforo verde: passa con attenzione (D063)")
    else:
        a = RA.a_necessaria(v, max(d - RA.P["D_RES_STOP"], 0.05), RA.P["T_LAT_STOP"])
        if sm["stato"] == "giallo" and a > RA.P["A_PICCO"]:
            prop = dict(azione="allerta", decel=0.0, regola="SM", motivo=f"semaforo giallo a {d:.1f} m: fermarsi chiede {min(a, 9.9):.1f} m/s2, si passa (D063)")
        elif a >= RA.P["A_INIZIO"]:
            prop = dict(azione="stop_linea", decel=round(min(a, RA.P["A_PICCO"]), 2), regola="SM", motivo=f"semaforo {sm['stato']} a {d:.1f} m: fermati alla linea (D063)")
        else:
            prop = dict(azione="rallenta", decel=RA.P["A_RALLENTA"], regola="SM", v_obiettivo_min=G["V_STOP_MIN"],
                        motivo=f"semaforo {sm['stato']} a {d:.1f} m: rallenta, poi fermati alla linea (D063)")
    dec = dict(dec)
    dec["semaforo_ombra"] = prop
    if G["SEMAFORO_COMANDA"] and RA.GRAVITA.get(prop["azione"], 0) > RA.GRAVITA.get(dec.get("azione"), 0):
        dec.update({k: v_ for k, v_ in prop.items()})
    return dec


def semaforo_d069(dec, st, mem, t, v):
    """D069 (Daniele 21/12 ~22:40: «se il semaforo e' verde lo stop non si doveva fare ... per poco un signore non mi tampona»).
    Dove un semaforo governa la linea comanda il SEMAFORO, non la linea:
      - semaforo PRESENTE = visto (qualunque classe 'semaforo', anche un pezzo scartato dai filtri) negli ultimi SEM_RICORDA_S entro 25 m;
      - stato della lampada (st['semaforo']: dall'uscita del maestro del semaforo; vale solo con la testa firmata, SEMAFORO_COMANDA):
        ROSSO = la linea si rispetta come uno stop; ARANCIONE = rallenta dolce e fermati alla linea; VERDE = nessuna frenata per la linea
        o lo stop (solo per un ostacolo vero);
      - stato NON noto (o testa in ombra) con semaforo presente: la linea NON fa frenare forte, al massimo rallenta (anche senza testa);
      - DOPO IL VERDE (semaforo presente, la bici era quasi ferma e riparte): un veicolo davanti che va via con noi (la sua distanza non cala)
        non e' un ostacolo: niente frenata (rischio tamponamento), al massimo rallenta. Un veicolo fermo o che si avvicina frena come sempre."""
    _incrocio(dec, st, mem, t, v)
    sem = [b for b in (st.get("oggetti_tutti") or (st.get("tenuti") or []) + (st.get("f10") or [])) if "semafor" in (b.get("classe") or "")
           and (b.get("d") or 99) <= G["SEM_D_MAX"]]
    sm = mem.setdefault("sem", dict(t=-99.0, piano_t=-99.0))
    if sem:
        sm["t"] = t
    presente = t - sm["t"] <= G["SEM_RICORDA_S"]
    if presente and v < 0.5:
        sm["piano_t"] = t                                         # fermi/quasi fermi al semaforo
    r, az = dec.get("regola"), dec.get("azione")
    inc = mem.get("incrocio") or {}
    if inc.get("dopo") and r == "L1" and az in FRENI_E_RALL:
        dec = dict(dec)
        dec.update(azione="allerta", decel=0.0, precarica=False, d069=True,
                   motivo=f"{inc['dopo']}: nessuno stop sulla stessa intersezione (D069) | prima: {(dec.get('motivo') or '')[:70]}")
        return dec
    if not presente:
        return dec
    stato = (st.get("semaforo") or {}).get("stato") if G["SEMAFORO_COMANDA"] else None
    if r == "L1" and az in FRENI_E_RALL:
        dec = dict(dec)
        if stato == "verde":
            dec.update(azione="allerta", decel=0.0, precarica=False,
                       motivo=f"semaforo VERDE: niente frenata per la linea (D069) | prima: {(dec.get('motivo') or '')[:80]}")
        elif stato in ("rosso", "giallo"):
            if stato == "giallo":
                dec["decel"] = min(dec.get("decel") or RA.P["A_INIZIO"], RA.P["A_INIZIO"])   # arancione: dolce, poi fermi alla linea
            dec["motivo"] = (dec.get("motivo") or "") + f" | semaforo {stato}: si rispetta la linea (D069)"
        elif az != "rallenta":
            dec.update(azione="rallenta", decel=RA.P["A_RALLENTA"], v_obiettivo_min=G["V_STOP_MIN"],
                       motivo=f"linea con semaforo, stato della lampada non noto: al massimo rallenta (D069) | prima: {(dec.get('motivo') or '')[:70]}")
        dec["d069"] = True
        return dec
    if az in FRENI and az != "emergenza" and t - sm["piano_t"] <= G["SEM_DOPO_VERDE_S"] and v >= 0.5:
        c = classe_causa(dec.get("motivo"))
        d = _d_causa(dec.get("motivo"))
        # D070 (10:03 984-995 s, auto in retromarcia: «e' un ostacolo dritto davanti al corridoio»): un veicolo FERMO al centro (O1, P2) non
        # "va via": solo chi precede in moto (SG, "va come noi") lo fa; e mai uno che si avvicina (veicolo_in_moto)
        fermo_davanti = "fermo" in (dec.get("motivo") or "") or dec.get("regola") in ("O1", "O3", "P2", "B3V")
        if "veicol" in c and d is not None and d > G["D065_CONTATTO_M"] and not fermo_davanti and not veicolo_in_moto(mem, d) and veicolo_va_via(mem, d, v):
            dec = dict(dec)
            dec.update(azione="rallenta", decel=RA.P["A_RALLENTA"], v_obiettivo_min=max(v - 0.5, G["V_STOP_MIN"]), d069=True,
                       motivo=f"dopo il verde: il veicolo davanti va via con noi, niente frenata (D069) | prima: {(dec.get('motivo') or '')[:70]}")
    return dec


def _incrocio(dec, st, mem, t, v):
    """D069 (evento 10:03 829,7-832 s: dopo 73 s fermi al rosso si riparte col verde e la L1 frena a 49 gradi per "STOP a 3,8 m" che erano
    le STRISCE subito dopo la linea, quasi tamponati). Memoria dell'intersezione:
      (1) attesa al SEMAFORO: stato della lampada confermato (rosso/giallo, >= 2 conferme, da semaforo_maestro.StatoPerGuida, ricordato
          12 s) e la bici si ferma: finche' resta ferma l'attesa vale; alla ripartenza (= verde) nessuno stop sulla stessa intersezione per
          la prima "linea" entro INC_SEM_D m vista nei primi INC_STRISCE_M metri (fino a quando e' passata);
      (2) fermi a una LINEA (L1 negli ultimi 3 s prima di fermarsi): alla ripartenza, nei primi INC_STRISCE_M metri, una "linea" a
          <= INC_STRISCE_D m sono le strisce dopo la linea (D061/D064/D067), non uno stop. Uno stop vero piu' avanti (10:03 751 s,
          11,5 m dopo la freccia) resta."""
    inc = mem.setdefault("incrocio", dict(t_sem=-99.0, t_l1=-99.0, fermo_t=None, attesa=False, linea=False, fatti=0.0, t_rip=None, dopo=None, t_prec=t))
    dt = max(0.0, min(t - inc["t_prec"], 0.5)); inc["t_prec"] = t
    sm = st.get("semaforo") or {}
    if sm.get("stato") in ("rosso", "giallo") and (sm.get("conferme") or 0) >= G["SEMAFORO_CONFERME"]:
        inc["t_sem"] = t
    if dec.get("regola") == "L1":
        inc["t_l1"] = t
        inc["d_l1"] = _d_causa(dec.get("motivo"))                 # distanza della linea all'ultima L1 (raggiunta = <= 1 m)
    if v < 0.1:
        if inc["fermo_t"] is None:
            inc["fermo_t"] = t
            inc["attesa"] = inc["attesa"] or t - inc["t_sem"] <= G["SEM_RICORDA_S"]
            inc["linea"] = t - inc["t_l1"] <= 3.0 and (inc.get("d_l1") or 99.0) <= G["INC_LINEA_RAGGIUNTA_M"]
            # (fermi PRIMA della linea, 10:20:12 a 4,7 m: alla ripartenza quella linea e' ancora lo stop da rispettare, 3000015)
        elif t - inc["t_sem"] <= G["SEM_RICORDA_S"]:
            inc["attesa"] = True
        return
    if inc["fermo_t"] is not None and v >= 0.3:                   # ripartenza
        if t - inc["fermo_t"] >= 0.5 and (inc["attesa"] or inc["linea"]):
            inc.update(t_rip=t, fatti=0.0, sem=inc["attesa"], lin=inc["linea"], fino=None)
        inc.update(fermo_t=None, attesa=False, linea=False)
    if inc.get("t_rip") is not None:
        inc["fatti"] += v * dt
        d = _d_causa(dec.get("motivo")) if dec.get("regola") == "L1" else None
        if inc.get("fino") is not None:                           # la "linea" subito dopo la ripartenza si ignora finche' non e' passata
            inc["dopo"] = inc["perche"] if inc["fatti"] <= inc["fino"] else None
            if inc["dopo"] is None:
                inc.update(t_rip=None, fino=None)
        elif d is not None and inc["fatti"] <= G["INC_STRISCE_M"] and d <= (G["INC_SEM_D"] if inc.get("sem") else G["INC_STRISCE_D"]):
            inc["fino"] = inc["fatti"] + d + 3.0
            inc["perche"] = ("ripartiti col verde dopo l'attesa al semaforo" if inc.get("sem")
                             else "strisce subito dopo la linea dello stop")
            inc["dopo"] = inc["perche"]
        else:
            inc["dopo"] = None
            if inc["fatti"] > G["INC_STRISCE_M"] or t - inc["t_rip"] > G["INC_SEM_S"]:
                inc["t_rip"] = None                               # una linea piu' avanti e' un'altra intersezione: lo stop vale
    else:
        inc["dopo"] = None


def veicolo_va_via(mem, d, v):
    """il veicolo a ~d m davanti va via con noi? la sua distanza nell'ultimo secondo non cala (o cala molto meno di quanto andiamo noi)."""
    h = mem.get("veicoli", [])
    if not h:
        return False
    tn = max(q[0] for q in h)
    ora = [q for q in h if q[0] == tn and abs(q[1] - d) <= 1.0]
    prima = [q for q in h if 0.4 <= tn - q[0] <= 1.2 and abs(q[2]) <= 1.2]
    if not ora or not prima:
        return False
    o = min(ora, key=lambda q: abs(q[1] - d))
    p = min(prima, key=lambda q: abs(q[1] - o[1]))
    if abs(p[1] - o[1]) > 2.5:
        return False
    chiude = (p[1] - o[1]) / (tn - p[0])
    return chiude <= G["SEM_VA_VIA_FRAZ"] * max(v, 0.1)


def _stop_linea(dec, v, mem=None, t=0.0):
    """5(c): il rallenta della linea di STOP porta al limiter una velocita' obiettivo minima: la bici arriva alla linea, poi la L1 frena."""
    if dec.get("regola") == "L1" and dec.get("azione") == "rallenta":
        dec = dict(dec)
        dec["v_obiettivo_min"] = G["V_STOP_MIN"]
        if v <= G["V_STOP_MIN"] + 0.1 and t - (mem or {}).get("protetta_t", -99.0) > G["DAV_PROTETTA_S"]:   # D067 11:34 205 s: muretto davanti
            dec.update(azione="allerta", decel=0.0, precarica=True,
                       motivo=(dec.get("motivo") or "") + f" | gia' a {v * 3.6:.1f} km/h: niente rallenta, la L1 frena alla linea (v1.2.12)")
    return dec


# ------------------------------------------------------------------------------------------------ D072: fermarsi APPENA PRIMA della linea
_RE_STOP = re.compile(r"STOP a (-?[\d.]+) m")


def odometro(st, mem, t, v):
    """metri percorsi, dall'ENCODER RUOTA: st['s_ruota'] se c'e' (rigioco: conteggi encoder x m/conteggio, velocita_ruota.metri_ruota);
    se no l'integrale di st['v'] (la velocita' dall'encoder ruota, velocita_ruota.py / VelRuota di bordo) fra i cicli, + v x 0,25 s
    (la velocita' e' la media degli ultimi 0,5 s: e' "vecchia" di 0,25 s, e cosi' la strada fatta)."""
    o = mem.setdefault("odo", dict(s=0.0, t=None))
    if st.get("s_ruota") is not None:
        o.update(s=float(st["s_ruota"]), t=t, rit=0.0)
        return o["s"]
    if o["t"] is not None:
        o["s"] += v * max(0.0, min(t - o["t"], 0.5))
    o["t"] = t
    return o["s"] + v * G["PF_V_RITARDO_S"]


def _linea_vista(dec, st):
    """-> (d, ignora): distanza (m dalla PUNTA DEL MUSO) della linea di STOP confermata vista ADESSO, o None.
    Sul Pi: st['linea_stop'] di asmile_nuovo (ferma nel mondo 3 su 5, vista da lontano, non ignorata; le righe '(memoria)' no: la
    memoria la tiene il punto di fermata). Nel rigioco dai registri: la decisione L1 ('STOP a X m')."""
    L = st.get("linea_stop")
    if L:
        if L.get("ignora"):
            return None, True
        if (L.get("viste") or 0) < 2 or "(memoria)" in str(L.get("da") or ""):
            return None, False
        return float(L["d"]), False
    if dec.get("regola") == "L1":
        m = _RE_STOP.search(dec.get("motivo") or "")
        if m and "D072" not in (dec.get("motivo") or ""):
            return float(m.group(1)), False
    return None, False


def _stessa_linea(pf, est, d):
    return any(abs(est - e) <= max(G["PF_NUOVA_M"], 0.25 * max(dd, 0.0)) for dd, e in pf["stime"])


def _punto_fermata(dec, st, mem, t, v):
    """D072 (Daniele 22/12 «agli stop ci si ferma appena prima della linea»). Il PUNTO DI FERMATA della linea di STOP:
      - si FISSA quando la linea e' confermata (L1) = odometro (encoder ruota) + distanza dal muso; ogni nuova vista lo raffina con le
        stime piu' vicine (mediana di quelle entro 2 m dalla piu' vicina); quando la linea non si vede piu' (sotto la bici, coperta) il
        punto resta e la distanza si porta avanti con l'encoder ruota;
      - la strada che resta r = punto - odometro - (0,30 m ruota anteriore prima della linea; la punta del muso e' la ruota);
      - la decelerazione necessaria si RICALCOLA a ogni ciclo (a_necessaria, latenza 0,6 s a freno aperto / 0,3 s in frenata);
      - si comincia quando servono 0,30 m/s2 (entro 12 m: lo STOP preso a ~10 m, v1.2.11) e da li' si e' IMPEGNATI fino a ruota ferma:
        decel >= 0,5 -> stop_linea con la decel necessaria (<= 1,6, picco di Daniele); sotto -> rallenta con v_obiettivo = velocita' da cui
        una frenata a max(necessaria, 0,30) finisce sul punto: il freno non si apre del tutto (pre-carica) e non ferma la bici lontano;
      - ultimi 0,35 m sotto 0,4 m/s: "fermati adesso" (0,5 m/s2) fino a ruota ferma; dopo la fermata il freno torna come sempre (D068 bis);
      - fermi entro 1 m dal punto = fatto: la stessa linea non fa piu' frenare (si riparte); fermi lontano (un'auto davanti, Daniele) = il
        punto resta e alla ripartenza si arriva alla linea (3000015).
    Strisce, frecce e semaforo (D061, D064.5, D069) restano: vengono DOPO (semaforo_d069 trasforma la L1) e non creano una L1.
    Nessun angolo del freno: solo velocita' obiettivo e decelerazione (le traduce il limiter, tetto 50 gradi)."""
    if not G["PF"]:
        return _stop_linea(dec, v, mem, t)
    s = odometro(st, mem, t, v)
    d_vista, ignora = _linea_vista(dec, st)
    pf = mem.get("pf")
    if ignora and pf is not None and not pf["fatto"]:
        pf.update(fatto=True, t_fatto=t)                          # A7 di asmile_nuovo: fermi davanti alla linea, si ignora
    if d_vista is not None and d_vista > -G["PF_PASSATA_M"]:
        est = s + d_vista
        if pf is not None and pf["fatto"] and _stessa_linea(pf, est, d_vista):
            pass                                                  # la stessa linea gia' fatta: non si ricomincia
        else:
            if pf is None or pf["fatto"] or not _stessa_linea(pf, est, d_vista):
                pf = dict(stime=[], impegnato=False, fatto=False, t_fatto=None, s_lin=est, t0=t, d0=d_vista)
                mem["pf"] = pf
            pf["stime"] = (pf["stime"] + [(d_vista, est)])[-30:]
            dmin = min(dd for dd, _ in pf["stime"])
            vic = sorted(e for dd, e in pf["stime"] if dd <= dmin + G["PF_STIMA_VICINE"])
            pf["s_lin"] = vic[len(vic) // 2] if len(vic) % 2 else 0.5 * (vic[len(vic) // 2 - 1] + vic[len(vic) // 2])
            pf["t_vista"] = t
    if pf is None:
        return dec
    d = pf["s_lin"] - s                                           # punta del muso -> linea, adesso
    if pf["fatto"]:
        if d < -G["PF_PASSATA_M"] or t - pf["t_fatto"] > 20.0:
            mem["pf"] = None
        if dec.get("regola") == "L1" and dec.get("azione") in FRENI_E_RALL and d_vista is not None and \
                _stessa_linea(pf, s + d_vista, d_vista):
            dec = dict(dec)
            dec.update(azione="allerta", decel=0.0, precarica=False, v_obiettivo_min=None, d072_fatto=True,
                       motivo=f"STOP a {d_vista:.1f} m: gia' fermi alla linea, si riparte (D072) | prima: {(dec.get('motivo') or '')[:60]}")
        return dec
    if d < -(G["PF_PASSATA_IMPEGNATI_M"] if pf["impegnato"] else G["PF_PASSATA_M"]) or \
            (t - pf["t_vista"] > G["PF_RICORDA_S"] and not pf["impegnato"]):
        mem["pf"] = None
        return dec
    r = d - (G["PF_RUOTA_OBIETTIVO"] - G["PF_RUOTA_DIETRO_MUSO"])  # strada che resta fino al punto (muso)
    prop = None
    if v < G["PF_FERMI_V"]:
        if r <= G["PF_ALLA_LINEA_M"]:
            pf.update(fatto=True, t_fatto=t)                      # fermi ALLA linea
        else:
            pf["impegnato"] = False                               # fermi prima (auto davanti, Daniele): si riparte e si arriva alla linea
        pf["freno"] = False
    else:
        # latenza: pinza gia' in contatto (l'ultimo ciclo frenava per lo stop, o decel misurata >= 0,3) 0,3 s; se no 0,6 s (pre-carica)
        frenando = pf.get("freno") or (st.get("a_mis") or 0.0) >= 0.3
        tl = RA.P["T_LAT_IN_FRENATA"] if frenando else RA.P["T_LAT_STOP"]
        a = RA.a_necessaria(v, r, tl)
        if pf["impegnato"] and r <= G["PF_RIPARTE_M"]:
            if v < pf.get("v_min", 99.0):
                pf.update(v_min=v, r_vmin=r)                      # dove la bici e' stata piu' piano
            # D075.8 (22/12 sera, giro 16:00 155,0 s: Daniele FERMO a ~1,8 m dalla linea, riparte a 155,5 s): ruota ferma davvero
            # (< 0,1 m/s) entro PF_RIPARTE_M dal punto = fermata fatta, ripartire lo decide Daniele (D068). Chi rotola piano senza
            # fermarsi (10:03 1031,9 s, 0,18 m/s a 1,3 m) arriva ancora alla linea; fermi a 4,7 m (3000015) resta lo stop da rispettare.
            fermo_vero = pf["v_min"] < G["PF_FERMI_V"]
            if pf["v_min"] <= G["PF_RIPARTE_V"] and v >= pf["v_min"] + G["PF_RIPARTE_V"] and \
                    (pf["r_vmin"] <= G["PF_ALLA_LINEA_M"] or d < 0.0 or fermo_vero):
                pf.update(fatto=True, t_fatto=t, freno=False)    # quasi fermi alla linea e Daniele riparte: si molla
                return dec if dec.get("regola") != "L1" else dict(dec, azione="allerta", decel=0.0, d072_fatto=True,
                                                                     motivo=f"STOP a {d:.1f} m: quasi fermi alla linea, Daniele riparte (D072)")
        if not pf["impegnato"] and r <= RA.P["STOP_RALL_D"] and a >= RA.P["STOP_RALL_A"]:
            pf["impegnato"] = True
        txt = f"STOP a {d:.1f} m (punto di fermata, D072): "
        if pf["impegnato"]:
            if v <= G["PF_V_FINE"] and r <= G["PF_FINE_M"]:
                prop = dict(azione="stop_linea", decel=G["PF_A_TIENI"], motivo=txt + f"fermati adesso ({v * 3.6:.1f} km/h, {r:.2f} m)")
            elif a >= G["PF_A_TIENI"]:
                prop = dict(azione="stop_linea", decel=round(min(a, RA.P["A_PICCO"]), 2), motivo=txt + f"decel {min(a, 9.9):.2f}")
            elif a >= G["PF_A_MIN"]:
                # continua a frenare con la decel necessaria: il limiter frena finche' v scende a v_obiettivo (v - a x 1 s, ricalcolata
                # a ogni ciclo): la pinza resta in contatto e non si apre fra "rallenta" e frenata (10:03 229-231 s, 715-717 s)
                vo = max(0.0, v - a * G["PF_PASSO_S"])
                prop = dict(azione="rallenta", decel=round(a, 2), v_obiettivo_min=round(vo, 2),
                            motivo=txt + f"frena dolce a {a:.2f} (fino a {vo * 3.6:.1f} km/h, poi si ricalcola)")
            else:
                prop = dict(azione="allerta", decel=0.0, precarica=True,
                            motivo=txt + f"arriviamo piano (decel necessaria {a:.2f}): pinza pronta, si frena piu' avanti")
        elif r <= RA.P["STOP_RALL_D"] and a >= 0.15:
            prop = dict(azione="allerta", decel=0.0, precarica=True, motivo=txt + f"ancora presto (decel necessaria {a:.2f}): pre-carica")
        elif dec.get("regola") == "L1":
            prop = dict(azione="allerta", decel=0.0, precarica=False, motivo=txt + f"ancora presto (decel necessaria {a:.2f})")
        pf["freno"] = prop is not None and prop["azione"] in FRENI_E_RALL
    if prop is None:
        if dec.get("regola") == "L1" and dec.get("azione") in FRENI_E_RALL:
            dec = dict(dec)
            dec.update(azione="allerta", decel=0.0, v_obiettivo_min=None,
                       motivo=f"STOP a {d:.1f} m: bici ferma (D072) | prima: {(dec.get('motivo') or '')[:60]}")
        return dec
    prop.setdefault("precarica", True)
    prop["regola"] = "L1"
    dec = dict(dec)
    if dec.get("regola") == "L1" or RA.GRAVITA.get(prop["azione"], 0) > RA.GRAVITA.get(dec.get("azione"), 0):
        if dec.get("regola") not in ("L1", None, "-") and dec.get("azione") not in ("niente", "allerta"):
            prop["motivo"] += f" | e {dec.get('regola')}: {(dec.get('motivo') or '')[:60]}"
            if dec.get("azione") in FRENI and prop["azione"] in FRENI:
                prop["decel"] = max(prop["decel"], float(dec.get("decel") or 0.0))   # la frenata dell'altra regola non cala
        dec.pop("v_obiettivo_min", None)
        dec.update(prop)
    elif dec.get("azione") in FRENI and prop["azione"] in FRENI:
        dec["decel"] = max(float(dec.get("decel") or 0.0), prop["decel"])     # un'altra frenata piu' grave: la decel non cala
        dec["motivo"] = (dec.get("motivo") or "") + f" | {prop['motivo'][:60]}"
    else:
        dec["precarica"] = bool(dec.get("precarica")) or prop["precarica"]
    dec["d072"] = dict(d=round(d, 2), r=round(r, 2), impegnato=pf["impegnato"])
    return dec


# ------------------------------------------------------------------------------------------------ ingresso unico
def correggi(dec, st, mem, raw=None):
    """-> la decisione v1.2.12. dec = uscita di regole_asmile.dopo(); raw = uscita di decidi() (prima della tenuta), None = dec.
    st: t, v (m/s ruota), k, tenuti (oggetti tenuti dai filtri con d/xr0/xr1/classe[/vx]), ferma, sterzo_ok."""
    t, v = st.get("t"), float(st.get("v") or 0.0)
    v_ruota = None if st.get("v") is None else v          # velocita' ignota = tetti 20 (D055), mai 45 da uno 0 di comodo
    if t is None:
        return dec
    raw = dec if raw is None else raw
    ep0 = mem.get("ep")
    out = _margine(dec, st, mem, t, v)
    if ep0 is not None and mem.get("ep") is None:
        mem["ep_fine"] = (ep0["lato"], t)                         # D075.3: fine della correzione di Asmile (la bici gira ancora un po')
    out = _b3_curva_propria(out, raw, st, mem, t, v)
    out = _conferma_fissi(out, raw, st, mem, t, v)
    out = _x1(out, st, mem, t, v)
    out = _davanti(out, st, mem, t, v)
    aggiorna_veicoli(st, mem, t, v)
    storia_curvatura(st, mem, t, v)
    out = _persone_che_entrano(out, st, mem, t, v)
    out = _manovra_dolce(out, v)
    out = _d065(out, st, mem, t, v)
    out = _strisce_d061(out, st)
    out = _punto_fermata(out, st, mem, t, v)
    out = _segui(out, mem, t, v)
    out = semaforo_d069(out, st, mem, t, v)
    out = semaforo(out, st, v)
    if out.get("sterzo_gradi") is not None:
        out["sterzo_gradi"] = min(float(out["sterzo_gradi"]), tetto_gradi(v_ruota))
    if giusta(out, v, st.get("k") or 0.0):
        mem["protetta_t"] = t
    out["sterzo_tetto_d055"] = tetto_gradi(v_ruota)
    out["sterzo_vel_max_d055"] = tetto_vel(v)
    return out
