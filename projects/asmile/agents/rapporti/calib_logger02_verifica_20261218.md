# Verifica calibrazione logger02 e "calibra dal primo giro" — 17-18/12/2026 (asmile-calib, per Daniele)

## Riassunto (leggi solo questo)
1. **La distanza di logger02 è ok da vicino, non dimostrata oltre.** Fino a 4 m l'errore è ≤2,5% (tabellone), la strada dà 0,705 m contro 0,712 del metro (-1%), il marker a 6,5 m è letto -4,5% e quello a 19,5 m -1,3%. Sono misure del 06-07/12: **dopo il 07/12 non esiste nessun giro all'aperto con A+B e una distanza nota**, quindi oggi non posso rifare il numero. Il banco fisso completo (soste a 4-6-8-12 m fuori dal fit) non è stato fatto.
2. **Dal rimontaggio del 07/12 le due camere hanno uno scarto verticale costante di ~2,8 px** (12 sessioni buone: da -2,5 a -3,1, stabile fino al 14/12). Si corregge da solo SOLO sul giro con `depth_giro.py`: 2,4 px → 0,41 px mediana (p95 0,70), mai peggio su 228 coppie.
3. **Ma la correzione non è nel sistema**: il registro dà a tutte le sessioni dal 06/12 la calib del 06/12 senza correzione, e maestro, situazioni, corridoio la usano così. Va scritta nel registro (proposta sotto).
4. **Cosa non si corregge in corsa**: yaw (convergenza) e scala. Si possono solo controllare (altezza dalla strada, marker, ruota). La ruota BLE di logger02 non registra più: non c'è scala in corsa.
5. **"Calibra da solo un logger nuovo senza tabellone": NO, rosso** (0/20 nel mock). La procedura scritta per il primo giro esiste ma richiede un tabellone a campione e i marker a distanza nota. Per #001 c'è solo un candidato pitch/roll, non sul Pi.
6. **Il monitor di dy è quasi cieco**: 12 sessioni su 53 valide, dal 15/12 nessuna. Non è un bug della calib: sono sessioni corte e ferme (vedi 2).

## 1. Calib e registro: perché cose_nuove salta logger02
- `registro_calib.json` sceglie per ogni sessione l'ultima voce con `da` ≤ ora della sessione. Per logger02 l'ultima è `calib_logger02.20261206.json` (da 06/12 15:44, altezza 0,712). Funziona (provato: `registro_calib.py`, `monitor_calib`, `depth_giro`, `logger02_comune`, `maestro`, `dataset_corridoio` la usano per questa via).
- Il nome `calib_logger02.json` non esiste e non deve esistere (il file ha la data). L'unico script che lo cercava era `training/set_manovre/cose_nuove.py` (`unita_ok`): diceva "manca la calib", ed era una scusa sbagliata. **Sistemato** (commit): ora cerca nel registro e dice il motivo vero. **Il risultato non cambia: logger02 resta saltato**, perché quel passo ha rettificatore e piano strada scritti solo per #001. Per includere logger02 serve codice nuovo (non è un nome da correggere).
- Controllati gli altri script: nessun altro cerca il nome fisso. `agents/ricerche/bordo_snello/estrai_fotogrammi.py` fa solo un elenco di candidati con `calib_logger02*.json`.

## 2. Misure oggi (dati che ho davvero)
**Quali giri hanno A e B sul Mac:** i video del 10-16/12 non ci sono più (restano i `_frames.csv`; i video vanno su TeraBox e si tolgono dal Mac: non verificato, nel log non ho trovato la cancellazione). Quelli del 17/12 (11 sessioni) hanno **solo la A**: la B non è scaricata o non è stata registrata (NON VERIFICATO quale). L'ultima coppia A+B sul Mac è del **09/12 pomeriggio, ed è in officina al chiuso** (`_officina_non_salvare_20261209`, 152701 A / 152621 B, 228 coppie, abbinate per orario, scarto mediano 23 µs). Quindi oggi:

| Cosa | Risultato | Fonte |
|---|---|---|
| dy 09/12 (calib 06/12, senza correzione) | +2,37 px al centro (+0,24 sul lato, -0,07 in altezza); mediana 2,33, p95 2,80 | misurato ora, SIFT su coppie rettificate |
| dy storico monitor 07-14/12 | mediana -2,83 px (da -3,09 a -2,53), p95 |dy| 3,9, solo 2% dei punti sotto 1 px; deriva nel giro 0,04-0,42 px | `logger02/storico_calib.csv`, 12 sessioni ok |
| Altezza camere dalla strada | 0,69-0,71 m (monitor, 9 sessioni dopo il 07/12) contro 0,712 = da -3% a -0,5%; nel giro 07/12 0,705 (-1%) | storico + calib verde |
| Distanza nota | 1/1,5/2/3/4 m letti 0,975/1,50/1,99/2,97/3,98; marker 6,51 m → 6,22 (-4,5%); marker 19,53 m → 19,27 (-1,3%); posa alla cieca 12,90 (nessuna verità) | `calib_logger02.20261206.json`, giro 07/12 |
| Punti non mai usati per il fit, 5-15 m | **uno** solo a 6,5 m (-4,5%, dentro il ±5% ma al limite) e uno a 19,5 m. 8 e 12 m: nessuno | |

Errore in %: **2-5 m: ≤2,5% (tabellone 1-4 m) e -1% (strada)**; **5-15 m: un punto a -4,5%, nessuno a 8-12 m: NON VERIFICATO**. Non esiste `banco_fisso_logger02` per la calib verde (gli ultimi file sono del 23-27/11, calib superate).

**Punto aperto da non nascondere:** il -4,5% a 6,5 m e il -1,3% a 19,5 m hanno lo stesso scarto in metri (0,28 m), e la calib lo spiega come "zero della griglia dietro le lenti". Se fosse vero, a 2-3 m sarebbe un 10% di errore: lo smentiscono la strada (-1% a 2-5,5 m) e il tabellone. Ma nel calibrare il 06/12 i marker 5,87/7,80/9,84/11,8 m erano multipli di 1,96 m e non di 2,17 m (Daniele): fino a -10% a 6-12 m. La calib dice "chiarire con Daniele"; il 07/12 è stata dichiarata verde con il solo marker a 6,5 e 19,5. **Serve una misura vera a 8 e 12 m col metro, mai usata nel fit.**

## 3. Correzione in corsa accesa/spenta (stesso giro, 09/12 officina, 228 coppie, `nice`)
| | spenta | accesa |
|---|---|---|
| dy mediano | +2,33 px | +0,02 px |
| |dy| mediana / p95 (28 coppie campionate) | 2,34 / 2,80 | 0,41 / 0,70 |
| punti validi (tutta l'immagine, mediana) | 47,2% | 48,3% |
| punti validi (metà bassa) | 57,6% | 59,7% |
| coppie in cui è peggio che spenta | | **0 su 228** |
- Quindi migliora il dy (sotto 1 px, p95 0,70) e non peggiora mai. Il miglioramento dei validi è piccolo perché la scena è un'officina (poche superfici); sulla strada il 07/12 era 90% contro quasi vuoto.
- **Limite:** l'altezza dal piano strada e la distanza NON sono valutabili su questo giro (al chiuso: il piano dà 0,4-1,7 m, senza senso). Altezza e scala con correzione accesa/spenta: NON VERIFICATO, serve un giro all'aperto con A+B.
- Il dy non vede yaw e scala: dy verde non dimostra la depth (provato nel mock: yaw 0,3° = dy ok e errore 15% a 5 m).

## 4. Il sistema "calibra dal primo giro / sistema le camere in corsa": cosa c'è
| Pezzo | Stato | Numeri |
|---|---|---|
| Misura dy sul giro (pitch/roll relativi) `depth_giro.misura_dy` | **provato sul vero** | 07/12 +2,81 px → residuo 0,23; 09/12 +2,37 → 0,41 (p95 0,70) |
| Correzione dy applicata alla B prima dell'SGBM | **solo dentro depth_giro.py, a mano, sul Mac** | non è nel registro né nelle altre pipeline |
| Monitor `monitor_calib.py` (avvisa se dy>1 px, altezza ±3%) | gira, **solo misura**, non corregge | 12 ok / 25 pochi_dati / 14 buio / 2 niente_coppie |
| Correzione in corsa per un'unità con calib buona (pitch/roll/ty/tz) | **parziale** (mock + immagini vere) | pitch 14/14, roll 11/12 ripristinati nel 1° run; ripristino 62% e 52% contro 85% dichiarato: **mancato**; yaw 0/14 (non visibile; il controllo ruota+altezza li rifiuta) |
| Set NUOVO senza tabellone (lente tipica + giro) | **ROSSO** | 0/20 entro uscita; errori 25-60% a 5 m; logger02↔#001 scambiati 0/6; lente tipica ≠ lente reale (curva di distorsione di ±0,004 rompe gli angoli) |
| Scala/yaw dalle targhe | **non valida** | 0-1 targhe utili per giro; per targa da -80% a +56% |
| Scala dalla ruota BLE | **non disponibile** | ruota logger02 spenta dal 03/12; bias del tracciamento 1-2% |
| Procedura primo giro logger nuovo (`mock_logger02_20261207.md` §6) | scritta | 8 passi; passo 2 tabellone a campione (prime 2-3 unità) e passo 4 marker a 3/6,5/13 m **obbligatori** |
| Asmile/#001: correzione in corsa pitch/roll | **candidato, non sul Pi** | fit su 165941, verifica su 171444 mai usato: dy mediana 0,51→0,05, zona peggiore 1,56→0,91; sul 03/12 sera peggiora: vale solo per l'epoca 07/12 |

**Differenza con quanto detto l'8/12 («senza scacchiera, lente da logger02»):** il mock lo smentisce per i set con lente diversa: la correzione in corsa tiene una calib buona, non ne crea una. Il tabellone a campione (una volta per unità) resta il modo di avere la lente; la correzione in corsa poi tiene pitch/roll. Questo va deciso da Daniele: la regola dell'8/12 oggi non ha una prova a favore.

## 5. Monitor dy: perché "pochi_dati" dal 15/12
- Il monitor prende 1 campione ogni 10 s e vuole ≥15 coppie utili (2,5 min di moto). I giri del 14-16/12 sono brevi (1-5 pezzi da ~1 min) e spesso fermi ("fermi 8 su 12"): 13 righe su 14 dal 14/12 sono pochi_dati o buio. Luce ok (96-105).
- Caso 20261216_150410: due blocchi (12-133 s e 1555-1677 s, buco di 24 min) ma il monitor ha contato solo 12 campioni: il secondo blocco non è entrato (video già tolto dal Mac, o fermo). **Ipotesi forte, non provabile ora** (video e log non più disponibili).
- Non è un abbinamento A/B rotto: A e B hanno gli orari allineati (scarto mediano 23 µs il 09/12).

## 6. Cosa va sistemato (ordine di utilità)
1. **Scrivere nel registro la correzione dy** per l'epoca dal 07/12 (valore ~-2,85 px nella convenzione del monitor, con p95 3,9 da controllare dopo) e farla usare a tutte le pipeline di logger02, non solo a depth_giro. Oggi maestro/situazioni/corridoio vedono 2,8 px di scarto non corretto. Va fatto con un test: dy < 1 px su un giro all'aperto.
2. **Un giro all'aperto con A+B** (anche il primo del 18/12), poi: `depth_giro.py --dir <giro>`, altezza per fascia, marker/oggetti a 8 e 12 m col metro non usati nel fit → `banco_fisso_logger02_<data>.json` con la tabella errore 2-5 / 5-10 / 10-20 m. Oggi gate banco fisso: NON chiuso.
3. **Chiarire con Daniele i multipli 1,96 / 2,17 m** dei marker (è il -10% a 6-12 m).
4. Monitor: abbassare la soglia (es. 8 coppie) o dare un esito "ok_breve", e avvisare quando le coppie A+B scaricate sono meno di quelle registrate.
5. Verificare perché le 11 sessioni del 17/12 hanno solo la A.
6. Decidere sul tabellone per i set nuovi (sezione 4).

Strumenti usati: `~/.asmile_depth_venv` con `nice -n 10`, 2 thread, senza SAM 3. Script di misura in scratchpad (non nel repo).
