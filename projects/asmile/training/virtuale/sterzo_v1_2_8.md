# Sterzo v1.2.8 (D038): cosa cambia e cosa è provato

## Per Daniele, in breve
- **Lo sterzo arriva e TIENE.** Va all'angolo chiesto da Asmile (fino a 8 gradi) e lo tiene finché Asmile lo chiede. Se la strada o la tua mano lo riportano indietro, corregge.
- **Si sente.** Se il manubrio non arriva, la spinta sale fino a 35 A. A 35 A molla subito e, se Asmile chiede ancora, riprende dopo 0,2 s. Non molla più dopo 0,5 s di manubrio fermo: l'unico rilascio per forza è a 35 A.
- **Niente falso "verso sbagliato".** Uno scatto all'avvio, o tu che sterzi un attimo dall'altra parte, non ferma più la corsa. Si ferma solo se il manubrio va dall'altra parte di oltre 1,5 gradi mentre il motore spinge nel verso giusto per più di 0,3 s, oppure se va oltre 1,5 gradi dall'altra parte a 35 A. Tetto assoluto (decisione del capo 16/12): oltre 3 gradi dall'altra parte con il motore che spinge nel verso chiesto lo sterzo si ferma subito, in qualunque momento della corsa.
- **Encoder: era un falso allarme.** Alle 10:34:02 lo sterzo è andato in ombra per un "encoder che non segue". Quel controllo usava una finestra di 4 s che univa la frenata (in cui la stima dal giroscopio è sbagliata) alla ripartenza dopo che avevi girato il manubrio da fermo. Ora il confronto encoder-giroscopio riparte da capo dopo ogni fermata. Resta solo lo zero misurato sul dritto, perché i salti veri dell'11/12 sono avvenuti a bici ferma. Un salto di lettura impossibile fra due letture consecutive viene preso subito.
- **Buzzer.** Suona al massimo per tutto il tempo in cui lo sterzo è comandato e tace appena smette. Se il freno deve dare un allarme, il buzzer dello sterzo cede subito il posto.

## Prove (Mac, VESC finto, nessun motore)
| prova | esito |
|---|---|
| encoder, rigioco del 16/12 10:29 | 0 allarmi (prima 1, alle 10:34:02) |
| encoder, rigioco del 14/12 18:13 | 0 allarmi |
| encoder, 11/12 con la cinghia saltata davvero | presi tutti e 3 i salti (−22,6, +7,4, +10,4 gradi) |
| encoder, salti simulati sul 16/12 | presi: −12 gradi in moto, +6 gradi in moto (dal giroscopio), −15 gradi a bici ferma; una lettura storta isolata viene solo registrata |
| sterzo: arriva a 8 gradi e tiene, anche con la strada che spinge | OK |
| sterzo: tu che tieni il manubrio | 35 A in 0,67 s, poi molla, riprende dopo 0,23 s; 3 cicli in 3 s, mai oltre 35 A |
| sterzo: scatto all'avvio, spinta contraria di 0,2 s che porta il manubrio a 2 gradi dall'altra parte | nessun "verso sbagliato" |
| sterzo: motore col segno sbagliato | STOP a 3,1 gradi dopo 0,34 s; per inerzia il VESC finto arriva a 8,3 gradi |
| buzzer: lgpio finto | acceso nello stesso ciclo del primo comando, spento entro un ciclo dalla fine, cede all'allarme del freno, non suona se il buzzer è occupato |
| registri scritti nelle prove | 0 errori, 0 Traceback |
| controllo statico (pyflakes) sui file toccati | 0 nomi non definiti |

**Rigioco delle corse con la logica nuova** (richiesta di Asmile come nel giro; quello che tu e la strada opponevate è stimato dalla traccia):

| giro | | gradi fatti (mediana) | A (mediana) | verso sbagliato | rilasci a 35 A |
|---|---|---|---|---|---|
| 16/12, 51 corse | nel giro | 2,75 su 6,9 chiesti | 2,4 | 8 | 0 |
| | v1.2.8, tu tieni dove si era fermata | 7,5 | 3,7 (massimo 33) | 0 (anche col tetto di 3 gradi) | 1 |
| 14/12, 59 corse | nel giro | 3,2 su 6,0 | 4,1 | 7 | — |
| | v1.2.8, tu tieni / tu cedi | 3,8 / 5,5 | 5,1 / 5,0 | 0 (anche col tetto di 3 gradi) | 9 / 0 |

## Cosa NON è provato
- Nessuna prova sul motore vero né sul Pi. I gradi e gli ampere del rigioco vengono dal modello dell'attuatore, che sul manubrio libero è più facile della strada vera.
- La durata delle correzioni dipende ancora da quando Asmile smette di chiedere, cioè dalla regola dei margini, che segue un altro lavoro.
- Il volume e la frequenza migliore del buzzer non sono misurati: 2500 Hz al 50% è una scelta, da sentire al primo ON.
- Precedenza degli allarmi del freno: provata solo col file finto, non con due processi veri sul GPIO 4.
- Col motore al contrario lo STOP arriva a 3 gradi, ma per inerzia il manubrio va ancora avanti (8 gradi nel VESC finto; sul vero da misurare).
- Una spinta tua contraria molto forte (oltre 3 gradi in 0,2 s) ferma la corsa come "verso sbagliato", e l'episodio non insiste.
- Le 8 corse "verso sbagliato" del 16/12 erano state fermate a 1,5 gradi: non sappiamo se sarebbero andate oltre 3. Il rigioco le tratta come scatti brevi.
