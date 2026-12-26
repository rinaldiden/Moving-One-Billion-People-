# Comparto 8 «Verifica delle attuazioni»? — risposta del capo (26/12/2026 sera)

Domanda di Daniele: per il messaggio delle 21:07 (R081, verifica delle correzioni di sterzo) conviene aggiungere uno scomparto alla
guida Asmile come controllo e verifica delle attuazioni? Sul freno c'è la verifica da decelerazione e velocità; per lo sterzo l'idea
del messaggio prima. SOLO PROPOSTA: niente Pi, niente deploy, niente codice di bordo toccato.

## Verdetto del capo: SÌ, comparto 8, ma come VERIFICATORE separato, non come pezzo dell'esecutore
- Oggi la «verifica» del freno sta DENTRO l'esecutore (`pi/autonomous/speed_limiter_v3/freno.py`, regola dura: sopra v_max con decel
  misurata < voluta l'angolo sale finché la decel compare). È un anello chiuso: corregge, ma nessuno controlla che chi corregge abbia
  ragione. Lo sterzo ha lo stesso schema (D059 dentro l'esecutore).
- Chi comanda e chi controlla devono essere due pezzi diversi (stessa logica di D076 primario/secondario): se l'esecutore sbaglia
  il segno o l'encoder mente, l'esecutore stesso non se ne accorge.
- Comparto 8 = sola lettura: legge comando (dal comparto 7/esecutori) e cosa è successo (encoder ruota, encoder sterzo, giri motore
  VESC, corrente, curvatura da sterzo+ruota D091), scrive un voto per ogni attuazione. Non comanda niente.

## Cosa c'è dentro
| | domanda | misura (sensori diversi dal comando) |
|---|---|---|
| Freno | è arrivata la decel chiesta, entro il ritardo atteso? | encoder ruota (+ IMU se viva), voti OK / LENTO / POCA / NIENTE |
| Sterzo | scelta giusta, eseguita giusta, coerente (strato A di `capo_verifica_sterzo_20261226.md`) | encoder sterzo vs giri motore, corrente/TETTO_35A, ping-pong, k_ok |
| Dopo il giro (Mac) | strato B: la correzione ha allontanato dal muro come Daniele? | muri visti, margine p10/p50 di Daniele |

## Come si giudica (regola COMPARTI: solo sulle sue misure)
1. Guasti finti messi apposta sui log veri -> rosso (segni sterzo invertiti: 98% VERSO già misurato; freno comandato senza decel).
2. Zero allarmi sul giro buono (24/12 17:26 e il prossimo giro buono, il 22/12 fuori dalla taratura).
3. < 0,1 ms, nulla nel ciclo a 400 Hz, scrittura solo nello scrittore ad anello (D030).

## Linee rosse
- In ombra: registra; suona solo dove i dati separano (2 casi sterzo già proposti). Nessun azionamento nuovo senza il sì di Daniele.
- Se un verificatore non ha dati: segnala, mai mollare il freno (D076).
- Il verificatore del freno NON tocca freno.py: un cambio = un pezzo (comparto 8), provato da solo.

## Costo e versione
- v1.3.2: sterzo strato A (~5 h, già stimato) + freno voto decel (~2 h, dai campi già nel log) + test guasti finti (~1 h).
- Strato B resta strumento del dopo-giro (~3 h, già stimato).
