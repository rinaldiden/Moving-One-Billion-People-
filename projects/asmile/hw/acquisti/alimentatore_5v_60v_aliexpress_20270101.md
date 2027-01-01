# Alimentatore 5 V da 48 V per #001 - giro 2 su AliExpress, 60 V ammessi (01/01/2027, seguito R254)

Daniele: «Vanno bene quelli che arrivano a 60V. Nessun picco di frenata rigenerativa. [...] Voglio solo schede come quella che ti ho mandato io o le prime due che mi hai mandato.»
Correzione al giro 1: avevo scartato il TPS54560 per i picchi del rigenerativo, che su #001 non c'è. Vincolo vero: 13S carica 54,6 V < 60 V.
Forma: solo schedina nuda non isolata (come TPS54560 https://a.aliexpress.com/_caxLkEQG e i n.1-2 del giro 1). Scartati incapsulati, da auto, USB, regolabili con display, alimentatori da banco.
Cercato con `compra-miglior-prezzo/cerca_prezzi.py --fonti aliexpress` (8 ricerche, grezzi in `ali_5v_60v_20270101/`). Filtro skill: voto >=4,5 e >=50 venduti.
LIMITE: pagine prodotto non leggibili da script: dati dalla ricerca (titolo, prezzo, voto, venduti). Variante da scegliere e spedizione NON VERIFICATE.

## TPS54560 5,5-60 V (come quella di Daniele)
- 1005007053307513 - 1,82 EUR (1 pz o 5 pz), 10000+ venduti https://it.aliexpress.com/item/1005007053307513.html
- 1005007174957390 - 4,23 EUR (1 o 10 pz), 2000 venduti https://it.aliexpress.com/item/1005007174957390.html
- 1005009578516587 - 3,55 EUR (1-10 pz), 534 venduti https://it.aliexpress.com/item/1005009578516587.html
- 1005009760482444 - 4,52 EUR, Choice, 166 venduti https://it.aliexpress.com/item/1005009760482444.html

## Altra schedina 60 V
- 1005009874876367 - 6,5-60 V -> 5 V 5 A, 3,87 EUR, 4,9 stelle, 434 venduti https://it.aliexpress.com/item/1005009874876367.html

## Le due del giro 1 (restano valide)
- 1005010168773022 - 10-110 V -> 5 V 5 A, 3,94 EUR, 4,9, 1000+ https://it.aliexpress.com/item/1005010168773022.html
- 1005007014032926 - 9-120 V -> 5 V 3A/5A, 5,81 EUR, 4,9, 91 https://it.aliexpress.com/item/1005007014032926.html

## Scartati in questo giro
Mini560 (20 V), XL4016/XL4015/LM2596 (40 V), 8A "25 V", MP1584 (24 V), 12-72 V 5V 15 W incapsulato (3 A veri), 8-90 V con USB, alimentatori da banco e da rete.

## Note
- TPS54560 = 5 A di picco del chip: su schedina senza dissipatore ~3 A continui; il Pi 5 di #001 ne usa ~2. Prova al banco 54,6 V, 3 A, 20 min.
- Variante: prendere l'uscita 5 V fissa, non la regolabile.
- Fusibile 1,5-2 A lato 48 V (D143). Niente comprato: decide Daniele.
