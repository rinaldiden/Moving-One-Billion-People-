# Allenamenti 02/12 — mix reale aumentato e pila di 3 fotogrammi (punti 5 e 7)

Tutti dal round2, 20 epoche, lr 0,003, stessa ricetta; test fisso reale #001 + metriche di sicurezza (confronta.py).

| misura | round2 | controllo | +30% aumentato | pila 3 |
|---|---|---|---|---|
| media 12 macro | 0,421 | 0,427 | 0,426 | 0,416 |
| persona | 0,246 | 0,259 | 0,237 | 0,227 |
| linea di stop | 0,141 | 0,142 | 0,100 | 0,095 |
| pericolo nel corridoio visto | 0,86 | 0,89 | 0,89 | 0,87 |
| falsi allarmi nel corridoio | 0,45 | 0,35 | 0,54 | 0,49 |
| stop di Daniele visti | 0,90 | 0,77 | 0,82 | 0,82 |

Esito: round2 resta in uso. Aumentato: linee di stop dipinte troppo finte, ritagli di persone senza testa/mossi, piu' falsi
allarmi -> prossima versione senza linee dipinte, solo persone intere, piu' fotogrammi difficili veri. Pila: con 20 epoche il
primo strato riparte quasi da zero, nessun guadagno. "Stop visti" cala anche nel controllo: 39 eventi, va letto coi falsi allarmi.
In corso contro lo stesso controllo: OHEM 0,3, Dice 0,5, curriculum 5.
