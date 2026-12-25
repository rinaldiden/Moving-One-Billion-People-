# Attuatore freno #001 con feedback: alternative al SER0062 (24/12/2026)

Ricerca solo web + file locali. Nessun acquisto, nessuna email. Prezzi da pagine in cache: da riverificare prima di ordinare.

## 1. Cosa abbiamo oggi e cosa ci serve
- SER0062: 35 kg·cm a 6 V (3,4 N·m), 45 kg·cm a 8,4 V. 0,12 s per 60° a vuoto. 40x20x40,5 mm. IP67 (secondo il rivenditore). PWM 500-2500 us. 5 A bloccato. Peso non dichiarato. Fonte: [DFRobot SER0062](https://www.dfrobot.com/product-2572.html). Nessun ritorno di stato.
- Misura nostra (memoria feedback_brake_angle_hydraulic): a 60° stallo >= 3,2 A, a 50° 0,03-0,16 A. Se la coppia è circa proporzionale alla corrente, a 60° servono ~2,2 N·m (stima, NON VERIFICATO). A 50° molto meno. La coppia vera alla camma non è mai stata misurata.
- Velocità richiesta: 0->50° in <= 0,3 s = 167°/s = 28 giri/min. Il SER0062 fa ~83 giri/min a vuoto: ampio margine.
- Regola di calcolo usata sotto: coppia a 28 giri/min ~ coppia di stallo x (1 - 28/giri a vuoto). È una stima lineare, NON VERIFICATA (i dati Robotis danno solo stallo e giri a vuoto).
- Requisito minimo: >= 2,2 N·m a 28 giri/min per stare larghi (meno se la misura 1 sotto lo conferma).

## 2. Classifica per noi (feedback sicurezza, poi ingombro/forza, IP, costo)

### 1) Dynamixel XM430-W350-R (RS485) — consigliato come candidato principale
- Coppia: 4,1 N·m stallo a 12 V, 4,8 a 14,8 V. A 28 giri/min ~1,6 N·m a 12 V (46 giri/min a vuoto), ~2,4 N·m a 14,8 V (57). Fonti: [Robotis XM430-W350](https://emanual.robotis.com/docs/en/dxl/x/xm430-w350), stallo e misure nel risultato di ricerca [Robot-Italy](https://robot-italy.com/en/products/dynamixel-xm430-w350-r).
- Misure: 28,5x46,5x34 mm, 82 g. Alimentazione 10-14,8 V (serve un convertitore nuovo: oggi abbiamo 6 V).
- Protezione acqua: NON dichiarata nella scheda (solo la serie XW è IP68). Va in scatola/guarnizioni nostre.
- Protocollo: RS485 multidrop, Protocol 2.0, 9600 bps - 4,5 Mbps. Letture: posizione (4096 passi), corrente (2,69 mA/unità), PWM, tensione (0,1 V), temperatura (1 °C).
- Errori segnalati: sovraccarico, "electrical shock"/alimentazione insufficiente, errore encoder motore, surriscaldamento, tensione ingresso.
- Heartbeat: registro Bus Watchdog (98), unità 20 ms; se il Pi tace oltre il tempo scelto, il motore si ferma. Utile come "dead-man" dal lato servo. Effetto preciso (molla o stop?) NON VERIFICATO.
- Frequenza stato: a 1 Mbps un pacchetto di lettura è sotto 1 ms, quindi 200-1000 Hz sono plausibili (stima, da misurare con U2D2).
- Senza corrente: rapporto 353,5:1, gioco 0,25°. Se si lascia andare il camma-pompante: NON VERIFICATO se si ritira da solo. Da provare (rischio: freno resta tirato).
- Modo "posizione con limite di corrente": può limitare la coppia sul software (utile contro lo stallo a 65°). Registro esatto del limite sul W350 NON VERIFICATO.
- Prezzo: 325,56 € IVA inclusa su [Generation Robots](https://www.generationrobots.com/en/402477-xm430-w350-r-dynamixel-servomotor.html); 330 € su [Robot-Italy](https://robot-italy.com/en/products/dynamixel-xm430-w350-r) (negozio italiano). Convertitore U2D2: ~56 € su [Funduino](https://funduinoshop.com/en/robotics/robotis/steuereinheit/robotis-dynamixel-u2d2).
- Integrazione Pi 5: USB (U2D2) o UART con adattatore RS485; libreria Python Dynamixel SDK (disponibilità su Pi 5 NON VERIFICATA da me). Sforzo: medio, serve nuovo supporto meccanico e nuovo attacco camma (ingombro diverso dal SER0062).

### 2) Feetech STS3250 (bus seriale TTL half-duplex) — più vicino al SER0062, il più economico
- Coppia: 50 kg·cm di picco a 12 V (~4,9 N·m), 16 kg·cm nominale (1,57 N·m). 0,133 s/60° a 12 V (~75 giri/min). A 28 giri/min ~3,1 N·m (stima). Fonti: [OpenElab](https://openelab.io/products/feetech-sts3250-c001-ttl-servo), [Evelta](https://evelta.com/sts3250-12v-50kg-cm-1-345-dual-axis-ttl-serial-servo-motor-magnetic-encoder/).
- Misure: 45,2x24,7x35 mm, 74,5 g (una sola fonte: [rcdrone](https://rcdrone.top/products/feetech-sts3250-servo-motor)). Rapporto 1/345. Encoder magnetico 12 bit. 6-12 V (il C002) ; il C001 12 V.
- Acqua: NON impermeabile (un negozio lo dice, un altro non dichiara IP). Va chiuso in scatola.
- Feedback: posizione, velocità, tensione, corrente, carico, temperatura; protezioni sovraccarico/sovracorrente/temperatura. Quali bit di errore e che frequenza: NON VERIFICATO (cercare la tabella memoria Feetech).
- Prezzo: 75,85 € su [OpenElab](https://openelab.io/collections/feetech-motor) (spedizione 72 h, dipende dal modello).
- Pi: UART TTL (serve adattatore tipo [Waveshare Bus Servo Adapter A](https://waveshare.com/wiki/Bus_Servo_Adapter_(A))); libreria scservo_sdk (Python). Sforzo: medio-basso.
- Rischio: qualità/ecosistema meno solido di Robotis; manca un watchdog documentato (NON VERIFICATO).

### 3) Dynamixel XW430-T200-R (IP68) — la versione stagna di Robotis, ma debole
- 2,3 N·m stallo a 12 V (2,7 a 14,8), 53-66 giri/min a vuoto. A 28 giri/min ~1,1 N·m (12 V) o ~1,5 (14,8 V): sotto il nostro minimo prudente. 28,5x46,5x34 mm, 96 g, IP68 1 m/24 h. Fonte: [Robotis XW430-T200](https://emanual.robotis.com/docs/en/dxl/x/xw430-t200/). La pagina ha anche una tabella con 6,4-8,3 N·m: dato contraddittorio, tenere il valore della scheda.
- Stessi registri e stessi errori del punto 1 (vedi anche la scheda [XW430-T333](https://emanual.robotis.com/docs/en/dxl/x/xw430-t333/), IP68, temperatura 80 °C). T333 è troppo lento (31 giri/min a 12 V).
- Prezzo: il T333 costa ~945 € IVA inclusa ([Generation Robots](https://www.generationrobots.com/en/403893-servomoteur-dynamixel-xw430-t333-r.html)); T200 NON VERIFICATO (ordine di grandezza simile).
- Da considerare solo se la misura 1 dice che basta ~1 N·m e se non si vuole fare scatola. Costo alto.

### 4) RobStride 02 IP67 (CAN) — stagno e con CAN, ma sovradimensionato
- 6 N·m nominale (una fonte dice 7), 17 N·m di picco, rapporto 7,75:1, 410 giri/min a vuoto, 60x60x27 mm, 490 g, IP67, 24-60 V, due encoder, 1 Mbps. Fonte: [OpenElab scheda](https://openelab.io/products/robstride02-ip67-robot-joint-actuator).
- Prezzo: non trovato; pagina in pre-vendita (riarrivo indicato luglio 2026). Errori/temperatura trasmessi: NON VERIFICATO.
- Alimentazione 24-60 V (non 6 V); pesa 6-7 volte il SER0062; trasmissione QDD ritraibile a mano: senza corrente il freno si molla (da un lato più sicuro, dall'altro serve corrente per tenere). Pi 5 serve HAT CAN.

### 5) moteus c1 + motoriduttore nostro con encoder (CAN-FD)
- Controller 69 $ (kit 149 $), 20 A di picco, -40/85 °C, CAN-FD 5 Mbps, telemetria e codici di guasto nel tool tview. Fonti: [reach.dog](https://reach.dog/shop/mjbots-robotic-systems/products/moteus-c1), [docs](https://mjbots.github.io/moteus). Motore, riduttore, tenuta all'acqua sono tutti da scegliere e costruire: sforzo alto. Servirebbe un HAT CAN-FD sul Pi 5 (NON VERIFICATO quale). Alternativa familiare: un secondo VESC piccolo con CAN, ma non ho trovato un gruppo pronto.

### 6) Scartate
- Hiwonder LX-824: 17 kg·cm a 11,1 V (circa 1,7 N·m), nessun IP trovato, torque troppo basso. [OpenElab](https://openelab.io/products/lx-824hv-bus-servo).
- Actuonix P16 con potenziometro: IP54, 300 N lenti (4,8 mm/s) oppure 80 N a 9 mm/s; solo segnale analogico, nessun errore di stato, e la camma andrebbe rifatta. [RobotShop](https://www.robotshop.com/products/p16-linear-actuator-100mm-2561-12v-potentiometer-feedback).
- Freni by-wire per bici già pronti: non trovati (solo brevetti Shimano e un articolo accademico su freno a cuneo). [BikeRadar](https://www.bikeradar.com/news/shimano-electronic-braking-patent/).
- Herkulex: NON VERIFICATO (non ho scheda con coppia sufficiente).

## 3. Opzione minima: tenere il SER0062 e aggiungere feedback esterno (piano B)
- Encoder assoluto sull'albero della camma (lo stesso tipo AMT22 SPI già usato sullo sterzo) + INA219 che già c'è. Dà posizione vera e corrente, non dice se l'elettronica del servo è viva a riposo (oggi con pulse-and-free è in alta impedenza). Costo: poche decine di euro, nessuna prova nuova di forza. NON dimostra "pronto a ricevere comandi" senza muoverlo.
- Nota: CLAUDE.md di asmile descrive l'INA219 su "PDI-6221MG": nome vecchio, il servo è il SER0062.

## 4. Raccomandazione
1. Prima scelta di sicurezza: Dynamixel XM430-W350-R (diagnosi completa, watchdog, 4,1 N·m, 325 € in Italia). Costo: nuova alimentazione 12 V, nuovo supporto, scatola stagna.
2. In parallelo, per provare subito in banco a poco: Feetech STS3250 (76 €), per capire se i dati di stato bastano. Se i bit di errore sono ricchi quanto Robotis, è la soluzione più piccola.
3. XW430-T200 solo se le misure mostrano che basta ~1 N·m e si vuole evitare la scatola.
4. Piano B (encoder esterno) subito, in ogni caso: costa poco e dà una verità indipendente anche con il servo nuovo.
- Da NON dimenticare: nessuna di queste è stata provata sulla nostra camma. Prima di spendere: banco.

## 5. Tre misure da fare sulla bici prima di scegliere
1. Coppia vera alla camma: corrente del SER0062 (INA219 a 6 V) a 20°, 35° (morso), 50°, con frenata finta forte (bici ferma, ruota che frena, nessuna ruota libera). Coppia ~ corrente x costante (da 5 A = 35 kg·cm). Dice se bastano 1,6 o 3,5 N·m.
2. Tempo reale 0->50° sotto carico: velocità del SER0062 con il carico idraulico (non a vuoto). Serve per sapere quanti giri/min veri servono.
3. Ritorno senza corrente: a 35° e a 50° togliere il segnale (come oggi pulse-and-free) e vedere se la camma torna indietro da sola (molla del pompante). Dice se un servo non ritraibile (Dynamixel/Feetech, rapporto ~350:1) lascia il freno tirato a corrente tolta. Misurare anche il momento di rilascio della frenata dopo lo stop.
