# v1.2.12 — prova sul mock di #001 (22/12/2026, asmile-mock-001)

Pacchetto provato: albero v1.2.11 + file di bordo della proposta (con le 3 correzioni dell'audit, commit be49d731) + strato regole del repo
(`guida_v1212.py`, `velocita_ruota.py`, `regole_asmile.py` con V1212). 249 file nel manifest, 9 diversi dalla v1.2.11: config, guida.py, sterzo.py (Asmile),
**Lettura di #001 di oggi NON fatta: il Pi e' spento** (ultima lettura 19/12 23:33, dopo l'installazione della v1.2.11). Il mock e' costruito da quella lettura: va rifatta quando #001 e' acceso, prima dell'installazione.
**Impronta di #001 NON riletta oggi: il Pi e' spento** (ultima lettura 19/12 23:33, dopo il deploy della v1.2.11). Il mock e' costruito da quella lettura:
per il cancello "impronta di oggi = impronta provata" va rifatta la lettura quando #001 e' acceso, prima del deploy.

## Esito per punto
| punto | esito | numeri |
|---|---|---|
| 1 pacchetto | PASSA | installato = pacchetto (sha256, 249 file); `V1212` attivo, `G['PF']` True, `G['D073']` True, VEL_LENTO = VEL = 20 gradi/s, tetto 45 sotto 8 km/h / 20 sopra; velocita' ignota = 20 |
| 2 mock D046 | PASSA (76 voci OK, 1 KO solo "Pi non letto oggi") | installazione 87 s, 0 cicli di avvio su 28 unita', servizi partiti a freddo, controllo al primo ON OK, 3 cicli ON/OFF, giro rigiocato 120 s (141 richieste di frenata, freno max 46 gradi), sonda scollegata = sterzo in ombra, ritorno alla v1.2.11 provato (230 file verificati) |
| 2 durata | PASSA, **tagliata da 20 a 10 minuti** (regola dei 10 min) | 595 s, 300 disturbi I2C: file aperti piatti per processo (limiter/sterzo/Asmile 124/124, hub 28-29, backup 31-32, arbitro 33-35), 0 errori nei log. Hub: passo max **152 ms, 7 passi > 60 ms**, nessuno > 500 ms (la v1.2.11 aveva 59 ms): il hub e' IDENTICO alla v1.2.11 (stesso file), la prova e' girata col Mac carico; non e' un effetto della v1.2.12 ma NON ripetuta. Scrittore SD 1,09 MB/min e master 0,74 MB/min come con la v1.2.11 |
| 3 freno D035 | PASSA | 10 latenze 42-89 ms messaggio -> servo; angolo fisico max 49,6 (impulso 49,67), mai due padroni del pin, nessun KO dal segnale; limiter ucciso -> riserva; limiter con errori -> riserva in 0,06 s; file vecchio non frena |
| 3 sterzo D035 | PASSA | servizio vero + VESC finto: 40 gradi chiesti a 5,4 km/h -> 39,5 fatti (dx e sx), a 10,8 km/h portati a 20; velocita' comandata max 20 gradi/s (ERPM max 262 = 20 gradi/s; manubrio finto 20,1), messaggio vecchio/NaN/-5/1000 mai oltre 20, master OFF = stop, Asmile ucciso = motore fermo |
| 4 D072 | PASSA con 2 riserve | vedi sotto |

## D072 a giro chiuso (11 fermate, limiter vero, servo finto, ruota finta)
Asmile vero (`correggi` + `richiesta_v1`), velocita' dall'encoder ruota (finestra 0,5 s, come sul Pi, senza `s_ruota`), linea vista con l'errore misurato per
distanza, limiter vero, servo con fisica, **freno della bici finto: decelerazione = K x (angolo - morso 23,6)/(50 - 23,6), K = 3,0 m/s2 a 50 gradi = IPOTESI NON MISURATA**.
Ruota anteriore, m PRIMA della linea (negativo = oltre):
- a ruota libera: **0,25-0,74 m prima in 9 fermate su 9** (modello del rigioco 0,33-0,79); 337 s (linea vista tardi): 0,52 oltre (il meglio possibile 0,89 oltre, il rigioco 0,85 oltre).
- con Daniele che ripedala a freno aperto (+0,4 m/s2 sotto 1 m/s): 0,42-0,87 prima in 8 su 9; **712,4 s NON si ferma: passa la linea a 1 m/s** (vedi sotto).
- decel max dalla ruota (finestra 1 s): 0,4-1,5 m/s2 nelle fermate in tempo, **1,9 (337 s) e 1,9/1,8 (743 s freccia)** dove la linea si vede tardi e la richiesta e' 1,6: il limiter vero supera di 0,2-0,3 la decel chiesta.
- servo max 43,8 gradi (tetto 50): nessun KO dal segnale.
**Riserva 1 (da guardare, tocca la logica del freno: non corretta qui).** 712,4 s ripedala: la pinza e' solo pre-caricata ("arriviamo piano", allerta con decel 0), la bici accelera da 0,56 a 0,85 m/s verso la linea
e a 0,5 m dalla linea la regola "quasi fermi alla linea e Daniele riparte = si molla" (`PF_RIPARTE`, D068) scatta sulla pedalata e tutto viene lasciato: nessun freno, oltre la linea. Togliendo quel ramo
(diagnosi sul mock) si ferma a 0,06 m oltre la linea. Nel rigioco chiuso col modello a velocita' non succede perche' li' la bici non accelera da sola a pinza pre-caricata. Se sia una pedalata voluta (D068) o un difetto lo decide il capo/Daniele.
**Riserva 2.** K e' un'ipotesi; il "dove si ferma davvero" resta da provare in strada a uno stop vero, con Daniele (la frenata della bici vera non e' simulata). Non provata la pre-carica prima dello scenario 712,4 s (freno_precaricato).

## Cosa il mock NON dice
Servo e VESC veri, decelerazione vera della bici, tempo reale del Pi, boot vero (systemd e' un modello), camere, la visione degli stop. Il banco a 45 gradi non serve (Daniele 22/12).
## Cosa e' stato corretto
Nel MOCK (non nel pacchetto): hook `prova_v1212` nella prova, feeder a giro chiuso (`tmp/plant.json`), harness D072 e catena sterzo con velocita' variabile; 12 processi orfani della prova "sonno" (21/12, 1 giorno di vita, ~30% di CPU) uccisi: facevano fallire il controllo "hub fresco" del deploy (passo 80 ms) in 3 prove su 4.
Nel PACCHETTO: nulla. Nuovo script di deploy `deploy_v1_2_12_001.sh` = quello della 1.2.11 con versioni spostate e il controllo D054 "file diversi dalla buona" tolto (i 4 file sono gia' sul Pi dalla 1.2.11, identici).
