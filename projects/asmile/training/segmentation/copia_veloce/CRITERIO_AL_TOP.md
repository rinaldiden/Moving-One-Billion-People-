# Criterio "al top" per la segnaletica (scritto 05/12 PRIMA delle prove nuove, non si cambia dopo aver visto il test)

Richiesta di Daniele 05/12: "trova il modo di arrivare al top, con anche le linee di stop e la segnaletica orizzontale e
verticale da rispettare". Si allena solo la COPIA (copia_veloce), Asmile in uso non si tocca.

Una classe e' AL TOP quando, sul test vero (fotogrammi nostri di #001 mai usati in allenamento, etichette controllate a occhio):
1. GIORNO: richiamo oggetti >= 0,90 sugli oggetti entro la distanza utile per frenare (<= 15 m; per i cartelli: distanza
   dalla larghezza vera 0,6 m; per i segni a terra: riga piu' bassa sul piano strada), con <= 0,10 falsi per immagine;
2. SERA: si dichiara il numero raggiunto (richiamo <= 15 m e falsi/img), senza soglia;
3. le altre classi non peggiorano: persona (richiamo e falsi del test vero), e sul test fisso round4 veicolo, ostacolo,
   strada, marciapiede/cordolo non scendono piu' di 0,01 di IoU rispetto ad Asmile in uso (c1);
4. servono almeno 20 oggetti veri <= 15 m di giorno per dire "al top"; con meno si scrive "non misurabile (n=..)".
   Con n piccolo si riporta anche l'intervallo (Wilson 95%).

Classi guardate: cartello stop, linea di stop (la scritta STOP a terra e' tenuta SEPARATA: dubbio aperto per Daniele),
segnaletica orizzontale (linee, strisce pedonali, frecce/scritte a terra), segnaletica verticale da rispettare
(stop, dare precedenza, divieti/obblighi per la bici, semafori se presenti).
Costo: ms stimati per Pi 5 (CPU, 4 thread) del passaggio in piu', dichiarati accanto a ogni strada.
