# Regole di guida di Daniele estratte dal maestro (#001) — raccolta del 05/12/2026

Daniele 05/12: "queste regole deterministiche sono all'apice del modello Asmile che stiamo mettendo su HF".
Quindi stanno SOPRA la parte imparata: la rete vede (segmentazione, distanza, corridoio), le regole decidono.
Nessuna di queste è ancora sul Pi come regola attiva, salvo quanto già nella policy in ombra. Da firmare prima di Asmile.

Fonti (tutte sul Mac / nel repo):
- risposte di Daniele ai casi: `training/perception_pipeline/knowledge/regole_maestro_ombra.json`, `agents/lezioni/daniele.md`,
  `training/perception_pipeline/casi_dubbi/decisioni_daniele.jsonl`
- manovre dai sensori: `training/set_manovre/manovre_001.csv` (frenate, sterzate, 13/11 → 03/12)
- lettura dei video: `asmile-loggers/_maestro_video/*.jsonl` (23 giri, 1,7 h in moto, perché delle frenate)
- distanze di frenata per velocità: `config/soglie_attuazione_001.PROPOSTA_guide.json` (13/11, mai validata)
- margini laterali: `training/perception_pipeline/knowledge/margini_guide_daniele.json`
- curve: `training/traiettoria/curva_salis_profilo.json`, `curva_casa_sx.json`, `sterzo_curvatura_001.json`
- sterzate di evitamento: `training/freno/sterzate_evitamento_001.csv`
- situazioni: `training/perception_pipeline/03_situations/registro_situazioni.jsonl`

## 1. Regole dette da Daniele (casi e lezioni)
| id | regola | azione |
|---|---|---|
| R1 | Tombino, carta, macchie a terra a filo strada NON sono ostacoli (ostacolo solo se sporge o affonda) | niente |
| R2 | Buca ≥ 20 cm: evitare con lo sterzo se gli ingombri lo permettono, altrimenti frenare | sterzo / freno |
| R3 | Moto relativo, per OGNI cosa nel corridoio: ferma e ci andiamo contro → agire; ci viene contro → agire; stessa velocità o si allontana → allerta senza agire | allerta / agire |
| R4 | Il corridoio segue la traiettoria e il raggio di sterzata: un oggetto che esce dal corridoio perché curvi non è un ostacolo | corridoio |
| R5 | Spigoli, archi, pali, muri a lato o lontani non contano se non ci vai dritto; negli stretti sterzo per restare dritti | corridoio / sterzo |
| R6 | Se c'è spazio per passare a lato (anche fra paletti, piano): rallenta e passa di lato con lo sterzo invece di frenare | sterzo |
| R7 | Situazione "quasi": pronto in allerta, ma non eseguire se non serve | allerta |
| R8 | STOP (cartello, linea a terra, e da 05/12 anche la scritta STOP a terra) e incroci/precedenze: si frena e ci si ferma, sempre | freno |
| R9 | Si frena davvero per: persone che si avvicinano o lavorano in strada, veicoli davanti che si avvicinano, cani/animali, fioriere, muri davanti, tutto ciò che non si evita sterzando leggermente | freno |
| R10 | Oggetto a < 1 m davanti in moto senza frenata di Daniele = guaina/manubrio davanti alla camera | niente |
| C1 | Corridoio 1,30 m ovunque (bici 1,10 m solo sagoma) | geometria |
| C2 | Seguire chi precede: reagire a QUALSIASI rallentamento del leader, frenata dosata come la sua; fermi dietro qualcuno minimo 3 m | freno |
| C3 | Passaggi stretti: varco < 1,10 m = STOP; 1,10-1,30 m = rallenta e centra; ≥ 1,30 normale | freno / sterzo |
| C4 | Come agire (provvisorio): priorità a una frenata DRITTA, dolce o emergenza secondo quanto decelera l'oggetto davanti; sterzo di evitamento dopo | ordine |
| C5 | Prima corridoio e sterzo leggero, freno solo quando serve davvero ("se migliora il corridoio molte emergenze spariscono") | ordine |
| C6 | Segmenti ai lati con velocità propria che possono entrare nel corridoio: tenerli d'occhio senza agire, pronti se entrano (TODO 06/12) | allerta |

## 1b. Regole dette da Daniele che nella prima raccolta avevo SALTATO (rilette in lezioni/daniele.md e nelle memorie)
| id | regola (condizione → azione) | da |
|---|---|---|
| S1 | Frena SEMPRE per evitare una collisione, da 0,1 km/h in su (regola ferrea) | memoria frena_sempre_collisione |
| S2 | Muro/facciata laterale parallela al percorso NON è ostacolo; DIVENTA ostacolo subito se ci andiamo contro (resta nel corridoio e la distanza cala), non in curva né per un attimo | 12/11, memoria muro_ostacolo |
| S3 | Altezza: da terra a 2 m davanti = ostacolo anche se sospeso; sopra 2 m si ignora | 13/11 |
| S4 | IMPUNTATA mai: appena l'IMU vede il dietro che si alza (beccheggio in avanti in frenata) si rilascia subito il freno, poi si riprende dolce | 13/11 regola ferrea |
| S5 | Due frenate per qualsiasi ostacolo: FRENATA dolce (soglie lunghe) ed EMERGENZA (morde di più, ferma in meno spazio) | 30/11 |
| S6 | Il freno lo comandano SOLO velocità e decelerazione (loop sull'encoder ruota), niente angoli fissi; servo mai oltre 50° | 24-25/11 |
| S7 | Velocità: 12-15 km/h rallenta dolce; sopra 15 riporta a 15 con anello chiuso sulla decel; mai a scatti | 23-25/11 |
| S8 | Margine laterale minimo da muro/cordolo/marciapiede = 0,30 m + 0,05 m per ogni m/s; sotto → sterza via dal bordo, se non c'è spazio frena | 12-13/11 tabella soglie |
| S9 | Secondo canale di emergenza: software nostro, doppia ridondanza sull'attuazione (non le leve di chi pedala) | 30/11 |
| S10 | Corridoio sempre pronto, proiettato dove va la bici (sterzo + velocità + visione), largo 1,30 m | 13/11 + 04/12 |

## 2. Come frena Daniele (sensori, 13/11 → 03/12)
| tipo | n | parte da (mediana, p10-p90) | decel media | decel picco | spazio | durata |
|---|---|---|---|---|---|---|
| fino a fermarsi | 126 | 8,3 km/h (3,9-12,8) | 0,61 m/s² (0,34-0,92) | 1,10 m/s² (0,62-1,73) | 4,4 m (1,1-12,1) | 3,4 s |
| rallentamento | 301 | 10,7 km/h (7,8-13,8) → 6,6 | 0,41 m/s² (0,26-0,66) | 0,71 m/s² (0,42-1,26) | 5,7 m | 2,4 s |

Daniele frena DOLCE: anche il p90 del picco è sotto 1,8 m/s². Le soglie della proposta del 13/11 (1,5 m/s² di frenata) e
quelle proposte da me il 05/12 (0,8/1,5) sono più forti di lui.

Perché (296 frenate lette dai video): stop 47, passaggio stretto 37, veicolo 34, curva 17, persona/bici 16, nessuna causa visibile 145.
→ Regole per causa coi numeri di Daniele FATTE (05/12, commit a6680d1c): training/freno/regole_da_daniele.md/.json (stop: inizio quando la decel necessaria ≥ 0,68 m/s², tenuta 0,68-1,6; veicolo TTC 1,3 s; persona 1,5 s; varchi 1,10-1,30 a 2,57 m/s; curve a_lat p90 1,31 m/s²)


## 3. A che distanza frena per velocità (proposta 13/11, mai validata)
| km/h | frena entro | rallenta entro | solidità (n) |
|---|---|---|---|
| 3 | 3,0 m | 4,5 m | debole (3) |
| 5 | 4,5 m | 6,7 m | media (8) |
| 8 | 6,7 m | 10,1 m | debole (3) |
| 10 | 8,4 m | 12,6 m | segnaposto (2) |
| 12-25 | 10-21 m | 15-32 m | segnaposto (0) |
Sopra 9,5 km/h non c'erano dati puliti: da rifare con le 427 frenate di oggi.

## 4. A che distanza resta dalle cose di lato (dal bordo bici)
| velocità | muri: p10 / mediana | altri oggetti: p10 / mediana | n |
|---|---|---|---|
| 4-9 km/h | 0,20 / 0,99 m | -0,03 / 0,61 m | 162 / 176 |
| 9-14 km/h | 0,42 / 1,15 m | -0,05 / 0,72 m | 600 / 683 |
| 14-22 km/h | 0,51 / 1,15 m | 0,03 / 0,60 m | 131 / 69 |
Dai muri sta più lontano quando va più veloce (p10 da 0,20 a 0,51 m); dagli oggetti tiene circa 0,6-0,7 m.

## 5. Come curva (163 sterzate)
- Sterzo tipico 26° (9-46°), girato a 32 °/s (19-58), imbardata 33 °/s, raggio mediano 4 m.
- Velocità per raggio: < 5 km/h raggio 2,6 m; 5-10 km/h 4,0 m; 10-15 km/h 6,5 m.
- Accelerazione laterale che tiene: 0,6 m/s² piano, 1,0 a 5-10 km/h, 1,6 a 10-15 km/h; p98 1,9 m/s² → regola v_max(curva) = √(a_lat / k).
- Curva verso piazza Salis (8 passaggi): entra a 13 km/h, scende a ~9,4 km/h nel punto più stretto, esce a ~11 km/h.
- Curva casa a sinistra: ~60° in 8 s a 10-11 km/h, minimo 7-9 km/h, sterzo max 10-16°.
- Sterzo → curva (linea Tesla di #001): dritto vero +55 passi, rapporto 0,70 a destra e 0,645 a sinistra, a sinistra oltre 15° curva meno.

## 6. Come evita sterzando (41 casi)
Sterza a 8 km/h (4,5-11), quando l'ostacolo dritto è a 1,55 m (1,25-3,6), con 28° di sterzo (17-49).
Frena insieme: no 23, poco 13, forte 5 → di solito evita SENZA frenare.

## 7. Situazioni coperte dai video
Coperta: curva (15 giri). Scarse: ostacolo fermo 6, stop 5, pedone vicino 4, strada aperta 4, bici/pedoni in gruppo 2,
incrocio/stretto/veicolo in arrivo/curva cieca/manovra/auto ferma/arrivo 1. Mancanti: precedenza, semaforo, animale, cordolo,
sorpasso, persona al lavoro, inversione, poca luce.

## 8. Cosa manca / da decidere
- Regole per causa con i numeri di Daniele (in corso) e tabella del §3 rifatta con tutte le frenate.
- Dare precedenza, semafori, rotonde: non ci sono ancora né regole né abbastanza video.
- Ordine frena/sterza (C4) "provvisorio": da decidere a tavolino coi dati del §6.
- Tutte le regole vanno firmate da Daniele prima di entrare in Asmile (policy) e nella scheda del modello su HF.
