# Red team policy ridotta al freno (commit 77994e4e) — 02/12/2026
Verdetto: **VETO**. Test e script rifatti da me: agents/prove/redteam_policy_20261202/ (scenari_redteam.py, fallimenti.py, trace_*.py, prova_fix.py, trace_rigioco.py).

## 1. Difetto grave: rilascio del freno da fermi davanti all'ostacolo (stati.py:_transizione, riga `if prop == cur: self.t_cond = t`)
In EMERGENZA, quando l'ostacolo e' gia' vicino e si e' fermi, la policy tiene con "tieni_fermo" che propone STOP (prop != cur = EMERGENZA):
t_cond NON si rinfresca. Basta UN fotogramma senza ostacolo (buchi stereo 10%, previsti dal banco) -> prop NORMALE, rilascio_s risulta
gia' trascorso (t_cond vecchio di secondi) -> EMERGENZA->NORMALE subito. Trace: ostacolo_h04_in_mezzo_8kmh seme 3: fermo a 0,76 m dall'ostacolo,
buco a t=7,45, a 7,7 NORMALE, riparte, URTO a 0,58 m/s. Il banco dato (5 semi) non lo vede; con 40 semi: muro_30_11_urto_5kmh 3/40 riparte,
sasso_in_mezzo e buca 5/40 mancati, muro con rumore stereo x3 (muro_5kmh_rumore3) 3/40 URTI al muro, ostacolo basso 8 km/h 2/40 URTI.
Regola: "se la policy urta dove non dovrebbe e' VETO".
Correzione proposta (non applicata): in _transizione, quando prop e' STOP per "tieni_fermo" e cur in (STOP, EMERGENZA), rinfrescare t_cond
(la condizione di cur e' presente). Provata in monkeypatch (prova_fix.py): 1320 corse, errori da 24 a 11, URTI da 5 a 0. Resto: muro_10kmh_buio_conf03 9/40 "non fermo a fine
scena" (da guardare). In piu': dopo uno STOP a <1 m con ostacolo basso uscito dal campo visivo, 1 s senza traccia non basta per ripartire:
servono memoria dell'ostacolo (d_ingresso) e ripartenza solo se lo si rivede sparito oppure dopo un tempo lungo.

## 2. Il gate "frena per niente 18% vs 21%" e' misurato in modo favorevole
- Rifatto: stessi 18% / 21% (rigioca_policy.py riproduce). Ma conta solo STOP+EMERGENZA; CAUTO (v_max 2,2 m/s = 7,9 km/h, a=frenata dolce se v>vmax+0,1) e' escluso.
  Daniele andava a 9-10 km/h: in moto (>=5 km/h, 90 s) la policy e' fuori da NORMALE per 58 s (65%) e chiede decelerazione per 67 s (74%). Come comando al freno
  sarebbe molto piu' del 21% di avoid. Il numero va riportato con CAUTO incluso (stati.py riga CAUTO v_max 2,2 / config stati.CAUTO.v_max_ms).
- "Le 2 emergenze di avoid non fatte sono fantasmi di un fotogramma": NON dimostrato. Evento 7647,3: la policy vede l'oggetto (statico_alto, d 8,2 m, vc 2,4) ma resta CAUTO
  (spazio emergenza 6,97 < 8,18), poi la traccia sparisce e riappare (eta' 0,33) a 4,6 m; Daniele frena DA 9,8 A 1,4 km/h in 3 s (7647-7650) = reazione umana vera, la policy non entra mai in STOP/EMERGENZA.
  L'evento 7721 (d 4,2 m, v 8,3 km/h, vc 1,3 m/s, eta' 1,07 s, 'dentro'?) la policy tiene CAUTO "rischio" e non emergenza pur con d < spazio emergenza 5,63: guardare perche' crit non e' 'dentro'/confermato (stati.py riga conta/dentro).
  Servono i fotogrammi, non l'etichetta "fantasma".
- La metrica e' relativa ad avoid (che e' il difetto noto), non a una verita' di terreno.

## 3. Banco modificato: non l'hai reso piu' facile in modo sostanziale, ma
- Il muro che converge ora si avvicina davvero: corretto, e la regola ferrea regge: muro dritto a 0,1 / 0,5 / 1 km/h e palo stretto 0,3 km/h: 40/40 fermi, 0 urti.
- Ma urto() conta urto solo se v > 0,1 m/s (=0,36 km/h, sim_chiuso.py riga `if u and v > 0.1`): un urto a 0,1-0,36 km/h passa come "investito/non nostro". E' proprio la fascia della regola ferrea.
- 5 semi sono pochi (il difetto di sopra appare con 40). Il banco ha rumore stereo senza bias sistematico (nessun test di distanza sovrastimata del 20-30%).
- Linea di stop "solo registrata" nella policy: ok per il freno, ma scelta da tracciare.

## 4. Casi nuovi (scenari_redteam.py, 40 semi) — esiti
- Persona che appare a 9 m con 4 m/s o a 2,7 m con 2 m/s: URTO 40/40, impatto a v=4,0 e 1,9 m/s (il freno non fa in tempo: latenza percezione 0,5 + morto freno 0,6 s).
  Fisicamente poco evitabile, ma la policy lascia NORMALE a 4,2 m/s (15 km/h): lo spazio di emergenza a 4 m/s e' 11,8 m, oltre la vista affidabile. Proposta: v_max NORMALE legata alla portata stereo affidabile.
- Persona ferma dritta 1,5 m/s, bambino che si butta dentro, persona laterale, cane h 0,3, auto dritta con 50% buchi, muro con 60% buchi: 0 urti.
- Bambino fermo a 0,3 m dal fianco: la policy si ferma e non riparte (0/40 "passa"): prudenza accettabile, ma blocca.
- Muro in curva (non nel corridoio): non frena, ok.
- Muro 12 km/h: "mancato" 4/40 = solo fine scena, nessun urto.

## Cosa serve per PASSA (eseguibile)
1. Correggere il rilascio (punto 1) e rilanciare: `~/.asmile_depth_venv/bin/python training/virtuale/sim_chiuso.py --semi 40 --solo policy` e
   `~/.asmile_depth_venv/bin/python agents/prove/redteam_policy_20261202/scenari_redteam.py 40` -> 0 urti, nessun "riparte" nei muri/sassi.
2. Aggiungere test unitario: fermo in EMERGENZA davanti a ostacolo a 0,8 m, un fotogramma vuoto -> deve restare STOP/EMERGENZA.
3. Portare i semi del banco a >=40 e urto() soglia v>0,01 m/s (0,036 km/h).
4. Rapporto del rigioco con CAUTO incluso; guardare i fotogrammi 7647-7650 e 7720-7722 prima di chiamarli fantasmi.

---
# SECONDO GIRO (commit d5ac9e93) — PASSA PARZIALE
Rifatto da me: test 20 verdi; sim_chiuso 40 semi: 0 urti su tutti gli scenari tranne cane_corre_incontro (16/40 urti, bici a ~0,12 m/s al contatto, chiusura 5 m/s da 16 m: limite fisico accettato, ma resta da dire a Daniele).
Miei scenari a 40 semi: rilascio da fermi RISOLTO (ostacolo_h04 40/40, muro_5kmh_rumore3 40/40, muro 0,1-1 km/h 40/40, buio 40/40). Resta 1 urto su 40 in muro_12kmh_buchi60 (60% di buchi, estremo; non riprodotto con buchi 10%). Persona che appare a 2,7-9 m a 2-4 m/s: urto 40/40, inevitabile col freno attuale (NORMALE ora senza v massima: aggiungere v max legata alla portata stereo nella speed policy, gia' nel TODO).
Fotogrammi 7647 (arco con svolta) e 7721 (vicolo libero, muri ai lati): accetto, non erano ostacoli sul percorso. Il mio dubbio del primo giro cade per questi due.
MA: le emergenze di avoid non coperte dalla policy sono ora 5 (prima 2): oltre a 7647 e 7721, restano da guardare nei fotogrammi 7533,9 (fermo, ostacolo a 1,21 m: regola ferrea!), 7734,5 (10,8 km/h, 2,26 m) e 7738,2 (12,3 km/h, 3,48 m). Finche' non si vedono, il gate "nessuna frenata vera mancata" NON e' dimostrato -> PASSA PARZIALE.
Per chiudere: estrarre i fotogrammi come per 7647/7721 (aggiungi_difficili.py o lo script del jpg) e, se c'e' un ostacolo vero nel corridoio, correggere; se e' muro in curva, scriverlo qui.
