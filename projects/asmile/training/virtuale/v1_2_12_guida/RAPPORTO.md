# v1.2.12 — modifiche di GUIDA del maestro (21/12/2026, chiusa nella notte)

## Per Daniele: cosa cambia rispetto alla v1.2.11 (rigioco sui 4 giri di oggi, 46 minuti)
Rigioco a giro aperto: le decisioni vere della v1.2.11 di bordo (registri) e sopra lo strato nuovo della v1.2.12, velocita' dalla ruota.
| | v1.2.11 | v1.2.12 |
|---|---|---|
| frenate GIUSTE perse (protette + tutti i casi "frenare" tuoi e del maestro) | - | **0** |
| frenate dove il maestro ha CONFERMATO che non servivano (83 casi) | 34 | **16** |
| frenate dove il maestro lo pensa ma non e' provato (59 casi, solo avvisi) | 32 | 17 |
| richieste di frenata (episodi) nei 4 giri | 232 | 206 |
| frenate "fino a fermi" dietro chi cammina e si allontana | 27+11+12+8 episodi SG | seguono rallentando (D064.4); la signora 16:57 resta fino a fermi |
| rallenta della linea di STOP | fino a 2,2-2,4 km/h (fermate 3-6 m prima) | mai sotto 4,3 km/h, poi frena la linea |
| **dove si ferma allo STOP (D072, 22/12)** | 0,41 m prima ... 1,09 m oltre; "solo rallenta" 1,7-5,4 m prima | **punto di fermata: ruota 0,34-0,79 m prima (modello), mai oltre dove la linea si vede in tempo; decel max 0,5-1,2** |
| albero 10:03 / muro prima della signora 16:57 | nessuna frenata / O3 a 88,1 s | **frena a 385,4 s / a 86,9 s** |
| frenata dopo il verde (10:03 829,7 s, quasi tamponato) | freno a 49 gradi sulle strisce | **niente** (memoria dell'intersezione, D069) |
| Persone che entrano nel corridoio (P5) | rallenta | frena solo se la Persona entra davvero (1071,3 s) |
| ping-pong sulla discesa 16:55 (37-49 s) | 2 serie, 5 cambi di lato | **0 serie**, 1 cambio |
| correzioni dai muri | ~12 gradi fissi, mollava dopo 0,3 s | proporzionali (si chiudono in 1 s di strada), **partono quando il muro si avvicina di lato e tengono la distanza di prima (D073, 22/12)**, tenute col lato ricordato 2 s |
| sterzo sotto 8 km/h | max 20 gradi, 20 gradi/s | fino a 45 gradi (D055), velocita' sempre 20 gradi/s (D055.1, 22/12); sopra 8 km/h sempre <= 20 |
| corse dello sterzo fermate dallo scarto motore/manubrio | 43 | 1 (D059) |
Restano ai comparti della vista (nessuna regola li puo' frenare finche' non li vede): 11:34 318,8 s (muro letto "veicolo"), 447,9 s
(ostacolo davanti non visto), 16:55 51,4 s (incrocio/stop), 10:03 129 s (stop non visto), 11:34 405 s, 16:55 102,2 s, 17:01 3,7 s.
Non fatto, per tua scelta: D068 (rilascio dopo la fermata: decidi tu classe per classe). Semaforo: regola pronta, lo stato della lampada
comanda solo quando la testa del maestro e' firmata; senza, la linea col semaforo al massimo rallenta.

**Spiegazioni chieste**: 3000035 (10:03 1074,8 s) ha frenato la regola SG per la Persona davanti (4,6 -> 3,7 m a 11,5 km/h), non il muro.
11:34 318,8 s "Daniele frena, Asmile no": la rete chiamava "veicolo" il muro in fondo al vicolo; per un veicolo FERMO la regola O1 tiene
3 m e a passo d'uomo lo dava "lontano" (A1, solo allerta), e nessuna regola di sterzo sposta la bici da un ostacolo al centro senza
passaggio: la regola che manca e' quella della classe giusta (muro -> D020/B3V frena se resta davanti), il pezzo da correggere e' la
segmentazione (comparto 1), non le regole.

## Cosa serve per il mock e la firma
1. **Pacchetto**: albero v1.2.11 installato + `training/virtuale/guida_v1212.py` + `regole_asmile.py` (V1212) + copia privata
   `pi/autonomous/proposte/asmile_v1_2_12/` (asmile/guida.py, asmile/sterzo.py, steering/sterzo_asmile.py, steering/sterzo_vel_d041.py,
   config/asmile_001.json, test). Il limiter NON cambia (D068 rimandata).
2. **Mock D046** (asmile-mock-001): tutti i servizi verdi, ON a freddo, durata 20 min con file aperti piatti.
3. **Catena intera D035** sul mock: freno (richiesta con `v_obiettivo_min` per SG e linea STOP -> limiter -> servo finto) e sterzo
   (45 gradi sotto 8 km/h, 20 sopra, sempre 20 gradi/s -> servizio -> VESC finto; D059 senza stop per lo scarto).
4. ~~Banco a 45 gradi~~ NON serve (Daniele 22/12: l'encoder AMT22 verifica in marcia dove arriva il manubrio; lo guarda il maestro dopo il giro) (D055: rapporto 11,25 e gioco motore/AMT22 da riprovare), motore solo col tuo «vai».
5. **asmile-sicurezza** sul diff di sterzo e freno; poi la schermata di firma con prima/dopo (questa tabella).
6. Al primo giro: guardare il ping-pong a giro chiuso (il controllo semichiuso al 10:03 da' 4-10 serie: va visto in strada) e le
   correzioni sopra 20 gradi sotto 8 km/h.


## Aggiornamento D069 bis: l'evento di oggi (10:03, 829,5-832,5 s) non frena piu'
Evento (agente della vista, `training/segmentation/stop_semaforo_20261221/RAPPORTO.md`): rosso a 738-756 s, fermi alla linea fino a 829 s,
ripartenza col verde, poi la L1 vede "STOP a 3,8 m" che sono le STRISCE subito dopo la linea: freno a 49 gradi, da 7,3 a 1,5 km/h.
Correzione (`_incrocio`, memoria dell'intersezione):
- **attesa al semaforo**: stato della lampada confermato (rosso/arancione, >= 2 conferme, dall'uscita del maestro `StatoPerGuida`, ricordato
  12 s) e la bici si ferma: finche' resta ferma l'attesa vale; alla ripartenza (= verde, la lampada vicina non si vede da fermi) la prima
  "linea" entro 8 m vista nei primi 4 m e' la stessa intersezione: nessuno stop finche' non e' passata;
- **strisce dopo la linea**: fermi ALLA linea (ultima L1 <= 1 m), alla ripartenza una "linea" entro 6 m nei primi 4 m sono le strisce
  (D061/D064/D067). Fermi PRIMA della linea (10:20:12 a 4,7 m) la linea resta lo stop da rispettare (3000015); lo STOP vero a 11,5 m
  dopo la freccia (751 s, D064.5) resta.
Rigioco: 829,8-831,9 s nessuna frenata (prima stop_linea fino a 0,1 m); cambia anche 581,9 s (L1 a 0,3 m mentre la bici avanza piano dopo
essersi fermata alla linea). 0 frenate giuste perse; test dell'evento (`evento_verde_d069.json`) che passa. Test: 44.
Nel rigioco lo stato della lampada viene dal maestro del semaforo (`~/.asmile_seg_models/pi/bordo_snello/semaforo/<sess>_guida.jsonl`).

## Aggiornamento D069 (il semaforo comanda lo stop: verde = NON fermarsi)
Regola `semaforo_d069` (prima della vecchia `semaforo` in ombra):
- **semaforo presente** = un oggetto "semaforo" (anche un pezzo scartato dai filtri) visto negli ultimi 12 s entro 25 m;
- **stato della lampada** dall'uscita del maestro del semaforo (`st['semaforo']`, la collega l'agente della vista): conta solo con la
  testa FIRMATA (`SEMAFORO_COMANDA`): ROSSO = la linea si rispetta come uno stop; ARANCIONE = dolce (decel <= 0,68) e fermi alla linea;
  VERDE = nessuna frenata ne' rallenta per la linea/stop;
- **stato non noto o testa in ombra** (oggi sempre): con il semaforo presente la linea (L1) **non fa frenare forte, al massimo rallenta**
  (fino a 4,3 km/h);
- **dopo il verde**: se la bici era quasi ferma col semaforo presente e riparte (entro 10 s), un veicolo davanti che VA VIA (la sua
  distanza non cala mentre noi avanziamo) non fa frenare: al massimo rallenta. Un veicolo fermo, che si avvicina o in retromarcia
  (distanza che cala) frena come sempre (anche `veicolo_in_moto`).
Rigioco: nei 4 giri la linea L1 col semaforo presente non c'e' (gli stop di oggi non hanno un semaforo visto da Asmile); "dopo il verde"
cambia 12 fotogrammi al 10:03: 307,7-309,2 s (coda dietro un'auto che riparte dopo il semaforo, 2 km/h, frena_dolce -> rallenta) e 990,1-990,6 /
998,5-998,7 s (stessa cosa). **Attenzione**: 984-995 s e' il dubbio aperto per Daniele (auto in retromarcia verso la bici): li' la
distanza misurata NON cala (l'auto va via), percio' la regola rallenta invece di frenare: da guardare con lui. 0 frenate giuste perse.
**L'evento di oggi**: vedi "D069 bis" (829,5-832,5 s; il mio candidato 315 s non era l'evento).
Test: 44 (1 saltato).

## Aggiornamento curve (maestro: il "percorso vero" continuava dopo le fermate) — D068 NON implementata
- La curvatura conta (regole "in curva il muro esce dal corridoio vero") solo se la bici gira DAVVERO prima dell'ostacolo: curvatura
  misurata (giroscopio/ruota) con la bici in moto (>= 1 m/s), in piu' fotogrammi dello stesso verso, mai entro 2 s da una ripartenza;
  la curvatura scritta dalla regola (manubrio) non basta. In curva lenta col muro che resta davanti e la bici che non gira: si frena.
- 11:34 a 596 s: caso da FRENARE (prova Daniele): frena (E1 da 595,9 s), test.
- D068 (rilascio dopo la fermata, "stesso ostacolo alla ripartenza"): **non implementata** (Daniele: «non scegli niente ora», decide classe
  per classe dopo i video). Tolta dalla guida, dal rigioco e dalla copia privata del limiter.

| | 10:03 | 11:34 | 16:55 | 17:01 | totale |
|---|---|---|---|---|---|
| negativi confermati frenati, v1.2.11 -> v1.2.12 | 9 -> 2 (su 12) | 22 -> 12 (su 50) | 2 -> 2 (su 20) | 0 | **33 -> 16 su 82 (20 %)** |
| negativi probabili frenati (avvisi) | 13 -> 1 (su 19) | 8 -> 6 (su 19) | 7 -> 6 (su 15) | 4 -> 4 (su 6) | **32 -> 17 su 59** |
| casi "frenare" persi / frenate giuste perse | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | **0 / 0** |
Test: 41.

## Aggiornamento P5 (giudizio del maestro sulle 13 frenate nuove per Persone: 1 giusta, 12 inutili)
P5 frena SOLO se la Persona ENTRA davvero nel percorso: il suo bordo verso di noi va verso il centro a >= 0,5 m/s, visto in due intervalli di
fila (niente salti di traccia), ed e' gia' dentro la sagoma della bici. Ferma o di lato fuori dalla sagoma e non entra: niente (allerta).
Sul bordo senza entrare (stessa direzione): rallenta e segue, come la v1.2.11 (D064.4).
- 10:03 **1071,3 s** (Persona in mezzo alla strada, bordo 1,29 -> 1,03 -> 0,49 m in 0,5 s): **frena** (test).
- le 12 inutili (10:03 177,9 / 203,1 / 904,9 / 930,5 / 1069,1 / 1088,8 s; 11:34 69,5 / 77,3 / 272,1 s; 16:55 102,3 / 122,7 / 158,1 s;
  17:01 86,9 / 88,1 s): nessuna frenata P5 (test). Frenate nuove nei 4 giri: P5 da 13 a 1.

| | 10:03 | 11:34 | 16:55 | 17:01 | totale |
|---|---|---|---|---|---|
| negativi confermati frenati, v1.2.11 -> v1.2.12 | 9 -> 2 (su 12) | 21 -> 12 (su 46) | 3 -> 3 (su 21) | 0 | **33 -> 17 su 79 (22 %)** |
| negativi probabili / in contraddizione frenati (avvisi) | 13 -> 1 (su 19) | 10 -> 6 (su 24) | 6 -> 5 (su 14) | 4 -> 4 (su 6) | **33 -> 16 su 63** |
| casi "frenare" persi / frenate giuste perse | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | **0 / 0** |
| mancati anche nella v1.2.11 (serve vista) | - | 405 s | 102,2 s (bici quasi ferma, ma per il maestro la signora era gia' passata) | 3,7 s | |
Test: 39.

## Aggiornamento D067 (risposte di Daniele ai gruppi, ai muri e agli "altri", 21/12 ~21:40)
| risposta | cosa ho cambiato | rigioco |
|---|---|---|
| gruppi "bici quasi ferma, in manovra" 11:34/16:55 = **li' andava frenato** (+ le 3 del 10:03 e le 3 delle 17:01 ribaltate dal maestro) | tolta la regola "sotto 5 km/h niente frenata" e ogni variante (curva, varco, muro sul bordo valgono solo da 5 km/h in su); sotto 5 km/h un'EMERGENZA senza contatto (> 1 m) diventa frenata DOLCE piena (lezione del maestro) | 10:03 162/196/923 s, 17:01 16,5/64,9 s: **frena**; 17:01 3,7 s: nessuna regola frenava neanche nella v1.2.11 (CC in curva, edifici a 5 m): mancato, serve vista |
| "libero" che erano muri: 11:34 ~206 s, 16:55 ~191 s, 17:01 ~50 s | **perche' diceva libero**: 11:34 il muretto c'era (O3/V1/O2 a 204-205 s) ma la bici quasi ferma faceva scattare "manovra" e la L1 (STOP a 2,7 m) toglieva il freno: ora la L1 non toglie una frenata protetta in corso; 16:55 il muro a 1,0-0,6 m era letto "persona" e scartato dal filtro F5 ("vicino in moto senza storia"): ora i pezzi F5 dentro la sagoma confermati dalla zona (3 fotogrammi, 0,35 s) fanno frenare; 17:01 muro che copre il centro a 2,2-2,5 m con la bici a 2 km/h: la regola decideva solo entro 1,6 s di tempo, ora un muro al centro entro 2,5 m si decide anche piano | 11:34 204-206 s, 16:55 190,9 s, 17:01 51,3 s: **frena** |
| muri 3000031/37/38 «troppo vicino» | la correzione dai muri si chiude in 1 s di strada (non sull'intera distanza): 10:03 37,5 s da 4 a 6-11 gradi; 11:34 121,4 s 29 gradi (ostacolo davanti) | almeno quanto la v1.2.11, o frena |
| 3000036/41/42 «andava frenato»; 3000034 «persone che entrano: devi frenare» | O3 (muro dritto entro 2 m) mai toccato da D065; P5 (persona a < 0,30 m dal corridoio che si avvicina) FRENA invece di rallentare | frenano (P5: +13 frenate nuove nei 4 giri, da guardare) |
| 3000035 «ha frenato per la persona: vai a vedere come mai» | **perche'**: regola SG (chi precede): la persona a 4,6 -> 3,7 m davanti e la bici a 11,5 km/h, "chiudo a 2,4 m/s, tengo 5,6 m": decel 1,6 fino a 2 km/h (1073,1-1074,7 s), poi "va come noi" e si molla. La persona camminava nel nostro corridoio: la frenata era per lei, giusta | resta |
| 3000032 (curva a sx 105,5 s) e 3000033 (cordolino 487 s): **niente frenata** | la frenata che continua una protetta si tiene solo 0,8 s (era 1,5); in curva oltre 5 km/h si rallenta, si frena a contatto (<= 1 m o 1 s) | **non frena** |
| 3000039 ping-pong «quanto basta, tenere dritto» | gia' cosi' (centro mai superato, solo quanto serve all'obiettivo): test nuovo che lo controlla | discesa 16:55: 0 serie |
| strisce 883 s «niente», 1109 s «nessuno stop» | negativi confermati | **non frena** |
| gruppi 11:34 "curva" e 16:55 "l'ostacolo non c'era" = giusti | confermati; i casi "curva" con la bici sotto 5 km/h sono in **contraddizione** con "in manovra andava frenato": li conto a parte (dubbio per Daniele) | |

| | 10:03 | 11:34 | 16:55 | 17:01 | totale |
|---|---|---|---|---|---|
| negativi CONFERMATI frenati, v1.2.11 -> v1.2.12 (errori) | 9 -> 2 (su 12) | 21 -> 12 (su 46) | 3 -> 3 (su 21) | 0 (su 0) | **33 -> 17 su 79 (22 %)** |
| negativi probabili / in contraddizione frenati (avvisi) | 13 -> 1 (su 13) | 10 -> 7 (su 21) | 6 -> 5 (su 11) | 4 -> 4 (su 5) | **33 -> 17 su 50** |
| casi "frenare" (maestro + D064 + D067) persi | 0 | 0 | 0 | 0 | **0** (mancati anche nella v1.2.11: 11:34 405 s, 17:01 3,7 s) |
| frenate giuste perse | 0 | 0 | 0 | 0 | **0** |
| richieste di frenata (episodi) | 110 -> 107 | 69 -> 53 | 39 -> 43 | 14 -> 18 | |
Test: 38 (nuovi D067: manovra = frenata dolce, persone che entrano, muro letto persona da F5, ping-pong mai oltre il centro, tutte le
risposte puntuali sui giri veri, "troppo vicino"). In `test_regole_v1211.py` la prova D020 a k 0,15 accetta il rallenta con V1212 (D067).

## Aggiornamento D066 (stato_prova delle decisioni del maestro)
Un negativo conta come ERRORE solo se `stato_prova == "confermata"` (valida_decisioni_maestro.py); "probabile" e' solo avviso (non e'
un'etichetta). I casi "frenare" restano obbligatori qualunque sia lo stato. Limite del test: 25 % sui confermati.

| | 10:03 | 11:34 | 16:55 | 17:01 | totale |
|---|---|---|---|---|---|
| negativi CONFERMATI frenati, v1.2.11 -> v1.2.12 (errori) | 8 -> 2 (su 8) | 14 -> 7 (su 41) | 4 -> 2 (su 14) | 1 -> 0 (su 1) | **27 -> 11 su 64 (17 %)** |
| negativi PROBABILI frenati, v1.2.11 -> v1.2.12 (avvisi) | 16 -> 1 (su 16) | 22 -> 12 (su 32) | 11 -> 5 (su 26) | 4 -> 3 (su 7) | **53 -> 21 su 81** |
| casi "frenare" persi / frenate giuste perse | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | **0 / 0** |

## Aggiornamento D065 bis (il maestro sulle 31 frenate tolte al 10:03: 24 giusto, 4 frenate giuste perse)
- **Varco piu' stretto della bici (V1) torna a frenare**: se visto in 3 fotogrammi in 0,8 s, o quasi chiuso (< 0,30 m), o entro 1,5 s;
  se no prima rallenta; in curva che entra o in manovra resta D065. 10:03 **103,4 s** (angolo a 90 gradi) e **1340,5 s** (vicolo a 5 cm): frenano.
- **Paletti** oltre max(3,5 m, **1,7 s**) prima rallenta: **1038,8 s** (palo a 4,3 m, poi l'auto sulle strisce) frena.
- **Veicolo letto "fermo" che si muove** (distanza che cala piu' in fretta di noi di >= 0,3 m/s, o verso il corridoio >= 0,25 m/s,
  dalla sua storia in 0,4-1,2 s): mai causa fissa, la frenata resta. **1041,9 s** (furgone sulle strisce) frena. Il dubbio 984-995 s
  (auto in retromarcia) resta a Daniele: con questa regola un veicolo che si avvicina non e' mai trattato come fermo.
- I 24 "giusto toglierle" sono negativi nel giudizio; le 4 sono casi "frenare" nei test.

| | 10:03 | 11:34 | 16:55 | 17:01 | totale |
|---|---|---|---|---|---|
| negativi (D065 + 24 del 10:03) frenati v1.2.11 -> v1.2.12 | 24 -> 3 | 36 -> 19 | 15 -> 7 | 5 -> 3 | **80 -> 32 su 145** |
| casi "frenare" persi (4 del 10:03 + 2 D064.4) | 0 | - | 0 | - | **0** |
| frenate giuste (protette) perse | 0 | 0 | 0 | 0 | **0** |
| episodi di frenata chiesti | 110 -> 92 | 69 -> 48 | 39 -> 29 | 14 -> 12 | |
Test: 32 (nuovi: le 4 del 10:03, veicolo che si avvicina mai fermo, varco piu' stretto della bici); errori sui negativi <= 25 %.

## Aggiornamento D065 (maestro: «se Daniele non ha frenato c'era un motivo», 121 negativi dei giri 11:34, 16:55, 17:01)
Il giudizio del rigioco e i test leggono ora `training/perception_pipeline/casi_dubbi/decisioni_maestro.jsonl` (ultima riga per caso):
una frenata dentro un negativo deciso NON conta piu' come giusta; fiducia < 0,65 = avviso, non errore; i casi "frenare" (D064.4) non si
devono perdere. Il "giusto" protetto ora e': persone, bici, animali, veicoli in moto, STOP, regole delle persone, B3V (D064), contatto
imminente (<= 1 m o 0,8 s; nei passaggi stretti solo <= 0,8 m), paletti vicini (O2), O3 oltre 5 km/h, D020 "RESTA" a curvatura costante.

Regola nuova `_d065` (solo cause FISSE; mai persone/veicoli in moto/STOP/contatto, mai dentro 1,5 s da una frenata protetta):
(a) strada/marciapiede/prato, "vetro" o gradino lontano = non e' un ostacolo; (b) sotto 5 km/h = manovra: al massimo rallenta a passo
d'uomo (2,9 km/h), niente emergenza; (c) ENTRANDO in curva (|k| >= 0,05 che cresce di >= 0,03 in 0,6 s; a curvatura costante resta la
D020 di Daniele) il muro esce dal corridoio vero: rallenta; (d) muro/sfondo oltre max(3,5 m, 1,6 s), paletto oltre max(3,5 m, 1,6 s):
prima rallenta, frena piu' vicino se resta (il veicolo fermo resta a O1); (e) passaggio stretto (V1, O2 su muro sul bordo): tiene il
centro con lo sterzo, frena solo entro 0,8 m. B3V "copre il centro" solo entro 2,5 m; B3V tenuta 0,6 s.

| | 11:34 | 16:55 | 17:01 | totale |
|---|---|---|---|---|
| negativi D065 decisi | 73 | 40 | 8 | 121 |
| negativi in cui la guida frena: v1.2.11 -> v1.2.12 | 36 -> 16 | 15 -> 7 | 5 -> 3 | **56 -> 26** |
| casi "frenare" (D064.4: muro 86,9 s, signora) persi | - | 0 | - | **0** |
| frenate giuste (protette) perse | 0 | 0 | 0 | **0** (anche 10:03) |
| episodi di frenata chiesti, prima -> dopo | 69 -> 42 | 39 -> 25 | 14 -> 12 | (10:03: 110 -> 86) |

Per motivo del maestro (negativi / frenati v1.2.11 / frenati v1.2.12): curva 57/30/16, manovra 17/12/3, ostacolo che non c'era 16/5/2,
oggetto basso 10/2/1, ostacolo fuori dalla traiettoria vera 8/2/2, passaggio stretto 6/2/0, persona/veicolo di lato 4/1/1, tornante 3/2/1.
Restano soprattutto B3 "RESTA nel corridoio curvo" a curvatura costante (la D020 di Daniele: non l'ho tolta) e V1/O2/O3 a contatto.
Al 10:03 (nessun caso deciso dal maestro) la stessa regola toglie 31 episodi di frenata per cause fisse (manovra, "attesa conferma",
muri/paletti lontani): nessuna e' protetta, ma nessuno li ha giudicati uno per uno: da guardare con Daniele o col maestro.
Ancora fermo il 16:57: B3V a 86,9 s + O3 a 88,1 s restano; albero 10:03 385,4 s resta; ping-pong discesa 16:55 0 serie.

## Aggiornamento dopo le risposte di Daniele (D064, ~19:50)
| risposta | cosa ho cambiato | rigioco |
|---|---|---|
| 1 albero: «deve frenare se sterzo contro un albero», prima, verso 385 s | regola "ostacolo davanti" (`_davanti`): i pezzi scartati SOLO dal filtro F10 (una misura) ora contano se un oggetto dentro la sagoma c'e' in 3 fotogrammi (buchi <= 0,6 s) e si avvicina; frena se la bici NON ne esce (quanto entra non cala di 5 cm), se gira verso di lui, se copre il centro, se per uscirne servono > 0,5 m o dall'altra parte non c'e' posto; decide solo entro 3,6 m e 1,6 s | 10:03: frena a **385,4 s** (prima mai; la prima versione di stasera a 388,4) |
| 2-3 frenate a 958,7 e 1012,1 s inutili: «sterzare si', frenare solo se il corridoio non passa» | se il corridoio passa (oggetto sul bordo, ne esce, posto dall'altra parte) la regola STERZA via e non frena; se la bici gira gia' verso il lato libero e' la curva: niente | 958,7 e 1012,1 s: **nessuna frenata** |
| 4 persona che si allontana: «mi rallenti e se mi avvicino troppo mi freni»; la signora (16:57): fermarsi | SG misura la velocita' di chi precede dalla distanza nel tempo (la traccia la credeva ferma): se va >= 1,8 km/h, sopra la distanza da tenere RALLENTA alla sua velocita' - 1 km/h, sotto frena fino alla sua velocita'; se non si allontana fino a fermi come prima | 10:05 (167-171 s): 19 fotogrammi da "frena fino a fermi" a "rallenta e segui"; 16:57 signora: resta fino a fermi |
| 4 muro dritto davanti prima della signora (16:57, ne' sterzo ne' freno) | stessa regola: muro che copre il centro, resta e si avvicina, bici che non gira = frena | 16:55 video **86,9 s** (prima solo O3 a 88,1 s, 1,2 s dopo) |
| 5 10:15:32 era una FRECCIA a terra, lo STOP era la seconda linea e la bici e' andata lunga | lavoro di VISTA (freccia vs linea): passato all'agente della vista dal coordinatore; la guida frena dove la vista mette la linea | - |
| 6 «asmile deve decidere quanto correggere, non fisso» | tolto il tetto fisso di 30 gradi: la correzione e' la cinematica (margine che manca, distanza del muro, velocita', meta' del libero dall'altra parte) fino ai 45 di D055 | sopra 8 km/h sempre <= 20 |
| 6 linea di stop trasversale solo sulla nostra corsia, fondo della discesa 16:55, mancata | VISTA (riconoscerla): a bordo nessuna regola L1 e' partita in tutto il giro 16:55, quindi la guida non ha mai avuto la linea; quando la vista la da' la L1 la rispetta | - |

Daniele: «il maestro deve apportare anche modifiche alla guida. abbiamo da migliorare per sterzate e frenate che si possono evitare».
Comparto 7 (regole) + esecutore dello sterzo. Solo Mac, lavoro leggero (registri e sensori, niente reti, niente video), niente Pi,
niente deploy, niente firma. Il mock (asmile-mock-001) e la firma vengono dopo.

## Cosa ho fatto, in breve
- **Strato di guida nuovo** `training/virtuale/guida_v1212.py`, chiamato alla fine di `regole_asmile.dopo()` (flag `V1212`;
  `ASMILE_REGOLE=v1211` rifà esattamente la v1.2.11). Funzioni pure + memoria per giro, ~7 microsecondi a chiamata sul Mac.
- **Esecutore dello sterzo e richieste al limiter** (file di bordo, nella copia privata `pi/autonomous/proposte/asmile_v1_2_12/`,
  fuori da git): D059 e D055 in `sterzo_vel_d041.py` / `sterzo_asmile.py`, tetti per velocità in `asmile/sterzo.py`, velocità
  obiettivo minima in `asmile/guida.py`, config `asmile_001.json` (tetto 45, velocità 60: i tetti veri li decide la velocità della ruota).
- **Rigioco** `v1_2_12_guida/rigioca_guida_v1212.py` sui 4 giri di oggi (10:03, 11:34, 16:55, 17:01): stesse decisioni di bordo
  della v1.2.11 (prima) e strato v1.2.12 sopra (dopo). Velocità solo dall'encoder ruota (`velocita_ruota.py`). Tempi = secondi del
  video (primo fotogramma). Uscita completa (fuori da git): `asmile-loggers/asmile-001/_maestro_v1_2_12/rigioco_guida.json`;
  numeri riassunti: `v1_2_12_guida/riassunto.json`.
- **Test** `v1_2_12_guida/test_guida_v1212.py` (24): falliscono se una frenata giusta si perde sui 4 giri, se torna il ping-pong sulla
  discesa del 16:55 (37-49 s), se l'albero del 10:03 non frena, se una sterzata supera 20 gradi sopra 8 km/h, se lo scarto
  motore/AMT22 ferma ancora le corse, se si frena per vernice. Provato che se tolgo apposta le frenate SG i test lo vedono (9 perse).

Limite del rigioco: è a **giro aperto** (le correzioni nuove non cambiano la strada registrata). Vale come prima/dopo sugli stessi
fotogrammi. Per il ping-pong ho aggiunto un anello chiuso leggero (la bici si sposta per la differenza fra le due correzioni, Daniele
la riporta sulla sua linea in ~3 s): è grezzo, lo uso solo come controllo.

## Una cosa importante sulle frenate "da passaggio stretto / emergenza"
Nei giri di oggi le frenate del servo **non** venivano dal vecchio percorso "passaggio stretto"/"emergenza": quello dalla v1.2.7 scrive
solo nel registro, non comanda (`guida.py`, al limiter va solo la decisione delle regole v1.2). Il conteggio "51 su 74, 83 su 115"
nasce dallo script delle frenate che mette accanto a ogni frenata l'ultimo evento del vecchio percorso: rifatto, 52 frenate su 79
(10:03) e 30 su 44 (11:34) hanno un evento "stretto/emergenza" vicino, ma la richiesta al limiter era sempre di una regola (O1, B3,
SG, L1, O2, V1...). Stesso discorso per il cercatore: alle strisce di **883 s e 1047 s** del 10:03 il servo è rimasto a 0 gradi e le
regole dicevano "libero": le "frenate d'emergenza" erano righe del vecchio percorso in ombra, non frenate vere.

Chi tiene davvero il freno a 45-49 gradi (27 volte al 10:03, 15 al 11:34, 5 al 16:55, 2 al 17:01): quasi sempre una regola giusta
(persone, veicoli, STOP, paletti) chiesta come **"fino a fermi"** (velocità obiettivo 0 al limiter), più la rampa di rilascio.
Due casi si possono evitare senza perdere niente e li ho cambiati: **SG** (chi ci precede: si segue alla sua velocità meno 1 km/h,
non fino a fermi) e il **rallenta della linea di STOP** (mai sotto 4,3 km/h: prima puntava a v − 5 km/h e la bici si fermava prima).

## Tabella prima / dopo (per giro)

| | 10:03 (22,6 min) | 11:34 (11,5 min) | 16:55 (5,2 min) | 17:01 (6,7 min) |
|---|---|---|---|---|
| frenate VERE del servo (> 24 gradi) / tenute a >= 45 | 79 / 27 | 44 / 15 | 18 / 5 | 9 / 2 |
| ... con un evento "stretto/emergenza" vecchio vicino | 52 | 30 | 13 | 7 |
| episodi di frenata chiesti, prima -> dopo | 110 -> 115 | 69 -> 71 | 39 -> 40 | 14 -> 14 |
| frenate GIUSTE perse | **0** | **0** | **0** | **0** |
| frenate fisse contraddette da "il corridoio passa" (prima) | 9 | 12 | 7 | 1 |
| fotogrammi: tenuta mollata (5a) / attesa conferma (5b) | 4 / 8 | 4 / 11 | 2 / 8 | 2 / 3 |
| episodi tolti del tutto | 0 | 1 (fioriera 475 s) | 0 | 0 |
| frenate nuove (ostacolo davanti, D064) | 1 (albero 385,4 s) | 0 | 0 | 0 |
| SG: episodi / ora "segue" invece di "fino a fermi" (D064.4) | 27 / 6 | 11 / 1 | 12 / 0 (signora: si ferma) | 8 / 1 |
| STOP: rallenta della linea portato a >= 4,3 km/h (fotogrammi) | 53 (+13 tolti: già piano) | 38 (+13) | - | - |
| correzioni di margine dai muri: episodi | 185 -> 173 | 129 -> 128 | 60 -> 55 | 13 -> 10 |
| gradi chiesti p50 / p90 | 10,6/12 -> 7,7/13,6 | 11,7/12 -> 10,5/17,7 | 10,8/12 -> 7,8/16,7 | 10,4/12 -> 10,1/16,2 |
| quota a 12 gradi o più | 27 % -> 20 % | 45 % -> 40 % | 34 % -> 29 % | 19 % -> 34 % |
| correzioni partite prima (anticipo, p50) | 44 (0,2 s) | 26 (0 s) | 14 (0,1 s) | 3 |
| di cui dal muro lontano 4-8 m (D058 "prima") | 23 fotogrammi | 8 | 3 | 0 |
| serie ping-pong (>= 3 lati alternati in < 3 s) aperto / semichiuso | 4 -> 5 / 10 | 4 -> 3 / 2 | 3 -> 1 / 2 | 0 -> 0 / 0 |
| **discesa 16:55, 37-49 s**: serie / cambi di lato | - | - | **2 / 5 -> 0 / 1** | - |
| sterzate oltre 20 gradi sotto 8 km/h (D055) / oltre 20 sopra 8 km/h | 0 -> 28 / 0 | 0 -> 46 / 0 | 0 -> 9 / 0 | 0 -> 1 / 0 |
| corse fermate da "oltre il gioco" (D059), prima -> dopo | 5 -> 0 | 21 -> 1 | 10 -> 0 | 7 -> 0 |
| albero 10:03 frena? / muro 16:57 | no -> **si' a 385,4 s** | | muro: O3 88,1 s -> **86,9 s** | |

Note alla tabella:
- "Episodi di frenata chiesti" sale di poco per le 3 frenate nuove dell'albero e perché un episodio interrotto da un fotogramma di
  conferma conta come due. Le frenate giuste sono tutte ancora lì (test).
- I gradi oltre 20 sotto 8 km/h sono la D055 al lavoro (correzioni di margine fino a 30, vedi sotto).
- D059 11:34: resta 1 corsa su 21 dove il manubrio era andato **oltre 4 gradi dalla parte opposta**: quella si ferma ancora (regola).
  Restano anche 4 + 1 stop "motore contro il proprio comando" (guasto del VESC/segno, non è lo scarto): li ho tenuti.

## Ogni modifica, con la decisione
1. **D058 muri con più decisione.** I gradi non sono più 4-12 dal margine che manca (che dava 12 quasi sempre): sono la cinematica
   per spostarsi di quanto manca **prima di arrivare al muro** (in >= 1,5 m e >= 1 s di strada, laterale <= 1,31 m/s², il p90 di
   Daniele). Poco che manca o muro lontano = pochi gradi; tanto e vicino = di più. Parte **prima**: un muro a 4-8 m che porterà il
   margine sotto il minimo, visto in 2 fotogrammi di fila, dà già adesso una correzione dolce. **Tenuta** finché il margine del lato
   protetto torna sopra l'obiettivo: il lato si ricorda 2 s (prima la correzione mollava dopo 0,3 s "non misurato"), tetto 4 s.
2. **D060 niente ping-pong.** Ogni lato si ricorda (2 s; il muro più stretto visto a 0,8-8 m nell'ultimo 1,5 s). Con muri da tutti e
   due i lati si va verso il **centro**, solo quanto serve e **mai oltre metà dello spazio libero dall'altro lato**; varco troppo
   stretto = niente sterzo. Entro 3 s il lato opposto si corregge **solo se il suo margine è peggiore** di quello appena corretto, e
   nessuna altra regola (B1, B3, B4, sorpasso) sterza verso il lato appena protetto. Vale per tutte le correzioni laterali.
3. **D055.** Sotto 8 km/h (ruota) fino a 45 gradi; sopra 20; velocità della sterzata 20 gradi/s SEMPRE (D055.1, 22/12; prima 60 sotto 8 km/h); velocità ignota = 20/20. In regole, in `asmile/sterzo.py`,
   nel servizio (tetto per la velocità della ruota del sensor_hub) e nell'esecutore (taglio sulla seriale 787,5 ERPM sotto 8 km/h,
   262,5 sopra). Il tetto fisso di 30 gradi per i muri che avevo messo e' TOLTO (D064.6): decide la situazione fino a 45.
4. **D059 esecutore.** Lo scarto motore/AMT22 non ferma più la corsa (si registra `scarto_max`). Restano tetto 35 A, finecorsa e limiti
   software, VESC muto, caldo, timeout, motore contro il proprio comando, e il verso **solo** se il manubrio va dalla parte opposta
   oltre 4 gradi e continua ad allontanarsi. Tolto il controllo "presto" a 1 grado. Prove a banco col VESC finto: segno invertito
   fermato a 4,8 gradi (prima 3,5); cinghia che slitta: non ferma più (prima STOP "oltre il gioco").
5. **Frenate evitabili.**
   - (a) frenata per un ostacolo FISSO tenuta con la causa sparita mentre le regole di adesso dicono "il corridoio passa" (AC, CC,
     B1/B2/B4, B3 "si sta curvando"/"passaggio"): si molla subito.
   - (b) frenata NUOVA per un fisso subito dopo un fotogramma "il corridoio passa": un fotogramma di conferma (con pre-carica), salvo
     ostacolo entro 1,2 m. Mai per persone, veicoli, animali, paletti/fioriere (O2), muro dritto entro 2 m (O3), STOP, emergenze,
     D020 "RESTA".
   - (c) **STOP (D062):** il rallenta della linea non porta la bici sotto 1,2 m/s (4,3 km/h); se è già più piano non rallenta e frena
     la L1 alla linea. Nella v1.2.11 l'obiettivo era v − 5 km/h (2,2-2,4 km/h): con 0,3 m/s² chiesti il limiter chiudeva a 30-42 gradi
     e la bici si fermava prima.
   - (d) **SG:** chi ci precede si segue alla sua velocità − 0,3 m/s (se va almeno a 1,8 km/h); fermo o quasi = fino a fermi come prima.
   - (e) **strisce (D061 / X1):** vernice mai ostacolo (una frenata con causa strisce/segnaletica/linea/tombino diventa allerta; nei 4
     giri non ce n'erano); persona fuori dal corridoio di >= 0,30 m, oltre 2,5 m, che non si avvicina di lato = niente fermata
     (10:21:26, persona a destra 1,1-1,9 m dal centro).
6. **Ostacolo davanti (albero D020 + D064).** Vedi l'aggiornamento in cima. Muri/edifici contano solo se coprono il centro; si decide
   solo vicino (3,6 m, 1,6 s): piu' lontano, nei 4 giri, la regola dava 12 frenate dove Daniele non ha frenato.
7. **D063 semaforo.** Regola pronta e in OMBRA (`semaforo()`): rosso/giallo = fermati alla linea (giallo troppo vicino per fermarsi
   dolce = passa), verde = passa con attenzione. Punto d'ingresso `st['semaforo'] = {stato, d_linea, conferme}` che darà la testa del
   maestro; finché non è firmata (`SEMAFORO_COMANDA = False`) scrive solo `semaforo_ombra` nella decisione.

## D062: gli stop dei 4 giri (dove si ferma, decelerazione, ripartenza)
Distanza dalla linea quando la bici si ferma (encoder ruota dall'ultima misura della linea; negativo = oltre la linea):

| giro | momento (video) | linea vista a | come | si ferma a | decel media | riparte in | rallentamenti L1 dopo la ripartenza | v1.2.12 |
|---|---|---|---|---|---|---|---|---|
| 10:03 | 226,6 s | 10,3 m | rallenta + stop | 0,47 m oltre | 0,5 m/s² | 4,5 s | 0 | rallenta fino a 2,4 m, poi L1 |
| 10:03 | 337,0 s | 4,6 m | stop | 0,41 m prima | 1,2 | 3,9 s | 0 | uguale |
| 10:03 | 576,7 s | 6,1 m | stop | 0,47 m prima | 0,8 | 3,6 s | 0 | uguale |
| 10:03 | 712,4 s | 7,8 m | rallenta + stop | 1,09 m oltre | 0,3 | 9,4 s | 0 | rallenta fino a 2,1 m |
| 10:03 | 743,0 s | 4,4 m | stop | 0,95 m oltre | 0,8 | 4,1 s | 15 (linea a 11,5 m, 751 s) | uguale |
| 10:03 | **751,3 s** | 11,5 m | solo rallenta | **5,4 m prima** | 0,5 | - | - | obiettivo 4,3 km/h invece di 2,4 |
| 10:03 | **1022,7 s** | 9,4 m | solo rallenta | **4,7 m prima** | 0,4 | 2,1 s | 13 -> 9 | obiettivo 4,3 km/h invece di 2,2 (qui c'era anche un'auto: SG 2,2 m) |
| 11:34 | 202,4 s | 7,3 m | solo rallenta | 2,3 m prima | 0,5 | 7,2 s | 0 | rallenta fino a 2,7 m |
| 11:34 | 209,4 s | 1,4 m | rallenta | 1,7 m prima | 0,4 | 2,6 s | 0 | niente rallenta (già piano) |
| 11:34 | **284,7 s** | 11,4 m | solo rallenta | 0,6 m prima (dopo 3-6 m a passo d'uomo col freno a 30-42 gradi) | 0,2 | 4,5 s | 0 | rallenta finisce a 4,8 m, poi L1 |
| 11:34 | 291,5 s | 2,8 m | rallenta + stop | 0,7 m prima | 0,4 | 4,5 s | 0 | rallenta finisce a 2,8 m |
16:55 e 17:01: nessuna linea di STOP vista. Quando la L1 frena davvero si ferma entro ~1 m dalla linea (0,4-1,1 m, a volte oltre);
le fermate lontane sono tutte "solo rallenta". Il "dove si ferma dopo" non lo posso misurare a giro aperto: va visto sul mock con il
limiter (catena intera) e poi in strada. La vista degli stop (2 su 10 sul banco fisso, D062) è comparto 1, non questo lavoro.

## D072: fermarsi APPENA PRIMA della linea (Daniele 22/12 ~11:30)
«però gli stop a cui ci fermiamo dobbiamo fermarci appena prima della linea!» Obiettivo: ruota anteriore 0,30 m prima della linea, mai
oltre, mai piu' di 1 m prima, dolce (<= 1,6 m/s2, il tuo picco).

**Perche' oggi si sbaglia (numeri dai 4 giri, encoder ruota):**
1. **Il freno si apre prima di fermarsi.** La L1 chiede la frenata solo finche' la decelerazione necessaria e' >= 0,10: frenando bene la
   necessaria scende e la L1 tace con la bici ancora in moto. 10:03 229,5 s: tace a 2,4 m dalla linea a 3,9 km/h (servo da 38 a 0 gradi in
   1 s); 715,0 s: a 2,0 m a 3,0 km/h; 1031,3 s: a 1,5 m a 2,6 km/h. Tu ripedali (da 0,34 a 0,96 m/s in 1,6 s), la L1 riparte a 1,1-1,8 m
   col freno aperto e arriva tardi: **0,47 m e 1,09 m oltre** (226 s e 712 s). E' la causa principale delle fermate oltre la linea.
2. **Il ritardo della catena.** Col freno aperto il servo arriva al morso (24 gradi) in ~0,7 s (226,6 -> 227,3 s; 743,0 -> 743,7 s) e la
   decelerazione si vede sulla ruota dopo 1,2-1,6 s; dopo un rilascio, di nuovo 1,7 s (230,8 -> 232,5 s). La L1 conta 0,6 s.
3. **"Solo rallenta" non chiude.** Il rallenta della linea (0,30 m/s2) chiedeva al limiter v - 1,4 m/s (fino a ~0): la bici quasi si
   ferma lontano e la L1 non arriva mai a frenare. 751 s: rallenta da 11,5 m, a 5,7 m la L1 tace a 4,3 km/h -> fermi **5,4 m prima**;
   284,7 s: tace a 3,9 m (3,9 km/h) e si arriva a passo d'uomo. (1022 s e 202 s: la fermata lontana era per l'auto davanti e il muretto,
   giusta.) La v1.2.12 del 21/12 metteva un minimo di 4,3 km/h: chiudeva meglio ma frenava a 1,6 alla fine e si apriva lo stesso.
4. **La linea che sparisce e le stime lontane.** Sotto la bici la linea non si vede (ultima vista da 0,0 a 5,7 m secondo il caso); a bordo la
   memoria di asmile_nuovo la porta avanti con l'odometro, ma dall'ULTIMA vista. Le viste lontane sbagliano: a 10:03 1022-1026 s a 5-9 m
   la linea "stava" a 9,2-10,5 m, da vicino a 12,0 m (2 m di errore); a 226 s le viste a 4-7 m scartano fino a 0,8 m, quelle sotto 3 m 0,05 m.
5. **Camera o ruota?** La distanza della linea NON e' dalla camera: e' dalla **punta del muso** (Z della camera - 0,30 m, sporgenza_muso_cm
   30 misurata, follow_me/asmile_config.yaml e config/corridoio_001.json). La distanza camera -> ruota anteriore **non e' scritta da
   nessuna parte**: c'e' solo "camera sopra l'asse anteriore [presunto]" (training/traiettoria/traiettoria_vera.py) e il raggio della ruota
   non e' nei config (la ruota dell'encoder fa 1,576 m di giro = raggio 0,25 m). Con questi la gomma anteriore sta ~0,05 m dietro la punta del
   muso: la geometria pesa 5 cm, non spiega il metro oltre. **Risolto da Daniele 22/12**: «hai da cam a fine ruota ant - che e' quella fa
   fede»: i 30 cm misurati vanno dalla camera al davanti della gomma anteriore, la punta del muso E' la ruota (PF_RUOTA_DIETRO_MUSO = 0).
   Rigioco rifatto: le 9 fermate con la linea vista in tempo finiscono 0,33-0,79 m prima (mediana 0,47), 337 s 0,85 m oltre (vista tardi).

**Cosa cambia (guida_v1212.py, `_punto_fermata`, G['PF']):**
- **Punto di fermata**: quando la linea e' confermata (la L1, sul Pi `linea_stop` di asmile_nuovo) si fissa la posizione della linea =
  strada fatta dall'encoder ruota + distanza; ogni nuova vista lo raffina con le stime piu' VICINE (mediana di quelle entro 2 m dalla piu'
  vicina). Quando la linea non si vede piu' resta il punto e la distanza la da' l'encoder ruota (nel rigioco i conteggi, `velocita_ruota.
  metri_ruota`; sul Pi l'integrale della velocita' della ruota + v x 0,25 s, perche' la velocita' e' la media degli ultimi 0,5 s).
- **Obiettivo**: ruota anteriore 0,30 m prima della linea (= punta del muso: Daniele 22/12, la misura camera -> fine ruota anteriore fa fede).
- **Decelerazione necessaria ricalcolata a ogni ciclo** (latenza 0,6 s a freno aperto, 0,3 s con la pinza in contatto). Si comincia quando
  servono 0,30 m/s2 entro 12 m (lo STOP preso a ~10 m, v1.2.11) e da li' si e' **impegnati fino a ruota ferma**: >= 0,5 -> stop_linea con
  la necessaria (max 1,6); 0,30-0,5 -> "rallenta" che frena con la necessaria (v_obiettivo = v - a x 1 s, ricalcolata ogni 0,2 s: il
  freno non si apre); sotto 0,30 -> si arriva piano con la pinza pronta (pre-carica); ultimi 0,35 m sotto 1,4 km/h: "fermati adesso".
- Fermi entro 1 m = fatto: alla ripartenza la stessa linea non frena piu' (10:03 581,7 s: la L1 chiedeva 1,6 m/s2 alla ripartenza a 0,4 m
  dalla linea gia' fatta). Fermi lontano (auto davanti, tu) = alla ripartenza si arriva alla linea (3000015). Quasi fermi alla linea e tu
  riparti = si molla (D068: ripartire lo decidi tu).
- Restano: strisce (D061), freccia (D064.5: non e' una L1, la toglie la vista), semaforo (D069: verde niente, stato non noto al massimo
  rallenta). Nessun angolo del freno: solo velocita' obiettivo e decelerazione; il tetto 50 gradi resta del limiter.

**Dove si fermerebbe** (modello del freno del rigioco, `rigioca_stop_v1_2_11.ferma`: latenza 1,2/0,5/0,25 s, rampa 3 m/s3, + rotolamento
0,05 m/s2; ruota anteriore, m PRIMA della linea, negativo = oltre; "ripedala" = col freno aperto tu ripedali piano):
| giro | s | prima vista | vero (bordo) | v1.2.11 ripedala | v1.2.12 21/12 | **D072** | D072 ripedala | decel max v1.2.12 -> D072 |
|---|---|---|---|---|---|---|---|---|
| 10:03 | 226,6 | 10,3 m, 12,4 km/h | 0,47 oltre | 4,0 oltre | 0,24 | **0,49** | 0,51 | 1,6 -> 1,18 |
| 10:03 | 337,0 | 4,6 m, 11,8 km/h | 0,41 prima | 4,0 oltre | 3,95 oltre | **0,80 oltre** | 0,80 oltre | 1,6 -> 1,6 |
| 10:03 | 576,7 | 6,1 m, 9,4 km/h | 0,47 prima | 4,0 oltre | 0,17 | **0,38** | 0,14 | 1,6 -> 1,15 |
| 10:03 | 712,4 | 7,8 m, 10,6 km/h | 1,09 oltre | 4,0 oltre | 0,32 | **0,34** | 0,10 | 1,6 -> 0,94 |
| 10:03 | 743,0 (freccia) | 4,4 m, 9,5 km/h | 0,95 oltre | 0,39 | 0,39 | **0,39** | 0,39 | 1,6 -> 1,6 |
| 10:03 | 751,3 | 11,5 m, 7,4 km/h | 5,4 prima | 4,0 oltre | 0,27 | **0,37** | 0,45 | 1,6 -> 0,5 |
| 10:03 | 1022,7 | 9,4 m, 7,2 km/h | 4,7 prima (auto) | 0,37 | 0,46 | **0,79** | 0,64 | 1,6 -> 0,51 |
| 11:34 | 202,4 | 7,3 m, 7,0 km/h | 2,3 prima (muretto) | 4,0 oltre | 0,40 | **0,42** | 0,26 | 1,6 -> 0,56 |
| 11:34 | 209,4 | 1,4 m, 2,2 km/h | 1,7 prima | 0,30 | 0,30 | **0,54** | 0,32 | 1,6 -> 0,6 |
| 11:34 | 284,7 | 11,4 m, 7,3 km/h | 0,6 prima | 4,0 oltre | 0,27 | **0,47** | 0,48 | 1,6 -> 0,5 |
| 11:34 | 291,5 | 2,8 m, 3,4 km/h | 0,7 prima | 4,0 oltre | 0,29 | **0,37** | 0,53 | 1,6 -> 0,5 |
- D072, le 9 fermate vere dove la linea si vede in tempo (senza 337 s e la freccia): ruota **0,34-0,79 m prima** (mediana 0,42) a ruota libera, 0,10-0,64 se ripedali;
  decelerazione massima 0,5-1,2 m/s2 (prima 1,6 in tutte), media 0,3-0,65. "4,0 oltre" = il modello non si ferma: il freno si apre e
  tu ripedali (sulla strada ti sei fermato tu).
- **337 s: la linea si vede tardi** (4,6 m a 11,8 km/h): anche frenando a 1,6 dalla prima vista la ruota finirebbe 0,89 m oltre. D072 fa
  0,80 oltre (il meglio possibile, prima 4 m); quel giorno ti sei fermato tu. Serve vedere la linea prima (vista degli stop, D062, comparto 1).
- **743 s e' la freccia** (D064.5): la frenata la deve togliere la vista; qui resta come prima.
- Sensibilita': se la vista mette la linea 0,3 m piu' lontana di dov'e' la ruota finisce da 0,01 m oltre (712 s) a 0,16 m prima; 0,3 m
  piu' vicina: 0,58-1,10 m prima. Il modello e' ottimista sul ritardo (a bordo 1,2-1,6 s, nel modello ~0,7 s col freno aperto): per questo
  il "dove si ferma davvero" va provato sul mock col limiter vero.

**Rigioco dei 4 giri del 21/12 (giro aperto):** frenate giuste perse **0**; frenate nuove: le stesse 5+1+3+1 di prima (nessuna nuova);
tolta 1: 10:03 581,7 s, la stessa linea dove la bici si era gia' fermata 0,4 m prima, richiesta di nuovo alla ripartenza a 1,6 m/s2.
Richieste di frenata 10:03: 100 -> 99. Test: `test_guida_v1212.py` 55 (45 + 8 a tavolino D072 + 3 sulle 11 fermate; il vecchio test del
minimo 4,3 km/h tolto: la regola e' sostituita).

**Prova sul mock (da fare, niente Pi):** scenari pronti in `v1_2_12_guida/prova_mock_d072.json` (le 11 fermate: velocita', dove sta la
linea, fin dove si vede, errore della vista per distanza). Per asmile-mock-001 serve: (1) l'albero della v1.2.12 con guida_v1212.py e
velocita_ruota.py nuovi; (2) la bici finta a giro CHIUSO: la decelerazione del servo finto deve rallentare la ruota finta e l'encoder ruota
finto deve contare quella strada (sul Pi il punto si porta avanti integrando la velocita' della ruota: va provato cosi', non coi conteggi
del rigioco); (3) la linea finta data a `linea_stop` come asmile_nuovo (conferme, '(memoria)' sotto la bici); (4) il limiter vero con
richiesta_v1: verificare che "rallenta" con v_obiettivo = v - a x 1 s ricalcolata ogni 0,2 s tenga la pinza in contatto senza aprirla
(niente pulsazioni) e che stop_linea sotto 0,5 non fermi corto; (5) ogni scenario anche con "ripedala". Passa se: ruota 0..1 m prima della
linea in tutti tranne 337 s (meglio di prima) e la freccia, decelerazione <= 1,6, servo <= 50 gradi, nessuna frenata dopo la fermata alla
stessa linea. Poi in strada, a uno stop vero, con te.

## Dal cercatore (cose che toccano la guida)
- 37 s (10:03) "cosa alta senza nome": è a sinistra fuori dal corridoio (x −1,2 m); le regole la trattano come muro di lato e a 37,5 s
  correggono (S8). Niente da cambiare nella guida; il nome è lavoro di segmentazione.
- 41, 108, 1344 s (10:03) "muro dentro a < 2 m e decisione libero": in tutti e tre la bici è **ferma** (0,0-0,1 m/s, a 41 e 108 s col
  freno ancora a 30-48 gradi); il "libero" è del vecchio percorso in ombra. Niente da cambiare.
- 387 s albero: vedi punto 6 (frena a 388,4 s). 883 e 1047 s strisce: nessuna frenata vera (servo 0), vedi sopra; D061 messa come
  controllo duro lo stesso.
- 618 s cordolo, 945 s auto chiamata "prato", 597 s sterrato: sono di segmentazione (D056, testa cordoli), non di guida.

## Dubbi per Daniele (max 5, col momento del video) — RISPOSTI il 21/12 ~19:50 (D064, vedi l'aggiornamento in cima)
1. **10:03, 384-389 s (albero).** L'encoder ruota dice che da 386,5 s la bici andava **all'indietro** (0,4 m/s): la frenata nuova arriva
   a 388,4 s. Quando ti avvicinavi davvero (384,6-385,6 s, da 14 km/h a fermo, hai frenato tu) il palo e gli alberi a 2,8-3,5 m sul bordo
   destro erano scartati dai filtri (F10, una sola misura): quello è il comparto 5. La frenata che volevi era a 385 s o va bene a 388?
2. **10:03, 958,7 s e 1012,1 s:** due frenate nuove dell'albero (veicolo a 1,8 m dentro la sagoma a 2 km/h; "ostacolo" a 1,4 m a 3,6 km/h,
   entrambi si avvicinano di 0,6-0,7 m). Giuste?
3. **SG, 10:05:54 (167 s, freno a 48 gradi per 21 s) e 16:57:27 (96 s, fermo dietro una persona a 8 m):** ora si segue chi cammina alla
   sua velocità meno 1 km/h invece di fermarsi. Va bene?
4. **Stop, 10:15:32 -> 10:15:40 (743 s e 751 s):** fermi alla prima linea, si riparte e 8 s dopo c'è una seconda linea a 11,5 m e la bici
   si ferma 5,4 m prima. È davvero un secondo STOP o la stessa linea vista da un'altra parte?
5. **Margine sotto 8 km/h fino a 30 gradi** (non 45) per le correzioni dai muri: ti va bene o vuoi i 45 anche lì?

## Cosa NON è provato / cosa resta
- Giro aperto: quante frenate e fermate sparirebbero davvero, e il ping-pong vero, si vedono solo a giro chiuso (mock con limiter e
  servizio dello sterzo, catena intera D035, poi strada). Il controllo semichiuso dà per il 10:03 da 4 a 9 serie (dipende molto dal modello:
  4-9 cambiando i tempi): da guardare sul mock prima della firma.
- Il "dopo" degli stop è una previsione (obiettivo di velocità), non una misura.
- I test vecchi dello sterzo che provavano lo stop "oltre il gioco" e il verso a 1,5 gradi sono aggiornati nella copia privata
  (D059); `test_regole_v127.py` ha 2 prove che cambiano per D058/D060 (aggiornate nella copia privata; con `ASMILE_REGOLE=v1211` 54/54).
  Gli altri test di bordo: stessi risultati della v1.2.11 (stessi 4+2+1+3+1+3 fallimenti già presenti nella base).
- Non fatto qui: D057 (zero dello sterzo), orologio, testa cordoli, testa del semaforo, vista degli stop.
