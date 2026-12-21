# Asmile v1.2.12 — da fare (aperto il 21/12/2026)

| # | cosa | decisione | stato |
|---|---|---|---|
| 1 | Sterzo fino a 45 gradi e 60 gradi/s sotto 8 km/h (ruota); sopra 20/20 | D055 | PRONTO, da provare (21/12 sera, maestro GUIDA): regole + asmile/sterzo.py + servizio + esecutore (copia privata asmile_v1_2_12), 0 sterzate oltre 20 sopra 8 km/h nel rigioco; margine fino a 30 (default da confermare). Restano banco a 45 gradi e mock. `v1_2_12_guida/RAPPORTO.md` |
| 2 | Zero dello sterzo controllato nei primi rettilinei: fuori di 5 gradi = sterzo non comanda + buzzer | D057 | DA FARE |
| 3 | Cordoli/marciapiedi/bordi come ostacoli (D056): testa NON basta (tetto 0,60); RETE INTERA di Asmile riallenata col maestro + fascia cordolo | D056, Daniele 21/12 18:10 | IN CORSO: set e criterio "nettamente migliore" pronti (giudica.py, scritto prima); allenamento notturno parte a maestro finito (notte.sh). `training/segmentation/rete_intera_20261221/RAPPORTO.md` |
| 4 | Orologio vero all'avvio (niente sessioni 20261030_1800xx) | già promesso | DA FARE |
| 6 | Lontano dai muri con più decisione: correzione proporzionale al margine mancante, prima e tenuta | D058 | PRONTO, da provare: gradi dalla cinematica (p50 10,6 -> 7,7 al 10:03), prima dal muro a 4-8 m, tenuta col lato ricordato 2 s. `v1_2_12_guida/RAPPORTO.md` |
| 7 | Lo scarto motore/manubrio non ferma la corsa (porta al target) | D059 | PRONTO, da provare (copia privata): stop "oltre il gioco" 43 -> 1 sui 4 giri; banco VESC finto verde. `v1_2_12_guida/RAPPORTO.md` |
| 8 | Niente ping-pong fra due muri: centro del varco, limite dal margine opposto | D060 | PRONTO, da provare: discesa 16:55 37-49 s ping-pong 2 serie -> 0 (test); altrove giro aperto 11 -> 9, semichiuso da guardare sul mock. `v1_2_12_guida/RAPPORTO.md` |
| 9 | Strisce: niente fermata se non c'è nessuno | D061 | GUIDA FATTA: vernice mai ostacolo + X1 persona di lato che non entra; 883/1047 s erano righe del vecchio percorso in ombra (servo 0). `v1_2_12_guida/RAPPORTO.md` |
| 10 | Stop: vederli tutti (banco) e fermarsi alla linea | D062 | GUIDA FATTA (rallenta della linea mai sotto 4,3 km/h; tabella stop dei 4 giri nel rapporto); VISTA IN CORSO (21/12 sera): etichette del maestro rifatte con D064 (10:03: da 11 "stop" di cui 9 strisce a 7 stop veri; 16:55 fondo discesa preso; freccia 740-744 s = negativo), stop nel set della rete intera solo se confermato (SAM 3 71 -> 27 fotogrammi), criterio stop del giudizio alzato prima degli esami (>= 5/10 sul banco, falsi <= 3); numeri stanotte (rete intera) e dopo (testa stop, `dopo_notte.sh`). `v1_2_12_guida/RAPPORTO.md`, `../segmentation/stop_semaforo_20261221/RAPPORTO.md` |
| 11 | Semaforo: quale lampada è accesa (camere mono) + regola | D063 | REGOLA PRONTA IN OMBRA (`guida_v1212.semaforo`, ingresso st['semaforo']); VISTA: metodo pronto senza testa (lampada accesa nel corpo + due camere + tempo, 0,06 ms), ma sui video di #001 un solo incrocio confermato (14 fotogrammi, solo rosso, 0 sbagliati): troppo pochi; serve un giro dei 4 semafori di Tirano (5 passaggi ciascuno, cielo coperto). `../segmentation/stop_semaforo_20261221/RAPPORTO.md` |
| 12 | Le altre cose che nota il maestro (cercatore) | 21/12 | GUIDA: letti i P1 del cercatore 10:03 (37, 41, 108, 387, 883, 1047, 1344 s): solo l'albero era di guida (frena a 388,4 s), gli altri sono bici ferma, ombra o segmentazione. `v1_2_12_guida/RAPPORTO.md` |
| 13 | Frenate evitabili (maestro GUIDA): SG segue chi cammina invece di fermarsi; frenata fissa tenuta mollata se "il corridoio passa"; conferma di 1 fotogramma dopo "passa"; albero D020 vicino | D020, Daniele 21/12 sera | PRONTO, da provare: 0 frenate giuste perse sui 4 giri (test). `v1_2_12_guida/RAPPORTO.md` |
| 14 | Risposte ai dubbi della guida: albero prima (pezzi F10 confermati dalla zona), sterzare si'/frenare solo se il corridoio non passa, SG segue chi si allontana / si ferma per chi resta, muro 16:57, niente tetto fisso 30 | D064 | GUIDA FATTA, da provare: albero 385,4 s, muro 16:57 86,9 s (prima 88,1), 958,7/1012,1 s senza frenata, 0 giuste perse (28 test). Freccia vs STOP (10:15:32) e linea trasversale solo-corsia (16:55 fondo discesa) = VISTA. `v1_2_12_guida/RAPPORTO.md` |
| 15 | Fotogrammi mancanti nel video (anello D030: coda letta 0 durante la scrittura di `struct`, anello "pieno" da vuoto; 10:03 right 12 fotogrammi a 419,5 s, 16/12 e 19/12 idem, 18/12 anche 3 righe di registro) | 21/12 sera | PRONTO, da provare: `anello.py` con letture/scritture a 8 byte senza struct + coda/testa mai in discesa; vecchio 542 scartati, corretto 0 nella prova a 2 processi; mock scrittura prima del deploy. `agents/rapporti/fotogrammi_001_20261221.md`, `pi/autonomous/proposte/fix_anello_zero_20261221/` |
| 5 | Registro dello sterzo di bordo (sterzo_*.jsonl) scaricato sul Mac con il resto | 21/12 | FATTO (pull_from_loggers) |

## Dopo (Daniele 21/12): rivedere i comparti
Finita la segmentazione dei video passati e pronte le teste (stop, cordoli/marciapiedi e gli altri segmenti visti nei video),
si valuta con Daniele se rivedere il comparto 1 (segmentazione) e quelli collegati (2 distanza, 3 oggetti, 6 corridoio, 7 regole: COMPARTI.md).
Da portare: per ogni segmento cosa vede la rete di bordo, cosa la testa, dove sbagliano, ms sul Pi; quali classi unire o separare.

## Dopo i dubbi veri (Daniele 21/12 sera): aggiornare anche gli altri comparti, non solo la vista
«dopo vediamo quali sono i dubbi veri per il maestro così rispondo e oltre alla visione aggiorniamo anche altri scomparti».
Dalle risposte di Daniele e dalle decisioni del maestro (D064, D065, casi ombra del freno) ogni errore va al suo comparto (COMPARTI.md):
2 distanza (muri a margine negativo letti male?), 3 oggetti (albero/palo scartati, auto chiamata prato), 4 tracce (Persona che si
allontana vista ferma), 5 filtri (F10: una sola misura scartava l'albero), 6 corridoio (strisce e frecce come ostacolo/stop), 7 regole
(già in guida_v1212). Si cambia e si prova solo il comparto toccato (feedback_scomparti_asmile), rigioco sui 4 giri del 21/12.
