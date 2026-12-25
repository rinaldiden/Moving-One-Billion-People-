# Verdetto bordo-misura su D084 tempi (25/12/2026) — PASSA PARZIALE su entrambe (non scrive la prova)

Pi #001 NON libero: /home/asmile/deploy_v1222/* cambiato da meno di 15 min (deploy v1.2.22 in corso). Sul Pi non ho eseguito altro che
una lettura (ls/find/pgrep). Giudizio su numeri dell'autore riletti dai JSON, sul codice e sui test. Ms Pi rifatti da me: NON VERIFICATO.

## Riletto dai JSON (misure/v1222_rip*.json, P7 = rip11, rip12, rip21, rip3)
- P7: attesa p50 0,2-5,4 / p99 14-33,5; depth 30-40 / 61-83; fotogramma->decisione 73-86 / 112-142 (max 118-160). I numeri scritti = i JSON.
- P0 oggi: attesa 24,5-34,5 / 70-80; depth 93-111 / 158-212; decisione 167-192 / 238-295. Uguale al report.
- Temperatura 60-69 C, hub vero p99 21 ms, 0 giri > 30 ms: ok. Sonde sterzo/limiter in processi finti (non i veri).
## Test
- test_ciclo_d084.py: 3/3 OK (rifatto sul Mac). Controlla il thread, non l'ordine verso sterzo/limiter.

## Perche' non PASSA pieno (CORREGGI)
1. Il banco misura "decisione" con regole finte da 40 ms fisse (banco_catena.regole). Nei giri le regole sono 58 p50 / 147 p99 (README).
   Stadio 2 con 58 ms su fotogrammi ogni 66 ms e' quasi saturo: fotogramma->decisione p99 con le regole vere sara' > 150
   (stima: depth ~55-70 + regole 58 -> p50 ~120-130; p99 con regole 147 e saltati > 150). Anche nel banco il max arriva a 160.
   Il tetto D084 (<150 ms da fotogramma ad ATTUAZIONE) non e' dimostrato: la misura si ferma alla fine delle regole, non al sendto
   verso limiter/sterzo, e conta solo i fotogrammi presi (344/451 in serie; i saltati non hanno latenza).
   Come si dimostra: banco con `misura_decidi.py` (regole vere, repliche dei giri 24/12) a pieno carico, p50/p99 di
   t_mono(sendto limiter) - t_scatto del fotogramma, 3 corse a ordine ruotato, e `ms.saltati_st2` / decisioni al secondo.
2. Ordine dei datagrammi: tutti i sendto della guida partono da UN solo thread (stadio 2), seq monotono: ordine mantenuto. MA
   ctl.fotogramma(N+1) (stima imbardata camera, controllo_sterzo.cam.update) gira sul thread 1 mentre la guida decide N: la guida
   legge yaw_a(t) di un fotogramma piu' nuovo. Non e' un datagramma, ma e' un dato di comparti 3-7 che cambia rispetto a oggi. In piu'
   v/t_ora/t_hub sono letti allo stadio 1, fino a ~100 ms prima della decisione (ritardo_max_s e GuardiaHub vedono un'eta' falsata,
   e la v data alle regole e' vecchia). Va fatto vedere all'agente delle regole prima di accendere (il README lo dice).
   Il rigioco NON copre nulla di questo (st2=None, serie): "decisioni identiche" vale solo per costruzione, non per il thread.
3. Salti: con regole > 66 ms lo stadio 2 salta fotogrammi (prende il piu' nuovo); la frequenza vera di decisione cala e moto.aggiorna
   (tracce) vede dt irregolari: da misurare nel registro (saltati_st2) prima di dire che non peggiora la guida.

## TIENI
- Rete S3n (169 KB): esame del metro 1,7% -> 1,5%, esame ruota appaiato migliore o uguale quasi ovunque, nessuna fuga (train <= 02/12),
  uscita Pi = Mac entro 7e-6. Dove non e' migliore (da riguardare al primo giro): troppo vicino 10-15 m 21 -> 27,5%, notte 6-10 m
  +1 fotogramma, 0,5-2 m sulle etichette stereo 1,95% -> 4,8%; notte n 56-88.
- Catena a due stadi: spenta di default, ritorno = togliere "catena": attesa p99 ~75 -> ~14-34, hub/sterzo/limiter non peggiori.
## CORREGGI
- Rimisurare con regole vere e fino all'attuazione (punto 1) a Pi libero; mettere a dato nel registro l'eta' di v/t_hub nello stadio 2;
  comunicare ai comparti 3-7 ctl.fotogramma anticipato. Nessun VETO: nessun dato dice che ms o visione siano peggiori.
