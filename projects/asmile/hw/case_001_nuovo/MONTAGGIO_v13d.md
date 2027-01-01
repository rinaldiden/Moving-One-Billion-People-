# Case #001 v13d: ingresso cavi da sotto AL CENTRO, sul piantone (01/01/2027, R264)

Daniele, 01/01, sulla v13c: «mettilo in centro l'asola così salgo da sotto dal piantone».
**v13d = v13b + un'asola a U nel fondo del RETRO, al centro.** Sostituisce la v13c (che aveva l'asola davanti all'Uno). Fronte e piastrina GPS identici alla v13b.

## Perché un'asola nuova
- Il camino che c'è è un foro CHIUSO a destra del piantone (X 18–30): i cavi vanno infilati, spine comprese.
- Il canale lungo il piantone sta fuori dall'interno del case (arco a Y ~30–34).
- Nessuno dei due permette di posare i cavi senza staccare niente: serve la U.

## L'asola
- **Nel retro, centrata sul piantone:** X −10…+10 (20 mm), da Y 50 fino al bordo della giunzione (attraversa anche la battuta a Y 63–64 e la nervatura a Y 58), angoli di fondo r 4. Aperta verso il fronte, che la chiude col suo fondo.
- **Sopra l'asola:** spazio libero dal fondo (Z −33) fino al Pi, che inizia a Z −26 (la pila USB a Z −24, X −2…14). Il tronco dei fili corre sul fondo a Y 58–66.
- **Percorso del fascio (Ø 9):** sale dritto dal piantone a X 0, Y 55 fino a Z −30 (sotto la pila USB) e si unisce al tronco centro, che lo porta a sinistra (scheda di distribuzione, pettine del Pi) e a destra (Uno, GPS, LED). Nessuna nuova curva stretta.
- **Vite del Pi in basso a X −11,5:** il fascio sta a X −4,5…4,5, fuori dall'asse del cacciavite.
- **Pioggia:** guarda in basso; spazzola passacavo o EVA 3 mm attorno al fascio dentro la U.
- **Stampa:** taglio passante sul bordo, senza tetti: niente supporti.
- **Camino:** resta aperto (riserva). Se non lo usi, un tappo o silicone.

## Sequenza
1. Retro sul piantone, interni come la v13b (IMU, cicalino, Pi, Uno, spine, scheda, GPS, LED).
2. **Cavi della bici:** salgono lungo il piantone, entrano nella U da sotto (48 V, VESC sterzo, VESC BBS02, master + LED, encoder sterzo e ruota, servo e 6 V dall'UBEC), si collegano e si fermano al tronco con una fascetta.
3. Spazzola o EVA attorno al fascio nella U.
4. Chiudi il fronte: il suo fondo chiude la U. Viti di chiusura.

## Verifiche (chk_v13d, in Fusion)
- **0 urti** fra i pezzi.
- **Fili contro pezzi uguali alla v13b** (tolto solo il tronco del camino); il fascio nuovo non tocca né retro né fronte.
- **Cacciaviti: 15 viti su 15**, nessuna bloccata, nessun filo nuovo da scostare.
- Asola aperta, fondo pieno attorno (X ±12,5, Y 47,5), retro uguale alla v13b fuori dall'asola (0 mm³), fronte uguale (0 mm³).
- Prova di calore ancora **NON fatta**.

File: `stampa_v13d/` (retro nuovo; fronte e piastrina GPS copiati dalla v13b; STEP guscio e assieme). Script `interni2/comp_v10.py`, `chk_v13d.py`, `stl_v13d.py`. Documento «case 001 elettronica» salvato (guscio v13c e cavi v5 spenti, intatti).

---
# (sotto: la scheda v13b, invariata per tutto il resto)

# Case #001 v13b: da stampare (01/01/2027)

Daniele, 01/01:
- «ubec lo possiamo mettere fuori sotto quindi ci stiamo sicuri anche con la v di prima» (D153, R250);
- «hai considerato il fissaggio del raspi con la ventola originale montata?» (R251);
- «il buzzer mettiamolo attaccato al case con finestrelle per farlo sentire alto di volume» (R252);
- «forellini tipo altoparlante nel case del logger» (R253).

**v13b = `MONTAGGIO_v13.md` + queste modifiche.** Tabelle dei fili, saldature, pin del Pi e sequenza restano quelle della v13.
File: `stampa_v13b/` (retro nuovo; fronte e piastrina GPS identici alla v13). Documento Fusion «case 001 elettronica»,
componenti `guscio v13b` e `cicalino v3` (v12/v14, UBEC e cicalino v2 spenti). Script `interni2/comp_v8.py`, `chk_v13b.py`, `stl_v13b.py`.

## 1. UBEC del servo fuori (D153)
- L'UBEC Hobbywing 10A H sta FUORI, sotto il case. Il Pololu 6 V sulla scheda di distribuzione non si monta (scheda v6).
- I fili del servo dall'UBEC entrano nel camino.
- Ponticello su **7,4 V solo se il servo è SER0062** (etichetta), altrimenti 6 V; mai 8,4 V. Tester sull'uscita prima del servo.

## 2. Cicalino sul fondo con i forellini (R252/R253)
- **Forellini come il logger5**: rimisurati da `~/Downloads/scatola logger5.stl` (export del 29/12 del case logger4 v15):
  33 fori **Ø 1,6**, colonne a **2,6 mm**, nella colonna passo **2,6**, colonne sfalsate di **1,3** (vicino più vicino 2,6-2,9).
  Sul cicalino la stessa griglia dentro r 4,4: **7 forellini Ø 1,6** attorno all'asse (−100; 37,6), rivolti in **basso**
  (la pioggia arriva dall'alto). Più di 7 non stanno dentro l'anello col passo del logger.
- Il foro vecchio Ø 3,2 è richiuso; la pelle esterna è invariata fuori dai forellini (differenza 0,0 mm³ fuori da r 8).
- **Anello d'appoggio** stampato r 4,7-6,0, alto 0,8: il cicalino ci preme sopra e il suono esce dai forellini, non dentro il case.
  Se vuoi più tenuta: anello di EVA 1 mm (Ø 12 / Ø 9,4) sotto il cicalino.
- **Sede a C** r 6,1-7,5 fino a Z −25,5, aperta verso la scheda (a 0,4 mm dalla scheda non c'è posto per la parete):
  il cicalino entra a pressione (0,1 mm di interferenza sul Ø 12 nominale) + una goccia di silicone sul bordo.
- Misure del cicalino (Ø 12 × 9,5) **NON VERIFICATE** sul pezzo [V]: misurarlo prima di stampare.
- Il fondo sotto i forellini è spesso ~4,8 mm (tubi lunghi): il volume sale comunque (14 mm² aperti contro 8 del foro vecchio); non misurato.
- Fili al driver: 8 mm, sul retro della scheda, lontani da SDA/SCL (invariati dalla v13).

## 3. Pi 5 con l'Active Cooler montato (R251)
Misure in Fusion sul modello `pi_leggero.py` (Active Cooler RP-008188: 63,5 × 42,5, h 13,7, ventola 30 × 30):
- **Fori**: le 4 viti M2,5 agli angoli (X −69,5 / −11,5; Z 25,5 / −23,5) su colonnine dal retro; il cooler ha le sue 2 spine
  nei fori dedicati. Le punte delle spine sotto il PCB restano a **0,9 mm** dalle colonnine.
- **Cacciavite** (fusto Ø 4,6, dal fronte): passa a **1,0 mm** dal bordo del cooler per tutte e 4 le viti; le 4 viti si
  raggiungono col cooler già montato (chk_v13b: 0 blocchi). Per −11,5/−23,5 e −69,5/−23,5 si scostano i fili del tronco.
- **Ordine**: cooler montato sul Pi fuori dal case, cavo della ventola infilato nel connettore FAN, poi il Pi sulle colonnine.
- **Presa d'aria della ventola** (faccia verso il fronte, Y 52,4): davanti ci sono **34,5 mm** fino al fronte; i flat delle
  camere passano 12,5 mm sopra la metà alta della ventola. Il bordo più vicino del fronte è a 10,8 mm.
- **Uscita dalle alette**: verso −X 6,8-9 mm fino alla salita dei fili della scheda e alle piazzole, verso +Z 10,7 e −Z 12,7 mm
  fino alla parete del retro. Le guaine del pettine stanno a 0,75 mm dal fianco della ventola (non davanti alla presa).
- **Connettore FAN**: nel modello alleggerito non c'è (pezzi sotto 5 mm tolti). Sta nell'angolo fra la fine del pettine e le USB,
  accanto alla vite −11,5/−23,5: **[V] controllare sul pezzo** che il cacciavite non schiacci il cavo; a destra della ventola
  verso le USB non c'è nulla per 29 mm.
- **Calore: la prova NON è fatta** (COMPONENTI §5: ~10 W, 35 °C, 30 min, limite 80 °C sul SoC). Il case è chiuso, la ventola
  rimescola l'aria interna. Proposta senza cambiare la forma esterna: fare la prova sul guscio stampato prima di chiudere per
  sempre; se il SoC passa 80 °C, aprire 2 feritoie nel fondo del retro sotto la presa d'aria (rivolte in basso come i forellini).
