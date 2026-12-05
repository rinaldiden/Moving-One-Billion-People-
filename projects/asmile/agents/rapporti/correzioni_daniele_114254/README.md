# Correzioni di Daniele sul video del 03/12 11:42 (Asmile, catena di bordo, corridoio arancione) — 05/12

Daniele guarda il video fotogramma per fotogramma e scrive cosa sbaglia Asmile rispetto a come guida lui, con screenshot.
Da ogni nota esce una REGOLA DETERMINISTICA (condizione misurabile → azione), aggiunta a REGOLE_DANIELE_dal_maestro_20261205.md
e poi al livello regole di Asmile (tabella a lookup, niente rete: lettura e azionamento in microsecondi).

| # | video | Asmile fa | Daniele dice | regola (condizione → azione) | stato |
|---|---|---|---|---|---|
| 1 | 05:33.6 (f5004) | EMERGENZA "angolo_cieco + passaggio stretto", ostacolo 1,9 m sul bordo sinistro del corridoio, Daniele 8,6 km/h senza frenare, curva a sinistra | (in arrivo) | | aperta |
| 2 | 04:16.7 (f3850) | ostacolo 6,2 m sul bordo sinistro dell'arancione, 11,4 km/h; poco dopo l'encoder sterza e il percorso esce | "qui si corregge di sterzo leggermente", non si frena | ostacolo sul BORDO del corridoio e sterzo che si sta spostando via → correzione di sterzo leggera, niente freno | aperta |
| 3 | 04:16.9 (f3854) | ostacolo 4,2 m = tombino | "tombino = regola. NON si frena sui tombini come ostacolo" | piatto a filo strada (tombino, chiusino) → mai ostacolo (R1 rafforzata) | aperta |
| 4 | inizio video → ~00:19 | corridoio prende il muro un po' lontano | "allerta ok, oppure si raddrizza con sterzo; non c'è direzione netta contro il muro per emergenza" | muro lontano nel corridoio senza direzione netta contro → solo ALLERTA (o raddrizzo sterzo), mai emergenza | aperta |
| 5 | 04:27.2 (f4008) curva a sinistra | il corridoio entra in curva in ritardo, vede il muro, EMERGENZA statico_alto 4,16 m; camere già girate in curva | "il corridoio deve seguire meglio la curva, soprattutto con sterzate oltre una soglia (non i piccoli raddrizzamenti sul dritto)" | sterzata oltre soglia = curva vera → corridoio segue di più l'encoder; piccoli raddrizzamenti sul dritto no | aperta |
| 6 | in curva | frena per cose che entrano nel corridoio | "in curva freno in ALLERTA; se l'encoder va in direzione, non troppo vicini ai muri e corridoio giusto: niente frenate, solo correzione di sterzo per tenerci in curva; se a metà curva si va dritti contro il muro → emergenza" | in curva con encoder coerente e margine dai muri ok → solo sterzo; dritti contro il muro a metà curva → emergenza | aperta |
| 7 | 04:28.6 (f4029) metà/uscita curva | arancione sbaglia a metà e in uscita; EMERGENZA statico_alto 3,94 m, "ostacolo 4,5 m", "vetro 3,9 m" a terra | "stai più diretta sull'encoder per qualche metro e dopo stimala di più"; "ostacoli per terra segnati non sono ostacoli: porfidi, sassolini; ostacoli sarebbero i muri esterni se passassimo a 10 cm" | corridoio: primi metri = encoder puro, poi stima; segmenti a terra (porfido, sassi, macchie) → mai ostacolo; muro esterno solo se margine < ~10 cm | aperta |
