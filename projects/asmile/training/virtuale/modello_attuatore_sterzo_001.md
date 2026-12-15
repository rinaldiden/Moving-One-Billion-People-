# Modello dell'attuatore dello sterzo di #001 (D027, D029)

Fonte: le 59 corse dello sterzo del giro 14/12 18:13 (v1.2.6). Registro a 400 Hz in corsa, corrente del VESC letta a 40 Hz.
Calcolato da `training/virtuale/modello_attuatore_sterzo_001.py`. Numeri in `modello_attuatore_sterzo_001.json`; tabella per corsa in `modello_attuatore_sterzo_001_corse.csv`.
Unità: gradi di **manubrio** e A di **fase**.

## In breve
| | mediana | note |
|---|---|---|
| Tempo morto (dal comando al manubrio che si muove) | **0,07 s** | p25 0,01 s, p75 0,19 s; dal comando alla corrente: 0,07 s |
| A per muovere il manubrio libero (stacco) | **0,2-0,3 A** | dx 0,31, sx 0,22: libero, il manubrio quasi non fa attrito |
| A mentre si muove a 15-25 gradi/s | dx **2,8 A**, sx **1,7 A** | |
| Velocità con 0-3 A | dx 13 gradi/s, sx 8 gradi/s | la corsa insegue 20 gradi/s (limite del controllo, non del motore) |
| Pendenza gradi/s per A oltre lo stacco | dx 3,9, sx 3,4 | rapporto mediano sui campioni in moto |
| Richiamo verso il centro | dx 0,26 A/grado, sx ~0 | debole, fit rumoroso |
| Velocità massima vista (p90) | 33 gradi/s | |

## Con e senza Daniele che tiene
- **26 corse arrivate** (nessuno trattiene): A medi **2,2**, stacco 0,3 A, 0,3-0,7 s per 6 gradi.
- **33 non arrivate**: A medi **6,9**. In 25 c'è uno **stallo**: il manubrio si ferma dopo ~2,4 gradi (mediana), a ~0,95 s dall'inizio, con 7,6 A. Poi la corrente sale piano (mediana **4 A/s**) fino a 15 A (mediana) e al massimo **26,6 A**, senza muovere il manubrio: è Daniele che tiene (o la strada). Il motore non ha mai vinto la mano.
- Lati: dx stallo a 7,6 A, max 24 A; sx stallo a 11,3 A, max 26,6 A.
- **Scatto all'avvio**: in 15 corse il manubrio va prima ~0,9 gradi (max 1,04) dalla parte opposta, con 1,4 A di fase. Le 9 corse "verso opposto" del 14/12 si erano fermate a 1,0 grado (era la soglia del verso), cioè proprio su questo scatto o su Daniele che spingeva. Non era il motore a girare al contrario.

## Lo stacco di oggi (il "clac")
- A fine corsa la corrente passa dall'ultimo valore a 0 **in un ciclo**. Lo stop dello script manda poi anche un SET_DUTY 0, che sul VESC **frena**.
- Corrente al rilascio: mediana 4,4 A, massimo **27 A**; 28 corse rilasciate sopra 5 A, 15 sopra 10 A.
- Nelle corse rilasciate sopra 5 A il manubrio **scatta** di 1,0 gradi (mediana) e fino a **6,6 gradi** in circa 63 ms. È la mano di Daniele (o la cinghia caricata) che torna di colpo.
- **51 inversioni di coppia** in 28 corse: il comando cambia segno e il gioco della cinghia batte. Pendenza del comando: mediana 17 A/s, p99 284 A/s, massimo **1320 A/s**.

## Come si usa
- **VESC finto** per le prove sul Mac: tempo morto 0,04 s, corrente del primo ordine 0,03 s, attrito di stacco, velocità = kv × (A oltre lo stacco), richiamo, inerzia 0,04 s. Daniele che tiene = attrito in più fino a N A. Spinta = coppia esterna.
- **Ombra larga** della v1.2.7: per ogni comando che Asmile darebbe fino a 40 gradi, gradi/s, A e durata previsti.

## Limiti (onesti)
- Il controllo insegue 20 gradi/s. Per questo la corrente in corsa dipende da quanto *si oppone*, non da quanto si vuole andare veloci: il fit diretto velocità-corrente è piatto (r² 0,05). La pendenza kv è una stima dai campioni in moto, non una prova a banco.
- Un solo giro, bici in moto, Daniele sempre al manubrio: "libero" vuol dire "Daniele non si opponeva", non manubrio senza mani.
- Non sappiamo quanto forte Daniele può tenere: abbiamo visto solo che regge almeno 26,6 A.
- Da rifare a banco con Daniele: velocità contro A a manubrio libero (bici ferma, ruota sollevata) e il richiamo in curva a velocità diverse.
