# R247 — Servo freno a 7,4 o 8 V da un altro modulo? (01/01/2027, asmile-hw)

Domanda di Daniele: «il servo freno gli diamo 7.4 o 8 V da un altro modulo va bene lo stesso?».
Sintesi: **SI col servo DFRobot SER0062 (6–8,4 V), NO col PDI-6221MG (4,8–6 V)**. A condizioni: vedi §5.

## 1. Quale servo c'e' davvero
- Montato: **DFRobot SER0062** (memoria 23/11: «misura INA: a 60° il servo SER0062 va in stallo»; CLAUDE.md §Servo freno). Miuzei MS69 = servo DANNEGGIATO sostituito (memoria `project_servo_upgrade`). **PDI-6221MG** compare solo in un commento INA219 di CLAUDE.md riga 41 e in COMPONENTI.md r.94: e' un nome vecchio. **Leggere comunque l'etichetta sul servo montato [V].**

### SER0062 (fatti, fonte primaria DFRobot)
Fonte: https://www.dfrobot.com/product-2572.html (copia rivenditore: https://core-electronics.com.au/45kg-torque-brushless-waterproof-servo.html.md); DigiKey «6 ~ 8.4VDC»: https://www.digikey.com/en/products/detail/dfrobot/SER0062/18069235 (senza link a datasheet).
| Tensione | Coppia max | Corrente a vuoto | «Load current» | Velocita' a vuoto |
|---|---|---|---|---|
| 6 V | 35 kg·cm | 450 mA | 5000 mA | 0,12 s/60° |
| 8,4 V | 45 kg·cm | 600 mA | 7000 mA | 0,11 s/60° |
- Tensione di lavoro **6,0–8,4 V** (min/max). Impulso 500–2500 us, banda morta 1 us, 180°, IP67. Valori a 7,4 V: **non pubblicati** (interpolando: coppia ~41 kg·cm, load ~6,2 A: DEDOTTO, lineare).
- La pagina chiama 5/7 A «load current», non «stall current»; un rivenditore scrive «fino a 7 A in stallo a 8,4 V» (secondario).
- **Livello logico del segnale: NON indicato** nella pagina DFRobot. NON VERIFICATO.

### PDI-6221MG (solo rivenditori, nessun datasheet JX trovato)
https://hobbyking.com/it_it/jx-pdi-6221mg-metal-gear-high-torque-digital-servo-20-32kg-0-16sec-62g.html , https://servodatabase.com/servos/jx-servo?page=3 , https://besomi.com/ae_en/servo-motor-high-tork-20kg-jx-pdi-6221mg-tpmp0102.html :
**4,8–6 V**, 17,25 kg a 4,8 V, 20,32 kg a 6 V, load 750/950 mA (non stallo). **7,4 V e 8 V sono fuori range: se fosse questo servo, NO** (pericolo bruciare scheda/motore). Stallo non pubblicato.

## 2. Segnale a 7,4/8 V
- Lo shifter BSS138 riporta all'uscita l'HV: con HV = 7,4/8 V l'impulso al servo e' 7,4/8 V. Il servo SER0062 e' alimentato fino a 8,4 V ma **il livello massimo accettato dal pin segnale non e' scritto** [NON VERIFICATO]: non lo do per buono.
- Modulo Adafruit 757 (modello tipico, **il nostro non e' identificato**: ELENCO riga 9 «modello DA VERIFICARE»): LV da 1,8 V, **HV fino a 10 V**, pull-up 10 k, «solo conversione logica, non per pilotare carichi» https://www.adafruit.com/product/757 . Moduli cinesi: 3–18 V circa in COMPONENTI.md r.133, non verificato. Il BSS138 (30 V Vds) regge, ma va letto il modulo montato.
- **Consiglio (non decisione): tenere HV dello shifter a 5 V (pin 2/4 del Pi, gia' in scheda: pochi mA) oppure 6 V fissi**, separato dall'alimentazione del servo; massa comune Pi/servo/shifter/nuovo modulo. Impulso 5 V = livello standard RC, sopra la soglia tipica; soglia minima del SER0062 NON VERIFICATA: da provare a banco (servo a 7,5 V, segnale 5 V, angoli 0–50°). Cosi' il servo non vede mai un impulso a tensione di batteria.
- Effetto collaterale con HV 5 V: il canale non dipende piu' dal 6 V che c'era per «INA219 vede servo alimentato»: la guardia «no PWM se servo non alimentato» va riletta (legge INA219, non HV).

## 3. Modulo: Pololu D42V55F7
Famiglia D42V55Fx (tutte 25,4 x 25,4 x 9 mm, 3 fori M2, Vin max 60 V, uscita FISSA): https://www.pololu.com/category/354/d42v55fx-step-down-voltage-regulators
| Codice | Uscita | Note |
|---|---|---|
| F6 (#5573, oggi) | 6 V ±3% | 5,5 A tip. https://www.pololu.com/product/5573 |
| **F7 (#5574)** | **7,5 V ±3% (7,27–7,73)** | Vin 7,6–60 V, 5 A tip. a 42 V, 47,95 US$ https://www.pololu.com/product/5574 |
| F8 (#5575) | 8,4 V ±3% (fino a 8,65) | 5 A tip., 47,95 US$ https://www.pololu.com/product/5575 |
- **Consigliato F7.** F8 con tolleranza +3% puo' dare 8,65 V > 8,4 V max del servo: NO. «8 V» esatti non esistono fra i fissi; Pololu dichiara uscite su misura su richiesta (da chiedere, non provato).
- Entra nel posto del D42V55F6: **stessa impronta e stessi fori** (misure pagina Pololu; F6 25,4x25,4x9 letto, F7 stessa famiglia, quote F7 non lette riga per riga: confermare sul disegno #5574). Va sulla scheda v13 o nella scatola di potenza (COMPONENTI §2.5 dice scatola, ELENCO riga 7 dice discordanza: da chiarire). Vin 48 V/54,6 V (13S) dentro i 60 V come F5/F6.
- Stock Pololu: le pagine indicano «Rationed/backorder» (F7) e «out of stock, backorder» sulla categoria: **tempi NON VERIFICATI**. Prezzo 47,95 US$ + spedizione/IVA (non pagare: decide Daniele).
- **Corrente:** 5 A tip. a 42 V (F7) contro load/stallo del servo ~6,2 A stimati a 7,5 V: in stallo il modulo puo' andare in limite corrente/termico. In uso normale (50°, 0,03–0,16 A) non e' un problema; e' un limite se il freno tocca lo stallo.
- **INA219** (TI, https://www.ti.com/lit/ds/symlink/ina219.pdf): VIN+/VIN- max **26 V**: 7,5 V ok. MA shunt 0,1 ohm e PGA /8 = ±320 mV = **fondo scala 3,2 A**: il «≥3,2 A a 60°» di novembre e' il fondo scala, non una misura dello stallo vero. Con 6–7 A in stallo: lettura saturata e shunt dissipa ~4–5 W a 6–7 A (breakout tipici 0,1 ohm 1–2 W: NON VERIFICATO il nostro). Per la guardia va bene (allarme a soglia bassa), ma non misura lo stallo.

## 4. Effetti sul freno (da segnalare, NON decido)
1. Coppia massima sale da 35 a ~41 (7,5 V) kg·cm: a **parita' di angolo**, dopo il contatto pastiglia l'idraulico (olio incompressibile) oppone la stessa reazione, ma il servo la vince di piu' e con piu' corrente: lo stallo a 6 V (a 60° corrente oltre il fondo scala) peggiora. Il guadagno di coppia non serve sotto 50°: prima del contatto e fino a 50° la coppia era gia' sufficiente (0,03–0,16 A).
2. Rischio: a 65° «inchiodata permanente» (memoria 22/05) — con piu' coppia il punto di stallo si sposta e la coppia che resta nel meccanismo dopo un errore e' maggiore.
3. **Velocita'** a vuoto 0,12 -> ~0,11 s/60°: poco (+8%). Le rampe in gradi/s sono del software (pulse-and-free, 50°/s sotto 25°, 16,7°/s sopra): restano invariate. Non cambiano.
4. Calore: a 7,5 V la potenza elettrica e' ~+25% a parita' di coppia; hold oltre il contatto = burnout piu' veloce (servo gia' bruciato in passato): resta la regola «impulso, poi PWM spento».
5. **Limite 50° invariato** (D105, `config/regole_dure.json`: freno_max_gradi_001). Nessuna delle due tensioni lo autorizza a salire.
6. Cosa cambia nella legge del freno: niente di scritto; cambia la **curva angolo→decelerazione** (piu' coppia → pastiglie premute di piu' a parita' di angolo, specie vicino al contatto), quindi le tarature «a quale angolo frena X m/s²» vanno **riprese**. Va ripetuta la prova sul freno vero (cancello E di D035) prima della strada: misura corrente/angolo (con INA219 su 7,5 V), rilascio pulito a 50° dopo 3 cicli, nessun surriscaldamento, prova a banco prima sulla bici ferma.

## 5. Risposta
- **SI** se il servo e' il SER0062 (etichetta da leggere), con **Pololu D42V55F7 (7,5 V)**, HV shifter a 5 V, prova a banco e prova sul freno vero. Niente F8 (fuori limite col +3%).
- **NO** se fosse PDI-6221MG (4,8–6 V).
- Non ho misurato nulla sul Pi/sulla bici: solo letture di fonti. Vantaggio reale non dimostrato: il limite e' 50° per il sistema idraulico, non per la coppia; alternativa software gia' in uso. **Serve davvero?** Il motivo per salire di tensione non e' scritto: se e' solo per «piu' forza», la mia lettura e' che non serve (a 50° la coppia basta); se e' per velocita'/ripetibilita', il guadagno e' ~8%.

## NON VERIFICATO
- Livello massimo del pin segnale del SER0062; coppia/corrente a 7,4–7,5 V; stallo vero (nessun dato pubblicato, solo «load current»).
- Etichetta del servo montato; modello e HV max dello shifter montato; quote/stock/tempi del D42V55F7 sul disegno Pololu.
- Corrente tipica reale di stallo a 6 V (INA219 saturo a 3,2 A).

## 6. Aggiunta dopo il critico-scettico (PASSA parziale)
**(a) Chi legge servo_ma.** `controllo.py:177` (contatto freno) e le guardie `ina219.ma_rilascio_max` 600 mA per 0,3 s e `ma_fermo_max` 1000 mA in `config/soglie_speed_limiter_v3.json`, tarate a 6 V (nota 24/11: a 0° servo aperto assorbe 25-30 mA; sopra 600 mA per 0,3 s = «freno non aperto» -> nuovo impulso lungo a 0). Non ho riletto controllo.py:177 (numero di riga dal critico). A 7,5 V il rilascio da 50° assorbe di piu': rischio di falso «freno non aperto» con impulso lungo verso 0°. Sopra 3,2 A l'INA219 satura: il contatto non viene visto. **Config non toccata** (percorsi vietati al mio ruolo).
**(b) Prova obbligatoria, in ordine:** 1) banco servo a 7,5 V, segnale 5 V, 0-50° x 3 cicli, con `servo_ma` registrato in rilascio da 50° e al contatto; 2) ritaratura delle soglie da chi ha il permesso (asmile-regole/attuazione); 3) freno vero (D035 cancello E) prima della strada. Senza 1-3 nessun passaggio a 7,5 V.
