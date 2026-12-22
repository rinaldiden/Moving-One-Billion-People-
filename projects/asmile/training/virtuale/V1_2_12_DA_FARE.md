# Asmile v1.2.12 — da fare (aperto il 21/12/2026)

| # | cosa | decisione | stato |
|---|---|---|---|
| 1 | Sterzo fino a 45 gradi e 60 gradi/s sotto 8 km/h (ruota); sopra 20/20 | D055 | PRONTO, da provare (21/12 sera, maestro GUIDA): regole + asmile/sterzo.py + servizio + esecutore (copia privata asmile_v1_2_12), 0 sterzate oltre 20 sopra 8 km/h nel rigioco; margine fino a 30 (default da confermare). Restano banco a 45 gradi e mock. `v1_2_12_guida/RAPPORTO.md` |
| 2 | Zero dello sterzo controllato nei primi rettilinei: fuori di 5 gradi = sterzo non comanda + buzzer | D057 | DA FARE (non e' del lavoro guida: controllo dello sterzo) |
| 3 | Cordoli/marciapiedi/bordi come ostacoli (D056) | D056, Daniele 21/12 | NON PRONTA (22/12 03:39): notte con 5 allenamenti + P0, criterio scritto prima: ri21 (0,56), ri21b (0,54/0,47), P0 geometria (0,005/0,185), P1 (0,52), P2 (0,51) contro >= 0,75 sul cordolo del parchetto; nessuna candidata, Asmile in uso resta. Strade rimaste: P3 (+16% ms, decide Daniele) o etichette sul cordolo lontano. `training/segmentation/rete_intera_20261221/RAPPORTO.md` |
| 4 | Orologio vero all'avvio (niente sessioni 20261030_1800xx) | già promesso | DA FARE (non e' del lavoro guida: avvio/GPS) |
| 6 | Lontano dai muri con più decisione: correzione proporzionale al margine mancante, prima e tenuta | D058 | PRONTO, da provare: gradi dalla cinematica (p50 10,6 -> 7,7 al 10:03), prima dal muro a 4-8 m, tenuta col lato ricordato 2 s. `v1_2_12_guida/RAPPORTO.md` |
| 7 | Lo scarto motore/manubrio non ferma la corsa (porta al target) | D059 | PRONTO, da provare (copia privata): stop "oltre il gioco" 43 -> 1 sui 4 giri; banco VESC finto verde. `v1_2_12_guida/RAPPORTO.md` |
| 8 | Niente ping-pong fra due muri: centro del varco, limite dal margine opposto | D060 | PRONTO, da provare: discesa 16:55 37-49 s ping-pong 2 serie -> 0 (test); altrove giro aperto 11 -> 9, semichiuso da guardare sul mock. `v1_2_12_guida/RAPPORTO.md` |
| 9 | Strisce: niente fermata se non c'è nessuno | D061 | GUIDA FATTA: vernice mai ostacolo + X1 persona di lato che non entra; 883/1047 s erano righe del vecchio percorso in ombra (servo 0). `v1_2_12_guida/RAPPORTO.md` |
| 10 | Stop: vederli tutti (banco) e fermarsi alla linea | D062 | GUIDA FATTA (rallenta della linea mai sotto 4,3 km/h; tabella stop dei 4 giri nel rapporto); VISTA IN CORSO (21/12 sera): etichette del maestro rifatte con D064 (10:03: da 11 "stop" di cui 9 strisce a 7 stop veri; 16:55 fondo discesa preso; freccia 740-744 s = negativo), stop nel set della rete intera solo se confermato (SAM 3 71 -> 27 fotogrammi), criterio stop del giudizio alzato prima degli esami (>= 5/10 sul banco, falsi <= 3); numeri stanotte (rete intera) e dopo (testa stop, `dopo_notte.sh`). `v1_2_12_guida/RAPPORTO.md`, `../segmentation/stop_semaforo_20261221/RAPPORTO.md` |
| 11 | Semaforo: quale lampada è accesa (camere mono) + regola | D063, D069 | REGOLA PRONTA (`guida_v1212.semaforo_d069`, D069: verde = niente frenata per la linea, rosso = stop, arancione = dolce; senza testa firmata la linea col semaforo presente al massimo rallenta; dopo il verde un veicolo che va via non fa frenare; evento di oggi da indicare in `v1_2_12_guida/evento_verde_d069.json`; ingresso st['semaforo']); VISTA: metodo pronto senza testa (lampada accesa nel corpo + due camere + tempo, 0,06 ms), ma sui video di #001 un solo incrocio confermato (14 fotogrammi, solo rosso, 0 sbagliati): troppo pochi; serve un giro dei 4 semafori di Tirano (5 passaggi ciascuno, cielo coperto). `../segmentation/stop_semaforo_20261221/RAPPORTO.md` |
| 12 | Le altre cose che nota il maestro (cercatore) | 21/12 | GUIDA: letti i P1 del cercatore 10:03 (37, 41, 108, 387, 883, 1047, 1344 s): solo l'albero era di guida (frena a 388,4 s), gli altri sono bici ferma, ombra o segmentazione. `v1_2_12_guida/RAPPORTO.md` |
| 13 | Frenate evitabili (maestro GUIDA): SG segue chi cammina invece di fermarsi; frenata fissa tenuta mollata se "il corridoio passa"; conferma di 1 fotogramma dopo "passa"; albero D020 vicino | D020, Daniele 21/12 sera | PRONTO, da provare: 0 frenate giuste perse sui 4 giri (test). `v1_2_12_guida/RAPPORTO.md` |
| 14 | Risposte ai dubbi della guida: albero prima (pezzi F10 confermati dalla zona), sterzare si'/frenare solo se il corridoio non passa, SG segue chi si allontana / si ferma per chi resta, muro 16:57, niente tetto fisso 30 | D064 | GUIDA FATTA, da provare: albero 385,4 s, muro 16:57 86,9 s (prima 88,1), 958,7/1012,1 s senza frenata, 0 giuste perse (28 test). Freccia vs STOP (10:15:32) e linea trasversale solo-corsia (16:55 fondo discesa) = VISTA. `v1_2_12_guida/RAPPORTO.md` |
| 15 | Fotogrammi mancanti nel video (anello D030: coda letta 0 durante la scrittura di `struct`, anello "pieno" da vuoto; 10:03 right 12 fotogrammi a 419,5 s, 16/12 e 19/12 idem, 18/12 anche 3 righe di registro) | 21/12 sera | PRONTO, da provare (PASSA PARZIALE asmile-anomalie 21/12): `anello.py` con letture/scritture a 8 byte senza struct + coda/testa mai in discesa + controllo di coerenza (coda <= testa, salto <= capienza, altrimenti si tiene il valore precedente; strappo iniettato in prova: OK). **CONDIZIONE DEL DEPLOY**: atomicita' dell'8 byte su Pi 5 / Python 3.13 NON VERIFICATA, da provare sul mock aarch64 con un giro >200 s di video (testa oltre la capienza) con persi = 0 su anello video e registro; vecchio 542 scartati, corretto 0 nella prova a 2 processi; mock scrittura prima del deploy. `agents/rapporti/fotogrammi_001_20261221.md`, `pi/autonomous/proposte/fix_anello_zero_20261221/` |
| 15 | Negativi del freno del maestro (121 casi "Asmile frena, Daniele no"): giudizio e test leggono decisioni_maestro.jsonl; regola _d065 (curva che entra, manovra < 5 km/h, piano/vetro, muri/paletti lontani, passaggi stretti) | D065 | GUIDA FATTA, da provare: negativi frenati 56 -> 26 su 121, 0 frenate giuste perse, D064.4 intatte; restano B3 D020 a curvatura costante. BIS (31 tolte al 10:03): rimesse le 4 giuste (103,4 / 1038,8 / 1041,9 / 1340,5 s: varco < bici frena, palo 1,7 s, veicolo che si muove mai fermo); negativi 80 -> 32 su 145. `v1_2_12_guida/RAPPORTO.md` |
| 16 | Risposte di Daniele ai gruppi/muri/altri | D067 | GUIDA FATTA, da provare: tolta la regola "manovra" (frenata dolce sotto 5 km/h), muri dati per liberi ora frenano (F5 dalla zona, muro al centro anche piano, L1 non toglie una frenata protetta), P5 frena solo se la Persona entra davvero nel percorso (13 -> 1 frenate nuove, 1071,3 s resta), correzione muri in 1 s; negativi confermati 33 -> 17 su 79, 0 giuste perse, 38 test. `v1_2_12_guida/RAPPORTO.md` |
| 17 | Rilascio dopo la fermata a zero (frena-riparti-frena) | D068 | RIMANDATO: Daniele «non scegli niente ora», decide classe per classe dopo i video (`v1_2_12_guida/fermate_a_zero.md`); nella guida non c'e' |
| 18 | Ultime risposte: auto contro nel vicolo, Persona verso la bici, auto in retromarcia = frenare; "Daniele frena, Asmile no"; stop 129 s | D070 | GUIDA FATTA (21/12 notte): frenano 544-548 s, 287-290 s, 984-995 s (la regola "dopo il verde" non tocca piu' un veicolo FERMO davanti); mancano alla VISTA: 11:34 318,8 s (muro letto veicolo), 447,9 s (ostacolo non visto), 16:55 51,4 s (incrocio/stop), 10:03 129 s (stop non visto) |
| 19 | **GUIDA v1.2.12 CHIUSA** (21/12 notte) | D055-D070 | rigioco finale sui 4 giri: 0 frenate giuste perse, 45 test verdi; RESTA per la firma: mock D046 + catena intera D035 + durata 20 min + banco a 45 gradi/60 gradi/s + asmile-sicurezza (vedi in cima a `v1_2_12_guida/RAPPORTO.md`) |
| 5 | Registro dello sterzo di bordo (sterzo_*.jsonl) scaricato sul Mac con il resto | 21/12 | FATTO (pull_from_loggers) |

## Dopo (Daniele 21/12): rivedere i comparti
Finita la segmentazione dei video passati e pronte le teste (stop, cordoli/marciapiedi e gli altri segmenti visti nei video),
si valuta con Daniele se rivedere il comparto 1 (segmentazione) e quelli collegati (2 distanza, 3 oggetti, 6 corridoio, 7 regole: COMPARTI.md).
Da portare: per ogni segmento cosa vede la rete di bordo, cosa la testa, dove sbagliano, ms sul Pi; quali classi unire o separare.

## Dopo i dubbi veri (Daniele 21/12 sera): aggiornare anche gli altri comparti, non solo la vista
«dopo vediamo quali sono i dubbi veri per il maestro così rispondo e oltre alla visione aggiorniamo anche altri scomparti».
Dalle risposte di Daniele e dalle decisioni del maestro (D064, D065, casi ombra del freno) ogni errore va al suo comparto (COMPARTI.md):
2 distanza (muri a margine negativo letti male?), 3 oggetti (albero/palo scartati, auto chiamata prato), 4 tracce (Persona che si
allontana vista ferma), 5 filtri (F10: una sola misura scartava l'albero), 6 corridoio (strisce e frecce come ostacolo/stop), 7 regole
(già in guida_v1212). Si cambia e si prova solo il comparto toccato (feedback_scomparti_asmile), rigioco sui 4 giri del 21/12.

## Percorso vero che finisce alla fermata (Daniele 21/12 22:13, 11:34 a 596 s «qui sembra che il muro ci sono andato dritto»)
FATTO nel codice: UNA funzione `training/virtuale/percorso_vero.py` (ruota + giroscopio in avanti, in ordine di strada, finisce quando
la bici resta ferma 0,5 s sotto 0,1 m/s). Test: `test_percorso_vero.py` (caso vero 596 s: si ferma dopo 2,2 s / 3,7 m, x +0,18 m,
6,5 gradi; come prima curvava di 1,2-2,2 m a sinistra) e `test_fonte_percorso.py` (script nuovi che integrano ruota + giroscopio
senza la funzione unica = errore; 9 vecchi in elenco DA SISTEMARE). La usano: video_confronto, video_asmile_vede, spiega_casi_ombra,
maestro_ombra_d065 (e quindi verifica_curve_d065, maestro_tolte_v1212_d065, maestro_p5_d065), traiettoria_vera (futuro e k a 3 s),
confronto_giro_* / episodi_giro_* / prova_controllo_sterzo_1112.
**Da rifare quando il Mac e' libero (NON ora: sta allenando), un lavoro pesante alla volta:**
1. video di confronto dei giri del 21/12 (e di chi si vuole rivedere), per ogni sessione:
   `~/.asmile_depth_venv/bin/python training/virtuale/video_confronto.py <sessione> <file sensori dello stesso avvio> <registro _asmile_bordo/asmile_*.jsonl> <asmile-loggers/.../confronto_<sessione>_<tag>.mp4>`
   poi `training/virtuale/casi_confronto.py <stesso .md>` (sono i passi `ombra_asmile` / `ombra_asmile_casi` di maestro_auto.py:
   rilanciare maestro_auto sulla sessione li rifa' con gli stessi argomenti).
2. misure del maestro D065 (percorso vero nuovo): `training/perception_pipeline/casi_dubbi/maestro_ombra_d065.py misura --sessioni ... --out ...`,
   poi `verifica_curve_d065.py --out ...` (le 64 "curva" gia' riviste a mano il 21/12: confrontare, non registrare due volte).
3. traiettoria: `training/traiettoria/traiettoria_vera.py run --sessione <sessione>` (CSV traiettoria_001_*.csv: colonne k_fut_3s, dpsi_3s_deg, x_5m, x_10m).
Nota: il bias del giroscopio preso da fermo su finestre corte e' sporcato dalle svolte fatte da fermo (596 s: 6,1 gradi/s sui 30 s
del caso, -5,6 nella finestra del maestro, 1,94 su tutto il giro): da prendere su tutto il giro (da sistemare in imbardata_dps/maestro).

### Etichette di allenamento col percorso vero nuovo + bias sull'intero giro (21/12 notte)
FATTO nel codice: `etichette_percorso.py` (dataset del corridoio) e `maestro_video.py` (lettura del maestro) passano da
`percorso_vero.py`: x a 0,5..15 m e posizioni a 1/2/3/5 s finiscono alla fermata (dopo: il punto della fermata), nuove colonne
`percorso: "v2_fermata"`, `fine_percorso`, `fine_dopo_s`, `bias_gz`. Anche la "curva del percorso vero" che maestro_video da'
come causa di frenata (angolo a 8 m) non vede piu' la svolta fatta da fermo. Bias del giroscopio: `percorso_vero.bias_giro`
sull'INTERO giro (fermate >= 3 s con ruota < 0,02 m/s, tolti 0,5 s ai bordi, tenute solo se gz resta fermo: MAD <= 1 gradi/s),
usato da etichette_percorso, maestro_video e maestro_ombra_d065 (`bias_giro_file`): 596 s -> 1,94 (prima 6,1 / -5,6).
Prova su 170120: etichette nuove e vecchie uguali nel moto (scarto p50 1 cm, p90 7 cm), diverse dove la bici si ferma.
**SET GIA' GENERATI DA RIFARE (non stanotte: il Mac allena; uno alla volta):**
1. `asmile-loggers/_dataset_corridoio/percorsi_veri.jsonl` (11.895 righe del 16/12, senza `percorso`):
   `~/.asmile_depth_venv/bin/python training/segmentation/dataset_corridoio/etichette_percorso.py --rifai` (leggero, solo sensori).
   Lo legge `training/segmentation/modello_pi/teste_v5.py` (x_m, tempo_xz_m): le teste v5 allenate su quel file vanno riallenate.
2. `asmile-loggers/_maestro_video/<sessione>.jsonl` (36 sessioni, senza `percorso` nella riga sessione):
   `~/.asmile_depth_venv/bin/python training/perception_pipeline/maestro_video.py --rifai [--sessioni ...]` (PESANTE: rifa' anche le
   feature npz con la base congelata su MPS). Lo leggono come etichette: `segmentation/modello_pi/tempo_v5.py` (x_vero, tempo ->
   corridoio futuro di Asmile v5 da riallenare), `freno/regole_da_daniele.py` (x_vero, angolo_percorso_8m_deg), e per confronti/video
   rigioca_corridoio_v5, confronto_v11, video_confronto_v5(_regole), video_asmile_nuovo.
3. Misure del maestro D065 (bias nuovo anche li'): `maestro_ombra_d065.py misura ...` come sopra.
Chi legge un set deve controllare `percorso == "v2_fermata"` per non mescolare righe vecchie e nuove.
