# Encoder AS5048A sul motore sterzo #001, collegato al VESC dello sterzo — 15/12/2026

Scopo: il VESC legge l'angolo del rotore dall'AS5048A (SPI) e fa il FOC con l'encoder al posto degli hall.
Niente comandi al motore in questo documento: le prove col motore le fa Daniele, col suo "vai".
Pi, VESC e motore NON toccati per scriverlo.

## 0. Cosa è certo e cosa no (leggere prima)

| Punto | Stato | Fonte |
|---|---|---|
| VESC #001 = hardware "60" (HW60), firmware 5.02 | CERTO (letto via UART) | `fleet/001/vesc_backup/README.md`, `agents/rapporti/vesc_001_banco_motore_prova_20261111.md` |
| Piedini SPI del VESC per AS5047/AS5048: **H1 = CLK, H2 = MISO, H3 = CSn, MOSI non pilotato** | CERTO dal codice del firmware 5.02 | `encoder.c` r.60-66 + `hwconf/hw_60.h` r.225-230 (link in §7) |
| Formato dati AS5048A uguale a quello che il VESC si aspetta (16 bit, parità pari, 14 bit d'angolo) | CERTO | datasheet AS5048A + `encoder.c` r.598-625 |
| Marca/modello fisico del VESC (Flipsky FSESC 6.x o altro clone HW60) e ordine dei piedini del connettore sensori | **NON CERTO**: da leggere sulla serigrafia della scheda | — |
| Se sulle linee hall del VESC ci sono filtri RC (es. 2,2 kΩ + 10 nF) | **NON CERTO**: da guardare sulla scheda (vedi §5.3) | Flipsky lo dichiara sui suoi FT85BS/FT110BS |
| Quale piazzola della scheda encoder è quale | **NON CERTO dalla foto**: le 8 piazzole in basso non hanno scritte; va fatto col tester (§2.3) | foto WhatsApp 15/12 15:05 |
| Le 3 piazzole grandi in alto: "P" = PWM; le altre due quasi certamente + (VDD) e − (GND) | PROBABILE (stile scheda con connettore PWM a 3 fili) | serigrafia "P" e "−" sulla foto; da confermare col tester |

Il cablaggio che gira sui forum (H1=SCK, H2=MISO, H3=CS, MOSI a VCC) coincide con il codice del fw 5.02.
**Attenzione**: la guida Flipsky per FT85BS/FT110BS dice H1=CS e H3=SCK, cioè il contrario. Vale per un'altra
scheda e un altro firmware: per il nostro HW60 fw 5.02 vale il codice (§3).

## 1. Lista componenti (tutto prima di cominciare)

| # | Pezzo | Q.tà | Note | Ce l'hai? |
|---|---|---|---|---|
| 1 | Scheda encoder AS5048A (quella della foto) | 1 | verificare la scritta sul chip: deve essere **AS5048A** (SPI). La **AS5048B** è I²C e col VESC NON va | sì |
| 2 | Magnete **diametrale** NdFeB Ø6 × 2,5 mm (o Ø6 × 3), meglio N35SH/N35H (regge il caldo del motore) | 1 (+1 scorta) | diametrale = poli sui lati, non sulle facce. Datasheet: 6-8 mm di diametro, ≥ 2,5 mm di altezza | ? |
| 3 | Cavo **schermato** a coppie intrecciate, 4 coppie (es. un pezzo di cavo di rete S/FTP o SF/UTP cat5e/cat6), **il più corto possibile, max 30 cm** | 1 | 1 coppia per CLK+GND, 1 per MISO+GND, 1 per CSn+GND, 1 per 5V+GND; calza a GND solo lato VESC | ? |
| 4 | Connettore per la porta sensori del VESC: **JST-PH 6 poli passo 2,0 mm** (femmina con crimpi) **oppure** prolunga/adattatore già fatto | 1 | il passo va verificato sul VESC: il motore usa un JST-ZH 1,5 mm lato motore (nota repo), il lato VESC è di solito PH 2,0. **Misurare prima di comprare** | ? |
| 5 | Condensatore ceramico **10 µF** 0805 o a filo, ≥ 10 V | 1 | serve SOLO se sulla scheda manca il 10 µF su VDD3V (pin 12) nel modo 5 V, vedi §2.4 | ? |
| 6 | Condensatore ceramico **100 nF** | 1 | da mettere sulle piazzole 5V-GND della scheda encoder se C1 non è già il 100 nF su VDD5V | ? |
| 7 | Resistenza **10 kΩ** 1/4 W | 1 | facoltativa: MOSI a VDD tramite 10 kΩ invece del ponticello diretto (più tollerante agli errori) | ? |
| 8 | Guaina termorestringente piccola + filo sottile AWG26-28 per i ponticelli | — | | ? |
| 9 | Supporto stampato: portamagnete sulla coda dell'albero Ø8 + cappuccio porta-scheda avvitato alla flangia (M3 nei 2 fori Ø~3 della scheda) | 1 | schema di massima già in `encoder_as5047p_montaggio_20261207.png` (vale uguale per l'AS5048A) | da stampare |
| 10 | Viti M3 × 6-8 in **acciaio inox A2 o nylon/ottone** (non magnetiche vicino al chip) + 2 distanziali | 2 | | ? |
| 11 | Colla cianoacrilica o epossidica per il magnete nel portamagnete | — | | ? |
| 12 | Tester con continuità e lente d'ingrandimento | — | per §2.3 e §7 | sì |

Nessun pezzo per il Pi: l'encoder va SOLO al VESC.

## 2. La scheda encoder (foto 15/12)

### 2.1 Cosa si vede
- Chip TSSOP-14 al centro, con il **pallino del pin 1 in basso a sinistra** (foto com'è, piazzole grandi in alto).
  Quindi: fila in basso, da sinistra a destra = pin **1-7**; fila in alto, da destra a sinistra = pin **8-14**
  (cioè in alto, da sinistra: 14, 13, 12, 11, 10, 9, 8).
- In alto 3 piazzole grandi ovali: a sinistra la scritta **"P"**, al centro nessuna scritta, a destra un **"−"**.
  È il connettore a 3 fili per l'uscita PWM: P = PWM, poi alimentazione e massa. Il pin 14 (PWM) è proprio sotto la "P": coerente.
- C1 (a sinistra) e C2 (a destra): due condensatori SMD. Dal datasheet servono 100 nF su VDD5V e, nel modo 5 V,
  10 µF su VDD3V. Quale dei due è quale non si vede.
- In basso 8 piazzole a pettine senza scritte, con una lineetta sopra la prima a sinistra (segno del contatto 1).
- Nessun prodotto in vendita trovato con questa serigrafia e uno schema pubblicato: la mappa va fatta col tester.

### 2.2 Piedini del chip (datasheet ams AS5048A, "TSSOP14 Pin Descriptions for AS5048A", pag. 4)

| Pin chip | Nome | Cosa fa |
|---|---|---|
| 1 | CSn | chip select SPI, attivo basso (ingresso) |
| 2 | CLK | clock SPI (ingresso) |
| 3 | MISO | dati verso il VESC (uscita) |
| 4 | MOSI | dati dal VESC (ingresso) |
| 5 | TEST | va a GND |
| 6-10 | TEST | lasciare scollegati |
| 11 | VDD5V | alimentazione 3,0-5,5 V |
| 12 | VDD3V | uscita del regolatore interno 3,3 V: 10 µF a GND nel modo 5 V; collegato a VDD5V nel modo 3,3 V |
| 13 | GND | massa |
| 14 | PWM | uscita PWM (non serve al VESC) |

### 2.3 Mappa delle piazzole COL TESTER (da fare prima di saldare qualsiasi filo)
Tester su continuità/ohm, scheda NON alimentata, punta sottile, lente. Per ogni piazzola del pettine (contatto 1 = quello
con la lineetta, a sinistra) e per le 3 grandi, toccare la piazzola e poi i piedini del chip uno alla volta; segnare
quello che suona a 0 Ω. Riempire:

| Piazzola | Suona col pin chip n. | Quindi è | Probabile (da confermare) |
|---|---|---|---|
| grande "P" | | | 14 PWM |
| grande centrale | | | 11 VDD5V (+) |
| grande "−" | | | 13 GND |
| pettine 1 (lineetta) | | | ? |
| pettine 2 | | | ? |
| pettine 3 | | | ? |
| pettine 4 | | | ? |
| pettine 5 | | | ? |
| pettine 6 | | | ? |
| pettine 7 | | | ? |
| pettine 8 | | | ? |

Ci si aspetta di trovare nel pettine: CSn (1), CLK (2), MISO (3), MOSI (4), VDD5V (11), VDD3V (12), GND (13), PWM (14).
Controlli extra col tester:
- GND: il pin 5 deve suonare con il pin 13 (TEST a massa).
- Fra pin 11 e pin 12: se suonano a 0 Ω la scheda è già nel **modo 3,3 V** (ponticellata) → NON darle 5 V, vedi §2.4.
- Condensatori: il condensatore che ha un lato sul pin 12 è quello di VDD3V. Col tester in capacità (se ce l'ha),
  da scheda staccata: ~10 µF = ok per il modo 5 V; ~100 nF = manca il 10 µF.
- Fra VDD5V e GND non deve esserci corto (deve salire a valori alti mentre i condensatori si caricano).

### 2.4 Alimentazione: 5 V (scelta) o 3,3 V
Datasheet pag. 7 e pag. 10 (Fig. 11 "Connections for 5V and 3.3V Supply Voltages"):
- **Modo 5 V** (VDD5V 4,5-5,5 V): VDD3V (pin 12) **deve** avere 10 µF a GND, mai lasciato libero, mai caricato.
- **Modo 3,3 V** (3,0-3,6 V): VDD3V va cortocircuitato a VDD5V.
- Livelli logici: ingressi CSn/CLK/MOSI alti sopra **0,7 × VDDCORE**, e VDDCORE è il 3,3 V interno (3,0-3,6 V)
  **anche nel modo 5 V**; l'uscita MISO alta = VDDCORE − 0,5 V. Quindi con 5 V di alimentazione il chip parla a 3,3 V:
  va bene con le linee a 3,3 V del VESC (STM32F4) senza traslatori.

**Scelta: modo 5 V dal pin 5V della porta sensori del VESC** (è lo stesso pin che oggi alimenta gli hall del motore),
a patto che §2.3 confermi il 10 µF su VDD3V e che 11 e 12 NON siano ponticellati. Se la scheda è ponticellata per
3,3 V, NON usare i 5 V: o si toglie il ponticello e si mette il 10 µF, o si prende il 3,3 V dalla porta COMM del VESC
(da leggere sulla serigrafia).

MOSI: il VESC con questo firmware non lo pilota mai (§3). Il chip deve ricevere sempre "1" → **MOSI collegato a VDD5V**
(sulla scheda, ponticello corto o 10 kΩ). È ammesso: tensione massima su un ingresso = VDD + 0,3 V (datasheet pag. 6).
Con MOSI fisso a 1 il comando è 0xFFFF = "leggi registro 0x3FFF (angolo)" con parità corretta: il chip risponde
sempre con l'angolo, che è proprio quello che il VESC legge.

## 3. VESC dello sterzo: cosa dice il firmware ufficiale

VESC #001: **HW "60", firmware 5.02** (letti via UART; UUID #001 5B 00 34 00 10 51 34 30 36 38 38 37).
Codice ufficiale vedderb/bldc al tag `5.02`:

- `hwconf/hw_60.h` r.225-230: `HW_HALL_ENC_GPIO1/PIN1 = PC6` (H1), `GPIO2/PIN2 = PC7` (H2), `GPIO3/PIN3 = PC8` (H3).
  `AS5047_USE_HW_SPI_PINS` NON è definito in hw_60.h.
- `encoder.c` r.60-66 (ramo usato quando AS5047_USE_HW_SPI_PINS non c'è):
  `SPI_SW_MISO = HW_HALL_ENC 2` → **H2 = MISO**; `SPI_SW_SCK = HW_HALL_ENC 1` → **H1 = CLK**;
  `SPI_SW_CS = HW_HALL_ENC 3` → **H3 = CSn**.
- `encoder.c` r.317-321: MOSI viene messo a 1 SOLO se AS5047_USE_HW_SPI_PINS → sul nostro HW60 **MOSI non esiste**
  lato VESC: va legato a VDD sull'encoder.
- `encoder.c` r.763-799: SPI software, 16 bit, CLK a riposo basso, campiona MISO dopo il fronte di salita
  (= modo 1, come vuole l'AS5048A: "scrive MISO sul fronte di salita", datasheet pag. 10). 20.000 letture al secondo (r.31).
- `encoder.c` r.598-625: tiene solo le letture con parità pari su 16 bit e prende i 14 bit bassi = formato AS5048A
  (bit 15 parità, bit 14 flag errore, 13-0 angolo). Le letture scartate contano come errori.
- `datatypes.h` r.164-171: `SENSOR_PORT_MODE_AS5047_SPI` = la scelta da fare in VESC Tool.
- `terminal.c` r.833-843: comando terminale **`encoder`** → stampa "SPI encoder value, errors, error rate": controllo
  passivo, il motore non si muove.

Conseguenze:
1. L'encoder usa **gli stessi 3 piedini degli hall**: gli hall del motore vanno **scollegati** dal VESC (non si possono
   tenere insieme). Il firmware 5.02 non ha "encoder con riserva hall".
2. La **sonda di temperatura NTC del motore** sta nello stesso connettore (REGISTRO_20261111 r.109) e oggi protegge il
   motore (limiti 85/100 °C): il filo TEMP del motore **va tenuto** sul pin TEMP del VESC (vedi net-list).
3. Nota di tempo (rischio piccolo, da guardare nel `encoder` error rate): l'AS5048A chiede 350 ns fra CSn basso e il
   primo fronte di CLK (datasheet pag. 12, tL); il codice non mette pause apposta. Con l'AS5047P (stessi tempi) funziona
   da anni sui VESC; se l'error rate fosse alto, è una delle cose da guardare insieme al cavo e ai filtri.

## 4. Porta sensori del VESC: ordine fisico dei piedini
NON trovato un pinout ufficiale del VESC fisico di #001 (il modello esatto della scheda HW60 non è scritto nel repo).
**Fonte da usare: la serigrafia stampata sulla scheda VESC accanto al connettore sensori** (di solito 6 poli:
5V, H1, H2, H3, TEMP, GND, in un ordine che cambia fra produttori). Daniele: fare una foto della serigrafia del VESC di
#001 e del connettore, così si chiude questo punto. Controllo incrociato senza alimentazione: il cavo hall del motore
che oggi funziona va già sui piedini giusti (5V, GND, H1-H3, TEMP): segnare il colore del filo per ogni piedino.
Controllo con VESC acceso a motore fermo (lo fa Daniele): fra 5V e GND ~5 V; H1-H3 a riposo alti (pull-up).

## 5. Net-list per contatto (saldare una volta sola)

Cavo suggerito: S/FTP cat6 a 4 coppie, max 30 cm. Colori del cavo di rete (T568B):
coppia arancio = 5V (arancio) + GND (bianco-arancio); coppia verde = CLK (verde) + GND (bianco-verde);
coppia blu = MISO (blu) + GND (bianco-blu); coppia marrone = CSn (marrone) + GND (bianco-marrone).
I 4 bianchi sono tutti GND: lato encoder si uniscono sulla piazzola GND, lato VESC sul pin GND.
"Piazzola X" = la piazzola trovata col tester in §2.3 (finché non è compilata, NON saldare).

### 5.1 Lato scheda encoder

| Contatto | Cosa ci arriva (tutto) |
|---|---|
| Piazzola **VDD5V** (pin chip 11) — NODO 5V | ← arancio (5V dal VESC) · ← ponticello verso piazzola MOSI (o 10 kΩ) · (100 nF verso GND se C1 non lo è già) |
| Piazzola **GND** (pin chip 13) — NODO GND | ← bianco-arancio · ← bianco-verde · ← bianco-blu · ← bianco-marrone · (lato freddo del 10 µF se aggiunto · lato freddo del 100 nF se aggiunto). **Calza NON collegata qui** |
| Piazzola **CLK** (pin chip 2) | ← verde (da H1 del VESC) |
| Piazzola **MISO** (pin chip 3) | → blu (verso H2 del VESC) |
| Piazzola **CSn** (pin chip 1) | ← marrone (da H3 del VESC) |
| Piazzola **MOSI** (pin chip 4) | ← ponticello da VDD5V (o 10 kΩ verso VDD5V). Nessun filo verso il VESC |
| Piazzola **VDD3V** (pin chip 12) | solo il 10 µF verso GND (se non c'è già: verificato in §2.3). **Niente altro**, MAI a 5 V, MAI ponticellata a VDD5V nel modo 5 V |
| Piazzola **PWM** (pin chip 14) e grande "P" | libera, niente |
| Grandi centrale / "−" | libere (sono le stesse reti di VDD5V/GND: non duplicare i fili) |

### 5.2 Lato VESC (connettore sensori, 6 poli) — ordine fisico dalla serigrafia del VESC (§4)

| Pin VESC (nome in serigrafia) | Cosa ci arriva (tutto) |
|---|---|
| **5V** | → arancio (verso VDD5V encoder). Il filo 5V degli hall del motore: **staccato** e isolato |
| **GND** — NODO GND | ← bianco-arancio · bianco-verde · bianco-blu · bianco-marrone · **calza del cavo** · **GND del motore** (serve all'NTC) |
| **H1** (PC6, SCK) | → verde (verso CLK encoder). Filo hall H1 del motore: staccato e isolato |
| **H2** (PC7, MISO) | ← blu (da MISO encoder). Filo hall H2 del motore: staccato e isolato |
| **H3** (PC8, CS) | → marrone (verso CSn encoder). Filo hall H3 del motore: staccato e isolato |
| **TEMP** | ← filo TEMP (NTC 10k) del motore, **tenuto** come oggi |

Lato motore: del cavo 6 fili del motore restano attivi solo TEMP e GND; 5V, H1, H2, H3 del motore si isolano
singolarmente (termorestringente), non si tagliano: così si torna agli hall in 5 minuti.
Consiglio pratico: fare un **cavo adattatore** nuovo (connettore VESC → encoder + coda con TEMP/GND verso il
connettore del motore) e lasciare intatto il cavo hall originale come riserva.

### 5.3 Filtri sulle linee hall del VESC (DA GUARDARE prima)
Alcuni VESC clone (Flipsky lo scrive per FT85BS/FT110BS; un utente lo riporta per FSESC 6.9) hanno su H1-H3 una
resistenza in serie ~2,2 kΩ e un condensatore ~10 nF verso massa. Con un filtro così (costante di tempo ~22 µs) un SPI
con bit da pochi decimi di µs **non può funzionare** (error rate ~100%). Flipsky indica: togliere i 10 nF e mettere
0 Ω al posto delle 2,2 kΩ. Prima di modificare la scheda: foto del lato componenti vicino al connettore sensori e
decisione di Daniele. Si può anche provare prima senza modifiche: il comando `encoder` (§8 punto 1) dice subito se passa.

## 6. Montaggio meccanico e cavo

- **Magnete**: diametrale, Ø6 × 2,5-3 mm, incollato in un portamagnete sulla coda dell'albero Ø8 del 6354, **centrato
  sull'asse dell'albero**. Datasheet: campo sul chip 30-70 mT; magnete tipico 6-8 mm di diametro, ≥ 2,5 mm di altezza.
- **Distanza magnete-chip ("z")**: tipica **0,5-2,5 mm** dalla superficie del chip (datasheet pag. 31, con magnete
  6 × 3 mm). Obiettivo **1-1,5 mm**: margine per il gioco assiale dell'albero.
- **Centratura**: asse del magnete entro **0,25 mm** dal centro del chip (datasheet pag. 31, "displacement radius Rd").
  Il centro del chip = centro del contenitore TSSOP. Il cappuccio stampato deve centrare la scheda sull'albero coi
  2 fori della scheda (fori stampati e poi alesati, niente gioco).
- **Faccia parallela**: chip parallelo alla faccia del magnete; la scheda non deve oscillare (2 viti + distanziali).
- **Niente ferro vicino**: viti inox A2/ottone/nylon; il campo dello statore e la calotta che gira disturbano: tenere il
  magnete il più possibile fuori dalla campana. Se la campana del 6354 ruota attorno all'albero (outrunner), il
  portamagnete va sulla coda dell'albero dal lato opposto ai fili, dove l'albero esce dalla flangia fissa
  (come nello schema `encoder_as5047p_montaggio_20261207.png`): verificare che sporga abbastanza.
- **Cavo**: SPI a bassa velocità ma motore fino a 60-80 A di fase a pochi cm: cavo schermato a coppie (ogni segnale
  col suo GND), **≤ 30 cm**, lontano dai 3 fili di fase (incrociarli a 90°, non correre paralleli), calza a GND **solo**
  lato VESC. Esperienza riportata (hackaday AS5048A+VESC): coi fili semplici rumore, risolto con cavo di rete schermato
  a coppie, una coppia per segnale, calza a massa.
- **Pull-up**: non servono. Il VESC mette i pull-up interni sui pin hall quando non usa l'encoder e in modo encoder
  pilota CLK/CS in push-pull; MISO dell'AS5048A è push-pull. Unica "resistenza" utile: MOSI a VDD (ponticello o 10 kΩ).

## 7. Verifiche col tester PRIMA di dare corrente (batteria staccata)

1. Chip = **AS5048A** (lente sulla scritta). Se è "B" fermarsi.
2. Tabella §2.3 compilata e ricontrollata due volte.
3. Fra VDD5V e GND dell'encoder: **niente corto**.
4. VDD3V ha il 10 µF verso GND e **non** suona con VDD5V.
5. MOSI suona con VDD5V (o 10 kΩ letti fra MOSI e VDD5V).
6. Cavo finito, punta per punto: arancio VESC-5V ↔ VDD5V; verde H1 ↔ CLK; blu H2 ↔ MISO; marrone H3 ↔ CSn;
   bianchi + calza ↔ GND. **Nessun** filo suona con un altro (prova incrociata tutti contro tutti).
7. Lato VESC: 5V, H1, H2, H3 del motore isolati; TEMP del motore ↔ TEMP VESC; GND motore ↔ GND VESC.
8. Calza: suona con GND lato VESC, **non** tocca la scheda encoder né la carcassa del motore.
9. Distanza magnete-chip misurata con lo spessimetro (1-1,5 mm); girando a mano il magnete non tocca.

## 8. VESC Tool e rilevazione (solo testo: le esegue Daniele col suo "vai")

Prima di tutto: backup mcconf (come sempre, `fleet/001/vesc_backup/`) e annotare la tabella hall attuale
[23,93,59,158,192,124] per poter tornare indietro.

1. **Lettura passiva, motore fermo** (VESC acceso, encoder collegato): in VESC Tool → Motor Settings → General/FOC →
   "Sensor Port Mode" = **AS5047 Encoder (SPI)** (in VESC Tool è la voce `m_sensor_port_mode` = AS5047_SPI);
   scrivere la config (vai di Daniele). Poi nel terminale VESC il comando **`encoder`**: deve dare "SPI encoder value"
   che cambia girando **a mano** l'albero, ed **error rate ~0 %**. Error rate ~100 % = cablaggio sbagliato, filtri sulle
   linee (§5.3) o chip/alimentazione; valori fissi = magnete assente/lontano.
2. **Albero libero**: la rilevazione fa girare il motore circa **1 giro meccanico avanti e uno indietro** più alcuni passi
   (codice `mcpwm_foc_encoder_detect`, fw 5.02: ratio × giri elettrici). Con la trasmissione attuale 1:11,25 un giro
   motore = ~32° di manubrio. Daniele ha chiesto albero libero: **staccare la cinghia** (o la puleggia) prima.
3. **Rilevazione**: VESC Tool → FOC → Encoder → "Measure Encoder" (comando terminale `foc_encoder_detect <A>`)
   con corrente bassa (es. 10 A a albero libero; la regola dei 20 A vale per vincere la riduzione, qui non c'è).
   Risultato atteso: **ratio = 7** (6354 = 14 poli = 7 coppie), "inverted" vero o falso (è solo il verso), offset in gradi.
   Se il ratio esce diverso da 7: magnete che slitta, encoder rumoroso o albero frenato → non usarlo.
4. Applicare: **Sensor Mode = Encoder** (`foc_sensor_mode`), offset/ratio/inverted rilevati; `foc_sl_erpm` (sopra
   questa velocità il VESC passa all'osservatore senza sensori) lasciarlo com'è all'inizio.
5. Scrivere la config (vai di Daniele) e rileggere con `encoder` che l'error rate resti ~0 anche con motore che gira.
6. Rimontare la cinghia. Gli script del Pi (velocità, SET_RPM, limiti) NON cambiano per l'encoder; restano i tetti di
   Daniele (60/35/80 A, 80 A per massimo 5 s). La prima prova sterzo: solo con Daniele alla bici.

## 9. Fonti

Primarie:
- Datasheet ams AS5048A/AS5048B v1-11 (2018): pin pag. 4, operating conditions e livelli logici pag. 7, alimentazione
  5 V/3,3 V Fig. 11 pag. 10, SPI pag. 10-12, magnete e distanza pag. 30-31.
  https://cdn.sparkfun.com/assets/e/d/e/1/d/AS5048_DS000298_4-00.pdf ·
  versione Infineon: https://www.infineon.com/row/public/documents/24/49/infineon-as5048a-as5048b-datasheet-en.pdf
- vedderb/bldc tag 5.02:
  https://github.com/vedderb/bldc/blob/5.02/hwconf/hw_60.h (r.225-230) ·
  https://github.com/vedderb/bldc/blob/5.02/encoder.c (r.31, 39-66, 310-345, 598-625, 763-812) ·
  https://github.com/vedderb/bldc/blob/5.02/datatypes.h (r.164-171) ·
  https://github.com/vedderb/bldc/blob/5.02/terminal.c (r.305, 833-843) ·
  https://github.com/vedderb/bldc/blob/5.02/mcpwm_foc.c (`mcpwm_foc_encoder_detect`, r.2441-2457)
- Repo: `fleet/001/vesc_backup/README.md` (HW60, fw 5.02, tabella hall), `agents/prove/sterzo_001/REGISTRO_20261111.md`
  r.109 (NTC nel connettore hall), `agents/prove/sterzo_001/encoder_1a5_20261209/PROTOCOLLO.md` (trasmissione 1:11,25),
  `agents/rapporti/encoder_as5047p_scelta_20261207.md`.

Secondarie (solo per confronto, non usate per i pin):
- Forum VESC "Encoder connection": https://vesc-project.com/node/950 (H1-SCK, H2-MISO, H3-CS, MOSI a VCC; cavi corti)
- Hackaday "AS5048A Rotary Position Sensor + VESC": https://hackaday.io/project/72497/log/137669-2018-04-02 (stesso
  cablaggio; rumore risolto con cavo schermato a coppie)
- Flipsky FT85BS/FT110BS AS5047P: https://flipsky.net/blogs/vesc-tool/ft85bs-ft110bs-as5047p-encoder-wiring (filtri
  10 nF/2,2 kΩ da togliere; il loro H1/H3 è invertito rispetto al nostro firmware)
- SimpleFOC "iPower Motor and SPI Wiring": https://community.simplefoc.com/t/ipower-motor-and-spi-wiring/323 (schede
  AS5048A senza documentazione: mappa fatta col tester piedino per piedino, come in §2.3)

## 10. Aperti (da chiudere con Daniele)
1. Foto della serigrafia del VESC di #001 vicino al connettore sensori + lato componenti (ordine pin, filtri).
2. Tabella §2.3 compilata col tester (o foto ravvicinata del retro della scheda encoder, se ha scritte).
3. Lista componenti §1: cosa c'è già e cosa ordinare (magnete diametrale, cavo schermato, connettore PH 6 poli).

## Aggiornamento 15/12 17:06 — piazzole della scheda dallo schema del venditore (Amazon, foto di Daniele)
Schema "Interface definition diagram of AS5048a" del prodotto acquistato (fonte: pagina Amazon.it, foto di Daniele PHOTO-2026-12-15-17-06-02).
Coerente con la foto della scheda di Daniele ruotata di 180° (C1/C2 scambiati, "P" a sinistra, "-" a destra).

Con la scheda come nella foto di Daniele (3 piazzole grandi IN ALTO, fila di 8 IN BASSO, chip al centro):
- Piazzole grandi, da sinistra a destra: **P = PWM**, **centrale = VDD5V**, **"−" = GND**.
- Fila di 8 in basso, da sinistra a destra: **GND, GND, VDD5V, MISO, MOSI, CLK, nCS, GND**.

Net-list finale (VESC hw 60, fw 5.02, porta sensori):
| VESC | piazzola scheda (fila di 8) | piedino chip | filo |
|---|---|---|---|
| 5V | VDD5V (3a da sinistra) | 11 | arancio |
| GND | GND (1a da sinistra) | 13 | bianchi |
| H1 | CLK (6a) | 2 | verde |
| H2 | MISO (4a) | 3 | blu |
| H3 | nCS (7a) | 1 | marrone |
| — | MOSI (5a) → ponticello alla VDD5V (3a) | 4 | corto sulla scheda |
MOSI a VDD: il VESC manda tutti "1" = comando 0xFFFF = lettura dell'angolo (0x3FFF) con parità pari, quindi valida.
Le piazzole grandi (PWM) restano libere.
Verifica col tester comunque (2 minuti, prima di saldare): nCS->pin 1, CLK->2, MISO->3, MOSI->4, VDD5V->11, GND->13 del chip (pin 1 = pallino).
