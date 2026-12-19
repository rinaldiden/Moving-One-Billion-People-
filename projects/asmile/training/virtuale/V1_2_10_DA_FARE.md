# Asmile v1.2.10 — da fare (Daniele 19/12, rientrato col giro della v1.2.9)

> «Va messo a posto con la prossima, adesso che lo riattiviamo: non lasciamo più 8 gradi ma 20 gradi di rotazione, con
> il bip che deve fare quando viene azionato. Ed è peggiorata molto sulle frenate, quindi non va bene assolutamente.»
> Diagnosi del giro: `agents/rapporti/giro_001_20261219_v1_2_9.md`. Decisione: D047.
> Stato: **PROPOSTA del Doppio da firmare**. Niente deploy finché il maestro non ha guardato il video e Daniele non è
> tornato («poi torno e vediamo come fare»).

## A. Sterzo che resta acceso (prima causa del «non funziona per niente»)
1. **Riallineare il controllo dell'encoder all'AMT22 sotto il piantone (D041, epoca 18/12):** verso, rapporto
   ruota/colonna e `gz_segno` presi dall'epoca attiva di `config/epoche_sterzo_001.json`, una sola verità come per gli zeri.
   Prova: rigiocare i registri del 19/12 (t = 121–471 s) → guadagno encoder/giroscopio **positivo**, 0 `encoder_saltato`
   nelle curve normali.
2. **Niente spegnimento muto per tutto il giro:** se il controllo mette lo sterzo in ombra, il suono deve essere lungo e
   ripetuto finché resta in ombra (oggi sono 3 toni una volta). Proposta del Doppio: il latch «fino al riavvio» resta
   solo per un salto confermato dalla camera; per il solo disaccordo col giroscopio, sterzo di nuovo attivo dopo
   N secondi di accordo sul dritto. **Da firmare:** tocca la sicurezza.
3. **Controllo incrociato motore↔AMT22 (corsa 2 del 19/12: motore 6,37, AMT22 1,95, STOP):** misurare alla bici, con
   Daniele, gioco ed elasticità con l'encoder sul motore e il rapporto 11,25. Con corse fino a 20 gradi una soglia fissa
   di 4 gradi va rivista (assoluta + in proporzione alla corsa + tempo). Prima si misura, poi si cambia.

## B. 20 gradi di rotazione (D047)
4. `TETTO_GRADI` / `TETTO_DURO` in `pi/autonomous/asmile/sterzo.py` e `pacchetti.sterzo.tetto_gradi` in
   `config/asmile_001.json`: da 8 a **20 gradi di manubrio** per correzione. Restano: finecorsa software dell'epoca,
   tetto 35 A con rilascio, verso giusto, bici in moto, master ON.
5. **Dubbio per Daniele:** il tetto dell'accelerazione laterale (1,0 m/s²) taglia ancora i gradi alle velocità normali.
   Esempio: a 3 m/s (~11 km/h) si arriva a ~13 gradi di manubrio, i 20 si raggiungono solo sotto ~2 m/s. Lo teniamo
   così (20 = tetto, la fisica decide sotto) o vuoi 20 gradi anche più veloce?
6. Rigioco dei giri 14/12, 16/12 e 19/12 con il tetto 20: quante corse arrivano oltre 8, quanti A, quanti rilasci a 35 A,
   quanti «verso sbagliato». Modello dell'attuatore da rifare con l'encoder sul motore (quello del 15/12 è con gli hall).

## C. Bip quando lo sterzo viene azionato
7. Il bip c'è già (D039: suona per tutta la corsa e cede all'allarme del freno): il 19/12 si è acceso 4 volte, solo nei
   primi 6 secondi, perché poi lo sterzo era spento. Da fare: un bip **a ogni azionamento**, che si senta in strada
   (volume e frequenza da sentire con Daniele al primo ON, oggi 2500 Hz al 50% mai misurati) e diverso dal suono
   «sterzo spento/ombra» del punto 2.

## D. Frenate «peggiorate molto» — prima il maestro, poi le correzioni
8. Il maestro scarica il video del 19/12 alla prossima accensione e fa il confronto per minuto di marcia e per regola con
   la v1.2.8b del 16/12. Da separare: corridoio piegato male dopo lo spegnimento dello sterzo (88 → 468 righe di
   emergenza), distanza veloce della v1.2.8c, emergenze vere. Max 5 dubbi a Daniele.
   **FATTO dal maestro 19/12 15:50** (video sinistro intero, registri copiati in
   `asmile-loggers.noindex/asmile-001/giro_20261219_1446_{registri,video,maestro}`; fogli `maestro/em_*.jpg`):
   - Frenate (livello `frenata`) su decisioni in moto: 16/12 16:42 **11%**, 16:37 **16%**, 19/12 **22%**. Delle 95 del
     19/12, **62 sono SN «senza sterzo: rallenta»** (sterzo non disponibile per il latch dell'encoder), 33 le altre
     (**8%**, meglio dei giri buoni). → il peggioramento è quasi tutto lo **sterzo spento che diventa freno**: SN frena
     anche per muri a 10-12 m «al centro, passaggio a dx». Sistemato A.1, sparisce.
   - Emergenze nuove («spazio di emergenza») per decisione in moto: 0,36 / 0,44 (16/12) → 0,30 (19/12): **non
     peggiorate, ma erano già troppe**. Sul video quasi tutte false: (a) oggetti bassi 0,12-0,46 m della rete piccola
     = tombini, canaletta di pietra al centro della via, riflessi del bagnato, cartello appoggiato al muro, paletti in
     fila sul bordo (46 righe su 129); (b) muri dello sfondo a 2,5-6 m nei vicoli in curva (corridoio senza sterzo);
     (c) auto parcheggiate a lato frenate fino a 0 (14:48:52, 14:50:40). Servo fino a 49° a 8-12 km/h.
   - Proposte (da provare col rigioco, non toccano persone/veicoli in mezzo/STOP): **SN tolta (D050, Daniele: «non freni quando avrebbe sterzato»):** senza sterzo frena/rallenta solo avoid collision dove serve; **emergenza su oggetto basso < 0,25 m solo se confermato in 3 fotogrammi e dalla stereo
     sopra il piano strada** (tombini e canaletta stanno sul piano); paletti/cartelli col bordo fuori dalla sagoma
     1,10 m = niente emergenza. **Oggetto basso vero (gradino, sasso): D048**, Daniele «dipende da come mi approccio»
     → di fronte e dosato = rallenta; di sbieco, o veloce senza rallentare = frena (dosato, non emergenza).
9. Ogni correzione del freno si prova come da regola (D046 + prove obbligatorie freno): rigioco del 19/12 e dei giri
   buoni, durata, catena intera Asmile→servo sul mock, nessuna regressione per regola.

## E. Prima della firma (D046, senza eccezioni)
10. Mock di #001 riletto da #001 (`asmile-mock-001`) con l'epoca AMT22 del 18/12 e il pilotaggio a encoder del motore;
    deploy completo, avvio a freddo, primo ON, rigioco del 19/12 sul mock: **sterzo attivo per tutto il giro**, bip a
    ogni corsa, nessun `encoder_saltato` falso.
11. Schermata di firma: «cosa migliora» (D046) con i numeri del rigioco: corse attive su 684 richieste, emergenze per
    minuto prima/dopo.

## STATO 19/12 sera (capo e4): PRONTA PER LA FIRMA
Pacchetto della v1.2.10 pronto in locale (244 file, controllo del manifest ok, non firmato): la 1.2.9 + le correzioni del deploy preparate
dall'altra sessione + D047-D050. Dettagli del pacchetto e del deploy nei file locali (non sul repo). Prove: `training/virtuale/prove_v1_2_10/`.

| punto | stato | prova |
|---|---|---|
| A.1 verso AMT22 SX (D049) | FATTO | rigioco controllo 19/12: guadagno -0,91 -> +0,91, encoder_saltato 7 -> 0; 3 richieste "dx" -> target sotto la posizione (destra fisica) |
| A.2 sterzo spento non muto | FATTO | suono "sterzo spento" ripetuto ogni 15 s (test nuovo) |
| A.3 soglia motore<->AMT22 4 gradi | NON FATTO | serve la misura alla bici (gioco/elasticita') |
| B tetto 20 gradi (D047) | FATTO | test_sterzo_tetto_d047 5/5; a_lat 1 m/s2 invariato (domanda 5 aperta) |
| C bip udibile | FATTO | duty 3 -> 10 da config (file dei suoni identici alla 1.2.9); da ascoltare al primo ON |
| D050 SN tolta | FATTO | test_regole 54/54 (nuovo test D050, ASMILE_REGOLE=v129 rifa' la 1.2.9) |
| D048 oggetti bassi + paletti fuori sagoma | FATTO (di sbieco NON distinto) | test_decisione_d048 9/9 |
| rigioco regole 19/12, 16/12 16:37/16:42 | FATTO | frenate 26 -> 14 (19,7 -> 10,9 s) sul 19/12 (5 min su 7: video destro incompleto); 16/12 identici; STOP tenuti |
| rigioco avoid (oggetti registrati) | FATTO | emergenze 19/12 45 -> 31, 16:37 13 -> 11, 16:42 17 -> 15; 0 frenate nuove |
| deploy: zeri della 1.2.9 per il ritorno, flag dello sterzo spento del 19/12, lettura del VESC | FATTO | con l'ok di Daniele («procedi»), dettagli nei file locali |
| mock | VERDE 60/60 (17:20, anche col flag del 19/12 presente) | firma di prova del mock, NON quella di Daniele |
| asmile-sicurezza sul pacchetto | DA FARE dal capo | controllo a mano: nessun riavvio, nessun comando nuovo a motore/freno, soglie freno invariate |
| prova del mock contro la strada | DA FARE dopo il primo giro con la .10 | rigiocare QUEL giro nel mock con la .10 e confrontarlo decisione per decisione con #001 (LEGGIMI del mock) |
