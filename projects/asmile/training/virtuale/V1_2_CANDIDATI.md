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

## Lista

| # | cosa | perché migliora (numeri) | stato | manca | commit / file |
|---|---|---|---|---|---|
| 1 | **Visione di bordo nhwc_rs**: stessa rete c1, uscita riscritta (classi contigue per pixel prima di Resize/ArgMax) | 0 pixel diversi su 6.789 fotogrammi. Mac 1 thread: p50 da 34,4 a 21,7 ms (−37%), p99 da 36,1 a 22,2 ms | MANCA PASSO | misura sul Pi con `banco_pi.sh` (0 pixel diversi anche sul Pi, p50/p99 a pieno carico) | 9e51a80e, 58891b06; `agents/ricerche/bordo_snello/` |
| 2 | **onnxruntime fisso a 1.31.1** nel venv della visione | stessa versione di tutte le misure; niente sorprese da aggiornamenti | MANCA PASSO | `banco_pi` dice quale versione c'è oggi su #001; se è diversa decide Daniele | 58891b06; `pi/autonomous/requisiti_venv_seg.txt` |
| 3 | **Regole v1.1e**: frenata alla linea di stop a terra + forma del veicolo sotto 8 m (tronchi, muretto non più "veicolo") | rigiocate sui video dei giri (`_confronti_v11/*_v11e.mp4`); `ASMILE_REGOLE=v11c` rifà la v1.1c identica | MANCA PASSO | via di Daniele. Limite: c1 non vede ancora la linea a 165941, quindi lì non frena | 3e5a0567, c05f95b7; `training/virtuale/regole_asmile.py`, `asmile_nuovo.py` |
| 4 | **Sterzo con l'encoder sulla 1:5**: epoca nuova, daemon SPI 1 kHz, set-zero, ricontrollo della posizione all'avvio | gradi di manubrio giusti col rapporto 2,25; le epoche vecchie restano identiche al bit (test) | MANCA PASSO | AMT22 nuovo: centro 14489, DX 2654, SX 9764, ma il salto 16383→0 cade dentro la corsa: cinghia da spostare di circa 8 denti, poi rilettura e prova con Daniele (PROTOCOLLO) | 248efc3e, 46ee0a3a, 38ac2d0e; `agents/prove/sterzo_001/encoder_1a5_20261209/PROTOCOLLO.md` |
| 5 | **v1.1 a bordo senza il modulo `maestro_video`** (la visione non partiva) | ripara la v1.1 | MANCA PASSO | controllo del pacchetto col rigioco dal pacchetto stesso, poi nuova firma | `deploy/rilascio_v1/file_extra_v1_1.txt` |

## Non va a bordo, ma rende migliore la prossima v1.2

Sono dati e strumenti del Mac: migliorano gli allenamenti da cui nascerà la prossima visione.

- **Coppie stereo per orario di scatto** in tutti gli strumenti offline: 21 giri su 71 erano sfasati di un fotogramma; 114 coppie su 215 del test vero sono state rifatte. Commit c9866f62, file `training/coppie_stereo.py`.
- **Etichette SAM 3 dei bordi senza buchi**, con i colori di persona e ringhiera corretti nei video. Commit 53d9a3bb.
- **Etichette allineate alle correzioni di Daniele** per il maestro (pavimento percorribile = strada, guaina tolta). Commit 1504ef45, file `agents/ricerche/bordo_snello/etichette_allineate.py`.

## In prova (entra solo se passa)

| cosa | dove è | criterio |
|---|---|---|
| **Maestro grande** DINOv2 → etichette per una rete piccola (il maestro resta sul Mac) | M2: test vero 0,517 contro 0,372 di c1, persona 0,81 contro 0,59; test fisso +0,044, linea di stop crollata. M3 coi pesi delle classi rare in corso | fisso ≥ c1 + 0,05, persona non peggiore, test A e test B passati |
| **Rete piccola** allenata dal maestro | aspetta il maestro | vede come c1 o meglio, **meno ms sul Pi**, stesse frenate nel rigioco |
| **Visione fusa A2** (c1 + distanza come ingresso) | aspetta il pacco TeraBox del 02/12 | solo qualità: persona e linea di stop migliori senza perdere ms |

Scartate (registro in `agents/ricerche/bordo_snello/REGISTRO.md`): famiglia q2/q2pv/q2px (persona piccola persa, fari scambiati per persone), fusa A1 (persona 0,38 contro 0,48), rete piccola da sola (persona sotto il minimo).
