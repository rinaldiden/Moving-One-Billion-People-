# Stima dell'angolo di sterzo SENZA AMT22 (IMU + ruota, e camera) come secondario — #001, 24/12/2026

Richiesta di Daniele (23/12, ripetuta 24/12) e precisazione vincolante: l'AMT22 resta PRIMARIO e comanda. Se non e' coerente, IMU+visione prendono i FINECORSA con qualche grado in meno per lato; senza IMU solo camera; senza camere ci si ferma. Solo analisi sul Mac, niente Pi, niente codice di bordo.

Script riproducibili: `training/sterzo_stima/` (`carica.py`, `stima.py`, `analisi.py`, `camera.py`; numeri completi in `risultati.json` e `risultati_camera.json`). Lancio: `nice /usr/bin/python3 analisi.py` poi `camera.py` (Python 3.9 di sistema, numpy/scipy/cv2/matplotlib). Grafici accanto a questo file: `..._errore_fasce.png`, `..._stima_vs_amt.png`, `..._margine_finecorsa.png`, `..._rilevatore.png`, `..._camera.png`.

## 0. Risposta corta
1. **(a) Riconoscere l'AMT22 incoerente: si', e in fretta.** Soglia 20 gradi su media di 2 s: 0 falsi allarmi nei 28 minuti di giri con zero misurato, 3 in 44 minuti di giri con zero ricavato dal giroscopio; slittamenti di 30 gradi o piu' visti in 1,4 s di moto (mediana), di 20 gradi nel 93% dei casi entro 10 s. I due casi veri del 23/12 sono visti in 1,4 s dal moto. Sotto i ~15-20 gradi di slittamento non vede nulla.
2. **(b) Margine ai finecorsa: con IMU+ruota serve 25 gradi per lato a v >= 1 m/s (14 gradi se lo zero e' misurato), e sotto 1 m/s la stima non puo' garantire il finecorsa.** I finecorsa veri sono +-50,7: usabile ~+-26 gradi (o ~+-36 con zero misurato) sopra 1 m/s. Sotto 1 m/s l'errore arriva a 37 gradi: li' l'IMU certifica solo ~+-13 gradi.
3. **Buco grosso:** il 90-98% del tempo a sterzo grande (> 20 gradi) la bici e' ferma o sotto 1 m/s, dove la stima IMU non esiste o non vale. Il secondario IMU/camera copre la bici in moto, NON la bici ferma col manubrio girato.
4. **(c) Camera:** l'angolo di sterzo e' ricavabile dal flusso ottico (yaw camera vs yaw IMU: correlazione 0,97). Sul giro pulito del 22/12: errore mediano 3,2, p95 12,7, p99 19,7 gradi (la stessa stima IMU: 2,7 / 9,0 / 13,8). Ma serve comunque la velocita' dalla ruota, e da ferma non vede nulla. Campione piccolo: un giro pulito.

## 1. Dati usati (e cosa e' stato scartato)
- CSV sensor_hub 50 Hz di #001 gia' sul Mac (`asmile-loggers.noindex/asmile-001`), dal 14/12 al 23/12: file univoci dopo aver tolto le copie; 14 blocchi (file x epoca) con bici davvero in moto (>= 300 campioni a v > 1 m/s e sterzo > 10 gradi di escursione).
- **Orologio finto 30/10:** molti file dei giri hanno la colonna `wall` 2026-10-30. La data vera e' ricostruita da `mtime` meno la durata (controllata a mano contro `gps_utc` + 1 h su 2 file, 21/12 e 19/12: coincide al minuto; **NON VERIFICATO sistematicamente sugli altri**, in particolare quelli senza GPS). Senza questo i giri 14/12 pomeriggio, 19/12, 21/12 e 23/12 sarebbero spariti.
- Epoca di zeri per riga dalla data vera (`config/epoche_sterzo_001.json`, via `pi/steering/sterzo_calib.py`). Scartate le righe senza epoca (944.885 righe: buchi fra epoche, 23/12 14:00-17:30 e altri) e le epoche senza centro misurato.
- Tre insiemi: **PURO** (zero misurato/confermato a mano: 14/12 pomeriggio, 18/12, 21/12 fissato; 5 file, 0,459 h osservabili a v >= 1) · **CIRC** (zero ricavato dal giroscopio: 14/12 sera, 21/12 mattino; 0,727 h; l'errore di offset e' *ottimistico*, circolare) · **ANOM** (23/12 11:24, vedi §4: tolto dalle statistiche d'errore).
- Passo: 1,150 m (`config/corridoio_001.json passo_mm`, misura dal 3D, non col metro). Rapporto ruota/colonna non usato come costante: la mappa curvatura -> gradi e' fittata sui dati.
- Velocita' dalla sola encoder ruota (`m_per_count_ruota` 2,1219e-5); scartati i valori > 6 m/s (glitch visti 11,5 e 17,4 m/s il 14/12 e 19/12). Nessun giro oltre 4,6 m/s: **> 4 m/s e' quasi vuoto** (19 s, tutti CIRC).

## 2. Stima A: IMU + ruota
Modello cinematico, tutto **causale** (usabile a bordo):
- yaw verticale = proiezione del giroscopio sulla gravita' filtrata 0,5 s, bias per asse da bici ferma (tau 5 s, come config), segno `gz_segno = -1`.
- curvatura kappa = EWMA(yaw*v) / EWMA(v^2), tau 0,25 s (e' una regressione, non una divisione: non esplode a v -> 0).
- angolo manubrio = c1*kappa + c3*kappa^3, **c1 = 127,4 e c3 = -146,9** (kappa in 1/m, gradi, fit pesato per fascia d'angolo). Scelta fra lineare, cubica, cubica pesata con leave-one-file-out sul rischio che conta (il vero oltre la stima a |angolo| >= 30: p95 15,2 lineare, 12,0 cubica pesata). La lineare ha mediana migliore (1,73 contro 2,06) ma sottostima gli angoli grandi.
- Correzione di rollio: effetto trascurabile (la mediana cambia di 0,01-0,1 gradi). Bias oracolo contro causale: 1,71 contro 1,76 (irrilevante).
- Ritardo medio della stima rispetto all'AMT22: **180 ms** (tau 0,25 + dinamica di imbardata). Per questo sotto si danno sia errori "grezzi" sia "allineati" (AMT22 ritardato di 180 ms).
- **Osservabile solo se la velocita' RMS (0,25 s) >= 0,3 m/s**: sotto, nessuna stima (flag), non si inventa. Per i finecorsa serve >= 1 m/s (vedi §3).

### Errore |stima - AMT22| (leave-one-file-out), gradi
Fascia di velocita' istantanea (ruota). Tutti = PURO+CIRC; n in secondi di dati a 50 Hz.

| v (m/s) | secondi | mediana | p95 | p99 | bias | allineato 180 ms: med / p95 / p99 |
|---|---|---|---|---|---|---|
| < 0,3 | n/a | **non osservabile** | | | | |
| 0,3-0,5 | 107 | 2,97 | 18,7 | 48,6 | -0,1 | 2,84 / 17,1 / 49,6 |
| 0,5-1 | 450 | 3,58 | 15,7 | 24,9 | +0,7 | 3,21 / 15,7 / 23,9 |
| **< 1 (0,3-1)** | 557 | 3,49 | 16,2 | 26,2 | +0,5 | 3,14 / 16,1 / 25,1 |
| 1-2 | 1.662 | 2,96 | 15,6 | 19,5 | +0,2 | 2,33 / 15,6 / 18,1 |
| 2-4 | 2.577 | 1,72 | 7,1 | 16,2 | -0,5 | 1,31 / 4,6 / 16,1 |
| > 4 | 19 | 0,45 | 2,0 | 3,2 | +0,1 | 0,34 / 1,4 / 2,2 |

Solo PURO (zero misurato): v 1-2: 2,84 / 9,3 / 14,4; v 2-4: 2,23 / 6,6 / 9,8 (allineato 4,3 / 5,5 sul p95/p99); v 0,3-1: 3,31 / 10,8 / 17,6. I p95-p99 alti di CIRC (15-19 gradi a 1-2 m/s) possono venire in parte dall'errore dello zero (circolare) e dalle curve strette a bassa velocita': causa NON VERIFICATA.

Per angolo (|AMT22|, v >= 1), tutti: 0-10: 1,7 / 6,9 / 13,0 · 10-20: 3,9 / 17,4 / 20,2 · 20-30: 3,9 / 16,2 / 19,6 · 30-40: 3,7 / 11,0 / 18,7 · 40-60: 5,2 / 15,1 / 23,2 (mediana / p95 / p99). Bias a grande angolo +3,5 / +4,9 gradi (la stima da' MENO del vero: lato pericoloso, vedi §3).

**Dove la stima IMU non vale:** sotto 0,3 m/s non esiste; fra 0,3 e 1 m/s la mediana va (3,5 gradi) ma la coda no (p99 26, max 37,5 gradi a sterzo grande); da 1 m/s in su e' accettabile per rilevare incoerenze, non per i finecorsa fini.

Dove sta il tempo a sterzo grande (cruciale): quota del tempo con v < 1 m/s per fascia d'angolo (PURO+CIRC) = 86% (0-10), 86% (10-20), 91% (20-30), **98% (30-40)**, 70% (40-60 pero' solo 133 s in tutto). I tratti a sterzo grande sono quasi tutti con la bici ferma (parcheggio, manovra): li' IMU e camera non vedono.

## 3. (b) Errore vicino ai finecorsa e margine per lato
Grandezza: scarto in cui il valore vero supera la stima nella direzione vera, `|AMT22| - segno*stima` (positivo = la stima sottostima l'angolo vero, cioe' si lascerebbe sterzare oltre). Finecorsa veri epoca 18-23/12: **+-50,7 gradi** (6917/11534 su centro 9223, 0,02197 gradi/passo).

| insieme, velocita', angolo | secondi | p50 | p95 | p99 | max |
|---|---|---|---|---|---|
| tutti, v >= 1, >= 30 gradi | 130 | 1,7 | 11,3 | **17,0** | **24,5** |
| tutti, v >= 1, >= 40 gradi | 39 | 5,0 | 13,5 | 16,5 | 23,7 |
| PURO, v >= 1, >= 30 | 51 | 1,1 | 7,7 | 9,1 | **14,0** |
| PURO, v >= 1, >= 40 | 15 | 3,2 | 8,8 | 10,1 | 14,0 |
| tutti, 0,3 <= v < 1, >= 30 | 106 | -0,3 | 12,7 | 21,6 | **37,5** |
| tutti, 0,3 <= v < 1, >= 40 | 43 | 2,5 | 15,1 | 24,9 | 37,5 |
| v >= 2, >= 30 | 12 | 2,0 | 15,4 | 18,0 | 20,1 |

Letture:
- **v >= 1 m/s:** perche' il vero non superi mai il finecorsa servono **25 gradi per lato** (copre il massimo osservato 24,5 su tutti i giri) o **14-15 gradi se lo zero dell'AMT22 e' misurato a mano** (PURO). Margine prudente da proporre: **25 gradi per lato -> angolo massimo ~+-26** (~+-36 con zero misurato).
- **0,3 <= v < 1:** massimo 37,5 gradi: l'IMU qui puo' certificare solo ~|angolo| <= 13 gradi (50,7 - 37,5).
- **v < 0,3 m/s:** niente stima. "Tenere l'ultimo valore valido" e' **sbagliato**: dopo 1-3 s di cecita' il vero supera l'ultimo valore fino a 68 gradi (p95, a >= 30) e 77 (max); dopo 3-10 s 69 / 84. Velocita' di sterzata osservata (AMT22): mediana 0, p95 9,6, **p99 28,9, max 158 gradi/s**: in 1 s il manubrio puo' attraversare quasi tutta la corsa.
- **Dati scarsi, lo dico:** a >= 40 gradi e v >= 1 ci sono solo 39 s (15 s nel PURO) e **nessun campione oltre 2 m/s**; a 45-50,7 gradi quasi nulla (la zona dei finecorsa e' estrapolata: NON VERIFICATO sopra i ~45 gradi). E' un buco di dati come per la frenata forte: non lo tappo estrapolando.

## 4. (a) Rilevare l'AMT22 incoerente
Rilevatore: differenza d = AMT22 - stima, media esponenziale (tau T) sui soli istanti osservabili con v >= 1 m/s; allarme se la finestra e' osservabile per > 50% e |media| > X gradi. Poiche' la stima e' assoluta (yaw zero = angolo zero), vede anche un offset da dritto.

**Falsi allarmi** (episodi separati > 10 s), per ora osservabile:

| T, X | PURO (0,459 h) | CIRC (0,727 h) |
|---|---|---|
| 2 s, 15 gradi | 1 (2,2/h) | 6 (8,3/h) |
| **2 s, 20 gradi** | **0** | 3 (4,1/h) |
| 4 s, 20 gradi | 0 | 0 |
| 2 s, 30 gradi | 0 | 0 |
| 1 s, 15 gradi | 1 | 6 |

Con 0 eventi in 0,46 h il limite superiore al 95% e' ~6,5 falsi allarmi/ora osservabile: **il campione e' piccolo, non e' una garanzia**; tradotto in ore di giro "vere" (bici in moto a v >= 1) non ho di piu'. Origine degli allarmi CIRC non analizzata (probabili tratti a sterzo stretto e bassa velocita', e zeri ricavati dal giroscopio): NON VERIFICATO; non sono slittamenti noti.

**Slittamento sintetico** (gradino di offset aggiunto all'AMT22 in 109 punti di giri veri, 40 s di finestra, ritardo contato in secondi di moto osservabile dallo slittamento), soglia 20 gradi, T = 2 s:

| slittamento | rilevato in 5 s | in 10 s | in 20 s | ritardo mediano |
|---|---|---|---|---|
| 5 | 0% | 0% | 1% | |
| 10 | 0% | 0% | 1% | |
| 15 | 6% | 8% | 20% | 15 s |
| 20 | 80% | 93% | 96% | 1,7 s |
| 30 | 96% | 96% | 96% | 1,4 s |
| 45-90 | 100% | 100% | 100% | 1,4 s |

(con soglia 15: 15 gradi 93% in 10 s, 20 gradi 96%, ma falsi allarmi 2,2/h PURO e 8,3/h CIRC). Il ritardo minimo 1,4 s e' la finestra della media + il "serve il 50% osservabile" (T = 1 s non provata sul ritardo di slittamento). **Importante:** il ritardo conta dal momento in cui la bici va a >= 1 m/s: se l'encoder slitta a bici ferma si vede solo alla ripartenza.

**Casi veri del 23/12** (stessa soglia 15 gradi, T = 2 s, qui `X = 15` come da script):
- **Pomeriggio, dopo lo slittamento** (file 16:12 e 16:33; non esiste una epoca, uso lo zero del 21/12 come riferimento): alla prima ripartenza l'AMT22 e' a **67 gradi** (16:12) e **160 gradi** (16:33) dalla stima (che dice dritto, mediana -1,3 gradi); allarme **1,4 s dopo** l'inizio del moto in entrambi. Nei file 14:12 e 15:12 la bici non si muove mai (v = 0): li' l'incoerenza **non e' osservabile**.
- **Mattina 11:24:** AMT22 coerente per 150 s (differenza mediana 1,9 gradi), poi a ~658 s **salta di 50-60 gradi** mentre la stima non si muove: allarme a 659,3 s (circa 1,3-1,4 s dopo il salto). La camera conferma da sola: yaw camera vs IMU corr 0,92, errore camera-IMU p95 13 gradi, camera-AMT22 p95 63. **NON VERIFICATO** se l'AMT22 abbia davvero slittato o altro (manca la verita' a terra); il segnale e' compatibile con uno slittamento.
- Il caso di mezzo (slittamento lento dell'albero fra 14:12 e 16:12, 7168 -> 2265): la deriva cumulata e' enorme (> 60 gradi) quindi fra le ripartenze e' visibile; **ma una deriva lenta (< 1 grado/minuto) e' vista solo quando supera ~20 gradi**.

## 5. (c) Stima B: sola camera (campione piccolo)
`camera.py`: Shi-Tomasi + Lucas-Kanade fra fotogrammi consecutivi della camera sinistra (640x400, fascia alta dell'immagine, coordinate normalizzate con K e distorsione di `calib_asmile-001.20261202.json`), yaw = -mediana(dx)/dt, poi lo stesso kappa e la stessa mappa dell'IMU. La velocita' viene ancora dall'encoder ruota: "sola camera" = niente giroscopio e niente AMT22; non esiste una velocita' dalla camera da sola.

| giro | secondi v>=1 | corr yaw camera/IMU | guadagno | camera vs AMT22 med / p95 / p99 | IMU vs AMT22 | camera vs IMU |
|---|---|---|---|---|---|---|
| 22/12 16:00, zero fissato | 195 | 0,972 | 1,13 | 3,2 / 12,7 / 19,7 | 2,7 / 9,0 / 13,8 | 0,9 / 6,9 / 14,5 |
| 23/12 11:32 (anomalia) | 140 | 0,921 | 1,24 | 4,9 / 63 / 71 | 3,4 / 63 / 68 | 1,2 / 13,2 / 24,9 |

- Per velocita' (22/12): 0,3-1 m/s n = 27 (troppo poco); 1-2: med 3,9, p95 15,7; 2-9: 2,9 / 10,6.
- Il guadagno camera/IMU e' 1,13-1,24: la camera sovrastima un po' lo yaw (focale/distorsione); la mappa fittata sull'IMU non e' la sua, quindi l'errore camera qui sopra e' un po' pessimistico. Un fit proprio serve (NON FATTO: un solo giro pulito).
- **Costo:** 2,7 ms mediana (p95 3,2) per fotogramma sul Mac (solo tracciamento, decodifica esclusa). Sul Pi 5 **NON VERIFICATO**; stima prudente 3-6 volte piu' lento = 10-20 ms, dentro i 66 ms di un fotogramma a 15 fps, ma da misurare sul Pi.
- **Dove non vale:** da fermo, e sotto ~0,3 m/s, non c'e' ne' yaw ne' flusso; l'angolo di sterzo statico (manubrio girato a bici ferma) e' invisibile alla camera quanto all'IMU. Con sola camera il margine ai finecorsa non e' misurato oltre a questo campione: **NON VERIFICATO**, uso per prudenza almeno quello dell'IMU (25 gradi) piu' un margine per il guadagno (+10 gradi proposto, da misurare).

## 6. Proposta per una versione futura (non scritta, niente codice di bordo)
1. **Dove gira.** Il rilevatore IMU+ruota e' aritmetica a 50 Hz su segnali che il `sensor_hub` ha gia' nello stesso `t_ms` (IMU, encoder ruota, AMT22): va **nell'hub**, accanto alla lettura AMT22, senza dipendenze dalla visione. La stima camera (flusso) va in **Asmile** (ha i fotogrammi), come secondo livello quando l'IMU manca.
2. **Soglie.** Rilevatore: media 2 s, **soglia 20 gradi**, richiesto >= 50% osservabile nella finestra, osservabile = v >= 1 m/s. Allarme *latched*: resta fino a riazzeramento esplicito (isteresi da misurare: NON VERIFICATA).
3. **Primario e secondario discordano.** AMT22 comanda finche' e' coerente (D076.1 invariato: secondario mancante = segnala). Su allarme: buzzer; **i finecorsa passano alla stima**, con angolo massimo = 50,7 - margine: **~+-26 gradi con v >= 1 m/s** (margine 25; ~+-36 se lo zero dell'epoca e' stato misurato e ricontrollato da poco). Se v < 1 m/s con AMT22 incoerente: **tetto ~+-13 gradi** e niente sterzata verso l'esterno oltre l'ultimo valore coerente; da fermo con AMT22 incoerente la stima non esiste, quindi lo sterzo motorizzato **non deve muoversi** (come l'encoder KO oggi) finche' non c'e' un riferimento.
4. **IMU manca.** Camera + ruota con margine 25 + ~10 = ~35 gradi per lato => in pratica +-15 gradi: poco utile ma sicuro; **camere mancano: ci si ferma** (come oggi).
5. **Il vero secondario per la bici ferma.** Nessuna stima inerziale/visiva vede lo sterzo da fermo, che e' dove si trovano i grandi angoli. Per quella condizione servono finecorsa esterni o un secondo encoder (l'AS5047P sul motore VESC e' gia' previsto come `sorgente_angolo: vesc_encoder`): **NON VERIFICATO** che i log `vesc_tach` bastino; non l'ho analizzato. Lo propongo come prossimo passo reale.
6. **Per ridurre il margine servono dati:** giri con sterzo a fondo corsa (> 40 gradi) a 1-3 m/s, che oggi sono 39 s in tutto e nessuno sopra 2 m/s; un fit del guadagno della camera; piu' ore di giro con zero misurato (oggi 0,46 h PURO).

## 7. Limiti e cose NON VERIFICATE
- Date ricostruite da `mtime` per i file con orologio finto (2 controllati col GPS, il resto no).
- PURO = 28 minuti osservabili a v >= 1; falsi allarmi 0 su quel campione non sono una garanzia (limite 95% ~6,5/h).
- CIRC usa zeri ricavati dal giroscopio (circolare): offset ottimistico.
- Nessun campione sopra 4,6 m/s e quasi nessuno a v > 2 con angolo > 30 gradi.
- Niente verita' a terra dello sterzo vero: "errore" = differenza dall'AMT22, che puo' avere i suoi errori (cinghia, slittamento, zero) di qualche grado.
- Camera: un giro pulito + un caso anomalo; costo sul Pi non misurato.
- Il passo 1,15 m e' dal 3D; il guadagno colonna->ruota viene dal fit, non da una misura geometrica.
