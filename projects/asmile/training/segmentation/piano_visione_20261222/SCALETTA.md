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
