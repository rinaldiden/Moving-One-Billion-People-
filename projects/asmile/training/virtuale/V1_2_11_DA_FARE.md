# Asmile v1.2.11 — da fare

1. **Asmile comanda la velocita' della sterzata** (<= 20 gradi/s), piu' bassa quando basta a spostare la traiettoria (Daniele 19/12).
   Oggi la velocita' la decide solo il servizio dello sterzo (profilo fisso, tetto duro 20 gradi/s dalla v1.2.10). Cambia il canale
   delle richieste Asmile -> sterzo: serve la **catena intera** (D035, skill asmile-capo §7 punto 10) sul mock prima della firma.

## Dal giro v1.2.10 del 19/12 18:05 (agents/rapporti/giro_001_20261219_1805_v1_2_10.md)
2. **Controllo «verso sbagliato» troppo pronto**: 9 corse fermate perché l'AMT22 si è mosso ~1,5 gradi al contrario
   prima che il motore si muovesse (mano/strada). Giudicare il verso solo dopo ~2 gradi di motore, motore contro AMT22.
3. **Corse troppo corte**: chiesti in mediana 6,5 gradi, fatti 3,2 (corsa 0,63 s, rilascio dopo 0,3 s senza richiesta).
   Tenere la richiesta finché il manubrio non arriva (con il punto 1, velocità scelta da Asmile).
4. **Veicolo fermo nel corridoio**: traccia che non perde il pezzo «dentro» per 1–2 s (furgone 133–139 s).
5. **STOP di notte**: scritta a terra presa a 4,5 m invece che a ~10 m (305–311 s): esempi notturni nel set stop.
6. **Cordolo di sbieco di notte** (291–295 s): D048 non lo vede: provare la stereo sul bordo a 8–12 m su questo tratto.
7. **Trillo «ombra» per buchi brevi del sensor_hub**: suona ~12 volte a giro perché l'ombra dura ~1,0 s anche per buchi da
   0,25 s; la soglia di 1 s va misurata sul buco del hub, non sulla durata dell'ombra.
8. **Buchi del sensor_hub subito dopo gli stop di errore dello sterzo** (8 su 13): capire la causa prima di toccare altro.
9. **Suono della frenata di emergenza** (D052): nuovo, diverso da tutti, all'inizio di ogni EMERGENZA vera.
10. **Sensori mai fermi** (D052): buchi del sensor_hub = guasto da togliere, non da coprire.
11. **OBBLIGATORIO (D053): ombra dello sterzo dalla strada vista** (D040): angolo scelto solo dalle camere, in ombra, misurato
    contro il manubrio di Daniele (verso, scarto, anticipo). Senza, niente firma.
12. **B3 «davanti ma si sta curvando» non deve zittire chi RESTA nel corridoio curvo** (D020): auto ferma 243–250 s mai frenata.
13. **Più margine allo sterzo** (D052): cominciare a correggere prima (margine di intervento più largo a destra/sinistra) e
    con corse che arrivano davvero: pilastro del portico 336 s a 0,01 m, Jeep 266 s a 0,15 m.

## Proposte del maestro accettate da Daniele (19/12 sera: «aggiungi … e la deployamo. ovvio deve valere anche di giorno»)
14. **Esame fisso del giro 19/12 18:05** prima della firma: da migliorare STOP 305 s, furgone 135 s, cordolo 291 s, auto ferma 245 s,
    pilastro 336 s, Jeep 265 s; da NON peggiorare persone 280 s e 342 s, STOP 152 s. **Più gli stessi controlli sui giri di GIORNO**
    (19/12 14:46 v1.2.9, 16/12, 18/12): ogni miglioria vale di giorno e di notte, mai una che peggiora il giorno.
15. **Precarica a 20 gradi** (sotto il morso 23,6) e solo con ostacolo vicino nel tempo, non per metà del giro (oggi 47 % del tempo a 24).
16. **Notte nel set** (stop, oggetti bassi, veicoli): fotogrammi del giro 19/12 sera con etichette col senno di poi, allenati su una
    COPIA; entra solo se migliora l'esame (14) di notte E di giorno.
17. **Sterzo: un buco breve del sensor_hub (< 0,5 s) non molla la corsa**: tiene la posizione; oltre, stop come oggi.
18. **Encoder ruota non plausibile** a 40 s e 418 s: causa (magnete, cavo, calcolo) dai dati; se fisica, cosa controllare alla bici.

## STATO 19/12 sera (capo, giro v1.2.11) — IN CORSO
Lavori in parallelo (cartelle private albero_v1_2_11_modifiche/<lavoro>, base = albero v1.2.10 deployato, non toccato):
sterzo (1, 2, 3, 13 corse, 17) · regole (4, 6, 12, 13 margine, 14 esame, 15) · sensori_suoni (7, 8, 9, 10, 18) · ombra_strada (11 = D053) ·
notte (5, 16, solo COPIA) · deploy v1.2.11 + rollback-guardian. Poi: unione, mock VERDE (D046), catena intera (D035), durata 20 min,
asmile-sicurezza, cancelli A-F, schermata FIRMA.
Causa dei buchi del hub (8): bus I2C 1 bloccato, timeout kernel 1 s (agents/rapporti/mock_buchi_hub_stop_sterzo_20261219.md);
chi sporca il bus (sirena, bip, corrente motore) NON stabilito: serve la prova a banco con Daniele.
19. **D054: INA219 con un solo lettore**, poche volte al secondo, solo log; limiter v3, safe_shutdown, health_logger (e sensor_hub se non è
    lui il lettore) smettono di leggerlo; master_switch invariato (parcheggio). Meno traffico sul bus dell'IMU.

## STATO 19/12 ~20:05 (capo): pacchetto costruito, prove finali in corso
| punto | stato | prova (rigioco sul Mac / mock) |
|---|---|---|
| 1 velocità sterzata scelta da Asmile <= 20 gradi/s | FATTO | catena intera Asmile->servizio->VESC finto 2/2 verde, primo comando 12-14 ms, mai > 20 gradi/s; messaggio vecchio compatibile |
| 2 verso giudicato dopo il motore | FATTO | stop «verso sbagliato» 18:05: 8 -> 1; verso invertito vero fermo entro 3,5 gradi |
| 3 corse che arrivano | FATTO (simulato) | gradi fatti mediana 3,1 -> 6,3 su 6,5 chiesti; corse 14 -> 70 al target (simulazione, sulla bici meno) |
| 4 furgone: traccia del pezzo «dentro» | NON FATTO | la stereo mette il bordo 0,3-1,1 m fuori dal corridoio fra 8,6 e 5,5 m; frena ancora a 3,3 m |
| 5 STOP di notte | PARZIALE | la visione vede lo STOP a 12-15 m (nessun modello nuovo serve); «rallenta» da 9-11 m (punto STOP); in piazza la distanza della linea è sbagliata di ~1,6 m: si fermerebbe ancora 0,8-1,2 m oltre |
| 6 cordolo di sbieco | NON FATTO | stereo: zero celle sopra il piano strada fra 291,7 e 293,5 s |
| 7 trillo solo buchi veri >= 1 s | FATTO | soglia sull'età del hub; con l'hub nuovo 0 trilli nel rigioco |
| 8 causa buchi del hub | FATTO (causa) | il cicalino disturba il bus I2C (14/14 blocchi con suono in corso; banco 6/12 suoni, 0 in 47 min di silenzio); cicalino non si sposta (camere) |
| 9 suono emergenza | FATTO | scala 1000-2000-3000 Hz x 3, una volta per episodio, solo sopra 1 m/s; rigioco 18:05: 4 suoni |
| 10 sensori mai fermi | FATTO (mock) | hub con I2C in thread + I2C_TIMEOUT 20 ms: passo massimo 1006 -> 25 ms; 20 min piatti |
| 11 D053 ombra dalla strada vista | FATTO (ombra) | verso giusto notte 61 % / giorno 77 %; anticipo notte +0,25..+0,5 s, giorno -0,25..+0,25 s |
| 12 B3 non zittisce chi resta | FATTO | auto 245 s: rallenta da 14,2 m (prima mai); veicolo 277 s da 8,8 m (prima 6,9) |
| 13 più margine sterzo | FATTO (parziale) | Jeep corretta 0,3 s prima fino a 12 gradi (prima 7,3); pilastro stessa partenza, 11,7 gradi (prima 6,1); di giorno +6-15 correzioni per giro |
| 14 esame fisso notte+giorno | FATTO | training/virtuale/esame_v1_2_11.py, prove_v1_2_11/regole/: nessuna frenata vera persa, giorno senza frenate nuove |
| 15 precarica 20 gradi solo con ostacolo vicino | FATTO | tempo in precarica notte 66 -> 41 %, giorno 48-56 -> 19-26 % |
| 16 notte nel set | NON SERVE | la segmentazione vede già di notte; 4058 fotogrammi notturni tenuti per la prossima Asmile |
| 17 buco hub < 0,5 s tiene | FATTO (test) | tieni la posizione max 0,5 s; con l'hub nuovo i buchi da 1 s non ci sono più |
| 18 encoder ruota non plausibile | FATTO (analisi) | 40 s: GPS che perde il fix inventa 2,2 m/s a bici ferma; 418 s: due blocchi I2C svuotano la vibrazione IMU. Niente da controllare alla bici |
| 19 D054 INA219 un solo lettore | FATTO (mock) | letture a 0x40: 151 -> 9,5 al s; safe_shutdown nuovo parte solo al prossimo avvio del Pi |
| extra: pin del cicalino basso a fine suono | FATTO | test che fallisce sulla 1.2.10 e passa sulla 1.2.11 |
Test dell'albero intero: stessi fallimenti vecchi della 1.2.10 (dati mancanti/test superati), 0 nuovi; pyflakes 0 nomi non definiti.
In corso: mock VERDE + catena intera freno/sterzo + durata 20 min (asmile-mock-001), asmile-sicurezza, --prova del deploy.

## STATO 19/12 22:30 (capo): PRONTA PER LA FIRMA (non firmata)
Pacchetto ~/asmile_rilasci/asmile-v1.2.11 (locale, manifest 1bb4b8de...). Prove sul pacchetto intero:
- test di tutto l'albero: 0 fallimenti nuovi rispetto alla 1.2.10 (i 16 vecchi uguali); pyflakes 0 nomi non definiti (cancello A).
- mock (D046): VERDE 80/80 alle 21:44 (deploy, avvio a freddo, primo ON, 3 ON/OFF, ritorno, giro) + catena intera freno (latenze 54-122 ms, mai > 50 gradi,
  riserva in 62 ms) e sterzo (primo comando 22,7 ms, mai > 20 gradi/s) + durata 20 min (598 stalli I2C, hub passo max 59 ms, file/thread piatti) + cancelli B-D.
  Mock finale sul pacchetto ricostruito: tagliato a 12 min (regola di Daniele 22:20: max 10 min): VERDE 46 OK / 0 KO su preflight, deploy, novità, avvio a freddo;
  primo ON/ON-OFF/ritorno/catena/durata NON rifatti su questo manifest (cambiati dopo le 21:44 solo: log I2C in try nel limiter, guardia pin 12 nei suoni, testo).
- asmile-sicurezza: ALLOW CON CONDIZIONI (rilettura sul finale); rollback-guardian: PASSA; capo-critico: PASSA PARZIALE (chiedeva mock e sicurezza sul finale).

## 19/12 23:12: FIRMATA da Daniele e INSTALLATA su #001 (deploy rc=0)
- Mock finale sul pacchetto firmato (manifest 1bb4b8de): VERDE 79/0 alle 23:07 a Mac libero (deploy, avvio a freddo, primo ON, 3 ON/OFF, giro, ritorno),
  catena freno (max 49,5 gradi, 45-112 ms) e sterzo (mai > 20 gradi/s) verdi, durata 20 min verde (597 disturbi I2C, hub passo max 53 ms). Quattro tentativi
  prima NON validi per il carico del Mac (load fino a 9,7) e per processi orfani di una prova tagliata.
- Deploy: tutti i file uguali al pacchetto firmato; freno tenuto per tutto il deploy; bip di inizio/fine.
- registra_deploy: commit FERMATO dal controllo privato (fleet/001/codice_sul_pi.sha256 con righe di meccanismo): da rifare a mano tenendo quelle righe in locale.
- Da fare al primo ON / dopo il giro: ascoltare i suoni (prima volta), ina_ma nel hub, I2C_TIMEOUT 20 ms in dmesg, «hub spento = avviso» a banco,
  current_mA != -1 dopo il prossimo riavvio del Pi; mock da riallineare (aggiorna_mock.sh): impronta #001 ora 838d881b.
