# Asmile Driving Patterns & Anti-patterns

Aggiornato: 2026-05-05. Estratti da 23 sessioni, 263.345 frame.
Keyframe extractor: 20.131 frame selezionati (7.6%) — smart (sensori) + brute (CV frame-by-frame).

## Dataset (da keyframe extractor full-scan)

| Categoria | Rilevamenti | Metodo | Note |
|---|---|---|---|
| person | 11.643 | brute | Ottimo dataset |
| lane markings | 12.370 | brute | Strisce bianche verticali |
| stop lines | 12.355 | brute | Righe orizzontali |
| scene change | 4.437 | brute | Cambi scena |
| braking | 3.800 + 2.089 hard | smart | Decelerazione IMU |
| car | 3.367 | brute | Ottimo |
| steering | 2.877 + 205 hard | smart | Cambio encoder |
| truck | 2.395 | brute | Buono |
| strong stop line | 2.262 | brute | Hough confirmed |
| turning | 2.153 + 425 sharp | smart | Gyro_z curve |
| traffic light | 781 | brute | Trovati con scan completo! |
| bicycle | 783 | brute | Buono |
| bus | 304 | brute | OK |
| motorcycle | 293 | brute | OK |
| full stop | 169 | smart | Fermata completa sensori |
| dog | 98 | brute | Sufficiente |
| stop sign | 74 | brute | Trovati con scan completo! |
| cat | 35 | brute | OK |
| stop arrival | 24 | smart | Transizione moving→stopped |
| departure | 37 | smart | Transizione stopped→moving |

## Confronto Smart vs Brute

| | Smart (sensori) | Brute (visione) |
|---|---|---|
| Keyframe trovati | 5.636 | 18.657 |
| Esclusivi | 1.474 (7%) | 14.495 (72%) |
| Trovati da entrambi | 4.162 (21%) | 4.162 (21%) |
| Forza | frenate, curve, stop | persone, segnaletica, oggetti |
| Debolezza | non vede ostacoli | non vede decelerazione |

Il brute trova 10x più keyframe perché rileva oggetti visivi. Lo smart trova eventi che solo i sensori catturano (frenata, sterzata). **Servono entrambi.**

## Sensori

| Sensore | Significato | Range osservato |
|---|---|---|
| encoder_pos | Angolo sterzo | 2520-3051, centro ~2750 (dritto) |
| imu_gyro_z | Velocità rotazione | ±45°/s max |
| imu_accel_x | Accelerazione longitudinale | ±0.4g |
| gps_speed_ms | Velocità | 0-5.4 m/s (~19 km/h) |

## Dimensioni Asmile

- Larghezza: 110 cm
- Camera: 77 cm da terra, 30 cm dal muso
- Distanza frenata a 5 km/h: ~50 cm

---

## PATTERNS (cosa fare)

### P1: Curva a sinistra
- **Vede**: muro/edificio a destra, strada curva a sinistra
- **Encoder**: scende (2750 → 2550, delta -200)
- **Gyro_z**: positivo (+15 a +45°/s)
- **Speed**: rallenta (3 → 1.5 m/s)

### P2: Curva a destra
- **Vede**: muro/edificio a sinistra, strada curva a destra
- **Encoder**: sale (2750 → 2950, delta +200)
- **Gyro_z**: negativo (-15 a -45°/s)
- **Speed**: rallenta

### P3: Frenata per persona/ostacolo
- **Vede**: persona/cane/auto a < 3m centro frame
- **Accel_x**: positivo (decelerazione, fino a +0.4g)
- **Speed**: scende rapidamente
- **Encoder**: stabile (frena dritto)
- **Dataset**: rider rallenta 81%, frena 6% vicino a persone

### P4: Passaggio stretto (narrow)
- **Vede**: muri su entrambi i lati, gap < 150 cm
- **Margini laterali**: < 20 cm per lato
- **Speed**: rallenta a < 1.5 m/s
- **Encoder**: micro-correzioni (delta ±5)

### P5: Strada libera (clear)
- **Vede**: strada aperta, nessun ostacolo < 5m
- **Speed**: mantiene o accelera (2-5 m/s)
- **Encoder**: stabile attorno a 2750
- **Gyro_z**: < ±5°/s

### P6: Raddrizzamento dopo curva
- **Encoder**: torna verso 2750 (centro)
- **Gyro_z**: torna verso 0
- **Speed**: risale gradualmente

### P7: Stop a segnaletica orizzontale
- **Vede**: riga bianca perpendicolare sulla strada, scritta STOP per terra
- **Speed**: scende a 0 m/s
- **Accel_x**: positivo costante poi 0
- **Durata fermata**: 1.9-613s (mediana ~5s)
- **White marking**: 1-47% del frame (soglia >1.5% = stop line rilevata)
- **Dataset**: 169 stop totali, 113 con segnaletica (67%)
- **8 stop con decelerazione chiara** (speed_before > 1 m/s + accel_x > 0.2g)

### P8: Lane keeping
- **Vede**: strisce bianche verticali (parallele alla direzione)
- **Encoder**: stabile, micro-correzioni
- **Dataset**: 22.482 frame con lane markings rilevate

### P9: Comportamento vicino a persone
- **Vede**: persona nel frame
- **Persona al centro**: 1.198 volte (44%)
- **Persona vicina**: 1.181 volte (43%)
- **Rider rallenta**: 81% dei casi
- **Rider frena attivamente**: 6%
- **Rider prosegue**: 16% (persona lontana o ai lati)

### P10: Vicino ai muri = non troppo vicino, non "in centro" (Daniele 22/12, D074/D075)
- «Il centro non vuol dire continua a sterzare per tenermi in centro. vuol dire che non devo passare troppo vicino ai muri»
- Dritti fra due muri, nessuno che si avvicina: manubrio libero. Un muro che si AVVICINA: correzione piccola, fino alla distanza giusta
- Controllo: `test_guida_v1212.py` test_d074_stretto_dritto_niente, test_d074_parallelo_al_muro_niente

### P11: La correzione dura quanto lo spostamento chiesto, poi raddrizza (D074.1)
- Cinematica: psi' = v·tan(g·0,55)/1,15, y' = v·sin psi; molla a spostamento fatto, muso 12 gradi o 4 s
- Daniele in strada: correzione intera ~1 s; Asmile mai piu' a lungo della versione prima sullo stesso giro
- Controllo: test_d074_durata_poi_molla, ControV1211 (giro vero 22/12)

### P12: Sterzare via dall'ostacolo invece di frenare va bene (Daniele 22/12, momento 5)
- «se mi ha sterzato per evitare di mandarmi contro il muretto invece che frenare è ok»
- Ma se la curva la sta facendo lo sterzo di Asmile e il muro e' entro 3,6 m: frena anche (D075.3)
- Controllo: test_b3_curva_di_asmile_frena

### P13: Fermo da solo vicino alla linea = fermata fatta (D075.8, default da confermare)
- Ruota ferma entro 2 m dal punto: ripartire lo decide Daniele (D068); chi rotola senza fermarsi arriva alla linea

---

## ANTI-PATTERNS (cosa NON fare)

### A1: Frenata tardiva
- Ostacolo a < 1m e speed > 2 m/s
- Il modello deve frenare PRIMA: a 3m inizio frenata, a 1.5m fermo

### A2: Sterzata brusca
- Encoder delta > ±30 in un singolo campione (100ms)
- Sterzare progressivamente, non a scatto

### A3: Velocità in passaggio stretto
- Speed > 2 m/s con margini < 15 cm
- Rallentare a < 1 m/s in passaggi stretti

### A4: Non rallentare in curva
- Gyro_z > 20°/s e speed > 3 m/s
- Sempre rallentare prima della curva

### A5: Ignorare ostacolo laterale
- Muro/persona a < 30 cm laterale e nessuna sterzata
- Deve sterzare dall'altra parte O fermarsi

### A6: Accelerare verso persona
- Persona rilevata a < 5m e speed in aumento
- MAI accelerare verso una persona

### A7: Non fermarsi allo stop
- Riga bianca perpendicolare rilevata e speed > 0.5 m/s
- Deve rallentare e fermarsi completamente

### A8: Correggere su una misura RICORDATA (giro 22/12, muretto)
- v1.2.12: lato ricordato 2 s + tenuta "finche' il margine torna" = correzione tenuta su un numero fermo (0,24 m per 2,1 s; la v1.2.11
  mollava in 0,3 s) -> bici girata di 55-60 gradi verso il muretto
- Una misura ricordata puo' FRENARE un ping-pong, mai TENERE una correzione o TOGLIERE quella di ritorno (D075)

### A9: Togliere la correzione di ritorno per una "via stretta" fatta con un muro che non si vede
- 187,7-188,2 s: muretto sx misurato a 0,12 m, dx solo ricordato a 0,13 -> "via stretta, niente sterzo" -> nessun ritorno
- Controllo: D075.test_muretto_ritorno_non_tolto (fallisce con D075 spento)

### A10: Prendere la curva fatta dallo sterzo di Asmile per la curva della strada
- B3 "muro davanti ma si sta curvando": vero se la strada gira, falso se gira perche' Asmile ha sterzato -> nessuna frenata al muretto

### A11: Lo stop da un solo indizio debole (giro 22/12 157 s)
- Specchio tondo letto "cartello stop" + riga di bordo strada in qualunque punto = bici ferma in mezzo alla strada
- Cartello quasi quadrato 0,4-1,1 m; cartello e riga nello stesso punto (entro 3 m). Controllo: test_stop_d075.py

### A12: Misurare la linea di stop sull'asse della camera in curva
- Uscendo in curva la linea si vede a 30-40 gradi: si misura rispetto all'ARCO della curvatura (D075.5)

### A13: Spegnere lo sterzo per sempre per un allarme del confronto col giroscopio
- In sbandata il giroscopio non misura lo sterzo: i campioni di sbandata non contano; dopo un "non segue" lo sterzo torna se l'encoder
  segue di nuovo con lo zero giusto (D075.7). Controllo: test_controllo_sterzo.py

### A14: Frenare per un veicolo fermo lontano come se fosse addosso
- Auto parcheggiate a 10-13 m con la strada che gira: prima rallenta (D075.4)

### A15: Prendere il margine di Asmile da quanto vicino passa Daniele (Daniele 22/12: «asmile meglio più distante»)
- Daniele passa a 10-25 cm perche' guida lui; Asmile deve tenersi piu' distante. Il comportamento di Daniele dice COSA fare (allontanarsi,
  quanto dura una correzione), non quanto vicino si puo' stare.

### Metodo (come NON si prepara una versione: giro 22/12)
- M1 **Giudicare lo sterzo a giro aperto**: le correzioni non spostano la strada registrata, l'effetto che si somma non si vede. Serve il
  giro chiuso (cinematica) prima della firma.
- M2 **Non confrontare con la versione prima sullo stesso giro**: la v1.2.12 ha rimesso un errore corretto il 16/12 (v1.2.8b). Ogni
  versione: `confronto_v11_v12_1222.py` / ControV1211 (mai piu' tenute o cambi di lato della versione prima).
- M3 **Togliere una regola a parere**: togliere memoria e centro sembrava la risposta a «toglila»; misurato, rimetteva il ping-pong
  (0 -> 5-9 serie). Si decide sui giri, e si dice a Daniele cosa si e' provato e scartato.
- M4 **Un nome di variabile riusato** (`ora` nella stessa funzione) ha fermato il rigioco senza che i test unitari se ne accorgessero:
  il rigioco dei giri veri va lanciato sempre, non solo i test.

### Metodo che ha funzionato (giro 22/12) = da rifare
- G1 **Confronto con la versione prima sullo stesso giro**, fotogramma per fotogramma, partendo dagli oggetti del registro di bordo: ha
  trovato la causa vera (strato nuovo della v1.2.12) dove l'analisi del solo video vedeva solo i sintomi. Fedelta' del rigioco misurata (90%).
- G2 **Ogni idea misurata su piu' giri prima di tenerla** (21/12 + 22/12): due idee scartate dai numeri, non dal parere.
- G4 **La prova a giro chiuso trova quello che il rigioco aperto non vede**: con D074.1/D075 il muso girava ancora 8,5 gradi e il muro 3 m
  avanti arrivava 0,4 m piu' vicino (16 momenti con un muro oltre il bordo bici); muso max 6 gradi (D075.10) -> 9, come Daniele.
  `v1_2_12_guida/giro_chiuso_sterzo.py`, test che fallisce sulla v1.2.12 del giro.
- G3 **Le risposte di Daniele sulla pagina col video**: 8 momenti, risposte brevi, regole chiare (D075).

## KNOWLEDGE (misure e cause, con la fonte)
- K1 La distanza stereo dei muri salta di 0,3-0,8 m fra fotogrammi e un lato puo' mancare per 1-1,5 s (16:55 37-49 s, 22/12 vicoli): senza
  memoria dei lati il ping-pong torna; la memoria si usa per non rovesciare, mai per tenere o togliere una correzione.
- K2 Daniele passa a 0,10-0,25 m dal muro a 10 km/h (22/12 dopo 188 s, sterzo spento), MA Daniele 22/12: «asmile meglio più distante».
  Quanto vicino passa Daniele NON e' il margine di Asmile: le soglie (0,30 + 0,03 v dal bordo bici, D052) restano o crescono, mai si
  abbassano copiando Daniele. Antipattern A15.
- K3 Dopo una correzione di Asmile il muso resta girato: al muretto la correzione finisce a 185,5 s e la bici gira ancora fino a 188,2 s.
- K4 In sbandata (22/12 188 s) imbardata fino a 93 gradi/s e manubrio "atteso" dal giroscopio oltre il finecorsa (-64 contro 50,7): il
  giroscopio li' non misura lo sterzo. Nei giri normali l'atteso non supera 46 gradi; l'accelerazione laterale arriva a 2 g sulle buche.
- K5 Il freno di Asmile sotto 23,6 gradi non morde (al muretto 6-11 gradi): una frenata vera si legge oltre il morso.
- K6 Uscendo in curva una linea di stop passa in ~1,5 s e si vede a 30-40 gradi dall'asse della camera (22/12 152-153 s).

---

## Soglie operative

| Situazione | Distanza trigger | Azione | Speed max |
|---|---|---|---|
| Persona davanti | 5m | rallenta | 2 m/s |
| Persona davanti | 3m | frena | 1 m/s |
| Persona davanti | 1.5m | stop | 0 |
| Passaggio stretto | qualsiasi | rallenta | 1.5 m/s |
| Passaggio < 120cm | qualsiasi | stop | 0 (non ci passa!) |
| Curva | inizio | rallenta | 2 m/s |
| Strada libera | > 5m | normale | 5 m/s |
| Stop line rilevata | approccio | rallenta | 1 m/s |
| Stop line sotto | 0m | stop completo | 0 |

---

## Steering-Vision Correlation

4.824 frame-pairs analizzati con optical flow + vanishing point vs encoder.

| Correlazione | Valore | Significato |
|---|---|---|
| encoder ↔ gyro_z | -0.66 to -0.83 (per sessione) | Forte — stessa misura, segni opposti |
| encoder ↔ optical_flow | 0.01 | Debole — flow grezzo non basta |
| encoder ↔ vanishing_point | 0.03 | Debole — linee irregolari nei vicoli |

Il modello Asmile deve imparare la relazione visione→sterzata che l'optical flow semplice non cattura.

## Cosa manca

- **Condizioni diverse**: pioggia, crepuscolo, controsole — serve variare orari e meteo
- **Più percorsi urbani**: abbiamo semafori e stop ma servono più esempi
- **Frenate documentate con decel**: solo 8 con speed_before>1m/s + accel_x>0.2g

## Note

- Centro encoder (dritto) = ~2750 — da calibrare per ogni bici
- Gyro_z positivo = rotazione antioraria (curva a sinistra vista dall'alto)
- Accel_x positivo = decelerazione (frenata), negativo = accelerazione
- Stop line detection: soglia white > 1.5% nel road zone, confermata con Hough horizontal lines
- I pattern migliorano con ogni sessione di guida aggiunta al dataset

### M — angolo freno -> decelerazione su #001 (misura 23/12, 28 giri 14-23/12, fonte ENC, v > 1,5 m/s, limiter attivo_*.csv)
Mediana decel (m/s²): <=32° ~0-0,1 | 32-36° 0,20 | 36-40° 0,37 | 40-44° 0,63 | 44-48° 0,90 | 48-51° 1,29. Cresce sempre; fra giri ±0,3
(pedalata, pendenza, pastiglie). Uso: frenata senza velocita' a 40° ~0,6 m/s² (D077.10).

### M — GPS appena riagganciato mente (23/12 19:06-19:08)
Dopo 11 min al chiuso: fix con 4-6 satelliti e HDOP 3-10, velocita' 0,4 m/s con la ruota a 3,2; al chiuso fino a 8,6 m/s con la ruota
ferma. A posto dopo ~2 min (11-12 sat, HDOP ~1). Regola: GPS solo con >= 6 satelliti e HDOP < 2 (D077.6).

### M — Come correlare encoder sterzo, IMU e motore del VESC (24/12, Daniele: «salva come correlare anche encoder con imu. può servire»)
Serve a sapere il VERSO dell'encoder (sale a DX o a SX), il segno del motore e se l'encoder e' slittato, SENZA muovere il motore.
Fonte: agents/rapporti/fallback_sterzo_vesc_tach_20261224.md §4.2 e stima_angolo_sterzo_senza_encoder_20261224.md; script
training/sterzo_stima/ (carica.py, stima.py, vesc_tach.py). Dati: hub 50 Hz (enc_steer_raw, imu_gz_dps, imu_gx_dps, vesc_*, ruota).
- Finestre buone: bici in moto v > 2 m/s (ruota) e |gz| > 8 °/s; finestre da ~120 s; tagliare al primo salto dell'encoder (> 300 passi).
- VERSO encoder: correlazione fra variazione di enc_steer_raw e imu_gz_dps. Su #001 gz POSITIVO = curva a SX (concorde col GPS
  heading, debole). Epoche vecchie: corr +0,87..+0,98 (sale verso SX); dal rimontaggio 23/12 17:25: corr -0,94 (sale verso DX).
  Correlazione col segno sbagliato rispetto all'epoca = verso/zeri sbagliati (il 23/12 19:30 sarebbe stato visto cosi').
- SEGNO motore: tach del VESC che cresce = manubrio a SX (corr tach-gz +0,93..+0,98 in 4 file); ERPM/corrente positivi fanno crescere
  il tach (corr +0,97) -> corrente positiva porta a SX. Vale anche a manubrio guidato dal pilota (il tach e' meccanico).
- Angolo da IMU: delta ≈ atan(L·gz/v), errore 2-3° sopra 1 m/s, inutile sotto 1 m/s e da fermo.
- Angolo dal tach: K = 0,7619 °/passo, errore mediana ~1°, p99 4,6°, gioco ~1°; il tach riparte a 0 all'accensione: va ancorato
  all'AMT22 quando e' coerente (se l'AMT22 e' gia' sbagliato all'accensione serve un terzo testimone: gz in moto).
- Inclinazione verso l'interno curva (rollio da gx integrato): concorda solo 57-70% (orientamento IMU non verificato): conferma debole.
- Da fermo: si fa solo con Daniele che dichiara centro/DX/SX (registrazione dal hub) — mai dedurre il verso dal min/max (D078.7).

## Giro 24/12 17:26 (v1.2.18) — dal maestro (agents/rapporti/maestro_giro_20261224_1726.md)
- A (antipattern) S8 «centro fra i muri» in curva: il muro INTERNO vicino (3 cm) spinge fuori, verso il muro di fronte (527,0 s: curva a
  sx corretta 12,9° a dx, poi «libero» col portone davanti). Segni giusti: e' la regola. Daniele: «mi ha corretto male verso dx».
- A D020 nelle vie strette: «frena se resta nel corridoio curvo e si avvicina» non diventa mai frenata se la decisione salta a ogni
  fotogramma (rallenta/libero/rallenta); in curva chiede solo RALLENTA = servo 19,6° (precarica), non morde. 411-416 s: muro di fondo a
  7,2 m a 13 km/h, Daniele frena tardi a 3,46 m/s² e c'e' l'impuntata (anti_impuntata, tetto 14°).
- A sterzo contro la mano: 23 corse su 55 spingono fino al tempo massimo; 6,4 s su 61 con >= 15 A e manubrio fermo (559,8 s: 25 A, 0,2° su 5,5°).
- P sterzo perfetto: corse B4/S8 piccole (3-8°, 5-12 A) arrivano senza contrasto (15 su 55).
- M battiti 1.2.18: letture ogni 30,0 ms (p95 42,8, max 123), eta' max freno 59 / sterzo 83 ms, 0 mancanti in moto, 1 all'OFF (vero).
- M emergenze: le righe `emergenza` dello stato vecchio (146) non comandano il freno; contano solo `asmile_v1` azione emergenza (2).
