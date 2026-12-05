# Come si pilota il VESC in VELOCITA' via UART — sterzo #001 (03/12/2026)

Autore: asmile-ricercatore. Solo lettura del codice e ricerca: niente Pi, niente VESC, niente comandi.
Firmware letto: **vedderb/bldc, tag 5.02** (il VESC Tool lo mostra come 5.2). Link con riga:
`https://github.com/vedderb/bldc/blob/5.02/<file>#L<riga>`. Nel tag 5.02 i file sono in radice (non in `motor/` o `comm/`, come nelle versioni 6.x).
Copia locale dei sorgenti letti: scratchpad della sessione (non nel repo).

## 0. Risposta corta

1. **Il comando che usiamo e' giusto**: pacchetto, CRC, struct, unita' (ERPM, scala x1) sono corretti. Provato: il nostro `pkt()` genera
   `02 01 04 40 84 03` per GET_VALUES (valore noto) e `02 05 08 00 00 00 7A DD F0 03` per SET_RPM 122. CRC identico a `crc16()` del firmware (XMODEM, init 0).
2. **Il VESC fa davvero quello che vuole Daniele**: tu mandi ERPM, lui regola la corrente con un PID a 1 kHz e il tetto e' `l_current_max`
   (l'uscita del PID e' una FRAZIONE di `l_current_max`, vedi sotto). Non c'e' nessun errore di protocollo da correggere.
3. **Il problema non e' il comando, e' il sensore**: a 20 gradi/s il motore fa ~122 ERPM = 12 transizioni hall al secondo (una ogni ~82 ms,
   cioe' ogni 1,6 gradi di manubrio). La velocita' che il PID vede viene da un PLL alimentato da quei gradini. Il firmware 5.02 con soli hall e' fatto per girare, non per regolare bene a ~120 ERPM.
4. **Fatti nostri che lo confermano** (REGISTRO_20261111, riga 15:37): l'oscillazione a 3 Hz = 2 per giro elettrico c'era ANCHE col campo commutato dall'encoder del piantone, senza hall e senza PID del VESC. Quindi una parte e' meccanica (ingranamento / ripple), non degli hall. Gli hall in piu' sono "significantly misaligned" (settori 54/60/67/50/61/69, deviazione 19 gradi, 11/11 18:25).
5. **Onestamente: con soli hall a 120 ERPM non si ottiene velocita' regolare**. Nessuna fonte primaria dice il contrario e nessuna dice un valore magico. Le uniche strade serie: **riduzione 1:20** (4 volte i giri: ~490 ERPM a 20 gradi/s, coppia x4) e/o **encoder sul motore** (AS5047P, supportato dal firmware 5.02). Vedi §4.

## 1. Come si comanda la velocita' via UART (fonti primarie)

| Cosa | Dal codice | Fonte |
|---|---|---|
| Framing | `0x02, len(1 byte), payload, CRC16 big-endian, 0x03`. Payload fino a 255 byte con il byte di lunghezza singolo. | packet.c L257-L288 (`packet_process_byte`), L89 |
| CRC | CRC16 con tabella 0x1021, valore iniziale 0 (XMODEM). | crc.c L54-L61 |
| SET_RPM | ID = **8**, poi int32 big-endian. Valore = **ERPM** (giri elettrici/min), **scala x1**, con segno. `mc_interface_set_pid_speed((float)buffer_get_int32())` | datatypes.h L817 (enum), commands.c L414-L418 |
| Unita' | Il PID confronta con `mcpwm_foc_get_rpm()` = `speed_rad_s / (2*pi/60)` con `speed_rad_s` elettrico dal PLL. Quindi ERPM, non RPM meccanici. | mcpwm_foc.c L1127-L1130, L2696-L2697 |
| Segno | `DIR_MULT * rpm` (DIR_MULT viene da `m_invert_direction`). Il verso fisico va misurato; per #001 positivo = encoder scende (misurato 09/11). | mc_interface.c L626-L648 |
| Timeout | Ogni SET_RPM chiama `timeout_reset()`. Se passa piu' di `timeout_msec` (app_conf, da noi 1000 ms) il thread Timeout fa `set_brake_current(timeout_brake_current)` (di fabbrica 0 A = motore libero). **Ripetere SET_RPM ogni 10-50 ms E' gia' il keep-alive**; COMM_ALIVE (ID 0x... `COMM_ALIVE`) serve solo se non si manda nessun setpoint. | commands.c L414-L418, L570-L573; timeout.c L80-L90, L169-L176 |
| Interrogare tra un comando e l'altro | **Non disturba il controllo**: GET_VALUES / GET_VALUES_SELECTIVE leggono soltanto, non toccano il setpoint e non resettano il timeout. Il PID gira per conto suo nel thread a 1 ms (`dt = 0.001`), indipendente dall'UART. Disturba solo il Pi: a 115200 baud una GET_VALUES intera e' ~73 byte = ~6,3 ms, la SELECTIVE molto meno. | mcpwm_foc.c L2955-L2975 (thread PID), commands.c L307-L371 |
| Maschera SELECTIVE utile | bit 5 = iq medio, bit 7 = ERPM, bit 6 = duty, bit 0/1 = temp FET/motore, bit 15 = fault. (`read_reset_avg_*`: la corrente e' la media dall'ultima lettura.) | commands.c L320-L372 |

### Cosa fa il PID di velocita' (mcpwm_foc.c L3722-L3778, `run_pid_control_speed`)

```
(se s_pid_ramp_erpms_s > 0)  set_rpm  si avvicina a command_rpm di ramp*dt          <- rampa interna, in ERPM/s
error = set_rpm - rpm_misurato(PLL)
se |set_rpm| < s_pid_min_erpm:  i_term = 0 ; return                                  <- vedi sotto
p = error * kp / 20 ;  i += error * ki * dt / 20 ;  d = ... (kd)
i_term troncato a +-1 ; output = p + i + d troncato a +-1
(se s_pid_allow_braking = false: niente uscita frenante sopra +-20 ERPM)
iq_set = output * lo_current_max                                                      <- FRAZIONE del tetto
```

Conseguenze concrete:

- **Il guadagno dipende dal tetto `l_current_max`.** Ampere per ERPM di errore = `kp/20 * l_current_max`. Con kp 0,02: a 30 A = 0,03 A/ERPM, a 60 A = 0,06, a **80 A = 0,08 A/ERPM** (2,7 volte piu' duro che a 30 A, con gli stessi kp e ki). Stessa cosa per ki. Chi alza il tetto senza abbassare kp/ki cambia il comportamento del PID.
- **Il tetto 80 A e' rispettato**: `iq_set` non supera mai `lo_current_max`; l'integrale a +-1 equivale a windup fino a 80 A (e' quello che e' successo il 11/11: windup a 63 A con tetto 70 A).
- **"Fermo = taglio a 80 A" non c'e' nel VESC.** Il VESC non stacca da solo se il motore e' fermo: continua a spingere fino al tetto finche' arrivano SET_RPM. Lo stacco lo fa solo il timeout (assenza di comandi) o un fault (ABS_OVER_CURRENT, temperatura). Quindi **lo stacco a 80 A letto dal VESC deve farlo il Pi**: smette di mandare SET_RPM e manda `SET_CURRENT 0` (o aspetta il timeout).
- **Sotto `s_pid_min_erpm` NON e' corrente zero**: se `|set_rpm| < min` il firmware passa al controllo in duty con duty 0, cioe' **freno a fasi in corto** (iq = -l_current_max con modulazione limitata a 0). Il manubrio si fa "duro". Fonte: mcpwm_foc.c L2368-L2373 (decisione) + L2378-L2420 (ramo duty); invariato anche in 6.06 (mcpwm_foc/foc_math, L3328-L3332 del file 6.06). **Questo spiega i "timeout vicino al target" dell'11/11** (REGISTRO riga 57): lo script scendeva a 9-10 ERPM sotto il minimo 10 e il VESC frenava invece di spingere. Il nostro script chiede minimo 0,8 gradi/s = 4,9 ERPM: con `s_pid_min_erpm = 10` sono sotto il minimo (freno!). Con min 3 va bene.
- **Rampa interna** `s_pid_ramp_erpms_s` (ERPM/s): se > 0 il VESC porta il setpoint verso il comando di `ramp*dt` a ogni ms (L3734-L3736); quando si entra in modo velocita' il setpoint parte dalla velocita' misurata (L809-L814). Con 400 ERPM/s: 0 -> 122 ERPM in 0,30 s. Se si vuole una rampa di 0,6 s: 122/0,6 = **~200 ERPM/s**. **Una sola rampa**: o quella del Pi o quella del VESC. Per volere di Daniele ("il Pi comanda la velocita', il VESC la rampa") meglio la rampa nel VESC e il Pi manda il valore finale (gradino) + stop a rampa.
- Aggiunta: nel 5.02 il PID gira nel thread a 1 kHz, non nell'anello a 20-30 kHz. Il firmware 6.x lo ha spostato (`foc_run_pid_control_speed`) ma e' un'altra versione.

## 2. Perche' a ~120 ERPM con soli hall fischia / non gira / va a scatti

Fonti: mcpwm_foc.c L2458-L2465, L2638-L2640 (modo HALL), L3229-L3238 (PLL), L3918-L3990 (`correct_hall`).

Come funziona in modo HALL a bassa velocita':
1. L'angolo del rotore NON viene dall'osservatore ma da `correct_hall`: la tabella hall da' un angolo a gradini di 60 gradi elettrici.
2. **Sotto `foc_hall_interp_erpm`** (nostro: 20; di fabbrica 500, mcconf_default.h L329-L331) l'angolo e' quello del settore (nessuna interpolazione): errore fino a +-30 gradi elettrici. **Sopra** si interpola con la velocita' dell'ultimo intervallo fra due transizioni (`rad_per_sec = (pi/3)/dt_ultimo`); se l'interpolazione si allontana piu' di 30 gradi dal settore, viene "tirata indietro" di 1/100 per passo (L3978-L4000).
3. Il **PLL** (`foc_pll_kp` 2000, `foc_pll_ki` 30000) trasforma quell'angolo a gradini in velocita' (L3229-L3238): `speed_rad_s` e' questo, ed e' quello che il PID di velocita' usa come feedback. A 120 ERPM il feedback aggiorna "vero" una volta ogni 82 ms.
4. **Hall non allineati** (nostro caso: settori 54/60/67/50/61/69 gradi) -> altri +-10 gradi di errore dell'angolo e un intervallo `dt` irregolare -> la velocita' interpolata sbaglia fino al 15-20% da transizione a transizione.
5. Se la velocita' reale e' a scatti (stick-slip, ingranamento) l'interpolazione usa la velocita' "vecchia": l'angolo anticipa o ritarda e la coppia cala (cos 30 = 0,87; cos 60 = 0,5).

Cosa dicono le fonti sul problema:
- Changelog ufficiale: "Hall sensors improvements: smooth transition to sensorless, bug fix in interpolation, use less noisy speed estimator for interpolation, adjusted rate limit", e "Limit hall sensor angle rate of change based on ERPM" -- sono tutte **successive alla 5.03** (CHANGELOG.md, sezioni 6.00-6.05). Il codice 6.06 (`foc_math.c`, `foc_correct_hall`) usa il PLL per la decisione hall/osservatore e limita la variazione dell'angolo: cioe' il 5.02 ha il comportamento piu' "ruvido".
  https://github.com/vedderb/bldc/blob/master/CHANGELOG.md
- Forum VESC, 2026, VESC Labs Maxim + motore 8 poli con hall, 10 RPM meccanici = 40 ERPM: "la fase del FOC salta ~90 gradi a ogni ciclo; l'interpolazione sottostima la velocita'". Con interpolazione che parte a 10 ERPM il problema c'era; con soglia 700 ERPM e setpoint 1000 ERPM "l'uscita era quella attesa". **Un solo post, nessuna risposta, nessun valore raccomandato** (e' un aneddoto, non una fonte).
  https://vesc-project.com/node/4903
- Altre voci del forum (non primarie, non verificate): per regolare lento con hall si alza `foc_sl_erpm` (qui di fabbrica 2500, gia' alto, quindi con hall noi siamo gia' sempre in modo hall); chi vuole movimento lento e regolare usa un encoder.

**Cosa non puo' essere la causa (dal codice):** `foc_sl_erpm` (2500: sotto 2500 ERPM si usa sempre l'hall), `foc_sensor_mode` (e' HALL, giusto), il comando UART.

**HFI: non e' una strada.** `FOC_SENSOR_MODE_HFI` (datatypes.h L59-L62) misura la salienza del rotore (Ld != Lq). Il Flipsky 6354 e' a magneti superficiali (SPM), la misura nostra ld-lq = 8,5 uH (11/11) su 17-19 uH: bassa. Su motori SPM l'HFI e' notoriamente inaffidabile: **NON VERIFICATO sul nostro motore, e comunque con gli hall presenti il firmware 5.02 non ha "HFI + hall"** (esiste solo il modo HFI da solo; "HFI start" compare nel changelog 5.03).
**Posizione PID / COMM_SET_POS: non e' una strada.** "only works when encoder support is enabled" (mcpwm_foc.c L826-L836) e l'angolo e' su UN giro di motore (L2740-L2762 + `p_pid_ang_div`): il nostro sterzo e' ~190 giri di motore.
**`foc_hall_extra_samples`** (`m_hall_extra_samples`, mcconf_default.h L459-L460): serve solo a filtrare il rumore di lettura degli hall (utils.c `utils_read_hall`, voto a maggioranza su 1+2n letture). Non aiuta la risoluzione.

### Ipotesi su 14:43 e 15:55 (NON VERIFICATE: non c'e' il registro riga per riga del 15:55)

1. **14:43 (SET_RPM, 60 A, 10 gradi/s veri invece di 20, oscillazione 87%)**: coerente con PID debole + stick-slip: a 60 A il guadagno e' 0,06 A/ERPM. Con errore 122 ERPM -> 7 A di P; l'integrale sale a ~7 A/s. Per vincere l'attrito di distacco (a mano 34-46 A) servono secondi, poi lo strappo e il PID frena (sotto min_erpm = freno a fasi in corto). E' il ciclo stick-slip gia' visto l'11/11.
2. **15:55 (80 A, fischia verso dx e NON si muove)**: dal codice non si puo' dire. Candidati da controllare con il registro: (a) il motore era contro il finecorsa o lo sterzo era bloccato (guardare `pos` nel CSV); (b) il setpoint era negativo (verso dx = encoder sale = ERPM negativi; se la copia sul Pi aveva il segno diverso spingeva contro il finecorsa); (c) VESC in fault dopo i 15:47 ("VESC muto", pacchetto 2639 A): un fault toglie la spinta, ma il fischio indica corrente in giro; (d) gli hall con angolo a gradini e corrente alta a motore fermo producono ronzio/fischio senza coppia utile: e' comune con soli hall a bassa velocita' ma **non e' verificato** qui. Serve il dato: ERPM, iq, duty, fault e stato hall dal VESC durante la prova. Lo script del 15:55 e' stato lanciato senza controllo "fermo"; non c'e' dato per scegliere.
3. **Lettura a ogni ciclo non spiega il fischio** (non cambia il controllo), ma `ser.reset_input_buffer()` + attesa con `timeout=0.02` dopo ogni SET_RPM puo' allungare il ciclo da 10 a 30 ms. Va bene per il VESC (timeout 1000 ms), ma cambia la rampa software.

## 3. Il nostro codice e' giusto?

| Controllo | Esito |
|---|---|
| `pkt()` in `vesc_return_to_center_duty.py` | **Giusto**: `0x02, len, payload, CRC>H, 0x03`. Verificato su GET_VALUES (02 01 04 40 84 03) e SET_RPM. Vale per payload < 256 byte. |
| `crc16()` | **Giusto**: stessa del firmware (0x1021, init 0). |
| `struct.pack(">Bi", 8, erpm)` | **Giusto**: ID 8 + int32 BE, scala x1. SET_CURRENT e' `>Bi` con mA (x1000), SET_DUTY con x100000: coerente con commands.c. |
| ERPM vs RPM | **Giusto**: sono ERPM. `ERPM_PER_DEG_S = 16384/448.7*60/360 = 6,086` (20 gradi/s = 121,7 ERPM). |
| Segno `erpm = -d * v_set * ERPM_PER_DEG_S` | Coerente con la misura del 09/11 (ERPM positivi = encoder scende). Il segno resta da verificare a ogni montaggio con un impulso breve. |
| Minimo 0,8 gradi/s = 4,9 ERPM | **Problema**: sotto `s_pid_min_erpm` 10 il VESC frena (L2368-L2373). Il commento nello script dice "min_erpm 3". Vedi se il VESC ha davvero 3 o 10 (lettura mcconf, solo lettura). |
| Doppia rampa (software 0,6 s + VESC 400 ERPM/s) | Funziona, ma non e' quello che vuole Daniele: una sola rampa, nel VESC. |
| `send_rpm(0)` poi `send_current(0)` allo stop | **Giusto**: SET_RPM 0 frena a fasi in corto (sotto min_erpm), SET_CURRENT 0 libera il manubrio. |
| Backup mcconf (binari in fleet/001/vesc_backup) | Nel backup 03/12 15:19 i valori float 900.0 (min_erpm di fabbrica) non ci sono piu' e 400.0 c'e' una volta: coerente con min 10 e rampa 400. |

Nessun errore di CRC, lunghezza, struct, segno o scala.

## 4. Ricetta passo passo (SOLO ruota sollevata, SEMPRE col "vai" di Daniele)

Prima: Daniele alla bici, ruota sollevata, dichiarare direzione attesa (verso DX = ERPM negativi). Il Pi non scrive nulla nel VESC senza il vai di Daniele, anche per i parametri.

**A. Leggere (senza vai, solo lettura):** `COMM_GET_MCCONF` e annotare `s_pid_min_erpm`, `s_pid_kp/ki/kd`, `s_pid_ramp_erpms_s`, `foc_hall_interp_erpm`, `l_current_max`, `foc_pll_kp/ki`, e `timeout` (appconf). Non partire se `s_pid_min_erpm` > 5.

**B. Parametri (scrittura = serve vai; un cambio alla volta, con backup mcconf prima, come gia' fatto):**

| Parametro | Valore da provare | Perche' (fonte) |
|---|---|---|
| `l_current_max` | 80 A (voluto da Daniele) | tetto vero del PID (L3778) |
| `s_pid_kp`, `s_pid_ki` | **kp = ki = 0,025** | guadagno in ampere: `A/ERPM = kp/20 * l_current_max`. Con 80 A = 0,10 A per ERPM di errore (errore 100 ERPM = 10 A, 300 ERPM = 30 A). Numero DERIVATO dalla formula, non da una fonte; e' vicino a 0,02 di oggi: non e' il guadagno la causa. Se si cambia il tetto, rifare il calcolo. |
| `s_pid_kd` | 0 | rumore degli hall a gradini; il D amplifica il rumore (L3751-L3755) |
| `s_pid_min_erpm` | **3** | sotto il quale c'e' freno a fasi in corto (L2368). Va sotto la velocita' minima chiesta (4,9 ERPM). |
| `s_pid_ramp_erpms_s` | **~200** (0,6 s per 122 ERPM) | una sola rampa, nel VESC (L3734-L3736) |
| `s_pid_allow_braking` | true | serve decelerare con la rampa |
| `foc_hall_interp_erpm` | **provare 20 (oggi), poi 60, poi 500 (fabbrica)**, uno alla volta | nessuna fonte da' un valore; unico indizio e' il forum 4903 (interpolazione troppo bassa = salti di fase). 11/11 abbiamo gia' provato 20, 60, 100: "nessun effetto". Non aspettarsi miracoli. |
| `foc_pll_kp/ki` | 2000/30000 (di fabbrica) | il 11/11 300/2000 non ha migliorato (REGISTRO 15:50). Non e' una leva. |
| app_conf `timeout` | 300 ms, brake current 0 | piu' corto = piu' sicuro; il Pi manda SET_RPM ogni 20 ms |

**C. Comando UART:** SET_RPM `-122` (verso DX 20 gradi/s) ogni 20 ms (basta: il PID gira a 1 kHz). Il Pi manda gradino al valore finale; la rampa la fa il VESC. Per fermarsi: SET_RPM 0 (rampa giu' in 0,6 s), poi SET_CURRENT 0 (libera).
Lettura: GET_VALUES_SELECTIVE `mask = (1<<5)|(1<<7)|(1<<15)` ogni 40-100 ms (iq, ERPM, fault) **su una finestra a parte**, non dopo ogni SET: non e' necessaria piu' veloce e non allunga il ciclo.

**D. Controllo "fermo -> stop" e stacco a 80 A, tutto nel Pi (il VESC non lo fa):**
- fermo = |ERPM| < 5 per piu' di 0,3 s mentre il setpoint > min_erpm **e** iq in salita fino a >= 0,95 * 80 A letto dal VESC (bit 5) -> stop: SET_RPM 0 + SET_CURRENT 0. Cioe': "dritto fino a 80 A, poi taglio netto".
- Letture di corrente > 150 A = pacchetto rovinato (15:47: 2639,8 A): scartare, non staccare per quello. CRC del pacchetto di risposta va controllato nel Pi.
- Fault del VESC (bit 15 != 0) -> stop subito.
- Timeout UART e `max motor temp` gia' impostati nel VESC.

**E. Cosa misurare (ogni corsa, registro RIGA PER RIGA al volo, non a fine corsa):** `t_ms, pos_encoder, erpm_comandato, erpm_VESC, iq, duty, fault, temp FET e motore`. Indicatori: velocita' vera (encoder su 40 ms) vs comandata; oscillazione %; tempo di arrivo; numero di sottopassi di `min_erpm`; iq massima; ritardo di partenza (tempo dal gradino al primo movimento = attrito di distacco vs guadagno).

**F. Criterio di successo e verdetto onesto.** Obiettivo: velocita' vera = comandata +-10%, oscillazione < 30% a 20 gradi/s, nessun fischio. Mi aspetto, dalle 3 ore di prove dell'11/11 (65-68% con hall, 87% oggi), che **NON si raggiunga con hall e riduzione 1:5**. Se dopo la ricetta B restano > 50%:

1. **Riduzione 1:20 (ordinata)**: il motore gira 4 volte piu' veloce per la stessa velocita' al manubrio: **20 gradi/s = ~487 ERPM** (6,086 x 4 x 20), cioe' ~49 transizioni hall/s (una ogni 20 ms), 4 volte meno attrito riflesso e 4 volte piu' coppia (l'attrito di distacco al motore scende a 1/4 circa). Interpolazione hall e PLL funzionano molto meglio (la soglia `foc_hall_interp_erpm` di fabbrica 500 e' quasi quel valore). Anche i ripple meccanici (2 per giro el.) salgono di frequenza (12 Hz) sopra la banda del PID di velocita'. **E' la strada piu' sicura**: cambia fisica, non software. (fonte: calcolo dal rapporto misurato; non e' una promessa del firmware.)
2. **Encoder sul motore (AS5047P)**: il firmware 5.02 lo supporta (`SENSOR_PORT_MODE_AS5047_SPI`, datatypes.h L164-L171; `FOC_SENSOR_MODE_ENCODER`, mcpwm_foc.c L2441-L2457). Con l'encoder l'angolo e' preciso a ogni velocita' sotto `foc_sl_erpm` e il PID di velocita' ha un feedback pulito: e' il modo supportato per girare lento e regolare (e per tenere coppia da fermo). Richiede: cablare l'AS5047P sulla porta sensori SPI del VESC (HW60: verificare pinout del Flipsky), "Encoder detect" (offset/rapporto/segno), `foc_sensor_mode = Encoder`. **NON VERIFICATO** il pinout della porta sensori del Flipsky 6354/HW60 con SPI: serve la scheda tecnica del fornitore.
3. **Firmware 6.x**: ha miglioramenti hall documentati (changelog sopra). **NON VERIFICATO** che una build 6.x per HW60 funzioni sul VESC Flipsky; rischio di brick: non farlo senza il via di Daniele e il bootloader giusto.

## 5. Conclusione

Il Raspberry deve mandare SOLO velocita' in ERPM con SET_RPM ogni 20 ms (frame verificato) e la rampa fatta dal VESC, con `s_pid_min_erpm` sotto la velocita' minima chiesta. Il tetto 80 A e' il tetto del PID; lo stacco a 80 A deve farlo il Pi leggendo iq dal VESC, perche' il VESC da solo non stacca se il motore e' fermo. Nessuna fonte promette velocita' regolare con soli hall a 120 ERPM: la riduzione 1:20 e/o l'encoder sul motore sono le strade giuste, la ricetta B e' un tentativo gratuito prima di montarle.

## Fonti

- Firmware 5.02 (tag): https://github.com/vedderb/bldc/tree/5.02 -- commands.c, mc_interface.c, mcpwm_foc.c, timeout.c, packet.c, crc.c, datatypes.h, mcconf/mcconf_default.h (righe nelle tabelle sopra).
- Firmware 6.06, foc_math.c (`foc_correct_hall`) e mcpwm_foc.c: https://github.com/vedderb/bldc/tree/release_6_06/motor
- CHANGELOG ufficiale (hall, speed PID ramp, 5.03 e 6.x): https://github.com/vedderb/bldc/blob/master/CHANGELOG.md
- Forum VESC (aneddoto, 1 post senza risposte): https://vesc-project.com/node/4903
- Nostri registri: `agents/prove/sterzo_001/REGISTRO_20261111.md` (righe 10, 24-25, 57, 62, 74, 15:37 e 18:25), `REGISTRO_20261203.md`, `fleet/001/vesc_backup/`.
- NON letti: documentazione PDF Flipsky (pinout porta sensori), pyvesc (non necessario: il protocollo e' nel firmware).

## Bilancio (onesto)

- Giusto: protocollo e CRC verificati sia sul sorgente sia con numeri noti; individuati il freno a fasi sotto `s_pid_min_erpm`, il guadagno proporzionale al tetto, l'assenza di stacco automatico a motore fermo.
- Sbagliato / limiti: causa del fischio delle 15:55 NON determinata (nessun dato registrato); nessun valore consigliato da fonte primaria per `foc_hall_interp_erpm` (l'unica fonte e' un post senza risposte); pinout AS5047P sul Flipsky non verificato; il test del CRC e' stato fatto su 2 pacchetti, non su una risposta VESC reale.
