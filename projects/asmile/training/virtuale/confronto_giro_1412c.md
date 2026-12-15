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

## 8. Risposte alle note di Daniele (15/12, registro risposte_daniele_session_20261214_181315, D028)
Dati: registro di Asmile (decisioni, oggetti tenuti e scartati, comandi), limiter (`attivo_*`: angolo, chi comanda), sensori (ruota, giroscopio, encoder sterzo), corse dello sterzo e fotogrammi guardati a occhio. Nessuna segmentazione.

| nota | cosa è successo (dati) | causa (comparto, regola) | correzione proposta |
|---|---|---|---|
| **18:14:57** muro, non ha frenato | Ripartito da 0 a 4 km/h verso il muro a 1,7-1,8 m. Asmile dice: B3 "si sta curvando" con k −0,02, poi A1 "muro 1,8 m lontano / non ancora contro (S2)", poi "libero". Servo 0-5°. I pezzi di muro al centro sono quasi tutti scartati (F10 traccia giovane, F4). Hai frenato tu a 18:14:57,1 (1,4 m/s²). | **regole**: O1 vuole il muro "fermo da ≥ 1 s", e A1/S2 lo chiama "lontano" perché a 1 m/s lo spazio di frenata è piccolo. **tracce/filtri**: F10/F4 sul muro al centro. | Muro (o ostacolo) **dritto** al centro del corridoio a ≤ 2 m in moto (> 0,3 m/s): frena subito, senza aspettare 1 s, con un minimo di 1,5 m davanti (D028.2). Il muro non passa da F10: è sfondo, non una traccia che deve maturare. |
| **18:22:19** muro e finestra con inferriate | Asmile ha frenato per primo (B3 → V1 → SG): servo 18 → 31 → 35°, da 4,8 a 0 km/h in 1,3 s, fermi a ~1 m dalla grata alle 18:22:18,4. Poi la ruota gira **all'indietro** per 3 m (18:22:19,5-24,5, encoder ruota che scende), mentre Asmile legge v = 0,6-0,8 m/s "avanti". Nei fotogrammi la grata scorre a ~1 m. | Frenata partita col muro a 2,1 m: tardi per la velocità del servo (sotto 31° quasi non morde). La retromarcia letta come marcia in avanti confonde regole e corridoio. | Rampa del servo più veloce fino al morso (vedi 9902: per ora lasciata com'è, da rivedere). La velocità con segno: retromarcia = nessuna regola di "avanti". |
| **18:22:49** dritti contro il muro | Da 18:22:47,6 a 48,5 (muro a 5,3 → 4,4 m, 8 km/h, manubrio −19°) Asmile dice "in curva, passaggio a sx" (B3/B4 allerta, sterzo tolto). A 18:22:48,9 B3 frena col muro a 3,9 m. Servo 27 → 34 → 41° (morde a 18:22:49,7) → 49°. Fermi alle 18:22:51. | **regole B3/B4**: in curva pensa che il muro esca dal corridoio, ma tu ti raddrizzi verso di lui (manubrio −19 → −2°). **attuatore**: morso 0,8 s dopo. | D028.2/D028.3: se il manubrio torna dritto e il muro resta al centro, è un muro DRITTO: frena subito, senza aspettare la "curva". Rampa più veloce. |
| **18:18:00** sterzo a sx tenuto troppo | B3 "cancello 5,9 m davanti in curva: sterza piano sx" mentre giravi già a sinistra (manubrio −14°, giroscopio +25 °/s). Corsa sx di 1,73 s a 26,6 A, BLOCCATO (tu tenevi). Poi a 18:18:03,8 B1 sx per un paletto a 7 m: altri 2,0 s a 23,6 A. | **regole B3/B1** (sterzo dove già giri, D025) + **attuatore** (spinge fino a 2 s contro di te). | In curva fatta bene niente sterzo (D025). Lo sterzo molla se non arriva in 0,3-0,6 s (D027, 9903 "ne parliamo"). B1 lontano (7 m a 10 km/h): niente. |
| **18:19:57** sterzo a dx su strada dritta | All'uscita di una curva a destra (manubrio +25 → +6°) S8 chiede 2,2° a dx. Corsa di 1,54 s a 11,8 A, finita con "VERSO SBAGLIATO" (tu raddrizzavi). Il manubrio resta +5,5-6° per ~1,3 s. | **regole S8** (margine dal muro all'uscita di curva) + **attuatore** (1,5 s prima di accorgersi che tu vai dall'altra parte). | Niente S8 all'uscita di curva quando il giroscopio dice che stai raddrizzando. Mollare in 0,3 s se il manubrio va dall'altra parte. |
| **18:18:07** fermato invece di rallentare, in ritardo | B3 "muro 3,9 m in curva, niente passaggio: frena fino a fermi" a 18:18:05,3, quando paletti e muro erano già di lato. Poi X1/P5 per persone **sulle strisce di lato**. Servo fino a 44°, da 8,3 a 2,5 km/h. | **regole B3** ("frena fino a fermi" senza guardare che la curva allontana) + **X1** (persone di lato, non nel corridoio). | D028.3: giudicare il muro nel tempo (si avvicina o si allontana), rallentare prima e rilasciare quando la curva allontana. X1 solo se la persona è nel corridoio o ci entra. |
| **18:21:34** fermato senza motivo | O1 "muro 4,0 m al centro" in una curva a destra (manubrio +15°, giroscopio −21 °/s). La frenata resta "tenuta" 1,3 s con "causa sparita": servo 28 → 45° e rilascio lento (45 → 37 → 29°). Da 7 a 0 km/h. | **regole O1** (muro della curva preso come "al centro") + **tenuta** dopo che la causa è sparita + rilascio lento del limiter. | La tenuta vale solo finché l'ostacolo resta nel corridoio (D028.4). Sparita la causa: rilascio subito. Fra i paletti: solo rallentare un poco. |
| **18:25:25** fermato vicino alle auto parcheggiate | O1 "veicolo 6,3 m al centro", poi **E1 emergenza** "veicolo 5,2 m" e SG, servo 50°, da 9,3 a 0,8 km/h, mentre giravi a sinistra (manubrio −17°, giroscopio +25 °/s). Nei fotogrammi il corridoio giallo rigiocato passa a sinistra delle auto, ma a bordo le auto risultavano "al centro" (xr da −0,45 a +0,60). | **corridoio**: a bordo, in quell'istante, il corridoio era più dritto del tuo percorso: è curvo solo a breve distanza e a 5-6 m è già quasi dritto. Da verificare col rigioco. | Usare la curvatura che tieni (giroscopio + manubrio, stabile da ≥ 0,5 s) su tutta la distanza di frenata. Auto parcheggiate di lato al corridoio curvo: rallentare e tenere la direzione, mai E1 (D028.4). |
| **18:25:34** quale "veicolo che entra di lato" | Auto parcheggiata a destra (xr +1,03…+1,98, 3,6-4,9 m). C6 la vede "muoversi verso di noi a 0,5 m/s" perché il bordo visibile dell'auto si sposta mentre le passi accanto (+1,34 → +1,03). Frenata 18 → 44°, da 10,8 a 4,9 km/h; tenuta anche dopo "libero" (44° alle 18:25:36). | **tracce/C6**: moto laterale finto. Il bordo di un oggetto fermo che cambia mentre gli passi accanto non è moto proprio. In più la tenuta. | C6 solo se l'oggetto si muove anche lungo la strada in modo diverso da noi (parcheggiato = −v) e la velocità laterale regge 0,6 s su punti stabili. Mai frenate forti per moto laterale senza conferma, soprattutto con un'auto dietro. |
| **18:19:06** persone che convergono vicine | Ripartivi dallo STOP (0,5 → 2,3 km/h). Due persone passano davanti da sinistra a 0,6-1,7 m. Sono tutte scartate: F3 (troppo strette), F4, F8 ("persona a terra": la testa è fuori dall'immagine, quindi sembra bassa), F10. Asmile resta in allerta B1/P1. Ti sei fermato tu a 18:19:07. | **filtri F3/F4/F8** e **tracce F10** sulle persone vicinissime; nessuna regola "converge vicino". | D028.1: persona o ostacolo che entra nel corridoio entro ~2 m = EMERGENZA anche a passo d'uomo. F8 non deve valere se la persona è tagliata in alto (vicina). Entro 2 m le persone non devono aspettare F10. |
| **18:21:06** auto che entra nel corridoio | Auto da sinistra coi fari accesi: prima letta come "muri 4,3" (abbagliamento), poi "veicolo" a 0,6-2,2 m, scartata F3. Asmile in allerta (B1 palo, S8). Tu eri già fermo a 18:21:06,3. **Tempi**: la catena di Asmile ci mette ~0,18 s dalla foto al limiter, più 0,5-0,7 s perché il servo morda: ~0,7-0,9 s in tutto. A 3 km/h servono ~1,1 m per fermarsi, quindi l'emergenza deve partire con l'auto a ≥ 1,5 m dal corridoio. | **segmentazione/distanza** (fari: auto letta come muro e a distanza sbagliata) + **filtro F3** sui veicoli vicini. | D028.1: veicolo che entra nel corridoio = E1. F3 non deve scartare un veicolo che si avvicina coi fari. Abbagliamento = zona incerta: frena dolce se c'è moto verso il corridoio. Tempi da guardare insieme (nota tua). |
| **18:21:50** «per poco la metto sotto, ho anche impuntato» | 16314,87-16316,04: **Asmile muto 1,2 s** (sensor_hub fermo 0,38 s, poi riammissione di 1 s). La signora era già vista a 3-4 m, ma scartata (F10/F8, letta come "muro 7,2 m"). Asmile decide di frenare a 2,4 m, ma la richiesta non parte perché è muto. Parte solo a 1,8 m (16316,1, SG) e poi E1 a 1,3 m. Il servo sale 2 → 25° in 0,5 s. A 16316,75 freni forte tu: la ruota decelera a 3-4,3 m/s² (impuntata) e l'**anti_impuntata del limiter rilascia il freno di Asmile** (25 → 13 → 0°). | **infrastruttura** (sensor_hub che si ferma ogni 31 s → ombra) + **filtri/tracce** + **attuatore** (rampa); l'impuntata l'ha fatta la tua frenata, l'anti_impuntata ha tolto quella di Asmile. | Sistemare il fermo del sensor_hub (fsync fuori dal ciclo di lettura) e accorciare la riammissione dall'ombra. Persona che entra = E1 (D028.1). Anti_impuntata: modulare (scendere di qualche grado e ripartire), non rilasciare a 0, e non scattare quando la frenata forte è la tua. |
| **18:22:33** il cestino: ha frenato Asmile o tu? | **Tutti e due, prima Asmile**: E1 emergenza per il bidone a 3,8 m alle 18:22:30,1. Il servo arriva a 32° alle 18:22:30,7 e a 40° alle 18:22:31,1. Alle 18:22:31,1-31,6 freni anche tu (2,3 m/s²). Fermi alle 18:22:32,7. Intanto B4 spingeva lo sterzo a sx per 2 s a 15 A. | Asmile giusto, ma morde ~1 s dopo la richiesta, anche in emergenza (la rampa vale pure lì). | In emergenza il servo deve andare al morso senza la rampa lenta (tetto 50° invariato). Sterzo: mollare in 0,3-0,6 s. |
| **18:19:16** muro in curva, frenato mentre la curva allontanava | V1 "varco 0,81 m < 1,10 a 5,3 m": il muro della curva letto come varco stretto. Poi tenuta 1,2 s con "causa sparita": servo fino a 41°, da 10,3 a 3,6 km/h, mentre giravi a destra (manubrio +11°). | **regole V1** (varco calcolato col corridoio dritto) + **tenuta**. | D028.3: in curva, guardare il muro nel corridoio curvo e nel tempo: se si avvicina, rallentare PRIMA della curva; se la curva lo allontana, rilasciare. V1 col corridoio curvo. |
| **18:25:51** paletti: giusto ma in ritardo | Primo paletto visto a 6,9-7,2 m alle 18:25:50,5, ma F10 (traccia giovane). Frenata O2 alle 18:25:51,3 col paletto a 4,9 m. Servo 21 → 36 → 44°, morde a ~18:25:52,0. **Ritardo**: 0,8 s di traccia + 0,7 s di servo = **~1,5 s, ~4 m a 10 km/h**. Sterzo sx 2 s a 11,6 A. | **tracce F10** + **attuatore** (rampa). | Paletto al centro visto 2 volte in 0,3 s: niente attesa, rallenta subito (D028.5: "solo un po' prima"). Rampa più veloce fino al morso. |

## 9. Correzioni per la v1.2.7, per comparto
- **Infrastruttura (prima di tutto)**:
  - sensor_hub che si ferma ogni ~31 s per 0,15-0,63 s: fsync in un thread di scrittura, misurato sul banco con la camera che registra;
  - riammissione dall'ombra < 1 s quando il hub riparte;
  - velocità con segno (retromarcia ≠ avanti).
- **Segmentazione/distanza**:
  - persone di notte oltre ~7 m (18:18:17, 18:20:44) da imparare con la testa separata (D021);
  - auto coi fari letta come muro e a distanza sbagliata (18:21:06);
  - il muro al centro molto vicino deve diventare oggetto (18:14:47-57).
- **Filtri**:
  - F8 non vale per persone tagliate in alto (vicine);
  - F3/F4 non scartano persone o veicoli che entrano nel corridoio entro ~2 m;
  - muro e sfondo al centro non passano da F10/F4.
- **Tracce**:
  - entro 2 m e per i paletti al centro, niente attesa F10;
  - C6 con moto proprio vero (parcheggiato = −v), non il bordo che cambia mentre gli passi accanto (18:25:34).
- **Corridoio**: a bordo usare la curvatura stabile (giroscopio + manubrio) su tutta la distanza di frenata, e verificare col rigioco il corridoio "dritto" delle 18:25:25.
- **Regole**:
  - D028.1: ostacolo che converge vicino = E1, anche a passo d'uomo e in ripartenza;
  - D028.2: muro/ostacolo dritto al centro a ≤ 2 m = frena subito (O1 senza aspettare 1 s, A1/S2 non "lontano" sotto 2 m);
  - D028.3: B3/V1 giudicano il muro nel tempo, rallentano prima della curva e rilasciano quando la curva allontana; manubrio che torna dritto col muro al centro = muro dritto;
  - D028.4: la tenuta vale solo con la causa ancora nel corridoio; X1 solo se la persona è nel corridoio; mai fermare accanto alle auto parcheggiate o fra i paletti, al massimo rallentare e tenere la direzione;
  - D028.6: persona al centro lontana = rallentare e passare piano;
  - sterzo: niente B3/S8 in curva fatta bene o all'uscita di curva (D025), niente B1 per ostacoli lontani.
- **Attuatore freno** (decide Daniele: 9902 "lascia così" per la frenata del gruppo):
  - proposta: in emergenza (E1) servo al morso senza rampa lenta, tetto 50° invariato;
  - anti_impuntata che modula invece di rilasciare a 0;
  - rilascio rapido quando la causa sparisce.
- **Attuatore sterzo (D027)**:
  - mollare se il manubrio non arriva in 0,3-0,6 s o va dall'altra parte (il tempo è da decidere con te: 9903 "ne parliamo");
  - nessuna spinta oltre l'arrivo;
  - verso sbagliato solo oltre ~1,5°;
  - modello dell'attuatore dalle 25 corse libere e dalle 26 lunghe;
  - più distanza dai muri (9903).
