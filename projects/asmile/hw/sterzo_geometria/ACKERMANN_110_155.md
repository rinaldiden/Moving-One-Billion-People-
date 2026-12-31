# Ackermann con biella centrale 110 e braccetti a 155 davanti al perno (R225, 31/12/2026)

Daniele: «considera biella centrale 110 mm e fissaggio sulla ruota davanti al perno circa 155 mm per avere il rapporto bello in guida. ridammi punti esatti dove fissare aste di sterzo per avere sterzata perfetta».

Calcolo: `sintesi_110_155.py`. Il test `--test` fallisce se l'errore supera 1 grado o se l'angolo fra asta e braccio scende sotto 40 gradi.
Dati da `MISURE_3D.md` (Fusion v96): perni a ±395, piantone a 55 davanti all'asse, passo 1150, ruota nel foro dietro (−61,6) come su #001.
Ackermann «esatto»: le due ruote girano attorno allo stesso punto della linea dell'asse dietro, contando che le impronte si spostano quando la ruota gira.

## Il risultato: le aste vanno INCROCIATE
Con le aste «aperte» (asta sinistra alla biella di sinistra) non si arriva all'Ackermann.
- Perché funzioni, il braccetto a 155 dovrebbe stare 53 mm più in fuori del perno (y 448), cioè dentro la gomma (che inizia a y 433).
- Il migliore possibile così ha le ruote quasi parallele: a 50 gradi di piantone la ruota interna fa 34,5 invece di 48,0 (errore 13,5 gradi).

Incrociando le aste, cioè l'asta della ruota sinistra attaccata allo snodo destro della biella e viceversa, l'errore resta sotto 0,75 gradi su tutta la corsa.

## Punti esatti (a ruote dritte, vista dall'alto)
**Biella centrale** (sul piantone): i due snodi sono **102,5 mm davanti all'asse del piantone e 40,0 mm a destra e a sinistra** (110 mm dall'asse).
- I due snodi stanno su **due quote diverse**, uno sopra e uno sotto la biella: le aste si incrociano al centro e devono passare una sopra l'altra.

**Braccetto sul fuso**: lo snodo è **155,0 mm davanti all'asse del perno e 5,0 mm più in fuori del perno**, verso la ruota.
- È a 400 dal centro bici: resta 33 mm dentro la faccia della gomma e 18 mm dentro la piastra del fuso.

**Aste**: due uguali, **440,0 mm da centro snodo a centro snodo**.
- Asta della ruota SINISTRA: dallo snodo DESTRO della biella al braccetto sinistro.
- Asta della ruota DESTRA: dallo snodo SINISTRO della biella al braccetto destro.

Coordinate (mm; x avanti, y verso sinistra; origine a terra sotto il centro dell'asse davanti):
| snodo | x | y | in Fusion (X_f = −y, Y_f = x) |
|---|---|---|---|
| biella, per l'asta sinistra | 157,5 | −40,0 | X_f +40,0, Y_f 157,5 |
| biella, per l'asta destra | 157,5 | +40,0 | X_f −40,0, Y_f 157,5 |
| fuso sinistro | 155,0 | +400,0 | X_f −400,0, Y_f 155,0 |
| fuso destro | 155,0 | −400,0 | X_f +400,0, Y_f 155,0 |

## Come sterza
| piantone (gradi) | ruota interna | ruota esterna | interna ideale | errore |
|---|---|---|---|---|
| 10 | 6,8 | 6,4 | 6,9 | −0,13 |
| 20 | 13,9 | 12,2 | 14,4 | −0,45 |
| 30 | 21,4 | 17,4 | 22,1 | −0,73 |
| 40 (PILOTA oggi) | **29,0** | **21,9** | 29,5 | −0,52 |
| 50 (fine corsa) | **36,8** | **25,5** | 36,0 | +0,71 |

- **Rapporto piantone/ruote al centro: 1,52**, cioè 10 gradi di manubrio danno circa 6,6 gradi di ruota.
- **Angolo fra asta e braccio**: sempre fra 65 e 89 gradi, quindi nessun punto morto e lo sterzo non si indurisce a fondo corsa.
- **Formula classica** (cot − cot = 790/1150): differisce dall'esatta di meno di 0,7 gradi.

## Variante, se per «biella 110» intendevi la distanza fra i due snodi
Snodi a 95,3 davanti al piantone e ±55 di lato, braccetto a 155 davanti e 53,6 più DENTRO il perno (y 341,4), aste da 396,4, sempre incrociate.
- Errore massimo 1,5 gradi; a 50 gradi di piantone interna 32,9 ed esterna 23,0.

## Da controllare [V]
- **Altezze**: biella e aste passano a x 150–160, dove nel 3D v96 c'è il motore DTN085, da Y_f 142 a 256.
  Le aste devono stare sopra o sotto il motore. Anche il vecchio leveraggio lavorava lì, quindi nel 3D sono su quote diverse: da verificare sul mezzo.
- **Incidenza −12 gradi (tacca −1)**: NON VERIFICATO in 3D, il calcolo è in pianta.
  Stima: con il perno inclinato di 12 gradi il braccetto lavora più corto del 2% circa (1 − cos 12), quindi le ruote girano un po' di più a parità di piantone.
  L'Ackermann cambia di pochi decimi di grado. Per il numero vero va aggiunto il leveraggio a `cinematica.py`.
- **Snodi della biella su due quote**: le due aste sono leggermente inclinate (per esempio 20 mm di dislivello su 440 = 2,6 gradi). Con le testine sferiche va bene.

## Con le aste «classiche», cioè aperte (R229, 31/12)
Daniele: «con aste classiche non riesco? i fulcri dovrei metterle in pratica dentro le ruote? o perdendo qualcosa posso avvicinarmi?»
Calcolo: `aste_aperte.py`. Stessa biella da 110 e stesso piantone. Ho provato i braccetti a 155 davanti e dietro al perno, con la biella che punta in avanti o indietro.
- **Braccetti davanti a 155, biella davanti**:
  - per l'Ackermann vero lo snodo sul fuso dovrebbe stare a y 448, cioè dentro la gomma (che inizia a 433);
  - fermandosi a 415 le ruote restano quasi parallele: errore 13,9 gradi, a 50 gradi di piantone 34,3 / 31,8;
  - è circa 1/6 dell'Ackermann.
- **Braccetti davanti, biella che punta indietro** (snodi 106 dietro al piantone, ±28; braccetto a 80 mm dentro il perno): Ackermann perfetto (0,2 gradi), ma **lo sterzo va al contrario**. Gira il manubrio a destra e le ruote vanno a sinistra: con la guida a mano non si può.
- **Braccetti dietro al perno** (Jeantaud classico, punta verso il centro dell'asse dietro, a x −155 y 342):
  - con la biella davanti l'Ackermann esce al contrario;
  - con la biella dietro, a ±50 gradi di piantone, asta e biella si allineano (punto morto);
  - in più dietro al perno ci sono i traversi Ø35.
Conclusione: con biella 110, braccetti 155 e manubrio che gira nel verso giusto, l'Ackermann si ottiene solo **incrociando le aste**. È lo stesso quadrilatero «classico», con le aste che si passano sopra e sotto. Con le aste aperte si arriva al massimo a ruote quasi parallele.

## Biella a perno unico: ricerca completa (R233, 31/12)
Daniele: «non c'è verso di farlo in questa configurazione? provale tutte».
Calcolo: `perno_unico.py`. Ho provato la biella col perno unico in tutte le posizioni:
- perno da 200 mm dietro a 200 mm davanti al piantone;
- fulcro dell'asta sul fuso da 260 mm dietro a 260 mm davanti al perno, da 145 mm dentro a 85 mm fuori;
- anche davanti alla gomma, dove il fulcro può andare più in fuori.
Vincoli:
- verso giusto;
- nessun punto morto (35 gradi);
- aste lontane dal piantone;
- fulcro fuori dalla gomma;
- rapporto fra 1,2 e 2.

Risultato: con il perno unico l'errore non scende sotto i 6 gradi. Con 110/155 e fulcro 30–40 fuori l'errore è di 10–12 gradi.
Il motivo: con le due aste sullo stesso perno i due lati sono uno lo specchio dell'altro. La differenza fra le ruote viene solo dall'inclinazione delle aste, e resta piccola.

Le migliori, tutte con errore ≥ 6:
- **Biella a 60 mm**, fulcro asta 100 avanti e 25 fuori, aste da 420: errore 6,9. Rapporto 1,68. A 50 gradi di piantone 29,4 / 25,7, con l'ideale 36: circa un terzo dell'Ackermann.
- **Biella a 60 mm**, fulcro 120 avanti: errore 6,1, ma rapporto 2 e ruote solo a 23,6 / 22.
- **Biella a 120 mm**, fulcro 220 avanti (davanti alla gomma) e 85 fuori, aste da 482: errore 7,0. Rapporto 1,77.

Per l'Ackermann vero (sotto 1 grado) servono **due perni sulla biella** con le aste incrociate.

## Già provate all'inizio e poi scartate: perché? (R235, 31/12)
Daniele: «lo avevo già fatto all'inizio, poi l'avevo scartato, chissà perché».
Nel repo non c'è nessuna traccia di quella prova né del motivo: ho cercato in DECISION_LOG, lezioni, rapporti, memorie e storia git.
Prima della biella c'era una cremagliera (`docs/ackermann_calc.py`, aprile).
Possibili motivi, da controllare prima di rifarle:
1. **Motore DTN085** davanti al piantone (x 142–256): biella e aste lavorano a x 150–160. È il candidato più probabile.
2. **Aste che si toccano dove si incrociano**: con i perni della biella a ±10 mm di quota, all'incrocio le aste sono a circa 18 mm una dall'altra. Con aste da Ø8 c'è gioco, se sono più grosse no.
3. **Aste lunghe (440) e sottili**: si flettono quando le spinge il motore. Servono tubo o tondo pieno adeguati.
4. **Finecorsa**: a 50° di piantone le ruote fanno 37° / 25,5°. Se a fondo corsa qualcosa toccava (gomma contro telaio), la corsa del piantone va limitata.
