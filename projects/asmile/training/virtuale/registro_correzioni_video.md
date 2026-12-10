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
- Correzioni totali: **13** (7 + 6) — corrette 6, parziali 4, no 1 (09/12: #1 stop a terra passa a parziale con la v1.1e + copia; A tronchi corretto come 'veicolo'), nessuna azione richiesta (giusto non fare nulla) 1, risposta/studio 1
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

## 09/12 — v1.1e: linea di stop a terra nella regola, tronchi e muretto non piu' "veicolo" (Daniele: "esegui")

Codice (solo Mac, niente Pi): `asmile_nuovo.py` (`linea_stop_terra`, `forma_veicolo`), `regole_asmile.py` (parametri LS_*, VF_*, righe
L1 e VF della TABELLA). `ASMILE_REGOLE=v11c` rifa' la v1.1c esatta (controllato: banco 31/78/8, 165941 4/14/1, 171444 5/14/0 identici).

**Regola STOP A TERRA (L1, in metri e secondi).** La classe 'linea di stop a terra' della segmentazione vale come STOP, senza chiedere
l'incrocio, solo se sul piano strada, nel riferimento del corridoio: e' larga di lato >= 0,8 m e almeno 0,6 x la sua profondita'
(profonda al massimo 3,5 m: la classe prende anche la scritta STOP prima della riga, 114254 05:05); il suo bordo lontano e' entro
35 gradi dalla perpendicolare alla nostra direzione; sta DENTRO il corridoio 1,30 m (allungato di 0,5 m a DESTRA, la nostra corsia:
165941 la vede solo da +0,44 a +1,7 m) per >= 0,3 m; fra muso+0,5 e 15 m, con la distanza STEREO d'accordo col piano (|z_stereo - z_piano|
<= 0,35 z + 0,5); distanza = bordo lontano (la riga). Poi come sempre: non strisce pedonali, ferma nel mondo in 3 degli ultimi 5
fotogrammi (~0,6-1 s a 5 Hz), vista una volta a >= 3,5 m, memoria con l'odometro sotto i 3 m; frenata PROGRESSIVA dalla velocita':
decel necessaria per fermare il muso a 0,05 m dalla linea con 0,6 s di latenza, comincia a 0,68 m/s2, al massimo 1,6 m/s2 (mai angoli
fissi: il servo lo comanda la decel). Il vecchio ingresso della classe senza orientamento e' tolto (era quello che faceva lo STOP falso
sulle strisce sbiadite di 151327 08:40-08:42, immagine `~/Desktop/asmile_stop_tronchi_0912/diagnosi/151327_f7815.jpg`).
Prova del NON scattare (171444 f830-860, STOP dipinti per la via laterale): ne' c1 ne' la copia ne' SAM 3 li chiamano 'linea di stop'
(sono 'segnaletica'); fingendo che TUTTA la segnaletica sia 'linea di stop' la regola li scarta 14 fotogrammi su 14 (forma 11, non
trasversale 2, fuori corridoio 1).

**Regola FORMA DEL VEICOLO (VF).** Un 'veicolo' a meno di 8 m vale come veicolo solo se largo >= 0,8 m o con la cima >= 1,2 m dal piano
strada, o tagliato dal bordo della stereo, o col moto proprio confermato (lungo la via >= 2 s e |vp| - 2 sigma >= 0,5 m/s; o di lato
verso il corridoio come C6). Se no NON sparisce: diventa 'ostacolo (non auto: forma)' con le regole del MURO (E1/O1 se resta davanti
>= 1 s). Perche': SAM 3 e' giusto (tronchi = alberi/pali, muretto = ringhiera/muri); sbaglia la segmentazione di bordo (pezzetti 'auto'
larghi 0,02-0,17 m sui tronchi, muretto nero = 'camion').

**Numeri** (frenate di Daniele prese / falsi allarmi / emergenze; banco = 114254, 171330, 173452, 151327 dal grezzo + 155957 dal video v4;
165941 e 171444 dalla colonna del video v11, base c1 sullo stesso ingresso; g1 = copia della segmentazione con la STESSA rete di c1,
`modello_pi/BORDI_REGISTRO.md` sezione 8):

| segmentazione + regole | banco 5 giri (60) | 165941 (8) | 171444 (6) | stop di Daniele 165941 01:15.6 | ms |
|---|---|---|---|---|---|
| c1 + v1.1c (PRIMA) | 31 / 78 / 8 | 4 / 14 / 1 | 5 / 14 / 0 | NO | 11,08 |
| **c1 + v1.1e** | **31 / 78 / 8** | **4 / 13 / 1** | **5 / 14 / 0** | NO (c1 non vede la linea) | 11,08 |
| g1s0 + v1.1c | 32 / 82 / 6 | 4 / 11 / 1 | 4 / 11 / 0 | NO | 10,97 |
| g1s0 + v1.1e | 31 / 81 / 6 | 5 / 12 / 1 | 4 / 11 / 0 | SI (+0,4 s) | 10,97 |
| g1s1 + v1.1c | 33 / 77 / 5 | 4 / 9 / 0 | 4 / 11 / 0 | NO | 11,06 |
| g1s1 + v1.1e | 32 / 76 / 5 | 5 / 10 / 0 | 4 / 11 / 0 | SI (+0,4 s) | 11,06 |

- v1.1e con c1: uguale o meglio su tutto (165941 un falso in meno); nel banco cambia solo chi prende (114254 05:05.7 ora L1 'STOP a 9,3 m'
  da 05:05.2, prima a 6,2 m; 173452 un falso L1 in meno, sostituito da un V1). Veicoli veri del banco presi: 9/14 prima e dopo.
- Con la copia g1 la v1.1e perde 1 presa nel banco rispetto alla v1.1c sulla stessa copia: 151327 08:42.1 (frenata per veicolo) era
  "presa" solo da uno STOP FALSO sulle strisce sbiadite, che la v1.1e non da' piu'. Le prese per veicolo vero restano le stesse.
- La copia g1 perde l'auto lontana che viene contro a 171444 01:35.5 (V3 a 19 m, con tutti e due i semi) e g1s1 una frenata per persona
  nel banco: per questo la copia NON e' candidata.

**Punti di Daniele** (video `asmile-loggers/_confronti_v11/<giro>_v11e.mp4` = copia g1s1 + regole v1.1e; `.md` accanto con prima/dopo):
| punto | prima (c1, v1.1c) | c1 + v1.1e | g1s1 + v1.1e (video) |
|---|---|---|---|
| 165941 01:14.4 f1116 stop a terra | niente (S8) | niente: c1 non segmenta la linea (0 px) | **STOP L1 da 01:15.0 a 7,6 m, decel 0,77 -> 1,6, fino alla linea (memoria a 1,4 m)**; frenata di Daniele presa +0,4 s |
| 171444 00:56.3 f845 STOP non nostri | niente nel punto (X1 per una persona nel +-1 s) | uguale | **niente** nel +-1 s |
| 171444 00:22.6 f339 tronchi | B1 'fioriera' (+ 'veicolo 1,6 m' nel video) | uguale nel punto | B1 'ostacolo (non auto: forma) 1,6 m': non piu' veicolo |
| 165941 02:29.7 f2246 muretto di notte | B1 'veicolo 4,2 m' + **E1 'muri 3,8 m'** | 'ostacolo (non auto: forma)' ma **E1 resta** | O1 'ringhiera 4,3 m' frena dolce + sterzo dx, **nessuna emergenza** (giro 1 -> 0) |
| 165941 02:31.1 f2266 | B1 'veicolo 1,9 m' | B1 'ostacolo (non auto: forma) 1,9 m' | **X1 'persona 1,9 m sulle strisce'** (falsa: peggio) |
Stato: #1 165941 stop a terra **parziale** (regola fatta e provata; serve la segmentazione che vede la linea: con c1 no, con la copia si');
A tronchi **corretto** come 'veicolo' (resta un ostacolo fermo a lato, giusto); #4 muretto **parziale** (con c1 resta l'emergenza per il muro
davanti prima della curva a destra: il muro nero c'e' davvero a 4 m davanti, d < 4 m = non scansabile; con la copia sparisce); F ok.
Cosa resta: la copia che vede la linea senza perdere l'auto lontana e lo stop del cancello (piu' esempi di auto lontane di sera e
di linee di stop vere nel train); E1 sul muro davanti prima della curva (non toccato: e' geometria, non classe); scaricare i .h264 di
165941/171444 e rifare il rigioco dal grezzo.

## 10/12 — v1.2 corretta (v12c): veicolo coi fari ripreso, X1 ristretta, emergenza confermata

Criterio scritto prima (coordinatore 09/12 notte): sui 5 giri prese >= 33, in piu' <= 76, emergenze <= 8, correzioni 114254 >= 21/22,
ASMILE_REGOLE=v11c identica alla v1.1c. Rigioco `asmile_nuovo.py --tag v1_2` (nice, CPU), stessa catena ricca c1.

| | v1.1 | v1.2 del 09/12 sera | v1.2 corretta |
|---|---|---|---|
| prese (su 60, ufficiali: v > 1 m/s) | 33 | 31 | **32** (criterio >= 33 NON raggiunto) |
| frenate in piu' | 89 | 76 | **75** |
| emergenze | 9 | 8 | **6** |
| correzioni 114254 | 21/22 | 21/22 | 21/22 |

1. **173452 05:01.7 (veicolo) ripresa.** Causa esatta: auto coi fari che arriva di notte nella via stretta. La rete dipinge i fari
   passeggino/moto e l'auto intorno veicolo; il voto della macchia mobile (correzione 3, vulnerabili >= 30% -> tutto persona/bici) la
   chiama "bici 12,5 m" (41% veicolo, larga 1,73 m); da persona/bici P1 la tiene solo d'occhio (frena a 1,6 m/s2). La v1.1 frenava per
   caso su una "persona 8,7 m" falsa (il pezzo dei fari, quella che il test B vieta). Correzione (regole_asmile MISTO_*): macchia
   persona/bici con >= 30% di celle veicolo, larga >= 1,0 m, ad almeno 5 m, al centro -> resta persona/bici e vale ANCHE la frenata del
   veicolo (P2, fermi a 3 m). Presa a 05:01.2 (-0,5 s), nessun'altra frenata cambiata, test B passato (nessuna 'persona' a 9-11 m).
   Con le reti nuove (snM2, snM3) la stessa frenata la prende O1 "veicolo 11 m": la rete che vede l'auto la risolve da sola.
2. **X1: le 9 frenate in piu' guardate sui fotogrammi** (catena disegnata, +-3 s): 8 false, 1 dubbia.
   114254 06:58.3 persona ferma accanto da 11 s, strisce solo in memoria; 114254 07:17.7 'animale' = fioriera, la "striscia" e' una linea
   di stop; 171330 07:21.6 di notte, riflessi presi per strisce, persone che camminano; 171330 09:00.4 persona vera nel corridoio a 12 m
   che esce a sinistra, Daniele non frena (dubbia), strisce 60 px; 171330 09:41.4 'bici' = pezzo di auto parcheggiata, strisce vere a
   lato; 171330 09:46.0 persona che cammina nel nostro verso, "strisce" = pozzanghera (35 px); 151327 06:34.0 persone ferme a lato,
   nessuna striscia (151 px); 151327 06:35.2 persona sul marciapiede che viene contro; 151327 07:12.2 due persone che camminano nel
   nostro verso SULLE strisce (noi le percorriamo per lungo).
   Ristretta (regole_asmile X1_VX, X1_PX): solo persona/bici; strisce viste con >= 200 px (le vere 265-2800, le false 35-180); una
   traccia matura vale solo se attraversa (>= 0,20 m/s di lato tolti 2 sigma, o entra come C6). X1 in piu': 9 -> 3 (restano 171330
   07:21.6, 171330 09:41.4, 151327 07:13.2). Le 2 prese nuove restano, ma: **173452 01:23.4 e' presa per il motivo sbagliato** (la
   'persona 8,4 m' e' un pezzo dell'auto parcheggiata a sinistra, classe fine 'auto'; le persone vere sono a 13-15 m OLTRE le strisce,
   P1 le guarda e non frena a 13 m); **155957 27:26.0** e' a 2,9 km/h: non conta nel numero ufficiale (sotto 1 m/s).
3. **Emergenza solo su oggetto tenuto anche al fotogramma prima** (E1). Togliere la X1 falsa a 151327 08:39.0 scopriva un'emergenza falsa
   a 08:39.2 (curva stretta a sinistra, fianco del furgone parcheggiato a 2,8 m; 0,2 s prima F4 lo dava per stereo finto). Ora l'oggetto
   deve essere tenuto due fotogrammi di fila per l'emergenza; nel primo frena dolce (O1/P2 fino a 1,6 m/s2). Tolte anche 114254 08:09.5
   ('veicolo 1,4 m' largo 0,34 m, nato dal filtro F3) e 173452 05:03.8 ('bici 0,6 m' larga 0,09 m: frammento; c'e' comunque la frenata
   dolce V1). Emergenze 8 -> 6.

Le 3 frenate vere perse rispetto alla v1.1, controllate: 151327 08:42.1 (la v1.1 la prendeva con uno STOP falso, cartello letto come
STOP); 171330 07:57.9 (la v1.1 frenava per una persona a 13,4 m fuori corridoio, regola di Daniele: oltre 10 m solo il corridoio; lo
stop vero, linea a terra, la c1 non lo vede: solo un cartello a 11 m per un fotogramma); 171330 09:20.6 (verificato: P5 "persona a
lato a 0,13 m" parte a 2,018 s prima, 18 ms fuori dalla finestra; poi la persona cammina a 0,3-0,5 m dal corridoio, oltre P5_GAP 0,30 di
Daniele; la v1.1 la prendeva con P6 grazie a una velocita' del pedone sovrastimata, 4 m/s contro 1,6-2,1).

Giri del 07/12 (confronto_v11.py --tag v12, catena dai grezzi): 165941 4/11/0 e 171444 4/13/0, uguali a prima.
Controlli: ASMILE_REGOLE=v11c rifa' la v1.1c (totali e serie identici sui 5 giri), ASMILE_REGOLE=v11e rifa' la v1.2 del 09/12 sera
(identica); banco ombra 5 giri 0 errori, comanda sempre False; test A/B (test_persona_strisce.py) con c1: passa. Con snM2/snM3 il
test A non passa: il test A cerca una 'persona' a 7,5-9,5 m che con c1 e' il pezzo d'auto (vedi sopra): il test va riscritto sulle
persone vere a 13-15 m.

Provata e NON tenuta: "una persona non si scioglie mai in un oggetto veicolo" (macchia mobile con < 30% di celle persona divisa in
persona + veicolo): con c1 3 frenate in piu' nuove a 173452 (P4/P5 su pezzi divisi) e non aiuta il test A (le persone vere a 01:22.8
sono oltre i 15 m della portata degli oggetti, non fuse).

### 10/12 sera — VETO di asmile-regressione (be3a6a8e) e correzione

Il critico: la soglia fissa X1_PX = 200 px rende X1 cieca oltre 8-10 m (sotto 200 px il 66% delle strisce viste a 7-10 m, l'86% a 10-13 m,
il 100% a 13-16 m) ed e' tarata sugli stessi 5 giri. Vero. Ho misurato anche l'AREA sul piano strada (m2, che non cala con la distanza) e
le "bande" (righe con 2 o piu' strisce separate): non separano le vere dalle false (strisce vere vicine viste in parte: 0,14-0,5 m2,
riflessi lontani 2-6 m2). Tolta la soglia in pixel: X1 ora vuole le strisce CONFERMATE, viste in >= 2 fotogrammi negli ultimi 3 s (la
stessa conferma "2 fotogrammi" di F10 e del varco; non dipende dalla distanza e non e' tarata sui giri). Restano solo persona/bici e
"traccia matura solo se attraversa". X1 vede di nuovo lontano (171330 09:00.4: strisce a 10,2 m).
Numeri (5 giri): prese 32 (uguale), in piu' 74 (75 con i pixel), emergenze 6. X1 in piu': 4 (171330 07:21.6, 09:00.4 dubbia, 09:41.4,
151327 07:13.2). Delle 8 false ne sono tolte 5 e non ne torna nessuna tolta prima; la dubbia 09:00.4 torna. 155957 27:26.0 (strisce
viste in un solo fotogramma, 2,9 km/h, causa di Daniele "stretto") non e' piu' presa: non contava nel numero ufficiale (sotto 1 m/s).
173452 01:23.4 resta presa (per il motivo sbagliato, vedi sopra). 07/12: 165941 4/11/0 e 171444 4/13/0, ogni frenata uguale.
ASMILE_REGOLE=v11c identica alla v1.1c; banco ombra 0 errori.
Test A riscritto (test_persona_strisce.py): le persone VERE a 12-16 m nel corridoio, >= 2 misure, fra 01:22.4 e 01:23.9. c1: A si', B si';
snM2 e snM3: A si', B si' (il test vecchio con snM2/snM3 falliva solo perche' cercava il pezzo d'auto).
Casi per Daniele (clip +-6 s con la catena disegnata, training/virtuale/clip_casi_v1_2.py, pagina http://localhost:8765):
101 171330 07:57.9, 102 171330 09:20.6, 103 151327 08:42.1, 104 173452 01:23.4, 105 171330 07:21.4, 106 171330 09:00.4.
Nota su 105: a 07:21.4 nessuna versione (v1.1, v1.1c, v1.1e, v1.2) vede una linea di STOP; la v1.2 frena per X1 dalle 07:21.6 (riflessi
presi per strisce). La domanda chiede a Daniele se li' c'e' una linea di stop.

### 10/12 notte — secondo VETO di asmile-regressione (5a562721)

Il critico conferma i numeri (32/74/6, v11c identica, X1 vede di nuovo oltre 10 m) e da' VETO per: prese 32 < 33 (31 giuste, 104 e'
per il motivo sbagliato); 3 frenate perse senza decisione di Daniele (casi 101-103 senza risposta); conferma in 2 fotogrammi debole
(105 e 106 tornano). Suggerimento provato: "persona sovrapposta alle strisce" (quota di pixel 'strisce' attorno ai piedi della persona,
288x512). NON funziona con la c1: anche le persone vere sulle strisce (165941 02:43.3, il caso #6 da cui nasce X1, giro non usato per
tarare) hanno quota 0-0,13 (le persone coprono le strisce e la c1 non le dipinge vicino ai piedi), come le false (0-0,08). Non tenuto.
Fermo qui: per chiudere il gate servono le risposte di Daniele ai casi 101-106 (pagina 8765) e una visione che veda meglio strisce e
linea di stop (il maestro M3 / lo studente).

### 10/12 mattina — risposte di Daniele ai casi 101-106 (v1.2d)

Regola del giorno (Daniele): TIENI IL BUONO. Base = la v1.2 del 10/12 notte (32/74/6, correzioni 21/22); cambiato SOLO quello che le
6 risposte chiedono. Testo integrale in `training/perception_pipeline/casi_dubbi/decisioni_daniele.jsonl` (righe dei casi 101-106).

**Regole (regole_asmile.py, ASMILE_REGOLE default `v12d`; `v12c` rifa' ieri, serie identiche sui 5 giri; `v11c` identica alla v1.1c).**
X1 (persone sulle strisce) non ha piu' una soglia sua: le strisce danno la precedenza, ma frenare o stare allerta lo decidono distanza
e tempo come per le persone (106: «a 12 m non si frena (in base alla velocita') ... ci sono le regole per frenare / stare allerta in
base alla distanza dei segmenti nel corridoio o appena di lato che sono in movimento verso il corridoio»):
- DI LATO: conta solo chi si muove verso il corridoio (bordo >= 0,20 m/s tolti 2 sigma, seguito >= 0,6 s), nella fascia di C6 per
  distanza (< 5 m il cono, 5-10 m 1,35 m, oltre 10 m nessuna) ed entra prima che arriviamo (+0,5 s). Gli altri: allerta.
- NEL CORRIDOIO, moto di lato misurato (>= 0,6 s): se ne esce (0,30 m oltre il bordo) prima che arriviamo (+0,5 s) -> allerta;
  se no PRECEDENZA come ieri (frena_dolce a 0,68, rallenta se ci arriviamo entro 6 s): il caso #6 (165941 02:43.3) resta preso.
- NEL CORRIDOIO, traccia appena vista (moto non ancora misurato; 105 e 106 erano tracce di 0,4-0,6 s): come P1, frena_dolce solo a
  1,6 m/s2 o TTC 1,5 s; entro 10 m "rallenta dolce" (105: «rallentare dolce se serve»); oltre 10 m allerta (106).
Provata e NON tenuta (prima versione di stamattina): "rallenta solo entro 1,5 x spazio di frenata" e tracce giovani solo allerta:
toglieva il caso #6 del 08/12 (165941 02:43.4-02:44.2, persone che attraversano a 5-6 m viste a pezzi): tornare indietro su un pezzo gia'
migliorato, scartata.

**Conteggio (esclusioni_daniele.py).** Due usi nuovi: `solo_allerta` (102, 171330 09:20.6: «tiene d'occhio, era fuori dal
corridoio») e `sosta_volontaria` (103, 151327 08:42.1: «mi sono fermato a bere un caffe'»). Righe aggiunte in decisioni_daniele.jsonl
(stage lettura_risposte_casi_v1_2, con la nota di Daniele). Valgono per tutte le versioni: v1.1 e v1.2 di ieri RICONTATE sulle serie
salvate (`riconta_serie.py`, nessun rigioco).

**Numeri (5 giri, catena ricca c1, 58 frenate di Daniele).**

| versione | prese | in piu' | emergenze |
|---|---|---|---|
| v1.1 | 31 | 91 | 9 |
| v1.2 del 10/12 notte | 32 | 76 | 6 |
| **v1.2d (oggi)** | **31** | **75** | **6** |

07/12 (confronto_v11.py --tag v12): 165941 4/11/0, 171444 4/13/0, frenate di Daniele identiche; cambia solo dove X1 frenava: 165941
02:47.6 X1 rallenta -> P5 rallenta, 03:03.0 X1 -> allerta P1; 171444 01:37.4 X1 frena -> allerta (persona di lato che non entra), 02:38.0
X1 frena -> P5 rallenta (frenata di Daniele 02:37.5 sempre presa). Correzioni 114254 21/22. Banco ombra 5 giri 0 errori, comanda sempre
False. test_persona_strisce (A persone vere, B fari): A si', B si'.

Prese diverse. Dalla v1.1: +171330 07:13.0 (V2 varco 2,49 m), -171330 07:57.9 (101). Dalla v1.2 di ieri: -173452 01:23.4 (104): ieri
X1 la prendeva per un pezzo d'auto a sinistra letto 'persona 8,4 m sulle strisce' (fotogramma dopo: e' 'veicolo'); oggi quella
macchia e' di lato e non entra -> allerta. Le persone vere sono a 12-14 m, OLTRE le strisce, tracce appena viste (B1 sterzo): con la
regola 106 non si frena a 12 m. Daniele rallenta per l'incrocio con lo stop e le auto in movimento: la c1 non vede ne' l'incrocio ne'
lo stop.
Frenate in piu' X1: 4 -> 3. 171330 07:21.6 (105) ora "rallenta dolce" a 6,7 m, poi V1 varco 0,98 m e X1 solo a 3,5 m; 09:00.4 (106)
X1 non frena: restano P1 (sorpasso a sx, rallenta 0,2 s, persona a 12,2 m) e P5 (persona che cammina a 0,1-0,3 m dal corridoio);
09:41.4 ora allerta (bici di lato che non entra), frena solo a 3,4 m (09:42.2); 151327 07:13.2 "rallenta dolce" invece di frena_dolce.
Una frenata in piu' nuova: 171330 09:24.8 O1 'veicolo 4,8 m al centro' (0,2 s): non e' un cambio di Asmile (serie identica a ieri),
era vicina alla frenata 102 che ora non si conta piu'.

**LAVORO DI VISIONE per il maestro (non regole):**
1. 101 (171330 07:57.9): linea di stop + scritta STOP a terra, perpendicolare: la c1 non la vede (solo un cartello a 11 m per un
   fotogramma). Servono fotogrammi del maestro con 'linea di stop a terra' / scritta STOP, anche di notte.
2. 105 (171330 07:21.4): riflessi a terra di notte letti come 'strisce': «e' molto importante non confondere situazioni». Servono
   esempi negativi (asfalto bagnato/riflessi di lampioni e fari) etichettati strada, non strisce.
3. 104 (173452 01:23.4): incrocio con stop e auto in movimento: la c1 non vede l'incrocio ne' lo stop; un pezzo d'auto parcheggiata e'
   letto 'persona'.

### 10/12 mattina (2) — STOP a terra: la scritta STOP + la riga (v1.2e)

Daniele: «deve riconoscere lo stop a terra! c'e' scritto e linea perpendicolare» (caso 101). bordo-snello: con s4m_s0 la linea si vede
0,7 s prima di Daniele ma L1 parte 1,5 s DOPO. Perche' (fotogramma per fotogramma, 171330 07:57.9 e 151327 07:21.4):
1. la classe 'linea di stop a terra' dipinge la SCRITTA "STOP" a LETTERE separate (ognuna 0,2-0,8 m di lato, 0,3-1,6 m lungo la via):
   linea_stop_terra guardava ogni macchia da sola e le scartava tutte per la forma ("forma", 0,6-0,8 x 1,1-1,6 m);
2. la riga di arresto vera la rete la dipinge 'freccia a terra'/segnaletica: oltre ~8 m e' sottile (< 200 px a 144x256) e
   riga_trasversale la scarta; la prende solo a 7 m (+1,1 s), poi la conferma 3 su 5 aggiunge 0,4 s -> L1 a +1,5 s, 5,6 m;
3. la riga oltre la scritta sta 4-5 m piu' in la' e spesso a SINISTRA del corridoio (il corridoio oltre la linea gira).
NON era la conferma 3/5 da sola, ne' D_LINEA_LONTANO, ne' la decel 0,68: la linea non entrava proprio nelle candidate.
Correzione (asmile_nuovo.scritta_stop, regole_asmile SC_*; ASMILE_REGOLE default v12e, v12d = senza, serie identiche): le lettere alla
stessa distanza prese INSIEME (larghe >= 1 m, profonde <= 2,5 m, dentro il corridoio, stereo d'accordo col piano) E la riga di
arresto oltre la scritta (da +0,5 a +6 m dal bordo lontano, da 2,5 m a sinistra a 0,5 m a destra della scritta nel riferimento della
camera, >= 0,8 m di larghezza). Distanza = la riga. La scritta senza riga NON vale (provata: un falso stop in 155957 28:53.7, pezzi
rossi sotto un furgone nel vicolo). Poi le conferme di sempre (3 su 5 ferma nel mondo, vista a >= 3,5 m, niente strisce pedonali).

Stop dei 7 giri (misura_stop_l1.py; 21 frenate 'stop' di Daniele, 8 con una linea; + = L1 prima di Daniele):

| stop | c1 v12d | c1 v12e | s4m_s0 v12d | s4m_s0 v12e |
|---|---|---|---|---|
| 114254 05:05.7 | +0,5 s | +0,5 s | +0,5 s | +0,5 s |
| 171330 07:57.9 (101) | -1,5 s | -1,5 s | -1,5 s | **+0,1 s** (decel 0,84 a 10,4 m, come Daniele) |
| 173452 01:28.6 | +0,2 s | +0,2 s | +0,2 s | +0,2 s |
| 151327 07:21.4 | nessuna | nessuna | nessuna | **+1,0 s** (decel 0,73 a 7,0 m) |
| L1 falsi (lontani dagli stop) | 2 | 2 | 2 | 2 (gli stessi) |

Rigioco completo (58 frenate): c1 v12e 31/75/6 = v12d (tieni il buono); cambia solo che a 114254 05:05.7 e 173452 01:28.6 Asmile
frena fino alla linea (prima mollava a 0,7 m). s4m_s0: v12d 28/84/7 -> v12e 29/84/7 (presa la 101). 07/12: c1 4/11/0 e 4/13/0,
s4m 4/11/1 e 4/12/0, uguali. Correzioni 114254 21/22, test_persona_strisce A si' B si', banco ombra 0 errori.
Con c1 la scritta a 101 si vede poco (1 516 px, 0,1 s prima) e a 151327 solo 2 fotogrammi: serve la visione nuova (s4m) per
vederla in tempo. Resta per il maestro: la riga di arresto dipinta 'freccia a terra' (andrebbe 'linea di stop a terra').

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
