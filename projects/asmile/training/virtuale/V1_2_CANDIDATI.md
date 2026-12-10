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

## Lista (stato vero, 09/12 sera — agente rilascio)

Congelata in `asmile_v1_2.json` (`congela_v1_2.py`, rifatta il 10/12 sulla v1.2 corretta): 55 file con sha256 (pesi solo sha256, mai su git) e i numeri rifatti.
Pacchetto per il Pi pronto sul Mac, **non firmato** e **non installato**: `~/asmile_rilasci/asmile-v1.2` (181 file, 14,3 MB, controllo ok).

| # | cosa | perché migliora (numeri) | stato | manca | commit / file |
|---|---|---|---|---|---|
| 1 | **Visione di bordo nhwc_rs** con INTERRUTTORE | stessa rete c1: 0 pixel diversi su 6 giri, serie di azioni identiche nel rigioco (114254, 173452). Dal pacchetto sul Mac: seg 35,5 -> 22,6 ms | MANCA PASSO (nel pacchetto ma SPENTA) | misura sul Pi con `banco_pi.sh` e PASSA di asmile-bordo-misura. Default = c1; si accende solo con un file di scelta sul Pi (da fermo), il registro scrive `seg_modello` con lo sha256 caricato | `deploy/rilascio_v1/crea_sorgente_v1_2.py` |
| 2 | **onnxruntime fisso a 1.31.1** | stessa versione di tutte le misure | MANCA PASSO | il controllo del deploy stampa la versione del venv di #001; se diversa decide Daniele (il venv non si cambia da solo) | 58891b06; `pi/autonomous/requisiti_venv_seg.txt` |
| 3 | **Regole v1.1c + v1.1e + v1.2c (10/12)** | 5 giri: v1.1 33/60 prese, 89 in più, 9 emergenze -> v1.2 del 09/12 31/76/8 -> **v1.2 corretta 32/60, 74 in più, 6 emergenze**. 07/12: 165941 4/11/0, 171444 4/13/0 (uguali). Correzioni 114254: 21/22. ASMILE_REGOLE=v11c rifà la v1.1c, v11e la v1.2 del 09/12 (serie identiche) | PRONTO (da firmare) — **criterio prese >= 33 NON raggiunto (32)**: le 3 perse sono spiegate sotto | v1.2c: veicolo coi fari (macchia mista), X1 ristretta (9 -> 4 in più, strisce confermate in 2 fotogrammi, senza soglia in pixel dopo il VETO del critico), emergenza su oggetto tenuto 2 fotogrammi; dettagli in `registro_correzioni_video.md` (10/12) | e8d1845b, 3e5a0567, commit 10/12; `asmile_v1_2.json` |
| 4 | **Sterzo con l'encoder sulla 1:5** (codice) | codice e test nel pacchetto | **NON PRONTO PER LA STRADA** | epoca "08/12 encoder su 1:5" senza dal/al e corsa che passa il salto 16383->0; angolo letto a bordo sbagliato (sotto) | 248efc3e, 46ee0a3a, 38ac2d0e |
| 5 | **Catena di bordo completa (fix `maestro_video`)** | dal pacchetto, cartella vuota, `python -I`: AsmileV1Ombra scrive `asmile_v1_avvio` (anche con l'epoca di bordo); rigioco corto dal pacchetto (173452) uguale al Mac; `--prova` di Asmile dal pacchetto 0 errori | PRONTO (da firmare) | — | `file_extra_v1_2.txt`, `crea_sorgente_v1_2.py` |
| 6 | **Visione c1 rifinita coi fotogrammi del maestro M3** (stessa rete ddrnet23slim 512x288, stessi ms; int8 + uscita nhwc_rs) | rifatta SENZA fuga di dati (10/12 notte), 2 semi: persona 0,247 → 0,275 / 0,264, veicolo 0,880 → 0,90, persona test vero di sera 0,51 → 0,55 (robusti); media +0,023 / +0,010, linea di stop +0,072 / −0,007, falsi allarmi nel corridoio 0,181 → 0,175 / 0,154 (NON robusti; lo 0,107 di prima era la fuga). Rigioco 7 giri: 41 / 38 prese contro 40, perse 3 / 4 (sempre 173452 01:23.4, 01:55.9, 05:01.7), emergenze 6 → 8 / 7. Test A e B sì | IN PROVA | non va nella v1.2 di domani: guadagno solido solo su persona e veicolo, la guida nel rigioco non migliora. Prossimo: più fotogrammi del maestro (02/12 da TeraBox, logger) | REGISTRO P17-P19 in `agents/ricerche/bordo_snello/` |

**Perché la v1.1 a bordo non partiva (trovato 09/12).** Il pacchetto v1.1 conteneva `maestro_video.py`, ma i servizi di #001 partono ancora dalla
cartella git del Pi e lì l'aggancio in ombra è stato copiato a mano prendendo solo `training/virtuale/*` e `training/traiettoria/*`:
`training/perception_pipeline/maestro_video.py` non c'era. La prova di allora importava solo la classe (gli import veri sono dentro
`__init__`), quindi diceva OK. Rifatto sul Mac: togliendo quella cartella dal pacchetto esce lo stesso errore del registro di bordo
(`No module named 'maestro_video'`). Dalla v1.2: si copiano tutti i file della catena presi dal manifest e la prova COSTRUISCE Asmile.
Trovato strada facendo: a bordo la segmentazione era ancora **round2** (manifesto della cartella git), non round4 c1 su cui la v1.x è
tarata. Il deploy della v1.2 porta c1.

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
