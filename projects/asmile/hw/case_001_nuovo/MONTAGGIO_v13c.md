# Case #001 v13c: ingresso cavi da sotto davanti all'Uno (01/01/2027, R262/R263)

Daniele, 01/01: «volevo mettere l'ingresso dei cavi da sotto tra il coperchio davanti e dietro così riesco a infilare dentro i cavi senza staccare niente. davanti ad ardu ho un po di spazio per far girare dei cavi?»; poi «l'asola mettila o davanti o dietro».
**v13c = v13b + un'asola a U nel fondo del RETRO.** Fronte e piastrina GPS identici alla v13b.

## Spazio davanti all'Uno (misurato in Fusion)
- Dalla faccia dei componenti dell'Uno (Y 47,6) al bordo del retro (Y 61): **13 mm**; oltre la giunzione, nel fronte, libero fino a Y ~80 in basso.
- In larghezza **X 48–114 (66 mm)**; in altezza dal fondo (Z −33) al flat della camera destra (Z +2): **35 mm**.
- Ingombri in mezzo: spine Dupont degli encoder e della seriale dell'Uno a Z −25…−23 (X 75–85 e 104–112), il bossolo della vite di chiusura a X 41, il tronco dei fili sul fondo a Y 58–68.
- Un fascio Ø 9 (i fili che passavano nel camino 8×14 al 40 %) ci sta largo.

## L'asola
- **Nel retro**, a U aperta verso la giunzione: X 48–68 (20 mm), da Y 52 fino al bordo (attraversa anche la battuta a Y 63–64), angoli di fondo r 4.
- **Perché nel retro e non nel fronte:** gli attacchi (Pi, Uno, scheda) sono tutti nel retro e il retro si monta per primo sul piantone. I cavi si posano nella U da sopra, già collegati; poi si monta il fronte e il suo fondo chiude la U. Nel fronte invece la U andrebbe chiusa dal retro già montato e i cavi andrebbero tenuti sollevati mentre si infila il fronte.
- **Pioggia:** l'asola guarda in basso; l'acqua che scende lungo il case non ci entra. Per gli spruzzi da sotto: un pezzo di spazzola passacavo o EVA 3 mm attorno al fascio dentro la U.
- **Stampa:** è un taglio passante sul bordo, senza tetti: niente supporti in nessun orientamento.
- **Vite dell'Uno in basso a sinistra (X 62):** il fascio sale a X 50,5–59,5 e non passa sul suo asse.
- **Camino di prima:** resta aperto com'era (ingresso di riserva). Se non lo usi, un tappo o una goccia di silicone.

## Sequenza
1. Retro sul piantone, montaggio interno come la v13b (IMU, cicalino, Pi, Uno, spine, scheda, GPS, LED).
2. **Cavi della bici:** da sotto li porti su nella U (48 V, VESC sterzo, VESC BBS02, master + LED, encoder sterzo e ruota, servo e 6 V dall'UBEC), li colleghi, li fermi con una fascetta al tronco.
3. Spazzola o EVA attorno al fascio nella U.
4. Chiudi il fronte: il suo fondo chiude la U. Viti di chiusura.

## Verifiche (chk_v13c, in Fusion)
- **0 urti** fra i pezzi.
- **Fili contro pezzi uguali alla v13b** (tolto solo il tronco del camino); il fascio nuovo non tocca né retro né fronte.
- **Cacciaviti: 15 viti su 15**, nessuna bloccata; la vite dell'Uno a X 62 ha da scostare solo il tronco dx 2, come nella v13b.
- Asola aperta, fondo pieno attorno (X 46, X 72, Y 48,5), retro uguale alla v13b fuori dall'asola (0 mm³), fronte uguale (0 mm³).
- Il punto di prova del «foro vecchio del cicalino» (X 65, Y 54) ora cade nell'asola: è voluto.
- Prova di calore ancora **NON fatta**.

File: `stampa_v13c/` (retro nuovo; fronte e piastrina GPS copiati dalla v13b; STEP guscio e assieme). Script `interni2/comp_v9.py`, `chk_v13c.py`, `stl_v13c.py`. Documento «case 001 elettronica» salvato.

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
