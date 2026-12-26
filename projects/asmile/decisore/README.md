# Decisore di Asmile (v2): il sorgente

Il decisore è la rete piccola che dalla v2 sceglie freno e sterzo di Asmile al posto delle regole scritte a mano (D043, D089).
Qui c'è solo il codice e i test. Dati dei giri, pesi allenati, esami, rapporti e piani restano in locale.

## Come funziona
- **`codifica.py`**: trasforma ogni momento del giro (la riga `st`: velocità, curva, oggetti visti, margini) nei numeri che la rete legge.
  La stessa codifica gira a bordo (dalla v1.3.1 ogni giro salva le righe `st`) e sul Mac. `firma()` cambia se cambia la codifica,
  così un dato codificato in un altro modo viene rifiutato.
- **`rete.py`** (allenamento, torch) e **`rete_numpy.py`** (a bordo, solo numpy): la stessa rete, ~20 mila pesi.
- **`pavimento.py`**: il controllo di frenata calcolato a parte. Sta sopra la rete e vince sempre: se l'ostacolo è vicino, la decisione
  finale non frena mai meno di quanto serve. `combina()` mette insieme rete e pavimento.
- **`albero.py`**: un albero di decisione allenato sugli stessi dati, per confronto.

## Allenamento ed esame
- `estrai_st.py`: dai registri dei giri di #001 ricava le righe `st` e le decisioni delle regole.
- `versioni.py`, `rietichetta.py`, `stato_regole.py`: le versioni delle regole e quali regole sono buone da imparare.
- `dataset.py`, `addestra_a.py`, `finale_a.py`: fase A, la rete impara a copiare le regole buone.
- `esame_a.py`: esame a giorno lasciato fuori (si allena su tutti i giorni meno uno e si esamina su quello), più un banco di giorni mai usati.
- `valida_pavimento.py`, `conta_dati.py`: controllo del pavimento sui giri veri e conteggio dei dati per caso raro.

Fasi: **A** copia le regole buone; **B** impara dalle decisioni di Daniele e del maestro; **C** gira in ombra a bordo (non comanda)
e si confronta con le regole e con Daniele. Dalla v1.3.2 la fase A gira in ombra su #001 (D097).

## Test
```
python decisore/test_codifica.py     # codifica stabile, gira senza torch, ordine degli oggetti indifferente, copertura dei campi
python decisore/test_pavimento.py    # il pavimento scatta dove deve; un decisore che non frena mai resta comunque sopra il pavimento
```
I test usano le righe `st` dei giri, che stanno in locale.
