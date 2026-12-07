# Encoder sterzo #001: cosa si compra su Amazon.it in pochi giorni (07/12/2026, ore 21)

Il breakout AS5047P-TS_EK_AB visto da Daniele (12 €) arriva il 28/12. Ricerca su Amazon.it, CAP 23037, `cerca_prezzi.py` + scheda prodotto.

## Scelta (arriva 12-14/12)
| Pezzo | ASIN | Prezzo | Venditore / spedizione | Consegna |
|---|---|---|---|---|
| Encoder AS5048A 14 bit, SPI+PWM, 17x15 mm | B0FG7RFZVS | 18,99 € | FASIZI EU (100% su 37 voti), spedito da Amazon | 12-14 dic |
| Magnete diametrale NdFeB 6x2,5 N35SH (150 °C) | B07CV8HX3T | 6,10 € + 7,80 € sped. | MTS Magnete (DE) | 14-17 dic |

Merce + spedizione dal sito: ~32,89 €. Il totale vero lo dà solo il checkout (sotto 39 € senza Prime Amazon può aggiungere la spedizione sull'encoder).

**Perché AS5048A e non AS5047P:** nessun AS5047P arriva prima del 25/12 (B0H15G7NPX 31,55 € e B0FLR68Z6Y 38,21 €, tutte e due Amazon US, consegna 25/12). L'AS5048A è assoluto a 14 bit e ha lo stesso frame SPI dell'AS5047 (lettura 16 bit del reg. 0x3FFF, 14 bit di angolo + parità + flag di errore), e c'è chi lo usa su VESC in modalità "AS5047 SPI". **DA VERIFICARE sul banco** con la VESC fw 5.02 prima di montarlo: se non viene letto, si torna all'AS5047P.

## Scartati
- AS5048A B0BRMSJK8J Candeon 22,19 € (stesso chip, costa di più, 14/12); B0CZ78X7LK 27,97 €; B0F7RPKXLC 28,13 €; B08CGYQQN2 31,63 €.
- AS5047P su Amazon: consegna 25/12 (sopra).
- Magneti 6x2 assiali in confezione da 60-200 (Wukong ecc.): sono ad asse, non diametrali, all'encoder non servono.
- Same Sky AMT102-V / AMT22: vedi encoder_as5047p_scelta_20261207.md (incrementale o non letto da fw 5.02).

## Blocco per il pagamento
Il profilo `~/.claude_pw_shop` non è loggato su Amazon e in `acquisti.json` manca `amazon.carta_ultime4` → `amazon.py prepara` non può leggere il totale. Serve che Daniele lanci `amazon.py login`, una volta sola.

## Magnete in Italia entro il 14/12 (richiesta di Daniele, 07/12 sera)
Il magnete MTS (B07CV8HX3T) arriva 14-17/12, troppo tardi. Su Amazon.it non c'è un magnete diametrale venduto da solo che arrivi entro il 14 (si trovano solo magneti assiali). Strada: un kit AS5600 spedito da Amazon, che ha il magnete diametrale nella confezione (di solito Ø6x2,5, lo stesso che va bene per l'AS5048A/AS5047); le schede AS5600 restano di scorta.
- **Scelta: B0FH2G8PLS** 2 pz AS5600 "con magnete", 10,99 €, venduto da Quan Ruiqi, spedito da Amazon, lunedì 14/12. https://www.amazon.it/dp/B0FH2G8PLS
- Alt: B0BGPF3WT3 DollaTek 2 pz 8,99 €, spedito da Amazon, 14/12 (il titolo non dice che c'è il magnete); B0D4YW7NVB Mohicans 4 pz 14,99 €, 14/12.
- Scartati: AliExpress magneti radiali 10 pz ~3,30 € (non arrivano entro il 14); sollau.com (CZ) 0,58 € + spedizione e tempi che non si conoscono; buyneomagnets 50-100 pz 15-19 €.
- Insieme all'encoder B0FG7RFZVS: 18,99 + 10,99 = 29,98 € (sotto i 39 €, senza Prime la spedizione la dice il checkout).
- Pagamento: ancora bloccato, il profilo Amazon non è loggato (`amazon.py stato` = NO) e manca `carta_ultime4`.

## AS5600 o AS5048A per pilotare il motore? (domanda di Daniele, 07/12 notte)
- **Per la VESC serve l'AS5048A (o l'AS5047P).** L'AS5600 parla I2C o dà un'uscita analogica/PWM unica: la VESC fw 5.02 tra i sensori ha AS5047 SPI, ABI, sin/cos (due canali), AD2S1205, non l'I2C dell'AS5600. Il motivo vero per scartarlo è questo, non la precisione.
- **La precisione non è il problema:** AS5600 12 bit = 0,088° all'albero motore → circa 0,005° al manubrio con 1:18,75 (0,008° con 1:11,25). AS5048A 14 bit = 0,022°. Tutte e due bastano largamente.
- **Velocità:** l'AS5600 è fatto per sostituire un potenziometro; col filtro lento di fabbrica risponde in circa 2 ms, e l'I2C è lento. Per la commutazione FOC serve una lettura rapida in SPI come quella dell'AS5047/48.
- **AS5600 ordinato solo per il magnete** diametrale nella confezione; le schede restano di scorta (al massimo come secondo sensore di posizione letto dal Pi, ma il manubrio ha già l'AMT22).
- Resta da verificare sul banco che la VESC 5.02 legga l'AS5048A in modalità "AS5047 SPI"; se no, AS5047P (25/12).

## Ordinati i sensori d'angolo magnetici per lo sterzo
<!-- voce di Daniele, 07/12/2026 -->
Ordinati. Sul carrello Amazon ci sono 2 AS5600 da 12 bit (AYWHP, €10,99) e 2 encoder magnetici da 14 bit (Lobamop, €25,92), €36,91 in tutto, arrivo lunedì 14 dicembre. L'AS5047D/P l'ho tolto.
