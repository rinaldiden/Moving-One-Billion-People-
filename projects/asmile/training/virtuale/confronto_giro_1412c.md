# Giro delle 18:13 del 14/12 (Asmile v1.2.6 su #001) — cosa dice il maestro a Daniele

## In breve, per Daniele

- **Il freno adesso arriva sempre**: 85 frenate chieste in moto, tutte ricevute dal limiter, nessun passaggio alla riserva in marcia. In 9 delle 14 fermate del giro ti ha fermato Asmile senza che tu frenassi (furgone 18:18:38, STOP 18:18:54, signora 18:24:10, persone 18:25:03, auto 18:25:24...); in altre 4 frenava lui e tu hai aggiunto.
- **Quelle perse (muri e persone), guardate a occhio sui fotogrammi: 5 vere**, tutte da cause diverse dal corridoio e dall'encoder:
  1. **18:21:50 signora che entra da destra** (PERSA, hai frenato tu): Asmile era **muto 1,2 s** perché il sensor_hub si è fermato 0,4 s. Prima l'aveva scartata (traccia giovane F10, "persona a terra" F8, poi letta come muro a 7 m). Ha frenato solo a 1,3 m, dopo di te.
  2. **18:14:47 muro davanti a 1,5-2 m a 4 km/h** (PERSA, hai frenato tu): il muro al centro **non diventa oggetto** (pezzi scartati F10/F4, letti come animale/persona); restano solo i bordi a ±0,66 m, fuori dal corridoio. **Il salto dell'encoder non c'entra**: è venuto prima, a 1 km/h, ed era un movimento vero (vedi sotto).
  3. **18:20:44 gruppo di persone e bici fermo al centro** (TARDI): di notte Asmile le vede solo a ~7 m, e il freno morde 0,5-1 s dopo la richiesta. Hai frenato anche tu.
  4. **18:18:17 persona che cammina al centro a 8-12 m** (NON VISTA): nessun oggetto persona; andava almeno rallentato.
  5. **18:17:40 muro in curva** (DUBBIO, curva fatta bene): la frenata B3 c'era ma è stata tagliata dallo stesso buco del sensor_hub.
- **Per comparto** (le 5): ombra per il sensor_hub fermo 2 · segmentazione/distanza di notte 2 · oggetti/filtri/tracce 1 (+ in parte la 1) · freno che morde tardi 1 (in parte la 3) · corridoio/encoder 0 · regole 0. Una frenata di troppo: 18:26:13 (O1 a 40° per il muro in fondo a un vicolo che gira: per D026 bastava rallentare).
- **Il sensor_hub si ferma ogni ~31 s** (0,15-0,63 s, 17 volte; c'era anche alle 16:38). Ogni volta Asmile va in ombra 1-1,4 s (14 volte, 9,3 s in moto). È la causa più grave del giro. Ipotesi da verificare: la scrittura su disco ogni secondo (fsync) del sensor_hub resta bloccata quando il kernel scarica sulla SD i video (lo fa ogni 30 s).
- **Freno lento a mordere**: dalla foto al limiter servono 183 ms in mediana (128 + 55; p95 ~240 ms, oltre i 200 di D023). Poi il servo impiega **540 ms in mediana** (fino a 1,2-2 s) per arrivare al morso, perché sopra 25° sale a 16,7°/s. Quando frena forte (45-50°) dà 1,3-1,6 m/s²: in 5 frenate hai aggiunto tu la tua parte (2,0-3,0 m/s²).
- **Sterzo (D027)**: quando nessuno lo tiene **arriva bene**: 25 corse su 56, 0,34 s in mediana, 0,3° oltre, poi molla. Le altre: **non arriva (18) o arriva troppo poco (11)**, perché spinge fino a 2 s a 10-27 A contro di te (17 volte). In tutto sono 50 s di motore su 64 in queste corse lunghe. Ci sono anche 4 "arrivato ma continua a spingere", 1 "troppo" e 7 corse fermate subito ('VERSO SBAGLIATO'): nei primi cicli il motore fa sempre ~104 passi (1,0°) all'indietro, cioè uno scatto del motore e non te.
- **Encoder del muro (18:14:44)**: **non è un salto dell'encoder.** Il manubrio è girato davvero a destra di ~25° per 1,5 s a 1 km/h. Lo dicono l'encoder, il contagiri del motore (stesso rapporto di tutto il giro, -75 contro -78 passi/giro, corr. 0,995), il giroscopio (-4/-6 °/s, atteso 6) e la camera, che gira a destra. Poi torna a +5° (il giroscopio dice ~1°) e da fermo torna a 0. Lo chiedo nel dubbio 9900.
- **Pi**: carico medio 5,6 su 4 core (max 6,8), Asmile 222% di CPU, 68 °C al massimo, una volta sola a 1600 MHz. On-check ok (av_vivo 100%, promossa). Memoria del backup ferma (56 → 56,4 MB). Passaggi alla riserva in marcia: **0** (2 all'avvio, da fermo).

**Dubbi per te: 4** → http://localhost:8765/casi/session_20261214_181315/dubbi.html · **Video completo del giro con note**: http://localhost:8765/casi/session_20261214_181315/rivedi.html · Archivio: episodi.html

---

Generato da `training/virtuale/confronto_giro_1412c.py tratti|analisi|perse|pagina`, `rivedi_giro_1412c.py`, `episodi_giro_1412c.py`, `dubbi_giro_1412c.py`
(dati locali in asmile-loggers/_maestro_giro_1412c/, mai su git). Niente segmentazione su questa sessione (Daniele 14/12): il maestro ha guardato
a occhio **~290 fotogrammi**: 196 a passi di 3 s in tutti i tratti in moto, più tutti gli episodi di muri e persone e il caso del muro. I giudizi per secondo sono in
`_maestro_giro_1412c/giudizi_maestro.json` e nella riga MAESTRO di rivedi.html. Pi solo letto. Sessioni di officina non toccate.

## 1. Dati scaricati (sha256 verificato)
- Sessione `session_20261214_181315` (video_left/right 530 MB ciascuno, frames/pts): sha256 uguale a quello calcolato sul Pi. I video sono quelli già
  scaricati dal pull automatico (`loggers/pull_from_loggers.py`), ricontrollati e collegati in `asmile-001/session_20261214_181315/`.
- Registri in `asmile-001/giro_20261214_1813_registri/` (SHA256SUMS.txt): asmile/sterzo_20261214_181315, limiter_v3 attivo/avoid_collision/
  avoid_collision_backup/brake_elector_20261214_181314, avoid_collision/speedlimiter_20261214_181314, on_check v1.2.6, carico_20261214_181216, sensors e
  actuators_20261214_175012, vesc sterzo_asmile(_loop)_20261214_181315, switch_reg, ombra_giro.log, prova.json. carico e sensors erano ancora in scrittura:
  scaricata una copia a lunghezza fissa, con l'sha di quella stessa lunghezza.
- Giro: ON 18:13:11, OFF 18:27:08. 4 tratti in moto, 9,8 min su 14.

## 2. Freno
- Richieste in moto (v ≥ 0,5 m/s): **85** (SG 20, O1 16, P5 11, B3 10, O2 9, V1 7, C6 6, L1 2, P3/C1/E1/P1 1); ricevute 85; servo ≥ 35° in 37.
  Il limiter vince su 3767 righe, la precarica su 7208.
- Latenza per richiesta (righe `latenza_richiesta`, 46 in moto): foto→decisione p50 128 / p95 165 / max 186 ms; decisione→limiter 55 / 74 / 82 ms;
  limiter→comando 0 ms; **comando→morso 540 / 1160 / 2000 ms** (dal servo a 0°: 500 ms; da 5-20°: 740 ms). 3 richieste non hanno morso.
- Frenate tue (decelerazione oltre quella che dà il freno di Asmile a quell'angolo: 20-30° ≈ 0,36, 30-35° ≈ 0,9, ≥ 35° ≈ 1,3 m/s², misurate su questo giro): 9.
  - 18:14:48: muro, persa. 18:21:52: signora, persa.
  - 18:20:15, 18:20:33, 18:20:51, 18:22:31: Asmile frenava già a 41-48°, tu hai aggiunto la tua parte (2,0-2,3 m/s²): la frenata era giusta ma debole (come 9803).
  - 18:19:50: 12,6 → 7,6 km/h, curva. 18:14:57 e 18:22:02: manovre a 4 km/h.
- **Frenate perse o tardi per muri e persone**. Ricerca automatica (`perse`, oggetti di Asmile anche scartati, contro il corridoio vero largo 1,30 m; un muro conta
  solo se taglia il centro del percorso vero ±0,30 m) → 15 candidati. Guardati a occhio: **5 veri** (sopra). Gli altri 10 non sono frenate perse:
  - muri di lato nei vicoli e bici parcheggiate;
  - persone finte scartate a ragione: F6 alle 18:20:37, F3/F5 alle 18:22:17-58, che erano transenne, panchine e bidoni;
  - manovre a 3-4 km/h.

| ora | cosa | v | Asmile | causa (comparto) |
|---|---|---|---|---|
| 18:14:47 | muro davanti 1,5-2 m | 4 km/h | "libero", nessuna frenata; hai frenato tu | oggetti/filtri/tracce: muro al centro non tenuto (F10/F4, "animale/persona"), solo i bordi a ±0,66 m |
| 18:17:40 | muro in curva 4,3 m | 7-11 km/h | B3 chiesta, servo 21-27°: tagliata | ombra (sensor_hub fermo 16064,5) — dubbio: per D020 la curva era fatta |
| 18:18:17 | persona al centro 8-12 m | 11 km/h | niente (mai vista) | segmentazione/distanza di notte |
| 18:20:44 | gruppo al centro 8-10 m | 9-10 km/h | vista a ~7 m, SG a 18:20:49,6, servo 12→39° in 1 s; hai frenato anche tu | segmentazione/distanza di notte + freno lento a mordere |
| 18:21:50 | signora che entra da destra a 3 m | 7 km/h | F10/F8 + "muro 7,2 m", poi MUTA 16314,87-16316,04; frena a 1,3 m; anti_impuntata la rilascia quando freni forte tu | ombra (sensor_hub) + filtri/tracce |

## 3. Il sensor_hub si ferma ogni ~31 s
Buchi nei dati del sensor_hub (dt > 150 ms): 15845,8 · 15877,2 · 15908,4 · 15970,7 · 16002,0 · 16064,5 · 16095,6 · 16127,0 · 16158,3 · 16189,4 · 16252,2 · 16283,4 ·
16314,6 · 16408,1 · 16532,1 · 16595,0 · 16626,2 s (lunghi 156-628 ms). Passo **31,2 s**, uguale nel giro delle 16:38 (10235,9 · 10267,2 · 10298,4 · 10329,6).
Con il hub fermo più di 0,2 s, Asmile entra in ombra dichiarata (muto per il limiter) per altri ~1 s di riammissione: 14 volte, 9,3 s in moto, con 8 frenate
non mandate in moto (B3 ×5, SG ×3). `avoid_collision` chiude il giro con 38611 timeout I2C.
**Proposta (tecnica, la faccio provare io)**: togliere l'fsync dal ciclo che legge i sensori (lo fa un thread di scrittura) e misurare i buchi sul banco
con la camera che registra. In alternativa, abbassare la soglia di riammissione dell'ombra da 1 s quando il hub riparte.

## 4. Sterzo (D027)
56 corse col motore mosso (su 59):

| giudizio | corse | com'è andata |
|---|---|---|
| giusto | 25 | parte in 0,03 s, arriva in 0,34 s (p90 1,1), 0,3° oltre (p90 0,6), 6 A di picco, poi molla |
| non arriva | 18 | spinge fino a 2 s |
| troppo poco | 11 | arriva sotto metà |
| tenuto troppo | 4 | arrivato, continua a spingere fino a 2 s mentre il manubrio torna indietro |
| troppo | 1 | 1,8° oltre |

- Corse ≥ 1,5 s: **26**, con 15 A di picco in mediana (p90 23) e il 68% dell'angolo chiesto. 17 volte eri tu che tenevi il manubrio. Fanno 50 s di motore sui 64 totali.
- **'VERSO SBAGLIATO' (7)**: sempre ±102-106 passi = 1,0° (≈ 1,3 scatti del motore) nei primi cicli. È lo scatto all'indietro all'avvio, non te.
- Il giroscopio conferma le corse giuste: correlazione 0,61, stesso segno in 22 su 25.

**Come comandarlo (proposta)**. È già un controllo di posizione che va al bersaglio e molla ("SUPERATO: mollo"). Mancano tre cose:
1. Se in 0,3-0,6 s il manubrio non si muove (< 2 °/s) con più di 8 A, sei tu che tieni: **molla** subito invece di insistere 2 s (dubbio 9903 per il tempo).
2. Arrivato, rilascia. Se il manubrio torna indietro, al massimo un secondo colpo breve, mai una spinta lunga.
3. Verso sbagliato solo oltre ~1,5° (150 passi) o dopo i primi 0,1 s, così lo scatto del motore all'avvio non ferma le correzioni buone (rivede D025.2).

**Modello dell'attuatore**: sì, serve, e da questi dati si può già fare. Si stima dalle 25 corse libere: tempo morto ~0,03 s, risposta del primo
ordine a ~15 °/s (6-20) con ~6 A, attrito/stacco, scatto all'avvio di 1 grado. Dalle 26 corse lunghe: quanta corrente ci vuole per vincere la tua mano. Con il
modello, Asmile sceglie la corrente per arrivare in 0,3 s e capisce subito quando non arriva perché lo tieni tu.

## 5. Il caso del muro (18:14:43-49)
| ora | v m/s | encoder | manubrio | contagiri VESC | manubrio dal contagiri | giroscopio − deriva |
|---|---|---|---|---|---|---|
| 18:14:44.0 | 0,20 | 7748 | +0,7 | 31 | — | +0,3 |
| 18:14:44.8 | 0,24 | 10316 | +25,7 | -2 | +25 | -3,5 |
| 18:14:45.7 | 0,29 | 10300 | +25,6 | -3 | +25 | -4/-6 |
| 18:14:46.6 | 0,50 | 8172 | +4,8 | 26 | +4 | ~-1 |
| 18:14:49 (fermo) | 0 | 7740 | +0,6 | — | — | — |

Contagiri del motore e encoder si muovono insieme (-75 passi per scatto, come i -78 di tutto il giro). Il giroscopio vede la virata a destra e la camera
gira. **Conclusione: il manubrio ha girato davvero**, a passo d'uomo, poco prima che tu ripartissi verso il muro. La frenata persa delle 18:14:47
viene dagli oggetti (punto 2), non dal corridoio.

## 6. Pi, on-check, riserva
- On-check v1.2.6 delle 18:14:54: ok, il limiter legge Asmile (av_vivo 100%), promossa, sterzo del master ON.
- Carico nel giro: load1 mediana 5,58, max 6,81; 68,3 °C al massimo; 1600 MHz una volta su 836 campioni. CPU mediana: Asmile 222%, avoid_collision_backup 18%,
  sterzo_asmile 11%, avoid_collision 10%, brake_elector 9%, sensor_hub 7%.
- Brake elector: 2 passaggi, tutti all'avvio (0→2 "avvio_senza_master", 2→1 ritorno). **In marcia: 0.**
- Memoria del backup: 56,0 → 56,4 MB (max 57), ferma.

## 7. Pagine
- Video completo con note: http://localhost:8765/casi/session_20261214_181315/rivedi.html. Contiene la camera di Asmile con gli oggetti tenuti, il corridoio giallo
  e quello verde, e le righe ASMILE / DANIELE / MAESTRO. La striscia è rossa dove il maestro dice sbagliato, gialla dove ha un dubbio, verde dove è giusto, grigia
  dove non ha guardato. Le note si salvano con frenata = 2000000 + decimi dal via. Il salvataggio è stato provato con una nota di prova, poi cancellata dal registro.
- Dubbi (4, numeri 9900-9903): dubbi.html. Archivio: episodi.html.
