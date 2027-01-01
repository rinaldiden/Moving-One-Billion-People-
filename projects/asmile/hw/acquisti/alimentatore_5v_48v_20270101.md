# Alimentatore 5 V >=5 A da batteria 48 V per il Pi 5 di #001 - richiesta R254 (01/01/2027)

Richiesta: «alimentatore 5A almeno 5V con ingresso per la batteria 48V, miglior compromesso su Amazon che arrivi il 4 gennaio». NIENTE ACQUISTATO: la spesa la decide Daniele.
Letto dalle pagine Amazon.it il 01/01/2027 con indirizzo di consegna **CAP 23037 (Tirano)**, confermato nella pagina ("Il tuo indirizzo di consegna: 23037"). Sessione senza account: le date sono quelle per un non-Prime; con l'account di Daniele possono essere diverse (NON VERIFICATO). Le caratteristiche elettriche sono quelle scritte dal venditore, tranne dove dico "PDF".

## Risultato onesto sulla data
**Nessun convertitore 48 V -> 5 V >= 5 A risulta consegnabile entro lunedi 04/01 a Tirano.** La consegna piu' vicina letta e' **giovedi 07/01** (Bauer, "ordina entro 2 h 13 min" al momento della lettura). Gli altri: venerdi 08/01 o sabato 09/01. Gli annunci con data entro il 04 non esistono tra quelli letti; quelli di venditori terzi vanno dal 15/01 a inizio febbraio. Se il 04 e' vincolante, l'unica strada e' tenere il Pololu D42V55F5 che c'e' gia' (5 V, 5,5 A, ingresso 60 V).

## Cosa serve e come ho filtrato
- Ingresso: 13S = 54,6 V carica, ~39 V scarica; BBS02 e VESC sulla stessa batteria, quindi picchi. Un modulo "60 V max" lascia 5,4 V (10%) di margine: poco. Meglio 75 V.
- Uscita 5 V, >= 5 A continui. Scartati: tutti quelli con solo USB (3 A: B09GFBB47L, B09GFFV8PC, B09GF1Z54G, B0DSQ2XL87), quelli "5 V 5 A" da 25 W senza margine con ingresso 60 V (B0CZDMJNVQ, 22,69 EUR, 3,9 stelle), quelli a 3 A (B0CZDRH6P8, 72 V ma solo 3 A), regolabili generici (uscita da tarare).
- Scartati per consegna oltre 2 settimane: B0FZ5X7X74 (22/01), B0DB5T6RW2 (15/01), B0CBKNLN7H (20/01), B0HC3BXRRP (26/01), isolati da 48 EUR (28/01), ecc.

## Le 3 opzioni

### 1) MIGLIOR COMPROMESSO e anche la PIU' ROBUSTA - Bauer Electronics 48 V -> 5 V 20 A isolato
- Link: https://www.amazon.it/dp/B0D2P4NVRX
- Prezzo 39,99 EUR. Spedito da Amazon ("Spedizione Gratuita"), disponibilita' immediata. Consegna letta: **giovedi 07/01**. Resi: "restituibile entro 14 giorni dalla consegna". Recensioni 4,7/5 su 55 valutazioni. Venditore esatto (Bauer o Amazon): non letto in modo chiaro.
- Ingresso **36-75 V** (titolo scheda "Input 36-75V", anche sistemi 60 e 72 V). Uscita **5 V, 20 A, 100 W**. Isolamento galvanico (nel PDF: "YES (functional)"). Regolazione di carico <1% (PDF).
- Dimensioni (PDF allegato alla pagina, serie ISOLATED 002/0824): **74 x 74 x 30 mm**, < 290 g. Incapsulato in resina epossidica, IP67 nella pagina, IP68 nel PDF; temperatura -35 ~ +80 C. Cavi 16 cm AWG16 (1,31 mm2) sia in ingresso sia in uscita, estremita' stagnate.
- Protezioni (PDF): corto circuito, sovraccarico, sovratemperatura, sovratensione. **Protezione inversione polarita': NO** (PDF). Efficienza tipica 90-92% (PDF, la colonna del 5 V 48 V non e' leggibile con certezza).
- Pro: unico trovato con 75 V (margine 20 V sul 54,6 V), 20 A (il Pi 5 ne usa ~2), isolato (il 5 V del Pi non e' legato al -48 V dei motori: meno rumore e meno danni se salta qualcosa), incapsulato, cavi gia' pronti, da Amazon.
- Contro: **non entra nel case** (74x74x30 contro 25,4x25,4 del Pololu): va FUORI, sotto, come l'UBEC del servo. Minimo 36 V: a fine batteria con picco del motore la 13S puo' scendere vicino a 36 V (tagli e cali da controllare con il VESC: soglia di taglio batteria configurata). Niente protezione da inversione: serve il fusibile e il connettore a prova di errore. Carico minimo dell'isolato: non dichiarato (NON VERIFICATO; il Pi sta al ~10% di 20 A). Arriva il 07/01 non il 04.

### 2) PIU' ECONOMICA con 75 V... quasi: MZHOU 10-72 V -> 5 V 5 A
- Link: https://www.amazon.it/dp/B0D3V5FZPT
- Prezzo 19,99 EUR. Venduto da Mzhou, spedito da Amazon, disponibilita' "solo 3". Consegna: **venerdi 08/01**. Resi 14 giorni dalla consegna. Recensioni 4,9/5 su 73.
- Ingresso 10-72 V, uscita 5 V **5 A max (25 W)**, con fusibile nel modulo, incapsulato. 6 x 3 x 2 cm, 85 g. Non isolato (scheda: "buck").
- Pro: meno della meta' del Bauer, 72 V di ingresso, entra quasi in uno spazio piccolo (in case? no: 6x3x2 cm contro 2,5x2,5 del Pololu; fuori case).
- Contro: **5 A "MAX" = nessun margine** sul richiesto (il Pololu attuale da 5,5 A e' meglio); il fusibile interno se salta ferma il Pi; venditore cinese; non isolato.

### 3) PIU' ECONOMICA pura con 10 A - Weishuo 36/48 V -> 5 V 10 A (20-60 V)
- Link: https://www.amazon.it/dp/B0CZP28DV8
- Prezzo 19,99 EUR. Spedito da Amazon, "solo 3". Consegna **sabato 09/01**. Resi: 14 giorni dalla consegna (30 per ripensamento). 4,0/5 su 119.
- Ingresso **20-60 V**, uscita 5 V 10 A 50 W, guscio alluminio + silicone, IP68 dichiarato, 66 x 60 x 22 mm, 100 g, cavi 13 cm. Protezioni: sovratensione, sovracorrente, corto, sovratemperatura. Non isolato.
- Pro: prezzo, 10 A, impermeabile.
- Contro: **60 V max contro 54,6 V carica**: margine 5,4 V, sui picchi del motore e sul rigenerativo e' il punto debole (la 13S carica + un picco oltre 60 V lo brucia); qualita' 4,0 stelle; non entra nel case. Simile: YWBL-WH https://www.amazon.it/dp/B07X3VQ9KH (34,05 EUR, 8-60 V, 10 A, 5,0/5, consegna 08/01): stessa limitazione a 60 V e costa 14 EUR in piu'.

## Caduta di tensione del cavo 5 V, modulo fuori dal case (30 cm, 5 A)
Rame 0,0175 ohm mm2 / m, andata e ritorno = 0,6 m:
- 1,5 mm2: R = 0,0175 x 0,6 / 1,5 = 7 mohm -> **35 mV** a 5 A (0,7%).
- 1 mm2: 10,5 mohm -> **52 mV** (1%).
- 0,75 mm2: 14 mohm -> 70 mV (1,4%).
- Aggiungi i cavi del modulo Bauer (16 cm AWG16, andata e ritorno: circa 4 mohm, 21 mV). Totale con 1,5 mm2: circa 56 mV a 5 A; a 2 A reali del Pi circa 22 mV. Il Pi 5 non negozia la potenza (pin 2/4) e si lamenta sotto ~4,63 V: con 5,0 V nominali da modulo c'e' margine. Se il modulo regola 5,0 V secco, meglio misurare i 5 V ai pin del Pi sotto carico (Pi + Uno + ventola) prima di chiudere il case.

## Consiglio (mio, la decide Daniele)
1. Se accetta il 07/01 e di montare fuori dal case: **Bauer B0D2P4NVRX, 39,99 EUR**. Il resto dei dati vale l'unico compromesso tra ingresso 75 V, 20 A e isolamento.
2. Se il 04 e' vincolante: non c'e' un'alternativa su Amazon; tenere il Pololu D42V55F5 (60 V, 5,5 A) gia' in uso.
3. Non comprare il Weishuo o YWBL (60 V) per sostituire il Pololu: non danno piu' tensione dell'attuale (anche 60 V) e nessun vantaggio elettrico.
4. Prima del montaggio: controllare con il VESC la tensione minima sotto picco della 13S (deve restare > 36 V), mettere fusibile 1,5-2 A sul lato 48 V (stesso valore D143), misurare i 5 V ai pin del Pi sotto carico, e annotare il pezzo in `agents/retrofit/PROSSIMO_INTERVENTO_HW_001.md`.

## Non verificato
- Date di consegna per l'account di Daniele (Prime/indirizzo salvato).
- Corrente continua reale, ondulazione, carico minimo e tenuta ai picchi della batteria: solo dati di scheda/PDF del venditore.
- Il Bauer ha il PDF con piu' modelli (01-40 ... 03-41): la riga del 5 V 48 V e' stata letta dalle colonne, non da una tabella singola.
- Venditore preciso e politica resi oltre il testo letto.

## Comprato da Daniele (01/01/2027 sera, AliExpress, ordine 8218076718438453 e altro)
- Modulo buck 9-120 V, variante 5V, ZC Technology Store, 5,99 € (tot. 9,06 €)
- TPS54360-5V «60V 5A» Ze Jie Store, 5,10 € (tot. 8,15 €): ATTENZIONE il TPS54360 è da 3,5 A (il TPS54560 è il 5 A); il Pi tira 1,7 A, basta ma con meno margine.
All arrivo: tester su uscita a vuoto e col Pi sotto carico (5,0-5,2 V).
