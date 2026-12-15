# Sterzo v1.2.7 — cosa cambia (D027 + D029 + il "clac", 15/12)

## Per Daniele, in breve
1. **Arriva e molla.** Lo sterzo va dove chiede Asmile, al massimo **8 gradi** (prima 6). Appena arriva ed è fermo **molla**.
2. **Niente più 2 s fissi.** La correzione dura finché Asmile la chiede e il manubrio va verso il punto. In una curva che stringe il punto si sposta senza mollare. Se dopo l'arrivo la curva continua e il manubrio torna indietro, corregge di nuovo.
3. **Se tieni, molla.** Se il manubrio non si avvicina al punto per **0,5 s** (tu che tieni), lascia e per quell'episodio non insiste. Prima spingeva fino a 2 s, con fino a 27 A.
4. **35 A.** Se la corrente arriva a 35 A molla subito. Se Asmile chiede ancora, riprova dopo 0,2 s (al massimo 3 volte).
5. **Più fluido (il "clac").** Al rilascio la corrente scende in rampa: 100 A/s, al massimo 120 ms. Prima da fino a 27 A a 0 in un ciclo, con una frenata del VESC. Il comando non fa più gradini e attraversa lo zero piano: il gioco della cinghia non batte. Gli stop di sicurezza restano immediati.
6. **Mai dalla parte sbagliata.** Lo scatto di ~1 grado all'avvio non ferma più la correzione. Oltre 1,5 gradi dalla parte sbagliata, stop come prima. In più non torna mai indietro: se il manubrio è già oltre il punto dal lato chiesto (la v1.2.6 lo riportava indietro), non lo tocca.
7. **Ombra larga.** Registra, senza comandare, come sterzerebbe fino a 40 gradi e per tutta la curva. Accanto mette il comando vero e i gradi/s e gli A previsti dal modello.

## Su cosa si basa
Il modello dell'attuatore dalle 59 corse del 14/12 (`modello_attuatore_sterzo_001.md`):
- tempo morto 0,07 s;
- a manubrio libero bastano 2-3 A;
- quando tieni il manubrio si ferma a ~2,4 gradi con 7,6 A e la corrente sale solo di ~4 A/s;
- il "clac" è lo scatto al rilascio: fino a 6,6 gradi in 63 ms.

## Prove sul Mac
Servizio vero e VESC finto col modello dell'attuatore; 10 prove, tutte passate.
- (a) Chiede 10 gradi: arriva a 8, molla in rampa, corrente 0, nessun SET_DUTY 0.
- (b) Richiamo fortissimo: a 35 A molla in ≤ 30 ms, riparte dopo 0,2 s.
- (c) Tu che tieni da subito, o dopo 2 gradi: molla entro 0,5 s, sotto i 35 A, l'episodio non insiste.
- (d) Curva che stringe per 5 s: seguita senza timeout, il punto si aggiorna dentro la corsa, manubrio oltre 6 gradi per tutta la curva.
- (e) Scatto di ~1 grado all'avvio: arriva lo stesso. Motore col segno sbagliato: STOP a 1,51 gradi, immediato.
- (f) Ombra larga scritta: fino a 40 gradi, con i campi previsti; il comando vero resta a 8.
- (g) Pendenza massima del comando 109 A/s (14/12: 1320). Con il motore che spinge a 12 A contro la tua mano, nei primi 100 ms dopo il rilascio il manubrio si sposta di 0,08 gradi invece di 0,68.

Gli altri test dello sterzo danno gli stessi risultati della v1.2.6: stessi test passati, stessi errori già presenti prima, nessuno nuovo.

## Le 59 corse rigiocate con la logica nuova
| | 14/12 (v1.2.6) | v1.2.7 sulle tracce vere | v1.2.7 a ciclo chiuso (modello) |
|---|---|---|---|
| arrivate | 26 | — | 21 |
| mollate per "tieni" (0,5 s) | — | 27 | 6 (le altre finiscono prima perché Asmile smette di chiedere) |
| secondi di motore | 64,4 | **40,3** | 39,6 |
| A medi | 4,9 | **4,2** | 5,0 |
| A al rilascio, corse non arrivate (mediana) | 9,6 di colpo | 6,5 in rampa | — |
| tetto 35 A raggiunto | 0 | 0 | 0 |

- Le 26 arrivate restano arrivate. Delle 5 "verso opposto" brevi (lo scatto), 3 su 5 arriverebbero; le altre si fermano perché Asmile smette di chiedere.
- Le corse in cui tenevi **non arriverebbero comunque**: la logica nuova molla prima (0,5 s invece di 2), con meno corrente e senza scatto.
- Anche ipotizzando che tu cedessi appena sopra la forza vista, il motore non ci arriva: la corrente sale piano (~4 A/s quando è trattenuto) e il "molla dopo 0,5 s" viene prima.
- Il ciclo chiuso usa la richiesta di Asmile ricostruita dal suo registro e un manubrio modello. Vale come ordine di grandezza; le corse "sulle tracce vere" sono esatte fino al punto del rilascio.

## Cosa NON è provato (serve Daniele alla bici)
- Niente sul Pi, motore mai mosso. Tutto è stato provato sul Mac col VESC finto.
- **Il "clac" va sentito alla bici**: se la rampa da 100 A/s (≤ 120 ms) basta, e se lo stop senza SET_DUTY 0 lascia il manubrio libero come prima.
- **35 A** non è mai stato raggiunto nel giro (massimo 27 A): il rilascio a 35 A è provato solo sul VESC finto.
- **Curva lunga**: provata solo col manubrio modello. Al vero bisogna vedere che accompagni senza tenere troppo (D028: «non tenere curvato a lungo»).
- **0,5 s di "tieni"** potrebbero essere pochi quando la strada frena il manubrio senza che tu tenga: con il controllo di oggi la corrente sale piano. Se in strada molla troppe correzioni giuste, il passo dopo è la spinta iniziale dal modello (feed-forward), da decidere con te.
- La pendenza del comando limitata (200 A/s, 40 A/s vicino allo zero) cambia di poco il controllo provato il 10/12: da sentire alla bici.
- Il modello: velocità contro A a manubrio libero va misurata a banco (bici ferma, ruota sollevata).
