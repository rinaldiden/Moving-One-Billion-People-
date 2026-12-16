# v1.2.8c — lo sterzo ricalcola lo zero in marcia (Daniele 16/12 sera)

## Per Daniele, in breve
- **Prima:** se l'encoder dello sterzo scivolava in marcia, lo sterzo di Asmile andava in ombra e ci restava per tutto il giro.
- **Ora:** subito dopo il salto lo sterzo va in ombra, come prima. Poi Asmile cerca i **tratti dritti**:
  - bici sopra 1,5 m/s;
  - giroscopio quasi fermo (sotto 3 gradi/s);
  - manubrio atteso sotto 2 gradi;
  - la camera, se c'è, non vede curva;
  - tutto per **1,5 s di fila**.
- Ogni tratto dritto dà una stima dello zero. **Due stime di fila entro 1 grado** confermano lo zero nuovo. Allora lo sterzo **riprende**: il centro, i limiti e i finecorsa si spostano tutti della stessa quantità. Sono gli stessi punti meccanici, mai oltre.
- **Vale solo per l'accensione.** `/data/steering_limits` non viene toccato: gli zeri li rifai tu col manubrio dritto.
- **Giro vero del 16/12 17:00, rigiocato:**
  - salto preso a 3058,97 s (a bordo 3058,949);
  - zero ricalcolato **5990** contro i tuoi **6006**: 16 passi, 0,16 gradi;
  - confermato **22 s dopo il salto**. Lo sterzo sarebbe ripartito lì invece di restare in ombra fino alla fine.
- **Quando NON riprende** e resta in ombra:
  - "non segue", cioè cinghia fuori: sul giro vero dell'11/12 resta in ombra;
  - salto a bici ferma senza tratti dritti dopo;
  - curve;
  - camera che vede curva;
  - stime che non coincidono;
  - zero spostato di oltre 30 gradi;
  - corsa che finirebbe vicino al salto 0/16383 dell'encoder;
  - flag fatto su un'altra calib.
- Se l'encoder salta di nuovo dopo il rizero, lo sterzo torna subito in ombra e ricomincia a cercare.

## Cosa cambia nel codice (privato, solo in `pi/autonomous/proposte/asmile_v1_2_8/`)
- `pi/autonomous/controllo_sterzo.py` (0.4.0):
  - nuova `StimaZero` e stato `RIZERATO` (peso encoder 1 con lo zero corretto, sterzo non in ombra);
  - i flag li scrive il controllo, nell'ordine sicuro: prima quello nuovo, poi via quello vecchio. `encoder_saltato` diventa `encoder_rizerato` (JSON con l'offset);
  - righe nel registro: `encoder_zero_stimato`, `encoder_zero_scartato`, `encoder_zero_confermato`, `encoder_zero_rifiutato`, `encoder_rizerato`, `encoder_rizero_perso`, `encoder_rizero_vecchio`.
- `pi/steering/sterzo_asmile.py` (1.2.8c):
  - legge `/run/asmile/encoder_rizerato` e sposta i limiti solo fuori dalle corse (riga `sterzo_ripreso`), oppure lo rifiuta (`sterzo_rizero_rifiutato`);
  - uno zero che cambia durante una corsa la ferma subito.
- `asmile/__main__.py`:
  - passa la calib al controllo e accende i flag solo a bordo;
  - all'avvio riprende un rizero dello stesso boot, se la calib è la stessa.
- `asmile/guida.py`: anche le regole vedono lo sterzo corretto quando lo stato è RIZERATO.
- `config/controllo_sterzo_001.json`: sezione `rizero` con le soglie.
- `pi/autonomous/test_controllo_sterzo.py`: i test vecchi di rilevamento girano col rizero spento. Controllano lo stato SALTATO come prima.
- Il corridoio delle regole resta sul giroscopio fino al riavvio di Asmile, come prima. È la scelta prudente.
- Suoni, freno e limiter non sono toccati. Il rizero usa il suono già esistente `zero_corretto`.
- La proposta per il preflight del deploy è in `prove/preflight_rizerato.txt`. Gli script del deploy non sono toccati.

## Prove (solo Mac, Pi spento: non toccato)
| cancello | esito |
|---|---|
| pyflakes su tutto il pacchetto | 0 nomi non definiti; 0 messaggi sui file toccati |
| test nuovi `pi/steering/test_zero_in_marcia.py` | **12/12** |
| test controllo sterzo / velocità | 22/22, 19/19 |
| test sterzo v1.2.8 + buzzer / v1.2.7 | 18/18, 10 OK (6 saltati già prima, superati da D038) |
| test regole | 54/54 |
| registri scritti dai test | 0 "errore", 0 Traceback |

I 12 test nuovi coprono:
- salto in marcia, poi ombra, poi dritto, poi zero confermato (-16,01 su -16) e sterzo ripreso;
- salto da fermo e poi solo curve: mai confermato;
- curva ampia, e giroscopio a 0 con la camera che vede curva: nessuna stima;
- stime a 2 gradi di distanza: nessuna conferma;
- salto dopo il rizero: di nuovo in ombra;
- "non segue": niente rizero;
- flag di un'altra calib: tolto;
- sterzo col motore finto e l'encoder scivolato di -1677 passi:
  - con il flag "saltato": ombra;
  - con il flag "rizerato": il manubrio vero arriva a 5,45 gradi (chiesti 6);
- offset vicino al salto dell'encoder: rifiutato;
- zero che cambia in corsa: corsa fermata;
- giro vero 17:00: zero 5990 e sterzo che riparte a -6,09 gradi (chiesti -6).

**Scelta delle soglie** (rigioco 17:00):

| giroscopio sotto / angolo atteso sotto | zero ricalcolato | confermato dopo il salto |
|---|---|---|
| 2,0 / 1,5 gradi | 6003 | 311 s |
| 3,0 / 2,0 gradi (scelta) | 5990 | 22 s |

Rigioco: `prove/rigioca_zero_in_marcia.py`, risultato in `prove/rigioco_zero_in_marcia_1700.json`.

## Cosa NON è provato
- **Niente sul Pi e niente col motore vero.** Il Pi era spento. I registri dello sterzo delle 17:00 non sono sul Mac: c'erano solo `asmile_…_170034.jsonl` e il sensors del boot.
- **Camera:** nel rigioco del giro vero non c'è. Ha girato solo il giroscopio. Il controllo con la camera è provato solo con una camera finta.
- **6006 è una lettura sola**, a manubrio dritto da fermo. Lo zero dai tratti dritti misura il dritto "di marcia". Il 14/12 differivano di circa 2 gradi (7451 contro 7680).
- **Il manubrio vero nel test arriva a 5,45 gradi su 6.** È il modello del VESC finto, come negli altri test: non è il motore vero.
- **Gli zeri vanno comunque rifatti con te** (encoder a 6006 contro 7680). Il rizero copre il giro, non sostituisce la calib.
