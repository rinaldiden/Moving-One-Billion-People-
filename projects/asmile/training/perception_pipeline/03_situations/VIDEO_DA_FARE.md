# VIDEO DA FARE — ordinati per quanto servono ad Asmile (sicurezza prima)

Ricostruito da `registro_situazioni.py` (dati fino al 2026-12-14). Per ogni voce: cosa manca ai MINIMI scritti prima di contare (`03_situations/minimi_situazioni.json`). Un episodio conta solo se solido (sensori+scena o parole tue). Le voci marcate PROPOSTA sono situazioni nuove che restano da confermare da te.

Regole per tutti i video: la bici DEVE muoversi (sulla ferma non conta), niente frenate di prova, e luoghi diversi (non sempre lo stesso vicolo).
Attenzione ai numeri 'solidi' di persone/ostacoli/stop: vengono dalla scena (posizione nel fotogramma, distanza grezza ~+-25%) letta con i sensori solo su 12 sessioni agganciate: sono un massimo, non una garanzia. Le sessioni senza sensori contano solo come candidate.

## 1. [sicurezza] POCA LUCE: giri al tramonto (circa 16:30-17:15) (stato: mancante)
- Oggi: 157 sessioni con video scuro (quasi tutte logger, forse ferme): moto NON MISURATO. Servono 4 sessioni con la bici in moto, 2 giorni, 600 s in moto.
- Avviso: le OV9281 (mono) con poca luce sono al limite. Meglio il TRAMONTO (circa 16:30-17:15, ancora un po' di luce) che il buio pieno: al buio pieno il video e' quasi nero e non insegna niente ad Asmile.
- Dove/quando: gli stessi posti dove hai gia' filmato di giorno, al calare della luce (16:30-17:15 a dicembre), non al buio pieno, con persone, stop e ostacoli bassi nei passaggi: cosi' ogni situazione di sicurezza ha anche la sua versione con poca luce.

## 2. [sicurezza] PRECEDENZA (stato: mancante)
- Oggi: 0 episodi solidi in 0 sessioni e 0 giorni (+0 candidati non sicuri). Minimo: 10 episodi, 4 sessioni, 3 giorni.
- Dove: incrocio con precedenza (senza stop): cedere il passo a chi arriva.
- Quanti: circa 10 passaggi, in almeno 4 posti nuovi, su 3 giorni in piu'; fra questi almeno 2 con poca luce (sera/alba), almeno 3 di giorno.
- Attenzione (riconoscimento): nessuna classe 'dai precedenza' in segmentazione e nessuna risposta di Daniele. Anche se la situazione c'e' gia' nei video, oggi non la riconosciamo: va guardata insieme.

## 3. [sicurezza] INCROCIO (stato: scarsa)
- Oggi: 1 episodi solidi in 1 sessioni e 1 giorni (+1 candidati non sicuri). Minimo: 12 episodi, 5 sessioni, 3 giorni.
- Dove: incroci e immissioni, anche senza visuale (curva cieca), con auto che possono passare.
- Quanti: circa 11 passaggi, in almeno 4 posti nuovi, su 2 giorni in piu'; fra questi almeno 2 con poca luce (sera/alba), almeno 2 di giorno.
- Attenzione (riconoscimento): solo risposte di Daniele e regola candidata (la forma dell'incrocio non e' misurata). Anche se la situazione c'e' gia' nei video, oggi non la riconosciamo: va guardata insieme.

## 4. [sicurezza] PASSAGGIO STRETTO (stato: scarsa)
- Oggi: 4 episodi solidi in 1 sessioni e 1 giorni (+0 candidati non sicuri). Minimo: 12 episodi, 4 sessioni, 3 giorni.
- Dove: passaggi tra paletti, auto parcheggiate e muri (pochi cm oltre la bici), con e senza persone.
- Quanti: circa 8 passaggi, in almeno 3 posti nuovi, su 2 giorni in piu'; fra questi almeno 2 con poca luce (sera/alba).
- Attenzione (riconoscimento): solo risposte di Daniele; la larghezza richiede la distanza stereo (solo finestre delle frenate). Anche se la situazione c'e' gia' nei video, oggi non la riconosciamo: va guardata insieme.

## 5. [sicurezza] VEICOLO IN ARRIVO (stato: scarsa)
- Oggi: 4 episodi solidi in 4 sessioni e 3 giorni (+1 candidati non sicuri). Minimo: 15 episodi, 5 sessioni, 3 giorni.
- Dove: auto che arrivano incontro in una strada stretta o da un incrocio, a due velocita'.
- Quanti: circa 11 passaggi, in almeno 1 posti nuovi; fra questi almeno 2 con poca luce (sera/alba), almeno 2 a velocita' normale (8-15 km/h).

## 6. [sicurezza] BICI PEDONE GRUPPO (stato: scarsa)
- Oggi: 6 episodi solidi in 4 sessioni e 3 giorni (+90 candidati non sicuri). Minimo: 10 episodi, 4 sessioni, 3 giorni.
- Dove: gruppi di persone/bici ravvicinati: marciapiede stretto, uscita da scuola o bar, mercato.
- Quanti: circa 4 passaggi; fra questi almeno 2 con poca luce (sera/alba).

## 7. [sicurezza] PEDONE VICINO (stato: scarsa)
- Oggi: 38 episodi solidi in 9 sessioni e 4 giorni (+276 candidati non sicuri). Minimo: 15 episodi, 5 sessioni, 3 giorni.
- Dove: persone vicine in centro, a passo d'uomo e in un viale piu' veloce (fino a ~12 km/h).
- Quanti: circa 2 passaggi; fra questi almeno 2 con poca luce (sera/alba).

## 8. [PROPOSTA da confermare] PERSONA AL LAVORO SU STRADA (stato: mancante)
- Oggi: 0 episodi solidi in 0 sessioni e 0 giorni (+0 candidati non sicuri). Minimo: 5 episodi, 3 sessioni, 2 giorni.
- Dove: cantiere o persona che lavora in strada con cartello.
- Quanti: circa 5 passaggi, in almeno 3 posti nuovi, su 2 giorni in piu'.

## 9. [PROPOSTA da confermare] VEICOLO IN MANOVRA (stato: scarsa)
- Oggi: 1 episodi solidi in 1 sessioni e 1 giorni (+0 candidati non sicuri). Minimo: 8 episodi, 3 sessioni, 2 giorni.
- Dove: furgoni o auto che fanno manovra davanti a te.
- Quanti: circa 7 passaggi, in almeno 2 posti nuovi, su 1 giorno in piu'.

## 10. [PROPOSTA da confermare] CURVA CIECA (stato: scarsa)
- Oggi: 2 episodi solidi in 1 sessioni e 1 giorni (+0 candidati non sicuri). Minimo: 8 episodi, 3 sessioni, 2 giorni.
- Dove: curva stretta senza visuale (come quella a sinistra di 90 gradi del 25/11).
- Quanti: circa 6 passaggi, in almeno 2 posti nuovi, su 1 giorno in piu'.

## 11. [sicurezza] ANIMALE (stato: mancante)
- Oggi: 0 episodi solidi in 0 sessioni e 0 giorni (+10 candidati non sicuri). Minimo: 5 episodi, 3 sessioni, 2 giorni.
- Dove: cani/gatti al guinzaglio o liberi vicino alla strada (anche solo 5 passaggi).
- Quanti: circa 5 passaggi, in almeno 3 posti nuovi, su 2 giorni in piu'.

## 12. [sicurezza] CORDOLO MARCIAPIEDE (stato: mancante)
- Oggi: 0 episodi solidi in 0 sessioni e 0 giorni (+131 candidati non sicuri). Minimo: 10 episodi, 4 sessioni, 2 giorni.
- Dove: cordoli e bordi del marciapiede alti vicino al percorso (aiuole, fioriere).
- Quanti: circa 10 passaggi, in almeno 4 posti nuovi, su 2 giorni in piu'; fra questi almeno 3 di giorno.
- Attenzione (riconoscimento): solo risposte di Daniele; nella scena manca la posizione laterale del bordo. Anche se la situazione c'e' gia' nei video, oggi non la riconosciamo: va guardata insieme.

## 13. [sicurezza] SEMAFORO (stato: mancante)
- Oggi: 0 episodi solidi in 0 sessioni e 0 giorni (+13 candidati non sicuri). Minimo: 10 episodi, 3 sessioni, 2 giorni.
- Dove: un semaforo: rosso (fermarsi) e verde (ripartire).
- Quanti: circa 10 passaggi, in almeno 3 posti nuovi, su 2 giorni in piu'; fra questi almeno 3 con poca luce (sera/alba), almeno 3 di giorno.
- Attenzione (riconoscimento): la classe c'e' ma nessuna risposta di Daniele sul comportamento. Anche se la situazione c'e' gia' nei video, oggi non la riconosciamo: va guardata insieme.

## 14. [PROPOSTA da confermare] AUTO FERMA LATERALE (stato: scarsa)
- Oggi: 1 episodi solidi in 1 sessioni e 1 giorni (+2 candidati non sicuri). Minimo: 8 episodi, 3 sessioni, 2 giorni.
- Dove: auto parcheggiate di lato: rallentare e allargare.
- Quanti: circa 7 passaggi, in almeno 2 posti nuovi, su 1 giorno in piu'.

## 15. [guida] VEICOLO SORPASSO (stato: mancante)
- Oggi: 0 episodi solidi in 0 sessioni e 0 giorni (+0 candidati non sicuri). Minimo: 10 episodi, 4 sessioni, 3 giorni.
- Dove: auto che ti superano da dietro/da lato vicino.
- Quanti: circa 10 passaggi, in almeno 4 posti nuovi, su 3 giorni in piu'; fra questi almeno 3 di giorno.
- Attenzione (riconoscimento): serve il moto laterale del veicolo (tracce/distanza), oggi non c'e'. Anche se la situazione c'e' gia' nei video, oggi non la riconosciamo: va guardata insieme.

## 16. [PROPOSTA da confermare] INVERSIONE MARCIA (stato: mancante)
- Oggi: 0 episodi solidi in 0 sessioni e 0 giorni (+0 candidati non sicuri). Minimo: 3 episodi, 2 sessioni, 2 giorni.
- Dove: strada chiusa o troppo stretta: fermarsi, fare manovra, ripartire.
- Quanti: circa 3 passaggi, in almeno 2 posti nuovi, su 2 giorni in piu'.

## 17. [PROPOSTA da confermare] ARRIVO DESTINAZIONE (stato: scarsa)
- Oggi: 1 episodi solidi in 1 sessioni e 1 giorni (+0 candidati non sicuri). Minimo: 8 episodi, 3 sessioni, 2 giorni.
- Dove: arrivare alla meta e fermarsi (negozio, portone): non e' uno stop ne' un ostacolo.
- Quanti: circa 7 passaggi, in almeno 2 posti nuovi, su 1 giorno in piu'.

## 18. [base] STRADA APERTA (stato: scarsa)
- Oggi: 27 episodi solidi in 10 sessioni e 4 giorni (+124 candidati non sicuri). Minimo: 50 episodi, 8 sessioni, 4 giorni.
- Dove: tratti liberi senza niente: servono anche questi, per non frenare a vuoto.
- Quanti: circa 23 passaggi; fra questi almeno 4 con poca luce (sera/alba).

---
## Situazioni gia' coperte (non serve girare)

- ostacolo_fermo: 32 episodi, 10 sessioni, 5 giorni
- stop_richiesto: 18 episodi, 8 sessioni, 4 giorni
- curva: 198 episodi, 26 sessioni, 11 giorni

## Da guardare con te (unknown, non sono video da fare)

- 258 momenti in 26 sessioni non hanno una situazione chiara. Cause principali: linea o cartello di stop visto ma la bici non si ferma (cont (66); veicolo vicino, bici senza sensori agganciati (64); unknown (51); nessuna regola (36).
- 33 'cose nuove' (segmenti non conosciuti) aspettano il tuo nome nel registro classi_nuove.
