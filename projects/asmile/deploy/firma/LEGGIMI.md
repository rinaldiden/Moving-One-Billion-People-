# La firma di Daniele e le versioni di Asmile — guida semplice

Stato 06/12: **provato a banco sul Mac, NON installato sul Pi** (#001 e' spento). Quando si installa serve il "vai" di Daniele.

## Perche'
Oggi il Pi accetta qualunque file messo nella cartella del codice. Con la firma, il Pi guida **solo** se il codice e' quello che
Daniele ha firmato, byte per byte. Se un file cambia (un errore, una copia a meta', un intruso) la guida **non si arma**, suona
il buzzer e il Pi torna da solo all'ultima versione che andava bene.

## 1. Una volta sola: creare la tua firma (1 comando)
```
deploy/firma/crea_chiave.sh
```
- ti chiede una **passphrase** (due volte): scegline una lunga e ricordala, **non si recupera**;
- la chiave privata (gia' cifrata dalla passphrase) va nel **Portachiavi** (voce `asmile-firma-rilascio`), su disco non resta niente;
- la chiave pubblica finisce in `config/chiave_pubblica_rilascio.pub` (e' pubblica: va nel repo e sul Pi);
- ti stampa l'**impronta**: annotala.
Poi: `git add config/chiave_pubblica_rilascio.pub` e commit. La chiave privata la genera solo te: gli agenti non la vedono mai.

## 2. Ogni volta che vuoi mandare una versione sul Pi
```
python3 deploy/firma/prepara_versione.py            # raccoglie codice, config, modelli ONNX, regole; scrive manifest.json
deploy/firma/firma_versione.sh ~/asmile_rilasci/<versione>   # scrivi FIRMO, poi la passphrase
```
`prepara_versione.py` si ferma se trova un indirizzo IP, una password o una chiave in un file. La cartella
`~/asmile_rilasci/<versione>` sta fuori dal repo (mai su git).

## 3. Sul Pi (da FERMO: interruttore OFF e bici ferma)
Copi la cartella sul Pi (scp) e lanci `installa_versione.sh installa <cartella>`. Il Pi:
1. controlla la firma con la tua chiave pubblica e ogni sha256 di ogni file; se non torna **rifiuta** e non scrive niente;
2. copia in una cartella **nuova** `/data/asmile/versioni/<versione>/` (mai sopra una vecchia), la rende di sola lettura;
3. sposta il collegamento `attiva`; la vecchia resta li' intatta;
4. **non riavvia niente**: i servizi useranno la nuova al prossimo avvio.
La nuova e' "in prova". Dopo **10 minuti di funzionamento sano** diventa `buona`. Se la nuova non passa il controllo, se un servizio
cade o si riavvia da solo, o se ci sono piu' di 3 avvii senza conferma, il Pi rimette da solo `attiva = buona`.

## 4. Come si torna indietro
- da solo: vedi sopra (`buona`);
- a mano, da fermo: `installa_versione.sh ripristina`;
- se **nessuna** versione passa il controllo: la guida non si arma e il Pi funziona come bici normale col registratore (si frena a mano).

## 5. Modo GUIDA / FERMO
Interruttore ON: **rete spenta del tutto** (wifi bloccato, Tailscale e aggiornamenti fermi e mascherati). Interruttore OFF **e** ruota
ferma: rete e aggiornamenti permessi. Al boot si parte in GUIDA (rete spenta) finche' il master non vede interruttore OFF e ruota ferma.
Quindi mentre la bici e' accesa non ci si collega via ssh: e' voluto.

## Onesta' sui limiti
- Il controllo sul Pi protegge da file sbagliati/corrotti, da aggiornamenti non firmati e da chi non e' root. **Un attaccante con root sul Pi
  puo' ancora cambiare il controllo stesso**: per questo il passo successivo e' il watchdog ESP32 (hash del manifest nel battito) e,
  piu' avanti, root verificata (dm-verity / secure boot). Vedi `agents/sicurezza/ARCHITETTURA_SICUREZZA.md`.
- Il controllo e la chiave pubblica vanno installati **una volta** in `/usr/local/lib/asmile-sicurezza` e `/etc/asmile` (root in sola
  lettura, da IDLE): non dentro la versione che controllano.
- La prova interattiva della passphrase (il terminale che la chiede) NON e' verificata: a banco la passphrase e' passata da un askpass finto.

## Prova a banco
`deploy/firma/test_banco_firma.sh` rifa tutto con chiavi di prova usa-e-getta (64 controlli: firma falsa, file cambiato, versione che
crasha, ritorno alla buona, installazione solo da fermo, segreti, modo guida/fermo).
