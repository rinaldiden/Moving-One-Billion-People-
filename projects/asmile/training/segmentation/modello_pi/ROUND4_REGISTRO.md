# Round4 segmentazione Asmile — registro dei cicli (dal 03/12 17:00)

Obiettivo (Daniele 03/12): tenere i miglioramenti di round3 e andare verticali sui deboli (persona, cartello stop, linea di
stop, strisce, bici/moto, animali, tombino vs buca, ostacoli bassi) e sui BORDI. Criterio "top" per proporlo a bordo
(decide Daniele): batte round2 E round3 su tutte le classi deboli, macro >= 0,50, bordi macro >= 0,15, accordo int8 >= 0,95,
ms int8 Mac 4 thread <= 15. Partenza: codice e pesi di round3 (ramo worktree-agent-abd21ab324f9f18d6, unito qui).

Strumenti nuovi: `valuta_onnx.py --per-immagine` (conteggi per immagine + matrice di confusione), `confronta_round4.py`
(intervalli bootstrap a blocchi: dice se una differenza e' vera o rumore), `misura_round4.sh`, `round4.sh` (un ciclo:
allena -> esporta senza Hailo -> misura su prova originale e pulita, con le regole del Mac), `prepara_round4.py`
(regola guaina), `prova_giro.py` (seconda prova: il giro del 03/12 mai visto, etichettato da SAM 3).

## Ciclo 0 — misurare bene prima di allenare (03/12 17:00)

**Ipotesi:** i "peggioramenti" di round3 sui deboli sono rumore della prova, non del modello.

**Misura** (`runs/round4/r2r3.json`, bootstrap 1000 x blocchi da 10 immagini, intervallo 90%), r3 - r2 sulla prova #001:
persona +0,001 [-0,044, +0,045] rumore; linea di stop -0,020 [-0,027, +0,014] rumore; strisce -0,015 [-0,057, +0,015]
rumore; cartello stop -0,115 [-0,272, 0,000] rumore; bici +0,019 rumore; animale +0,033 rumore. Veri: strada +0,224,
marciapiede +0,188, vetro +0,041, ostacolo +0,007, veicolo +0,012, passeggino +0,067, barriera +0,079; veri in giu':
buca -0,043 [-0,087, -0,003], camion -0,065.
Esempi in prova: cartello stop 3 immagini (1518 px), linea di stop 5, bambino 15 immagini (760 px).

**Scoperta grossa — persona:** il 36% dei pixel 'persona' veri finiva su 'palo'. Guardando i fotogrammi: e' la GUAINA DEL
FRENO sfocata davanti alla camera (sessione di prova 20261125_100852 quasi tutta), che SAM 3 chiama persona o palo.
Contando i pezzi alti >= 60%, stretti e sfocati: **55% dei pixel 'persona' della prova e 65% dei 'palo' sono guaina**; nel
train 23% della persona e 51% del palo. La regola EGO di correggi_daniele.py la prendeva quasi mai (riquadro, non maschera).
Quindi: il modello imparava "banda grigia sfocata = persona/palo" e la prova premiava chi lo faceva. Persona ferma a 0,24 in
tutti i giri (round2, ohem, dice, curriculum, mix...) si spiega cosi'.
Anche le strisce della prova sono quasi tutte inventate da SAM 3 (macchie sull'asfalto nella 100852): fogli in
scratchpad diag_r3/.

**Tombino vs buca** (round3): tombino visto come buca 24%, buca vista come tombino 38%.

**Decisione:** (1) regola guaina sulla maschera (prepara_round4.py, solo oggetti sottili: la prima versione toglieva anche
4,3 M pixel di porte vere) applicata uguale a train/val/prova -> dati_round4; round2/round3 rimisurati anche sulla prova
pulita; ogni candidato misurato su ENTRAMBE le prove. (2) Seconda prova mai vista: il giro del 03/12 etichettato dal maestro
(prova_giro.py). Tenuto: si'.

**Prova pulita (regola guaina), r2 / r3** (`runs/round4/r2r3_pulita.json`): macro 0,420 / 0,459, bordi macro 0,105 / 0,123,
persona 0,234 / 0,233 (classe person 0,214 / 0,189, rumore), bici 0,541 / 0,566, animale 0,063 / 0,102. Tolta la guaina,
nella prova restano 185 000 pixel di persona veri, quasi tutti persone piccole o coperte (dietro scatole, nel cassone del
camion); round3 mette ancora 'persona' sulla guaina (falsi positivi) perche' l'ha imparato.

Disco: alle 17:08 5-6 GB liberi, poi 2-3 GB (aggiornamento macOS + video): tutto in attesa automatica fino alle 17:53.

## Ciclo 1 — c1_guaina: etichette senza guaina (03/12 17:55-18:27)

**Ipotesi:** togliendo la guaina dalle etichette di train il modello smette di inventare persone/pali sulla banda sfocata
e la persona vera sale.
**Dati:** dati_round4 (476 immagini toccate: palo 6,1 M px, persona 3,1 M, ringhiera 0,3 M, paletto 0,26 M, animale 0,17 M
-> ignora). **Allenamento:** da round3 migliore.pt, 30 epoche, lr 0,003, stessa ricetta (r4 + bordi 2 + sovracampionamento),
29 min. Epoca migliore val 16.
**Numeri, prova pulita** (r2 / r3 / c1, fp32): macro 0,420 / 0,459 / **0,468**; bordi macro 0,105 / 0,123 / **0,130**;
persona 0,234 / 0,233 / **0,247**; linea di stop 0,315 / 0,295 / **0,316**; strisce 0,094 / 0,079 / **0,098**;
bici 0,541 / 0,566 / **0,567**; animale 0,063 / 0,102 / **0,121**; ostacolo 0,918 / 0,925 / 0,927; veicolo 0,871 / 0,882 /
0,880; strada 0,553 / 0,775 / 0,804; marciapiede 0,285 / 0,473 / 0,438 (-0,035 contro r3: passa a strada).
Tutte le differenze sui deboli sono ancora dentro il rumore (intervalli che contengono 0). Classi: moto -0,057 e camion -0,099
contro r2 (veri); tombino visto come buca 30% (r3 24%).
int8: macro 0,463, accordo 0,946 (sotto 0,95), 11,6 ms (4 thread).
**Prova originale:** persona 0,177 (r3 0,244): giusto, c1 non chiama piu' persona la guaina e la prova vecchia lo puniva.
**Verdetto:** TENUTO (e' una correzione delle etichette, i deboli salgono tutti contro r2 e r3 sulla prova pulita). Da
recuperare: marciapiede, moto, camion, tombino/buca, accordo int8 (quantizza.py r001/esclusi in corso).

**Aggiunta c1, int8 (quant_c1.log, 18:29, non ancora scritta):** variante `esclusi` di quantizza.py (strati sensibili
lasciati in fp32) -> macro 0,464, **accordo 0,959 (>= 0,95: passa)**, 12,5 ms (4 thread, p95 13,4); `r001` 0,946/0,448
(peggio). L'int8 di c1 da tenere e' `int8_..._c1_guaina/..._esclusi_int8.onnx`.

## Ciclo 2 — c2_virt: immagini virtuali + internet (03/12, ripreso alle 19:10 dopo il riavvio del Mac delle 18:40)

Ricostruito dalla trascrizione del ciclo 1 (comando esatto lanciato alle 18:28, era in attesa di SAM 3 quando il Mac si e'
riavviato): da c1 migliore.pt, 30 epoche, lr 0,003, `--mix-internet 0.12` (Mapillary/COCO/marciapiedi da internet portati
nella nostra visuale, ~1745 immagini) `--mix-aumentato 0.10` (reale aumentato v2: oggetti incollati su sfondi veri).
**Correzione rispetto al comando originale:** il reale aumentato v2 ha sfondi #001 con le etichette VECCHIE (guaina =
persona/palo): stessa regola guaina applicata (`prepara_round4.py --aumentato`, cartella aumentato_v2_r4): 66 immagini
su 1336, palo 1,12 M px, persona 0,27 M, animale 0,10 M -> ignora. Senza, c2 rimetterebbe la guaina che c1 ha tolto.
**Ipotesi:** gli esempi esterni recuperano le classi che c1 ha perso o non ha mai visto abbastanza: marciapiede (dataset
marciapiedi + Mapillary sidewalk), moto e camion (Mapillary), tombino (Mapillary manhole), senza perdere i deboli di c1.
TENUTO se sulla prova pulita macro >= c1 e marciapiede/moto/camion salgono senza che persona/linea di stop/strisce scendano
fuori dal rumore. Nota sul Mac: SAM 3 del maestro (maestro_auto, coda di ~30 sessioni = ore) gira insieme; il sorvegliante
mette in pausa per primo modello_pi/train.py se la RAM stringe (51 GB, 76% liberi alle 19:07, disco 38 GB).
**Allenamento:** 19:09-20:12 (62 min, SAM 3 del maestro in parallelo, sorvegliante mai in pausa, RAM libera >= 65%). Train
6235 (5061 nostre + 506 aumentate + 668 internet), epoca migliore val 28 (val 0,248 contro 0,243 di c1).
**Numeri, prova pulita** (`runs/round4/confronto_c2_pulita.txt`, `confronto_c2_vs_c1_pulita.txt`; c1 / c2, differenza
c2-c1 [90%]): macro 0,468 / 0,464; bordi macro 0,130 / 0,133; 61 classi 0,223 / 0,228.
Recuperati (VERI): marciapiede 0,438 / 0,457 (+0,019 [+0,001, +0,036]), camion 0,346 / 0,385 (+0,039 [+0,004, +0,090]),
bici 0,567 / 0,609 (+0,042), tombino 0,187 / 0,205 (+0,018), tombino visto come buca 30% -> 23% (ma buca vista come tombino
35% -> 41%); moto 0,403 / 0,447 (+0,045, rumore).
Persi: persona 0,247 / 0,224 (-0,023 rumore), linea di stop 0,316 / 0,251 (-0,065 [-0,199, +0,005] quasi vero), strisce
0,098 / 0,091 (rumore), **linee -0,025 VERO**, **strada -0,016 VERO**, **paletti 0,381 / 0,317 (-0,064 VERO)**.
int8 normale: macro 0,458, accordo 0,934 (peggio di c1). Seconda prova (giro 03/12): ferma a 85 immagini su 400, l'etichettatura
SAM 3 e' stata interrotta dal riavvio e non la rilancio (il maestro sta gia' usando SAM 3).
**Verdetto: SCARTATO** come candidato: scendono proprio le prime classi di Daniele (persona, linea di stop) e i paletti
(ostacolo basso) cadono davvero. Lezione: gli esempi esterni recuperano marciapiede/camion/tombino, ma il reale aumentato v2
ha 566 paletti incollati (finti) e potrebbe essere lui a rovinare i paletti veri. Il migliore resta **c1** (int8 `esclusi`).

## Ciclo 3 — c3_inet: solo internet, senza reale aumentato (03/12 20:20)

**Ipotesi:** i guadagni di c2 (marciapiede, camion, tombino) vengono dalle immagini internet; le perdite (paletti, linea di
stop, persona) dal reale aumentato v2 (oggetti incollati, 42% paletti). Stesso allenamento di c2 con `--mix-internet 0.12`
e senza `--mix-aumentato`: se ho ragione tiene i recuperi e non perde paletti/persona/linea di stop.
TENUTO se contro c1 sulla prova pulita: macro >= c1, nessun debole giu' VERO, e almeno marciapiede o camion su VERI.
**Allenamento:** 20:16-20:59 (43 min), train 5668 (5061 + 607 internet), sorvegliante mai in pausa.
**Numeri, prova pulita** (`runs/round4/confronto_c3_pulita.txt`; c1 / c3, c3-c1 [90%]): macro 0,468 / **0,469**; bordi macro
0,130 / 0,134; 61 classi 0,223 / 0,229. Recuperati VERI: **marciapiede 0,438 / 0,469 (+0,031 [+0,015, +0,046])** (torna al
livello di r3 0,473), **moto 0,403 / 0,465 (+0,063 [+0,013, +0,123])**, **camion 0,346 / 0,373 (+0,027 [+0,000, +0,059])**;
salgono nel rumore bici +0,024, animale +0,020, cartello stop +0,069, cancello +0,080. Tombino visto come buca 30% -> 26%.
Restano nel rumore: persona 0,247 / 0,237, linea di stop 0,316 / 0,309, strisce 0,098 / 0,070 (-0,027 [-0,064, +0,016]),
strada e linee (-0,016, quasi vero). **Paletti 0,381 / 0,336 (-0,045 [-0,076, -0,018] VERO)**: dalla confusione i
paletti veri li vede uguale (61% -> 60%), ma ne mette di piu' dove non ci sono (precisione 50% -> 43%, su bici, pali, auto).
Le immagini internet non hanno paletti etichettati (Mapillary non ha la classe): l'ipotesi "i paletti li rovina il reale
aumentato" era SBAGLIATA, li sposta anche internet da solo.
int8: normale accordo 0,936; **`esclusi` macro 0,461, accordo 0,955 (passa), 11,0 ms 4 thread.**
**Verdetto: SCARTATO** per il criterio scritto prima (un debole, i paletti, giu' davvero), ma e' la **riserva migliore**: stessa
macro di c1, recupera marciapiede, moto e camion, e il paletto perso e' falso allarme in piu', non paletti mancati. Lo decide
Daniele se il compromesso va bene. Il migliore secondo le regole resta **c1** (`..._c1_guaina_esclusi_int8.onnx`, accordo 0,959).

**Prossimo ciclo proposto (non lanciato):** c3 + sovracampionamento paletti (`cose:bollard=2` in SOVRA) o rifinitura breve di
c3 solo sulle nostre immagini (5 epoche, lr 0,001) per riprendere la precisione dei paletti tenendo i recuperi; e finire
l'etichettatura della seconda prova (giro 03/12, 85/400) quando il maestro ha liberato SAM 3.
