# Registro delle correzioni di Daniele sui VIDEO di confronto

Ogni correzione che Daniele da' guardando un video di confronto (Asmile rigiocata sul giro, catena di bordo) entra qui: video,
fotogramma, cosa ha detto, la regola o il fix nel codice, lo STATO (corretto / parziale / no) con la PROVA misurata.
Le correzioni stanno anche in `training/perception_pipeline/casi_dubbi/decisioni_daniele.jsonl` (stage `confronto_v11_video`,
caso_id `v11_*`). Tempi = "video mm:ss.d" del giro intero; fNNNN = fotogramma del video destro sorgente.
Versione corretta = **v1.1c** (rigioco sul Mac, 08/12, niente deploy): `regole_asmile.py`, `asmile_nuovo.py` (CatenaV1, la stessa
catena che gira a bordo in ombra), `tracce_asmile.py`. Prova: `confronto_v11.py <giro> --tag v11c --prima v11`.
Rifare la prova di un punto: `asmile-loggers/_confronti_v11/<giro>_v11c.md` (tabella "Correzioni di Daniele su questo video").

## Contatori

- Video visti da Daniele: **2** (session_20261207_165941 v1.1, session_20261207_171444 v1.1)
- Correzioni totali: **13** (7 + 6) — corrette 6, parziali 4, no 1, nessuna azione richiesta (giusto non fare nulla) 1, risposta/studio 1
- Proposte annotate e NON attive: 1 ("nel cassetto": frenate a ruote dritte)

## Numeri per giro (frenate di Daniele prese da 2 s prima, falsi allarmi = frenate di Asmile in moto lontane da Daniele)

| giro | versione | frenate Daniele | prese | perse | falsi allarmi | emergenze |
|---|---|---|---|---|---|---|
| 165941 | v1.1 | 8 | 4 | 4 | 12 | 2 |
| 165941 | v1.1c | 8 | 4 | 4 | 12 (E1 2->0, L1 2->0, C6 1->0, P5 2->1; O1 2->5, B4/V1/X1 +1) | 0 |
| 171444 | v1.1 | 6 | 4 | 2 | 18 | 1 |
| 171444 | v1.1c | 6 | 4 | 2 | 16 (B3 3->2, B4 1->0, C6 2->1, S7 7->8, C1 3, V2 2) | 0 |
| 5 giri del banco (114254, 171330, 173452, 151327, 155957) | v1.1 | 60 | 33 | 27 | 89 | 9 |
| 5 giri del banco | v1.1c | 60 | 31 | 29 | 76 | 8 |

Banco: le 22 correzioni del 05/12 su 114254 restano 21/22 ok (nessuna peggiorata). Prese cambiate: +3 (171330 07:13 V2, 173452 01:23
X1, 155957 27:26 X1), -5 (171330 07:57.9 presa da C6 su una persona a 13,4 m: ora oltre 10 m conta solo il corridoio, regola di
Daniele #2; 151327 08:42.1 presa da uno STOP falso del cartello; 171330 09:20.6 P6 e 173452 05:01.7 P1: la velocita' del ciclista/
persona cambia con le macchie nuove, rumore). File: `training/virtuale/risultati_asmile_nuovo_v1_1c.json`.

## session_20261207_165941 (video v1.1, 7 correzioni, 08/12 mattina)

| # | video | f | Daniele (riassunto) | regola / fix | stato | prova (prima v1.1 -> adesso v1.1c, nel punto) |
|---|---|---|---|---|---|---|
| 1 | 01:14.4 | f1116 | linea trasversale a terra a ~10 m in direzione di marcia = STOP: frenare dolce fino alla linea | provato: unire i tratti della riga (chiusura 1x7, area 30 px) in `riga_trasversale`; TOLTO perche' non basta | **no** (percezione) | la segmentazione round4 vede a 71,6-77 s solo 40-670 px di 'segnaletica', a pezzi larghi 0,4-0,9 m sul piano (serve >= 1 m) e stimati a 4-7 m invece di ~10; la linea vera c'e' nel grigio (tratti bianchi). Prima S8 -> adesso S8. Serve ALLENARE la classe 'linea di stop a terra' su questi fotogrammi (sotto) |
| 2 | 01:18.4 | f1176 | zone: < 5 m tutto il cono, 5-10 m verifica, > 10 m solo il corridoio; studio nel tempo | `asmile_nuovo.py` D_CONO/FASCIA_CONO (oggetti a lato fino a 6 m sotto 5 m, 1,35 m a 5-10 m, 0 oltre 10 m); `regole_asmile.py` C6 fascia per distanza; studio `studia_ingressi.py` -> `studio_ingressi.md` | **corretto** (regola) + studio con numeri | prima: allerta C6 'veicolo 3,3 m' poi P3 'veicolo 0,6 m' -> adesso: rallenta X1 (persona 3,4 m sulle strisce) da 01:18.0, poi frena P1 'persona 2,9 m'. Studio: 72 episodi su 7 giri, chi entra e' a <= 0,45 m dal corridoio (p90) quando lo si vede muoversi, anticipo solo 0,6-0,7 s (p10 0,2 s) |
| 3 | 01:18.4 | f1176 | il segmento in movimento cambia classe (persona/uccello/ringhiera/macchina): identita' stabile | `tracce_asmile.py` classe_votata (voto con decadimento 0,85, cambio solo a 1,5x, vulnerabile se >= 35%); `asmile_nuovo.py` persona/bici/animale/veicolo UN gruppo di macchie, classe a voto (vulnerabile se >= 30%) | **corretto** (mobili) / parziale (ringhiera: classe ferma, resta separata) | cambi di classe sulla stessa traccia: 165941 250/2266 osservazioni (11,0%) -> 56/1990 (2,8%); 171444 80/606 (13,2%) -> 9/433 (2,1%). Nel punto: 'veicolo 3,3 m' -> 'persona 3,4 m' |
| 4 | 02:29.7 | f2246 | cartello di SENSO UNICO letto come STOP; E1 'muri 4,8 m' falsa | L1: un cartello vale solo con INCROCIO alla sua distanza o una riga vista negli ultimi 3 s (la forma non li distingue: riempimento 0,4-0,85 per veri e falsi su 7 giri); E1: un fermo ad almeno 4 m con passaggio verso strada vista = scansabile -> B4 | **corretto** | prima: stop_linea L1 'STOP (cartello) 12,2 m' + emergenza E1 'muri 4,8 m' -> adesso: sterzo B4 'muri 4,8 m passaggio a dx 0,48 m', nessuno stop (cartello scartato 20 volte nel giro), emergenze del giro 2 -> 0 |
| 5 | 02:31.1 | f2266 | si accosta al muretto: rallentare ok, ma sterzare a DX verso la strada, mai verso il muretto | `regole_asmile.py` strada_ok/sposta_ok: ogni spostamento B1/B4/S8/V2/sorpasso solo dove la segmentazione vede STRADA per tutto il corridoio spostato (`asmile_nuovo.strada_lati`, buchi chiusi 9 px, 75mo percentile); B3 escluso (approvato 06/12) | **corretto** | prima: emergenza E1 'veicolo 5,4 m' + sterzo SX 0,71 m (B4) -> adesso: nel punto sterzo B4 DX 0,61 m; da 1 s prima frena_dolce O1 (rallentare: ok per Daniele) |
| 6 | 02:43.3 | f2450 | persone sulle strisce a profondita' diverse con la stessa distanza (7,4-7,5 m); Daniele frena, v1.1 NIENTE | distanza per oggetto: gruppi di profondita' nella macchia (salto > 0,6 m + 12%), celle di bordo "allargate" dalla stereo scartate, 20mo percentile delle celle interne (`_gruppi_profondita`, `_blob`); persona che ATTRAVERSA = come al centro; nuova regola X1 'precedenza sulle strisce' | **parziale** | prima: niente / B1 -> adesso: rallenta X1 da 02:43.4 ('persona 6,2 m sulle strisce 7,7 m'), frena_dolce X1 nella finestra. Distanze nel video f2450: prima auto 7,5 / persona 7,5 / bici 7,4 m -> adesso auto 13,4 m, persona 7,6 m, bici 5,4 m (l'auto prendeva la distanza della persona dalle celle di bordo: z20 6,5 m, mediana 10,4); ma il rigioco nel punto fa ancora B1 sterzo, X1 solo da 02:43.4; l'auto vera e' FUORI dalla stereo (prime 14 colonne di celle senza distanza) e non si puo' misurare |
| 7 | 02:38.3 | f2374 | auto che entra nella via stretta davanti: rallentare e accostare a destra | nuova regola V3 + `veicoli_lontani` (veicoli 15-30 m nel corridoio, tracciati) | **corretto** (1,7 s dopo l'inizio della frenata di Daniele) | prima: allerta A2 -> adesso: rallenta V3 'veicolo 21,2 m viene contro in via stretta' + sterzo DX 0,49 m da 02:38.6 a 02:39.0. L'auto e' visibile solo da 02:37.4 (26 m); la frenata di Daniele (02:36.9) resta NON presa |

## session_20261207_171444 (video v1.1, 6 correzioni, 08/12 mattina)

| # | video | f | Daniele (riassunto) | regola / fix | stato | prova |
|---|---|---|---|---|---|---|
| A | 00:22.6 | f339 | "auto 1,6 m", "auto 3,1 m", "auto 1,0 m" su tronchi e pali: etichette false | le etichette nel video vengono dalla SEGMENTAZIONE di Asmile (pezzetti 'auto' sui tronchi) con la distanza stereo; le regole li toglievano gia' (F3). Video: si etichettano solo le macchie che Asmile tiene come oggetto o grandi (>= 150 px) | **parziale** (video corretto; la segmentazione sbaglia ancora) | nel punto Asmile decide 'niente' prima e dopo; i pezzetti restano colorati senza nome nel video v11c |
| B | 00:27.7 | f416 | contorni esatti sui pixel, soprattutto in Asmile (512x288 a chiazze) | misura gia' fatta il 07/12 (`risultati_bordi_sam3.md`, `modello_pi/BORDI_REGISTRO.md`): non e' la risoluzione | **no** in questo giro (proposta) | F dei bordi a 2 px: Asmile 0,15-0,17 contro SAM 3 ridotto a 512x288 0,96 (la griglia 512x288 basterebbe); le copie allenate (stessa rete) danno +0,02. Causa: rete con semantica a 1/8. Proposta: copia con la testa r2 a 1/2 (gia' in reti.py, +10% ms) allenata sulle etichette SAM 3 piene, da decidere (costa ms) |
| C | 00:35.6 | f535 | persona vicina a sinistra che entra, Daniele si ferma, v1.1 NIENTE | nuova regola C7 + `zona_cieca`: le prime ~14 colonne di celle a sinistra NON hanno stereo (una camera): li' persona grande che arriva in basso = VICINA (senza stimare la distanza, due camere sempre) e si misura il bordo in px/s | **parziale** | prima: niente -> adesso: allerta C7 da 00:35.2, rallenta C7 a 00:36.2 (27 px/s verso il centro). La frenata di Daniele (00:34.2) resta non presa: la persona compare in immagine solo a 00:34.8 |
| D | 00:45.3 | f680 | fioriera etichettata veicolo/ostacolo: "mancano casi o hai allenato male?" | risposta con la prova (sotto) | **risposta** | ci sono 1416 immagini di train con fioriera (2078 in tutto, 6,2 M pixel, 38 sessioni); sulle 212 di prova/val la IoU fioriera e' 0,118: solo il 26,9% dei pixel veri esce 'fioriera', il resto muri 20,5%, edifici 15,8%, bidone 7,7%, ringhiera 4,5% -> NON mancano casi: e' l'allenamento/la rete (classe piccola, ~3000 px a immagine, simile a muri/bidone) |
| E | 00:51.3 | f770 | persona che dopo poco diventa macchina (identita'); anche RALLENTA S7 e' disaccordo | identita': come #3 (voto + isteresi); S7: tolleranza 0,5 km/h (scatta sopra 15,5 km/h) | **parziale** (S7 a 15,0 km/h tolto; resta S7 nella finestra +-1 s dove la ruota legge > 15,5 km/h; la persona li' e' oltre 15 m, fuori dagli oggetti) | nel fotogramma: niente (prima e adesso); S7 falsi del giro 7 -> 8 (episodi spezzati diversamente). Cambi di classe 171444: 13,2% -> 2,1% |
| F | 00:56.3 | f845 | persone e due STOP dipinti a terra NON nella nostra direzione: giusto non fare nulla; usarli per allenare | nessuna regola da cambiare; esempi messi nella lista per allenare (positivi e negativi) | **ok** (giusto non fare nulla) | prima niente -> adesso niente |

## Esempi per allenare la COPIA della segmentazione (feedback_allena_copia_non_asmile; i .h264 sono su TeraBox: riscaricare il giro)

- STOP A TERRA nella nostra direzione (positivo, 'linea di stop a terra'): session_20261207_165941 f1086-f1161 (01:12.4-01:17.4).
- STOP A TERRA NON nella nostra direzione (negativo per la regola: non frenare; positivo per la classe): session_20261207_171444 f830-f860.
- fioriera: 171444 f680 (+-15); tronchi/pali scambiati per auto: 171444 f339 (+-15); persona -> auto: 171444 f770 (+-15).
- muretto/cielo scambiati per 'veicolo' di notte (165941 f2246-f2374): da etichettare (la segmentazione notturna sbaglia molto).
08/12 pomeriggio (Daniele: VIA alla copia con la testa r2 a 1/2): FATTO, dettagli e numeri in
`training/segmentation/modello_pi/BORDI_REGISTRO.md` sezione 7. 82 fotogrammi (sopra, uno ogni 3; notte uno ogni 8) con SAM 3
(`bordi_extra_0812.py`; i .h264 sono su TeraBox e lo scarico non e' finito: ingresso 512x288 dalla colonna del video v11) insegnati
alla copia x6, insieme a SAM 3 a 1152x648 su tutto il train. Copia migliore f1s1: bordi BF3 0,457 -> 0,495, cancello MEGLIO, ma
**candidato NO** (bordi non nettamente meglio, cancello fragile col seme, rigioco senza guadagno, +15,6% ms sul Mac).
Video della copia: `asmile-loggers/_confronti_v11/<giro>_v11d.mp4` (+ .md). Cosa cambia nei punti (copia f1s1, v11d):
- 165941 #1 stop a terra f1116: la segmentazione della copia ORA vede la linea (da f1116, 149 -> 5055 px; c1 0 px) ma la regola
  dello stop non scatta (S8 come prima): resta **no**; prossimo passo = geometria/distanza della riga, non la segmentazione.
- 165941 #4/#5 (02:29.7-02:31.1): torna l'emergenza E1 'veicolo 3,4-5,4 m' (muretto di notte): PEGGIO con la copia.
- 171444 A tronchi f339: ancora B1 'veicolo 1,6 m' nel +-1 s; D fioriera f680, E persona->auto f770, F STOP non nostri f845:
  niente come prima. Fioriera su prova+val (mai viste): IoU 0,225 -> 0,259 (f1s1), 0,195 (f1): non risolta.
Numeri del giro (prese / falsi / emergenze, base c1 sullo stesso ingresso del video v11): 165941 4/14/1 -> 4/11/2; 171444
5/14/0 -> 4/11/0; banco 5 giri 31/78/8 -> 32/82/7. Su 165941/171444 la copia ha visto i fotogrammi insegnati (non tenuti da parte).

## Proposte annotate, NON attive

- "Nel cassetto" (Daniele 08/12): preferire le frenate a ruote dritte (niente camere laterali/posteriori). Decide Daniele dopo la
  prima prova su strada.

## Altro trovato strada facendo

- `classi_pi.json` ha nomi 'it' DOPPI: persona (0 e 58), ringhiera (24 e 55), buca (30 e 53), bidone (18 e 60); 53/56/58/59/60 sono
  alias senza frase SAM 3. Etichette: NESSUN bug (etichetta_sam3 usa la chiave 'cose:person'/'sfondo:...'; 0 pixel di alias in
  dati_round4). Bug VERO nei video (08/12, sistemato): video_asmile_nuovo.py e video_confronto_v5_regole.py facevano {it: id} e
  coloravano solo l'ULTIMO id -> la persona vera (id 0) e la ringhiera 24 restavano SENZA colore nei video v3/v11/v11c. Ora
  nome -> lista di id. asmile_nuovo/regole usano nomi unici (strisce, linea di stop a terra, cartello stop...): non toccati.
- F11 (nuovo filtro): sotto 1,5 m, basso (< 1,2 m), seguito >= 1 s alla NOSTRA velocita' = pezzo della bici/riflesso (165941
  01:26.6, 02:22.4: "veicolo 1,1-1,6 m al centro" frenate false).
- 'taglia verso il centro' ora con la velocita' laterale robusta (2 sigma) e non col Kalman: 114254 05:47.6 (correzione 16 del 05/12).
- C6 per un'auto col moto non confermato e larga da auto (>= 1 m): solo tenuta d'occhio (114254 05:51.7 correzione 17 del 05/12).
