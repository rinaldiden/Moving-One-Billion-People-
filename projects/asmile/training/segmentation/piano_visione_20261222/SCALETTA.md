# Scaletta visione 22/12 — cordolo e stop alla pari, ≤ +5% ms (D071)

Daniele 22/12: «entrambi sono importanti uguali. accetto 5% max mi ms» · «parti con nuovi test come suggerito e ottimizza».
Fonti: piano della Fonderia `fonderia/visione_20261222/aiengineer.md` (privato), misure `visione_passi12_20261222/RAPPORTO.md`,
notte `rete_intera_20261221/RAPPORTO.md`, `stop_semaforo_20261221/RAPPORTO.md`.

## Cosa sappiamo già (misurato, non si rifà)
- 5 allenamenti della notte NON candidati; P0 stereo di bordo non disegna la fascia; P3 non serve (SAM 3 ridotto perde 4-5% delle linee oltre 8 m).
- Il cordolo "≥ 0,75" è irraggiungibile per definizione (etichetta contro etichetta 0,71). Il metro di oggi favorisce Asmile in uso.
- I cordoli dell'esame stanno a 5,8 m in mediana: il problema NON è solo "oltre 8 m", è la qualità dell'etichetta (stereo 72x128) e i pochi tratti.
- Stop: 23 eventi indipendenti nel set; la testa su rete congelata scambia recall con ~10x falsi; SAM 3 sbagliava il 62% delle linee della 10:03.
- Base ms sul Pi: segmentazione 186 ms p50 / 264 ms p99 → tetto +5% = 195 / 277 ms.

## Fase 0 — criteri in codice PRIMA (giudica_d071.py)
- Cordolo (sui 59 tratti, etichetta senza Asmile in uso, etichetta dalla stereo fine): recall per tratto ≥ in uso + 0,10; errore laterale
  p90 nei primi 6 m non peggiore; cordoli inventati ≤ in uso; vecchio IoU parchetto scritto accanto (informazione).
- Classi protette: persona, veicolo, muro, persona di notte non peggiori oltre il rumore dei due semi.
- Stop: banco 11/12 ≥ 5/10 veri e ≤ 4 falsi sul banco fisso; zebratura 14:44:58 non presa; split per GIRO, non per tratto.
- ms: modello int8 entro +5% (Mac come stima relativa; sul Pi solo in ombra dopo la firma di Daniele).

## Fase 1 — dati (0 ms, cordolo e stop insieme)
1.1 Cordolo: etichetta rifatta con stereo fine (FoundationStereo) su tutti i giri #001 del set, fino a 12 m dove il gradino c'è;
    a occhio un campione per giro; esame a 59 tratti + tratti nuovi. Cancello: ≥ 300 fotogrammi nuovi con cordolo confermato.
1.2 Stop: tutti i giri #001 e logger02 già scaricati passati col maestro §7; positivo solo dopo occhio (verifiche_a_occhio.json);
    negativi difficili (ciottoli, foglie, panche, strisce, abbagliamento). Giri dedicati sui 23 stop OSM di Tirano = Daniele in bici.
1.3 Filtro della testa stop già fatta (0 ms): GPS+mappa, persistenza 2 su 3, test strisce. Cancello Fase 0 sul banco.
1.4 prepara_set --controlla obbligatorio (fuga di dati).

## Fase 2 — allenamenti a ms invariati (stesso grafo 512x288, una notte)
2.1 Rete intera con etichette nuove del cordolo (quota nuovo 0,70, peso cordolo alto, KD dalla rete in uso fuori fascia).
2.2 Testa stop con i positivi nuovi + negativi difficili + filtro 1.3.
Se uno passa si tiene quello; se nessuno passa → Fase 3.

## Fase 3 — micro-spesa ≤ +5% (UNA sola, sul fronte rimasto indietro)
A testa stop più larga (1-3%) · B ramo alto più ricco per il cordolo (2-4%) · C feature a 1/4 solo per la classe cordolo.
Prototipo → int8 (accordo fp32/int8 ≥ 0,96) → ms relativi sul Mac → allenamento → cancello. Ms veri sul Pi solo in ombra dopo firma.

## Fase 4 — candidato → rigioco guida v1.2.12 → mock → firma di Daniele. Niente deploy da qui.

## Esiti
- 22/12 07:25 **Fase 0 cordolo** (fronte cordolo): criterio in `giudica_d071.py` → `giudica_cordolo()` (K0 metro valido: rif stereo fine senza Asmile in uso, ≥ 50 tratti; K1 recall per tratto ≥ in uso + 0,10, IC95 > 0, sopra il rumore dei due semi; K2 errore p90 1,5-6 m non peggiore; K3 inventati ≤ in uso; K4 persona/veicolo/muri/persona di notte; K5 ms int8 Mac ≤ ×1,05). Misure: `metro_d071.py` (metro congelato di passo1_metro), esame congelato `esame_d071.json` (535 fotogrammi, uno ogni due). Prova `test_giudica_cordolo.py --vero`: Asmile in uso contro sé stesso → **NON passa (K1: +0,000)**, 94 tratti col rif 72x128, ms ×1,00. Giudice pronto prima di ogni esame.
- 22/12 08:10 **Fase 0 stop** (fronte stop, asmile-bordo-snello): `giudica_stop()` in `giudica_d071.py` scritto prima degli esami
  (S1 split per GIRO: niente dal giorno del banco 11/12, soglia scelta fuori dal banco; S2 ≥ 5/10; S3 zebratura non presa; S4 falsi
  banco fisso ≤ 4; S5 se il filtro usa GPS: falsi sui giorni #001 tenuti fuori ≤ in uso; S6 ms ≤ ×1,05). Trovato e corretto: la
  vecchia misura non poteva MAI dire "zebratura presa" (contava i pixel dell'etichetta, vuota sulla zebratura). `test_giudica_stop.py`:
  Asmile in uso misurato 2/10, zebratura no, 3 falsi → NON passa (solo S2). **Testa stop rifatta per giro** (`misura_stop.py`, stessa
  ricetta, senza 11/12): **3/10, non 6/10** (a 0,90 prende anche la zebratura e 8 falsi; a 0,98-0,99 3/10, zebratura no, 3 falsi).
  Il 6/10 veniva dai positivi dello stesso giro. ms testa ×1,032 / ×1,030.
- 22/12 08:10 **Fase 1.3 stop** (filtro 0 ms di rete, `filtro_stop.py`, 0,15-0,4 ms in Python): GPS+incroci OSM (soglia bassa
  entro 35 m da un incrocio), persistenza 2 su 3, D069 verde. Soglia scelta sui giorni #001 tenuti fuori (14, 16, 21/12): **nessuna
  combinazione tiene i falsi ≤ in uso (27 su 505 negativi difficili; la migliore 35-47)** → NON passa. Per informazione sul banco:
  il massimo è 4/10 e prende sempre la zebratura. Perché: i 10 stop veri del banco NON sono vicini a uno "stop" OSM (179-431 m,
  la mappa ne ha 23 in tutta Tirano), solo a incroci (9-28 m), e metà del giro sta entro 30 m da un incrocio: la mappa non separa.
  Test delle strisce (pettine) provato in tre forme: sul selciato toglie tanti stop veri quanti falsi → scartato (resta spento nel codice).
- 22/12 10:50 **Fase 1.2 stop** (`stop_giri_nuovi.py`, lucchetto del maestro una sessione per volta): maestro §7 su 13 giri #001 mai
  fatti (logger02 sul Mac: tutti gia' fatti). Esclusi: giri vietati (rigioco/test), giri prima del rimontaggio camere del 02/12.
  Doppione trovato: `session_20261030_180037_2e060235` e' lo stesso avvio del 19/12 14:46 (`session_20261030_180037`), righe tolte.
  Positivi guardati TUTTI a occhio (`stop_occhio.py`, esiti in `verifiche_a_occhio.json`): 15 eventi automatici → **7 veri**
  (6 stop diversi: 02/12 14:43 due, 19/12 14:46 due, 19/12 18:04 due di sera), 4 falsi (ombre, erba/porfido, linea della strada
  laterale) diventati negativi, 2 dubbi fuori dal set (02/12 14:43 a 288 s "linea fra due cancelli" e 637 s "cartello lontano poi
  marciapiede"), 2 doppioni. Set stop: eventi 26 → 33, positivi 219 → 276, negativi +82. Il maestro automatico sui giri nuovi:
  7 veri su 13 (54%): la verifica a occhio resta obbligatoria.
  **Stop OSM con meno di 2 passaggi utili con video: 22 su 23** (`stop_osm_passaggi.py`, `d071_stop/osm_passaggi.json`; solo
  Piazza Marinoni ne ha 2). Per il giro di Daniele: Via Beato Mario; Via Stelvio con Via Omodei (2) e Via Lavizzari; Via Quadrio;
  Lungo Adda 4 Novembre con Via Piazzi, Via Porta Milanese (2), Via Martiri della Liberta' (2); SS38 con Via Ninguarda, tre lungo
  la SS38, Via Omodei, Via Lavizzari, Via Porta Milanese, Via Torelli, Via XX Settembre, Lungo Adda Battaglione Tirano; Lungo Adda
  V Alpini; Via Roma con Via Maestro Carminati e Piazza Marinoni (1 a testa). Attenzione: i 10 stop del banco 11/12 NON sono nella
  mappa (gli stop veri di Tirano sono molti di piu' dei 23 di OSM).
- 22/12 10:55 **Fase 2.2 stop** (`misura_stop.py tutto`, set con i 7 positivi veri nuovi e 82 negativi, teste per giro, soglia
  scelta su 5 giorni #001 tenuti fuori: 02, 14, 16, 19, 21/12): **NON passa**. Testa 1x1 sul banco 11/12: **3/10 a ogni soglia**
  (0,90 prende anche la zebratura e 6 falsi; 0,95-0,995 zebratura no, 3 falsi sul fisso); in uso 2/10. Sui giorni tenuti fuori nessuna
  soglia ne' filtro tiene i falsi <= in uso (in uso 41 su 587; testa 54-291), mentre prende piu' eventi (in uso 13/20, testa 11-18/20).
  Col filtro mappa il banco arriva a 4/10, mai 5. ms testa x1,031 / x1,033. Si passa alla Fase 3 opzione A (testa col contesto 3x3,
  x1,040 / x1,042 misurati prima di allenare; con 24 canali x1,053 / x1,063: scartata senza allenarla).
- 22/12 11:15 **Fase 3 A stop** (`testa_ctx.py`: testa col contesto 1x1 93->16, 3x3 16->16, 1x1 -> 1, perdita a piena risoluzione,
  rete in uso congelata, 61 classi identiche per costruzione; stesso split per giro, stesso giudice): **NON passa (S2: 3/10)**.
  Alla soglia scelta fuori dal banco (filtro 0,98/0,95 + persistenza): banco 3/10 (14:44:45, 14:48:03, 14:48:28), zebratura no,
  fisso 3 falsi, giorni tenuti fuori 37 falsi contro 41 di in uso (S5 ok, prima volta) MA 11 eventi su 20 contro 13 di in uso;
  ms x1,037 / x1,038 (S6 ok); filtro 0,13 / 0,29 ms in Python. Il meglio sul banco e' 4/10, sempre con la zebratura presa.
  Fase 3 era UNA sola micro-spesa: non se ne fanno altre. Nessuna riga IN PROVA. Tolta da V1_2_CANDIDATI.md la testa stop del
  14/12 (misurata per tratto); `riallena_testa.py` non scrive piu' candidate da solo (il suo cancello e' per tratto).
  **Verdetto del fronte stop D071: Asmile in uso resta.** Il limite non e' la soglia ne' la testa: con la rete congelata le feature
  non separano lo stop dalle linee/ombre del selciato; servono piu' stop veri (oggi 31 passaggi, 22 stop OSM su 23 senza 2 passaggi)
  e, poi, uno stop dentro la rete intera (lo stop entra nel set del fronte cordolo solo dagli eventi confermati, D062).
- 22/12 14:40 **Fase 1.1 cordolo (fronte cordolo): cancello NON raggiunto, Fase 2.1 NON avviata.** Etichetta rifatta con la stereo
  fine (FoundationStereo 576x960 come il passo 1a, arena spenta: 13,9 GB; la striscia 320x736 scartata, IoU 0,83 < 0,85), senza
  Asmile in uso, fino a 12 m, + `filtro_muri` (base dei muri -> ignora) + cose del maestro -> ignora. 520 fotogrammi di allenamento
  provati su 12 giri, guardati a occhio per giro: **7 giri scartati** (vicoli del centro storico e sera: 3/6-5/6 positivi sbagliati,
  base dei muri, paracarri, binari, canalette), tenuti 5 giri di giorno su strade aperte: **164 fotogrammi con cordolo confermato**
  (124 con un pezzo oltre 8 m) contro i 300 del cancello. **Esame**: con lo stesso controllo a occhio (K0bis, scritto prima) escono
  16/12 17:00 (5/5 positivi sbagliati), 19/12 notte (5/8) e il sostituto 16/12 10:29 (4/4): resta solo il parchetto, < 50 tratti, e
  **i video del 21/12 (10:03, 11:34, 17:01 e la left delle 16:55) sono spariti dal Mac verso le 14:03** (non sono su TeraBox: il log
  dice "lo tengo sul Mac"), quindi anche il parchetto non si puo' etichettare. Senza un esame valido il giudice darebbe K0 NO a
  qualunque allenamento: non ho speso il Mac per 2.1 ne' per la Fase 3. Asmile in uso resta, nessuna riga IN PROVA.
  Serve: (1) capire chi ha tolto i video del 21/12 e se si recuperano; (2) giri di GIORNO su strade con marciapiedi (non vicoli) per
  >= 50 tratti d'esame fuori allenamento. Codice: `etichetta_d071.py`, `prepara_d071.py`, `studente_d071.py`, `catena_d071.sh`
  (pronti), note a occhio in `occhio_giri_d071.json` ed `esame_occhio.json`.
