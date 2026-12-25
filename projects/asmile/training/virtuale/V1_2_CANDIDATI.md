# Asmile v1.2: i miglioramenti tenuti

Daniele, 09/12: «sulle cose che miglioriamo devi tenere le cose che migliorano per il prossimo asmile v1.2».

In questa lista entrano solo le cose che **migliorano Asmile misurato**, cioè quelle che hanno passato il controllo del loro critico. Le prove scartate restano nei registri degli agenti e qui non entrano.

La v1.2 si congela come la v1.1 (`congela_v1_1.py` → `asmile_v1_2.json`, con la lista dei file e i loro sha256). Prima si rigioca e si confronta con la v1.1 sugli stessi giri. Poi va a bordo **solo con la firma di Daniele**.

**Chi aggiorna:** ogni agente, quando una sua miglioria passa il critico, aggiunge qui la sua riga, nella stessa giornata. Se una miglioria finisce scartata, la riga si toglie e si scrive il perché.

## Stati

| stato | cosa vuol dire |
|---|---|
| PRONTO | misurato, passato il critico, aspetta solo il deploy con Daniele |
| MANCA PASSO | migliora, ma manca un controllo, scritto nella riga |
| IN PROVA | promette, ma non ha ancora passato il criterio fissato prima |

## Lista (stato vero, 10/12 mattina — v1.2d dopo le risposte di Daniele)

Congelata in `asmile_v1_2.json` (`congela_v1_2.py`, rifatta il 10/12 mattina sulla v1.2d, commit 9372843c): 55 file con sha256 (pesi solo sha256, mai su git) e i numeri rifatti.
Pacchetto per il Pi pronto sul Mac, **non firmato** e **non installato**: `~/asmile_rilasci/asmile-v1.2` (181 file, 14,3 MB, prova da cartella vuota PASSA; rispetto a ieri cambiano solo `regole_asmile.py` e `asmile_v1_2.json`). Copie precedenti: `~/asmile_rilasci/asmile-v1.2_v12c` (ieri), `asmile-v1.2_v12d` (prima dello stop a terra). Rifatto con la v1.2e (commit 0b8363f2): cambiano `regole_asmile.py`, `asmile_nuovo.py`, `asmile_v1_2.json`.

| # | cosa | perché migliora (numeri) | stato | manca | commit / file |
|---|---|---|---|---|---|
| 1 | **Visione di bordo nhwc_rs** con INTERRUTTORE | stessa rete c1: 0 pixel diversi su 6 giri, serie di azioni identiche nel rigioco (114254, 173452). Dal pacchetto sul Mac: seg 35,5 -> 22,6 ms | MANCA PASSO (nel pacchetto ma SPENTA) | misura sul Pi con `banco_pi.sh` e PASSA di asmile-bordo-misura. Default = c1; si accende solo con un file di scelta sul Pi (da fermo), il registro scrive `seg_modello` con lo sha256 caricato | `deploy/rilascio_v1/crea_sorgente_v1_2.py` |
| 2 | **onnxruntime fisso a 1.31.1** | stessa versione di tutte le misure | MANCA PASSO | il controllo del deploy stampa la versione del venv di #001; se diversa decide Daniele (il venv non si cambia da solo) | 58891b06; `pi/autonomous/requisiti_venv_seg.txt` |
| 3 | **Regole v1.1c + v1.1e + v1.2c + v1.2d + v1.2e (10/12 mattina)** | Su 58 frenate (casi 102 "solo allerta" e 103 "sosta per un caffe'" fuori, per tutte le versioni, `riconta_serie.py`): v1.1 31 prese / 91 in piu' / 9 emergenze -> v1.2 del 10/12 notte 32/76/6 -> **v1.2d 31/75/6**. 07/12: 165941 4/11/0, 171444 4/13/0 (uguali). Correzioni 114254: 21/22. ASMILE_REGOLE=v12c rifa' la v1.2 di ieri, v12d quella prima dello stop, v11c la v1.1c (serie identiche). v1.2e (STOP a terra: scritta STOP + riga): con c1 numeri uguali; con la visione s4m_s0 il caso 101 parte 0,1 s PRIMA di Daniele (era 1,5 s dopo) e 151327 07:21.4 1,0 s prima (era nessuna), nessuno stop falso in piu' | PRONTO (da firmare) — prese 31 = v1.1; la sola presa in meno di ieri e' 173452 01:23.4 (caso 104), che ieri era presa per il motivo SBAGLIATO | v1.2d: X1 a tempo/distanza dopo le risposte di Daniele (105, 106): di lato conta solo chi entra prima di noi, chi esce dal corridoio prima che arriviamo = allerta, traccia appena vista = frena solo a 1,6 m/s2 / TTC 1,5 s, "rallenta dolce" entro 10 m, oltre allerta; chi attraversa davvero = precedenza come prima (#6). VISIONE per il maestro: stop a terra (101), riflessi di notte presi per strisce (105), incrocio con stop (104). Dettagli in `registro_correzioni_video.md` (10/12 mattina) | e8d1845b, 3e5a0567, 5c15e9b3, commit 10/12 mattina; `asmile_v1_2.json` |
| 4 | **Sterzo con l'encoder sulla 1:5** (codice) | codice e test nel pacchetto | **NON PRONTO PER LA STRADA** | epoca "08/12 encoder su 1:5" senza dal/al e corsa che passa il salto 16383->0; angolo letto a bordo sbagliato (sotto) | 248efc3e, 46ee0a3a, 38ac2d0e |
| 5 | **Catena di bordo completa (fix `maestro_video`)** | dal pacchetto, cartella vuota, `python -I`: AsmileV1Ombra scrive `asmile_v1_avvio` (anche con l'epoca di bordo); rigioco corto dal pacchetto (173452) uguale al Mac; `--prova` di Asmile dal pacchetto 0 errori | PRONTO (da firmare) | — | `file_extra_v1_2.txt`, `crea_sorgente_v1_2.py` |
| 6 | **Visione c1 rifinita coi fotogrammi del maestro M3** (stessa rete ddrnet23slim 512x288, stessi ms; int8 + uscita nhwc_rs) | rifatta SENZA fuga di dati (10/12 notte), 2 semi: persona 0,247 → 0,275 / 0,264, veicolo 0,880 → 0,90, persona test vero di sera 0,51 → 0,55 (robusti); media +0,023 / +0,010, linea di stop +0,072 / −0,007, falsi allarmi nel corridoio 0,181 → 0,175 / 0,154 (NON robusti; lo 0,107 di prima era la fuga). Rigioco 7 giri: 41 / 38 prese contro 40, perse 3 / 4 (sempre 173452 01:23.4, 01:55.9, 05:01.7), emergenze 6 → 8 / 7. Test A e B sì | IN PROVA | non va nella v1.2 di domani: guadagno solido solo su persona e veicolo, la guida nel rigioco non migliora. Prossimo: più fotogrammi del maestro (02/12 da TeraBox, logger) | REGISTRO P17-P19 in `agents/ricerche/bordo_snello/` |
| 7 | ~~D084: seg+depth in serie sullo stesso fotogramma + coda144~~ | TOLTA 24/12 notte: la serie allunga fotogramma->decisione (VETO asmile-bordo-misura); coda144: nessun guadagno in ms sulla decisione (p99 200-237 contro 208-243, 3 corse; solo -7..-9% sulla seg) e perde frammenti di bordo (2-11 px ai bordi o ai piedi di Persone grandi, che la coda144 vede ancora; corretto con asmile-bordo-misura 24/12). REGISTRO bordo_snello 24/12 | SCARTATA | — | `agents/ricerche/bordo_snello/d084_tempi/` |
| 8 | **D084.3 depth piccola S3n + catena a due stadi** (comparti 1-2; rete stereo distillata 143 M MAC contro 490, stesso ingresso/uscita; depth a nice 0, guida su un thread suo al core 3) | Pi #001 a pieno carico (banco_v1222, 3-4 corse): depth p50/p99 93-111/158-212 -> 30-40/61-83; fotogramma->decisione 167-192/238-295 -> 73-86/112-142; attesa del fotogramma 24-35/70-80 -> 0-5/14-34; hub/sterzo/limiter (sonde + hub vero) uguali. Metro 1,7% -> 1,5%. Esame ruota appaiato, 6 giri tenuti fuori, solo arresti: meglio in tutte le fasce 0-10 m giorno e notte su mediana e % oltre 1 m (giorno 6-10 1,11 -> 0,71 m); troppo lontano >2 m uguale entro 1-3 fotogrammi; frenate a vuoto 14,8 -> 13,0/min | MANCA PASSO (FUORI dalla v1.2.22, D088: entra in una versione dopo) | PASSA di asmile-bordo-misura (tempi) e asmile-occhio (distanze); comparti 3-7: ingresso/sterzo di N+1 prima della guida di N; giro vero + esame ruota del giro | `pi/autonomous/proposte/depth_piccola_d084/`, `pi/autonomous/proposte/ciclo_d084/`, `~/.asmile_seg_models/pi/asmile_piccolino_stereo_d084_S3n.onnx` |
| 9 | **v1.2.22: regole veloci D084.2 + vecchio avoid tolto D087** (comparti 3-7, sopra la v1.2.21 con D082/D085) | decisioni di freno e sterzo IDENTICHE alla v1.2.21 su 4 giri veri di #001 (24/12 17:26, 23/12 19:06, 21/12 11:34 e 16:55; tolleranza 0, 0 differenze; nel 24/12 17:26 346 frenate + 34 emergenze confrontate); test_regole_d082 13/13. Guida.passo sul Mac (min di 3 rigiochi): p50 11,0 -> 2,3 ms, p99 19,5 -> 5,3 (24/12 17:26), sugli altri giri p50 9,5-10,9 -> 2,2-2,4; regole sole 7,5/12,3 -> 2,3/5,2 = circa 4 volte piu' veloci. PASSA di asmile-regressione 25/12 (solo Mac) | MANCA PASSO (installata su #001 il 25/12 09:35, attiva al prossimo ON; da firmare D088) | i ms veri sul Pi (campi ms e ms_cpu del registro asmile_v1) al primo ON: stima ~85 ms p99, tetto D084 40 ms NON sicuro | `agents/prove/asmile-regressione_d084/` (verdetto in locale), DECISION_LOG D087/D088 |
| 6b | **Visione s4m: c1 → s3b → KD MORBIDA dal maestro M3** (23 691 fotogrammi, stop a terra x60; stessa rete, int8 + nhwc_rs, grafo ONNX IDENTICO a c1 = stessi ms per costruzione) | s4m_s0: linea di stop test fisso 0,316 → 0,406 (int8 0,433 → 0,529), persona 0,247 → 0,300, veicolo 0,88 → 0,91, stop visti per evento nei giri del rigioco 4/8 → 6/8, riflessi notturni presi per strisce (caso 105) 293 → 14 px; MA strisce vere 0,083 → 0,013, marciapiede −0,03, rigioco metro nuovo 31/77/6 → **28/84/7** | IN PROVA (non candidata: guida peggio) | correzione s4n (KD solo dove maestro e SAM 3 concordano) in corso; poi stesso cancello; la regola L1 scatta tardi anche con la linea vista (101: 1,5 s dopo Daniele) → regola da rivedere a parte | REGISTRO bordo_snello P21; ONNX `~/.asmile_seg_models/pi/bordo_snello/chirurgia/asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx` |

**Perché la v1.1 a bordo non partiva (trovato 09/12).** Il pacchetto v1.1 conteneva `maestro_video.py`, ma i servizi di #001 partono ancora dalla
cartella git del Pi e lì l'aggancio in ombra è stato copiato a mano prendendo solo `training/virtuale/*` e `training/traiettoria/*`:
`training/perception_pipeline/maestro_video.py` non c'era. La prova di allora importava solo la classe (gli import veri sono dentro
`__init__`), quindi diceva OK. Rifatto sul Mac: togliendo quella cartella dal pacchetto esce lo stesso errore del registro di bordo
(`No module named 'maestro_video'`). Dalla v1.2: si copiano tutti i file della catena presi dal manifest e la prova COSTRUISCE Asmile.
Trovato strada facendo: a bordo la segmentazione era ancora **round2** (manifesto della cartella git), non round4 c1 su cui la v1.x è
tarata. Il deploy della v1.2 porta c1.

### 10/12 mattina — v1.2d: le risposte di Daniele ai casi 101-106

| caso | giro / secondo | Daniele | cosa cambia |
|---|---|---|---|
| 101 | 171330 07:57.9 | frenare GIUSTO: «deve riconoscere lo stop a terra! c'e' scritto e linea perpendicolare» | VISIONE (maestro): la c1 non vede linea e scritta STOP. Resta persa, motivo scritto |
| 102 | 171330 09:20.6 | «tiene d'occhio, era fuori dal corridoio» | fuori dal conteggio (uso `solo_allerta`): niente frenata, solo allerta |
| 103 | 151327 08:42.1 | «mi sono fermato a bere un caffe', mia volonta'» | fuori dal conteggio (uso `sosta_volontaria`); frenera' a destinazione col percorso A->B |
| 104 | 173452 01:23.4 | rallentare GIUSTO: persone e auto in movimento vicino a un incrocio, poi uno stop | ieri presa per il motivo sbagliato (pezzo d'auto 'persona 8,4 m'); oggi persa: le persone vere sono a 12-14 m oltre le strisce, appena viste (regola 106); incrocio e stop = VISIONE |
| 105 | 171330 07:21.4 | «NO ... stare allerta, persone e passaggio stretto: rallentare dolce se serve e aiutare con lo sterzo» | X1 prima "rallenta dolce" (non piu' frena a 6,7 m), poi V1 varco 0,98 m; riflessi presi per strisce = VISIONE |
| 106 | 171330 09:00.4 | «a 12 m non si frena (in base alla velocita')» | X1 non frena piu' (traccia appena vista a 12 m: allerta); restano P1 sorpasso a sx (rallenta 0,2 s) e P5 (persona a 0,1-0,3 m dal corridoio) |

Numeri (stesso metro, 58 frenate): v1.1 31/91/9, v1.2 ieri 32/76/6, v1.2d **31/75/6**. Prese diverse dalla v1.1: +171330 07:13.0
(V2 varco), -171330 07:57.9 (101, visione). Dalla v1.2 di ieri: -173452 01:23.4 (104, presa sbagliata). Frenate in piu' X1 4 -> 3.
Pacchetto rifatto: `~/asmile_rilasci/asmile-v1.2` (la copia di ieri in `~/asmile_rilasci/asmile-v1.2_v12c`).

### 10/12 — v1.2 corretta (v12c)

- **173452 05:01.7 (veicolo) ripresa**: la macchia dell'auto coi fari (41% celle veicolo, larga 1,73 m) era votata "bici 12,5 m" e P1
  la teneva solo d'occhio. Ora una macchia persona/bici con >= 30% di celle veicolo, larga >= 1 m, ad almeno 5 m, al centro, frena
  ANCHE come un veicolo (P2). Presa 0,5 s prima di Daniele; test B (fari non persona) passato.
- **X1 ristretta**: 9 frenate in più guardate sui fotogrammi, 8 false e 1 dubbia; ora 4 (171330 07:21.6, 09:00.4 dubbia, 09:41.4,
  151327 07:13.2). 10/12 sera, VETO di asmile-regressione: tolta la soglia di 200 px (rendeva X1 cieca oltre 8-10 m); ora le strisce
  devono essere viste in >= 2 fotogrammi negli ultimi 3 s. Test A riscritto sulle persone vere a 13-15 m: passa con c1, snM2, snM3.
- **Da decidere con Daniele** (clip ±6 s, http://localhost:8765/casi/<giro>/v12_casi.html): 101 171330 07:57.9, 102 171330 09:20.6,
  103 151327 08:42.1, 104 173452 01:23.4, 105 171330 07:21.4, 106 171330 09:00.4.
- **Emergenza** solo su oggetto tenuto anche al fotogramma prima: 8 -> 6 (tolte 3 false su frammenti/stereo finto; frena comunque dolce).
- Ancora da guardare con Daniele: **173452 01:23.4** è presa da X1 per il motivo sbagliato (pezzo d'auto a sinistra letto 'persona'; le
  persone vere sono a 13-15 m oltre le strisce e Asmile non frena per loro); **171330 09:20.6** persa per 18 ms (P5 a 2,018 s prima;
  poi il pedone cammina a 0,3-0,5 m dal corridoio, oltre la soglia 0,30 di Daniele); **171330 07:57.9** lo stop a terra che la c1 non vede.

### Frenate di Daniele cambiate (5 giri, v1.1 -> v1.2 del 09/12 sera)

| giro | secondo | Daniele | | perché |
|---|---|---|---|---|
| 171330 | 07:13.0 | stretto | presa in più | V2 varco 2,49 m a 5,6 m |
| 173452 | 01:23.4 | persona/bici | presa in più | X1 persona 8,4 m sulle strisce: precedenza |
| 155957 | 27:26.0 | stretto | presa in più | X1 persona 1,3 m sulle strisce |
| 171330 | 07:57.9 | stop | persa | la v1.1 frenava per una persona a 13,4 m fuori corridoio (regola di Daniele: oltre 10 m solo il corridoio). Motivo giusto, ma lo stop vero non è visto |
| 151327 | 08:42.1 | veicolo | persa | la v1.1 la prendeva con uno STOP FALSO (cartello letto come STOP). Giusto |
| 171330 | 09:20.6 | persona/bici | persa sul filo | la v1.2 rallenta (P5) esattamente 2,0 s prima, al limite della finestra |
| 173452 | 05:01.7 | veicolo | **persa davvero** | la v1.1 frenava per caso ("persona 8,7 m"); con la distanza per gruppo la macchia è "bici 12,5 m tenuta d'occhio" e il veicolo a 11 m non fa scattare niente. **Da guardare con Daniele** |

Frenate in più per regola (5 giri): C6 9 -> 2, O1 21 -> 15, P5 10 -> 4, P4 3 -> 0, B4 12 -> 10, E1 1 -> 0; nuove **X1 0 -> 9**, V1 6 -> 7, V2 3 -> 4.
Giri 07/12: 165941 02:26.6 ora presa da P1 (prima da uno STOP L1 a 4 m), 02:59.8 da C7 invece di P5. Giri mai visti (02/12 e 07/12 145707):
video non sul Mac, non rigiocati.

### Sterzo: cosa legge oggi l'angolo a bordo (il punto da chiudere prima della strada)

- **Asmile v1.2 in ombra** prende la calib dell'ULTIMA epoca di `config/epoche_sterzo_001.json` (anche se `dal` è vuoto): centro 14489, sale
  verso DX, encoder:manubrio 2,25. Giusto fra il finecorsa SX e circa 18 gradi a destra; **oltre il salto 16383->0 (più di ~18 gradi a
  destra) legge -115/-137 gradi** (finecorsa DX 2654 -> -115,6).
- **Il corridoio della guida** (quello che usa la policy) legge `/data/steering_limits_asmile-001.json` sul Pi. Se è ancora quello del 07/12
  (encoder sul piantone, centro 2440, come la copia nel repo): manubrio dritto (14489) -> **+95 gradi**, tutto sbagliato. Va riletto sul
  Pi (sola lettura: lo fa `deploy_v1_2_001.sh controlla`).
- Gli script del motore rifiutano già (calib_bordo: manca `dal`): nessun rischio di muovere il motore con questi numeri.
- Per chiudere: Daniele sposta la cinghia (salto fuori dalla corsa) **oppure** si srotola l'angolo attorno al centro nel codice; poi si
  segnano dal, centro, finecorsa e verso con Daniele alla bici, si riscrive `/data/steering_limits` (calibrate_steering_limits.py) e si
  rifà il pacchetto (l'epoca entra nello sha256). Fino ad allora l'angolo sterzo di bordo NON è affidabile, nemmeno in ombra.

## PRONTO PER LA FIRMA DI DOMATTINA: sì, per la parte "vista e regole" in ombra; NO per la strada con lo sterzo

- **Sì, si può firmare** `~/asmile_rilasci/asmile-v1.2` così com'è: catena completa che parte, regole v1.2, c1 in uso, nhwc_rs spenta,
  comanda=False, numeri rifatti. Va in ombra come la v1.1.
- **Prima di andare in strada mancano**:
  1. lo sterzo (sopra): con l'encoder spostato l'angolo letto a bordo è sbagliato; se la cinghia si sposta, l'epoca cambia e il pacchetto va rifatto (5 minuti: `crea_sorgente_v1_2.py`, `prepara_versione.py`, nuova firma);
  2. la prova al muro / un giro rigiocato dopo il deploy (regola "rigioca prima del vai");
  3. guardare con Daniele 173452 01:23.4 (presa per il motivo sbagliato), 171330 09:20.6 (persa per 18 ms) e le 4 X1 in più rimaste (casi 101-106 sulla pagina 8765);
  4. per accendere nhwc_rs: `banco_pi.sh` sul Pi e PASSA di asmile-bordo-misura (non blocca la v1.2: resta spenta).

## Non va a bordo, ma rende migliore la prossima v1.2

Sono dati e strumenti del Mac: migliorano gli allenamenti da cui nascerà la prossima visione.

- **Coppie stereo per orario di scatto** in tutti gli strumenti offline: 21 giri su 71 erano sfasati di un fotogramma; 114 coppie su 215 del test vero sono state rifatte. Commit c9866f62, file `training/coppie_stereo.py`.
- **Etichette SAM 3 dei bordi senza buchi**, con i colori di persona e ringhiera corretti nei video. Commit 53d9a3bb.
- **Etichette allineate alle correzioni di Daniele** per il maestro (pavimento percorribile = strada, guaina tolta). Commit 1504ef45, file `agents/ricerche/bordo_snello/etichette_allineate.py`.

## In prova (entra solo se passa)

| cosa | dove è | criterio |
|---|---|---|
| **Maestro grande** DINOv2 → etichette per la rete (il maestro resta sul Mac) | M3: test fisso 0,539 contro 0,462 di c1 (+0,077), test vero 0,516 contro 0,372, persona 0,32/0,79 contro 0,23/0,59, linea di stop 0,50 contro 0,40; test A (riscritto da asmile-regressione: persone vere a 13-15 m) sì, test B sì. Criterio passato: è servito per lo studente (riga sopra), non va a bordo | — |
| **Rete piccola** allenata dal maestro | aspetta il maestro | vede come c1 o meglio, **meno ms sul Pi**, stesse frenate nel rigioco |
| **Visione fusa A2** (c1 + distanza come ingresso) | SCARTATA (10/12 notte): test vero media 0,376 con distanza contro 0,373 senza (controllo) e 0,370 di c1; quello che sale viene dalle etichette del maestro, non dalla distanza | — |

Scartate (registro in `agents/ricerche/bordo_snello/REGISTRO.md`): famiglia q2/q2pv/q2px (persona piccola persa, fari scambiati per persone), fusa A1 (persona 0,38 contro 0,48), rete piccola da sola (persona sotto il minimo).

## v1.2.1 (10/12, Daniele: «se sem3 vedeva meglio - asmile vede meglio. l'apprendimento dev'essere lineare»)
Pacchetto `~/asmile_rilasci/asmile-v1.2.1` = v1.2 + visione **s4m_s0** (dal maestro M3, stesso grafo e ms di c1 nhwc_rs, 5,6 ms Mac come c1 nhwc_rs) come candidato `s4m` (`echo s4m | sudo tee /data/asmile_seg_candidato`, da fermo; senza file = c1). Linea di stop 0,43 -> 0,53, stop visti 6/8 contro 4/8, riflessi notte 293 -> 14 px, persona 0,20 -> 0,27. Da provare su strada da Daniele: il suo giudizio di guida vera sostituisce secondo seme e critico. NON firmato, NON installato. Deploy: `deploy_v1_2_1_001.sh controlla|vai` (copia in ~/asmile_sicurezza_privata).

**10/12 Daniele: «questa diventa la v1.2 da deployare»** → il pacchetto `~/asmile_rilasci/asmile-v1.2` ORA è v1.2 = regole v1.2e + visione s4m DI DEFAULT (ritorno a c1: `echo c1 | sudo tee /data/asmile_seg_candidato`). La v1.2 solo c1 è in `asmile-v1.2_c1_v12e`. Prova da cartella vuota PASSA. Git push 99a24d1e, HF rinaldiden/asmile aggiornato (scheda v1.2, modello s4m).

## v1.2.7 — distanza dalle due camere veloce (asmile-bordo-snello, 15/12)

| cosa | perché migliora (numeri) | stato | manca | file |
|---|---|---|---|---|
| **Depth stereo veloce**: stessa rete fine4_v3d e stessi pesi ri-esportata (correlazioni come MatMul, niente GridSample) + onnxruntime senza ConvAddActivationFusion (`asmile/depth.py` 0.2.0) | Mac 2 thread 8,0 -> 4,3 ms (stima Pi in strada 104 -> ~52-56 ms, foto -> primo comando ~205 -> ~155). Rigioco 07/12 (5 656 decisioni): 0 decisioni e 0 richieste al limiter diverse; esame del metro 1,665% = 1,665% | MANCA PASSO | banco sul Pi (`prove/distanza_veloce/prova_pi_distanza.sh`) + PASSA di asmile-bordo-misura; al deploy copiare `asmile_piccolino_stereo_fine4_v3d_veloce.onnx` in /data/asmile/modelli | `training/virtuale/v1_2_7_distanza_veloce.md`; albero privato proposte/asmile_v1_2_7 |

## Per la prossima versione (segnalato da Daniele 11/12)
- **Visione: muro letto come "persona" da s4m** (giro 10/12 17:37:28, fermo davanti al muro: quasi tutto il muro colorato persona, registro "persona 1,0 m"). Correggere nella visione (caso al maestro / etichette) prima della prossima versione.

## DA FARE (Daniele 11/12): ricontrollare encoder sterzo, posizione e zeri
Nel giro comandato lo zero è saltato due volte (14:45:56 +7,8 -> -14 gradi; 14:50:41 -10,2 -> +4,2): cinghia 20:45 o puleggia/encoder che scivolano. Prima di nuove prove di sterzo attivo: fissaggio AMT22 e puleggia, tensione cinghia, poi centro/SX/DX con Daniele. Dopo, aggiornare OVUNQUE: config/epoche_sterzo_001.json (Mac, git del Pi, /media/root-ro), /data/steering_limits_asmile-001.json, nuovo pacchetto firmato, finestra encoder_sterzo_live.

## Candidate automatiche della testa stop (riallena_testa.py, D021)

| data | verdetto e numeri | stato | manca | file |
|---|---|---|---|---|
| 20261214_1619 | TOLTA il 22/12 (D071): era misurata per TRATTO sul banco 11/12 (3 contro 2 di in uso, soglia scelta sul banco); col criterio D071 (split per GIRO, soglia scelta fuori dal banco, >= 5/10) la stessa ricetta prende 3/10 e sui giorni tenuti fuori fa piu' falsi di in uso (54-291 contro 41). Numeri: training/segmentation/piano_visione_20261222/SCALETTA.md, Esiti | TOLTA | - | training/segmentation/piano_visione_20261222/misura_stop.py |

## Testa cordoli (D056, asmile-bordo-snello, 21/12)

| cosa | numeri | stato | manca | file |
|---|---|---|---|---|
| ~~Testa cordoli su Asmile congelato~~ (1o giro IN PROVA, tolta 21/12 sera) | Con l'etichetta della fascia intera e la soglia scelta sul controllo il vantaggio del 1o giro non regge: parchetto pezzi 0,50 -> 0,53-0,55 ma cordoli inventati 15 -> 16-19; 16/12+19/12 29 -> 36-40. Tetto della testa congelata: IoU maestro 0,60 (maestro 0,89, in uso 0,54) | SCARTATA (perche': la testa non basta, misurato col tetto) | riallenare lo studente intero sulla fascia (set pronto) | `training/segmentation/testa_cordoli/RAPPORTO.md` |
