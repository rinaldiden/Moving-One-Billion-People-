# Alimentatore 5 V da 48 V per #001 - versione AliExpress (seguito di R254, 01/01/2027)

Richiesta di Daniele: «intendo un modulo così» (TPS54560 5,5-60 V -> 5 V, https://a.aliexpress.com/_caxLkEQG): cercare su Ali quello che serve.
Cercato con `compra-miglior-prezzo/cerca_prezzi.py --fonti aliexpress` (7 ricerche, risultati grezzi in `ali_5v_48v_20270101/`).
LIMITE: le pagine prodotto di Ali non si leggono da script (captcha o JavaScript), quindi i dati vengono dalle schede della ricerca (titolo, prezzo, voto, venduti). Chip, corrente continua vera e negozio sono NON VERIFICATI.

## Il TPS54560 non va bene per la 13S
- TPS54560 (TI): ingresso consigliato fino a 60 V, massimo assoluto 65 V. La 13S carica fa 54,6 V, con i picchi di BBS02 e VESC (e il rigenerativo) il margine è troppo poco. È lo stesso limite del Pololu D42V55F5 di oggi: non è un passo avanti.
- Sui moduli piccoli il "5 A" è di picco: senza dissipatore ne reggono 2,5-3 continui.

## Candidati nello stesso formato (modulo piccolo, non isolato), ingresso oltre i 75 V
1. 10-110 V -> 5 V 5 A, 3,94 EUR, 4,9 stelle, oltre 1000 venduti. https://it.aliexpress.com/item/1005010168773022.html (spedizione non letta)
2. 9-120 V -> 5 V 3 A/5 A, 5,81 EUR, 4,9 stelle, 91 venduti. https://it.aliexpress.com/item/1005007014032926.html (scegliere la variante 5 V 5 A)
3. 13-90 V -> 5 V fino a 5 A, incapsulato da auto, 6,63 EUR, Choice, 4,8 stelle, 424 venduti. https://it.aliexpress.com/item/1005008124441727.html
4. 12-72 V -> 5 V per computer di bordo, 17,79 EUR, spedizione gratis, 4,8 stelle, 141 venduti. https://it.aliexpress.com/item/1005008153347036.html
Scartati: TPS54560 (60 V), Mini560 (massimo 20 V), LM2596 (40 V), 8A "25 V", quelli da 24 V in uscita, quelli solo USB.

## Consiglio (la decisione è di Daniele)
- Ordinare 2 pezzi del n.1 (uno di scorta) insieme a 1 pezzo del n.3: meno di 15 EUR in tutto, si prova al banco e si tiene il migliore.
- Prova al banco prima di montarlo: 54,6 V in ingresso, 3 A di carico per 20 minuti, temperatura e 5 V ai pin del Pi; poi sulla bici con i picchi del motore.
- Serve comunque il fusibile da 1,5-2 A sul lato 48 V (D143).
- Consegna da Ali: di solito 1-2 settimane, quindi non entro il 04/01: fino ad allora resta il Pololu.
