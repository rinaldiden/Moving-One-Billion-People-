# v1.2.7: la distanza dalle due camere più veloce (comparto 2) — 15/12

## In breve, per Daniele

- **Quanti ms in meno.** La distanza stereo è la stessa rete con gli stessi pesi, solo scritta meglio per il processore.
  - Sul Mac: **da 8,0 a 4,3 ms** con 2 thread come a bordo, cioè il 47% in meno.
  - Stima sul Pi in strada: **da ~104 a ~52-56 ms** in mediana (p95 da ~128 a ~65, p99 da ~142 a ~73).
  - Con la v1.2.7, dalla foto al primo comando al servo si passa da **~205 a ~155 ms** in mediana e da **~226 a ~165** nei casi lenti.
- **Cosa cambia per la guida: niente.** Ho rifatto gli stessi video del 07/12 (17:14 e 16:59) con Asmile vero, in modo "comanda":
  - 5 656 decisioni;
  - **0 decisioni di Asmile diverse e 0 richieste al limiter diverse**;
  - la distanza di ogni cella cambia al massimo di 0,02 mm a 15 m.
- **Esame del metro: identico.** Errore 1,67% prima e dopo, con differenza 0,00 mm su tutti e 5 i punti.
- **La segmentazione non è toccata**: stesso modello, stesse classi.
- **Cosa resta da fare sul Pi.**
  - I ms veri si misurano col banco in sola lettura già pronto, o al primo giro dal registro (`ms.depth`).
  - Al deploy va copiato sul Pi il file del modello nuovo (`asmile_piccolino_stereo_fine4_v3d_veloce.onnx`) in `/data/asmile/modelli`. Senza quel file la distanza non parte.

## 1. Dove andava il tempo

- **Registro di bordo**, giro 14/12 18:13, 4 741 decisioni:
  - `ms.depth` (ingresso della seconda camera + rete) p50 104,0, p95 127,6, p99 141,6, max 240;
  - il resto prima della depth (ingresso della prima camera + controllo sterzo) p50 2,9 ms.
  - Giro 16:38: 105,0 / 128,1 / 146,5 ms.
- **Sul Mac** (M4 Pro, onnxruntime 1.31.1, la stessa versione del Pi):
  - l'ingresso (rettifica e ritaglio delle due camere) costa **0,4 ms**: non c'è niente da guadagnare lì;
  - tutto il tempo è nella rete stereo.
- **Profilo della rete**, 1 thread, 12,4 ms:

| pezzo | quota |
|---|---|
| 7 `GridSample` della correlazione fine a 1/4 (ritocco ±3 px) | **36%** |
| Conv (NHWC) | 38% |
| correlazione a 1/8 (24 Slice + Mul + ReduceSum + Pad) | ~12% |

- Dentro le Conv c'era una sorpresa. Le 3 Conv con la **somma residua** (`Blocco`), che onnxruntime fonde in `NhwcFusedConv` con la somma, costano **4-6 volte** lo stesso Conv senza somma: rit.1.b 1 324 µs contro 208 di rit.1.a, che ha la stessa forma.

## 2. Cosa ho cambiato

Tutto è nell'albero privato `pi/autonomous/proposte/asmile_v1_2_7/`, non su git.

| file | cambio |
|---|---|
| `modelli/asmile_piccolino_stereo_fine4_v3d_veloce.onnx` (sha256 `b63c6186…5002`, 538 kB) | STESSA rete `AsmileStereoFine(mezza=False)` con gli STESSI pesi (`runs/piccolino_stereo_fine4_v3d/migliore.pt`), ri-esportata con le due correlazioni scritte in un altro modo (vedi sotto) |
| `pi/autonomous/asmile/depth.py` 0.1.0 → 0.2.0 | sessione onnxruntime con `disabled_optimizers=["ConvAddActivationFusion"]`; se onnxruntime non conosce l'opzione si torna a com'era (stesso risultato, più lento) |
| `config/asmile_001.json` | solo `pacchetti.depth`: modello `_veloce` + sha256 nuovo + nota di ritorno (vecchio sha256 `b1259ce5…`) |
| `prove/distanza_veloce/` | esportatore (`stereo_veloce.py`), rigioco prima/dopo, confronto, esame del metro doppio, banco per il Pi |

**Le due correlazioni riscritte.** I conti sono gli stessi, è cambiato solo l'ordine delle somme.
- **Correlazione a 1/8 (24 disparità).**
  - Prima: per ogni d c'erano fetta, prodotto, somma sui canali e pad, cioè 24×4 operazioni.
  - Ora: una `MatMul` per riga (64×24 · 24×64), poi le 24 diagonali prese con un solo `Gather`. Gli zeri a sinistra restano come il pad di prima.
- **Ritocco locale a 1/4 (±3 px).**
  - Prima: 7 `GridSample` bilineari, uno per spostamento, ciascuno su 24 canali.
  - Lo spostamento è solo orizzontale e la riga è esatta (`align_corners=True`), quindi l'interpolazione bilineare è lineare in x. I 7 spostamenti hanno la stessa parte frazionaria. Dunque basta:
    - una `MatMul` per riga (128×24 · 24×128);
    - 8 prodotti presi con `GatherElements` alle colonne `clamp(floor(x−d)+k)`, con k = −3..4;
    - `(1−w)·p_k + w·p_{k+1}`.
  - Il clamp degli indici fa la stessa cosa del bordo (`padding_mode="border"`).
- **Uscite.** In PyTorch la rete nuova e la vecchia differiscono di 8e-5 px al massimo. In ONNX, fra il modello in uso e il veloce senza fusione, la differenza è di 6,5e-4 px al massimo su 276 coppie vere (p50 2,7e-4). Lo stesso modello in uso differisce già di 1,3e-3 px dal suo PyTorch.

## 3. Tempi della rete sul Mac (stesse 276 coppie del 07/12 171444)

| | 1 thread | 2 thread (come a bordo) | 3 thread |
|---|---|---|---|
| in uso (fine4_v3d, tutte le fusioni) | 12,38 | **8,01** | 6,66 |
| in uso senza la fusione Conv+somma | 10,57 | 7,03 | 5,98 |
| veloce con le fusioni | 7,46 | 5,20 | 4,49 |
| **veloce senza la fusione (v1.2.7)** | **5,62** | **4,27** | 3,83 |

Valori p50 in ms. I p95 sono entro 0,2 ms dal p50.

Altre strade provate e scartate:
- le due camere insieme (batch 2) negli strati condivisi: **9,53 ms** con 1 thread, peggio;
- il ritocco fatto con Gather + somma invece della MatMul: 10,3 ms;
- la correlazione 1/8 a "fette impilate": 11,7 ms.

Nel rigioco con Asmile vero, `ms.depth` (ingresso della seconda camera + rete, 2 thread):

| sessione | prima p50 / p95 / max | dopo p50 / p95 / max |
|---|---|---|
| 07/12 17:14 (2 768 decisioni) | 8,4 / 8,9 / 11,4 | **4,6 / 4,9 / 6,6** |
| 07/12 16:59 (2 888 decisioni) | 8,4 / 8,8 / 14,9 | **4,6 / 4,9 / 6,7** |

Nella ripetizione "dopo" un max di 60,9 ms: un singolo intoppo del Mac, che nell'altra corsa uguale non c'è.

## 4. Stima per il Pi 5 (NON misurata: il Pi è spento)

- **Base.** Il banco del Pi del 14/12 (`agents/ricerche/bordo_snello/catena_veloce_20261214.md` §2) dà, per la depth in uso con 2 thread sui core 2-3:
  - da sola: 69,3 ms (Mac 8,5 → rapporto ~8,2);
  - in strada: 104 ms, cioè ×1,5 per memoria condivisa, encoder video e Python.
- **Il conto con lo stesso rapporto:**

| | da sola sul Pi | in strada p50 | p95 | p99 |
|---|---|---|---|---|
| in uso | 69 | 104 | 128 | 142 |
| veloce | ~35-37 | **~52-56** | ~65 | ~73 |

- **Effetto sulla catena** (rapporto `v1_2_7_pausa_e_ritardi.md` §4, stime v1.2.7):

| tratto | v1.2.7 | v1.2.7 + distanza veloce |
|---|---|---|
| foto → decisione | ~143 / ~160 | **~93 / ~100** |
| foto → primo comando al servo | ~205 / ~226 / ~275 | **~155 / ~165 / ~215** |

  I valori sono p50 / p95 / max. Il max stimato è vicino ai 200 ms di D023 ma non sicuramente sotto. Restano le regole (44 ms) e il giro del limiter.
- **Il rapporto Mac/Pi non è uguale per ogni operazione.** GridSample, MatMul e Conv possono pesare in modo diverso sul Cortex-A76. Per questo la misura sul Pi è obbligatoria prima di dare per buoni i ms.
- **Un vantaggio in più non contato.** Il ciclo di Asmile si accorcia di ~50 ms, quindi un fotogramma nuovo aspetta meno il ciclo precedente.

## 5. Prova prima/dopo: distanze e decisioni

- **Albero congelato.** Le corse le ho rifatte su una copia dell'albero congelata alle 11:59:19.
  - Durante le prime corse altri agenti modificavano `regole_asmile.py`, `asmile_nuovo.py`, `tracce_asmile.py`, `guida.py` e `asmile_v1_ombra.py` (11:52-11:56).
  - Per questo il primo confronto aveva dato 54 decisioni diverse anche fra due corse del modello vecchio.
  - Le prime corse sono scartate.
- **Strumenti.** Script: `prove/distanza_veloce/rigioco_distanza.py` (Asmile vero, `--replay`, `--comanda`) e `confronta_distanza.py`. Risultati in `prove/distanza_veloce/risultati_mac/`.

| | 07/12 17:14 | 07/12 16:59 |
|---|---|---|
| decisioni | 2 768 = 2 768 | 2 888 = 2 888 |
| celle < 15 m: differenza relativa max / p50 | 8,1e-6 / 1,7e-6 | 1,5e-5 / 2,0e-6 |
| celle < 15 m: differenza assoluta max | 0,08 mm | 0,21 mm |
| oggetti (classe, zona) diversi | 0 su 15 623 | 0 su 24 219 |
| oggetti con distanza diversa | 0 | **3** (1-2 cm) |
| decisioni di Asmile v1.2 (azione, regola, sterzo, decel) diverse | **0** | **0** |
| richieste al limiter (livello, v_obiettivo, a_voluta, precarica, regola) diverse | **0** | **0** |
| azioni: niente / allerta / sterzo / frena_dolce / rallenta / emergenza | 1841/396/261/150/111/9 uguali | 1589/468/324/306/189/12 uguali |

- **I 3 oggetti con distanza diversa (16:59, seq 119 e 153)** sono "ostacolo" di **lato** del vecchio percorso avoid, che non comanda.
  - Distanze 1,89 → 1,87, 1,90 → 1,89 e 0,87 → 0,86 m.
  - Una cella al bordo del taglio cambia lato per una differenza di 1e-5 nella distanza.
  - Non tocca nessuna decisione.
- **Ripetibilità.** Due corse uguali dello stesso modello sull'albero congelato sono identiche bit per bit, sia prima sia dopo.
- **Esame del metro** (`prove/distanza_veloce/esame_metro_due.py`, punti `logger/depth/esame_metro_001_20261202`):

| punto | metro | in uso | veloce |
|---|---|---|---|
| muro vicino | 1,69 | 1,687 (-0,18%) | 1,687 (-0,18%) |
| muro | 3,95 | 3,825 (-3,16%) | 3,825 (-3,16%) |
| B spigolo dx | 4,80 | 4,828 (+0,58%) | 4,828 (+0,58%) |
| A tubo dx | 8,60 | 8,738 (+1,60%) | 8,738 (+1,60%) |
| C muro sx | 11,85 | 11,734 (-0,98%) | 11,734 (-0,98%) |

  - rms 1,665% = 1,665%. Differenza su tutti i punti: 0,00 mm.
  - Con l'ingresso di bordo (`asmile/ingresso.py`) è 1,737% = 1,737%.

## 6. Strade considerate e NON fatte (con il perché)

| strada | perché no (adesso) |
|---|---|
| SGBM → BM / NEON | a bordo la distanza è la rete stereo (fine4_v3d), non SGBM: SGBM resta solo nel vecchio avoid e per le etichette |
| stereo solo nella fascia del corridoio / ROI | cambia le altezze e i bordi degli oggetti ("da terra a 2 m è ostacolo") e le distanze ai lati (D028.1: chi converge da fuori). Serve un esame nuovo: rischio alto per ~35-45% di una rete che ora vale ~50 ms |
| risoluzione o disparità ridotte | cambiano i numeri della distanza (vicino < 0,6 m e lontano): serve riallenare e rifare l'esame del metro |
| int8 / fp16 della rete stereo | stesso motivo: numeri diversi. Possibile passo dopo (Conv = 72% del tempo rimasto) con esame del metro e rigioco |
| 3 thread per la depth | misurato il 14/12 sul Pi: col seg sul core 1 peggio (max 145 ms). Il banco nuovo la rimisura |
| pipeline a due stadi (depth di N+1 mentre le regole lavorano su N) | tocca `__main__.py` (classe `Visione`, non è mio) e mette la depth (2 thread) e la guida (Python) a contendersi i core 2-3. Con la depth a ~50 ms il guadagno atteso scende a ≤ 10-15 ms di attesa, non dimostrabile senza il Pi. Nessuna patch: da rivalutare dopo la misura del Pi, quando il vecchio avoid sarà fuori dal ciclo (D024) |
| copie di memoria | ingresso + conversioni a float32 = 0,4 ms sul Mac (~3 ms sul Pi): niente da guadagnare |
| `allow_spinning=1` | sul Mac 4,5 → 4,3 ms. Sul Pi può rubare CPU ai core condivisi: lo misura il banco, non lo accendo al buio |

## 7. La prova da rifare sul Pi

1. **Banco in sola lettura**, da fermo, con Asmile spento. Si rifiuta se il Pi registra o è caldo.
   - Comando: `H=asmile pi/autonomous/proposte/asmile_v1_2_7/prove/distanza_veloce/prova_pi_distanza.sh`.
   - Copia in `/tmp/distanza_veloce` i due modelli e 40 coppie vere già rettificate. Usa `/data/seg/venv` senza installare niente, con nice 19.
   - Misura in due giri alterni:
     - in uso e veloce, 2 thread sui core 2-3, da soli e con la segmentazione 1 thread sul core 1;
     - in uso senza la fusione;
     - veloce con lo spinning e veloce con 3 thread.
   - Controlla anche che le uscite del Pi siano uguali a quelle del Mac (`uguale_al_mac_max_px`).
   - Provato sul Mac: uscite identiche, veloce 4,5 contro 8,7 ms.
   - **Passa se:** la depth veloce con seg ha p99 e max minori dell'in uso, e le uscite sono uguali al Mac entro 1e-3 px.
2. **Deploy della v1.2.7** (lo fa asmile-deploy, col via di Daniele): copiare `asmile_piccolino_stereo_fine4_v3d_veloce.onnx` in `/data/asmile/modelli` e controllare lo sha256 del manifesto. Il modello vecchio resta per il ritorno.
3. **Primo giro.** Dal registro `asmile_*.jsonl` servono:
   - `ms.depth` p50/p95/p99/max (atteso ~52-56 / ~65 / ~73);
   - foto → decisione e foto → primo comando con `training/virtuale/ritardi_catena_giro.py`;
   - la riga `avvio`, che deve avere depth `versione 0.2.0` e il modello `_veloce`.

## 8. Cosa NON è provato

- **I ms sul Pi.** Il Pi è spento. I numeri del Pi sono stime dal rapporto Mac/Pi del 14/12, non misure.
- **I giri del 14/12 16:38 e 18:13 non sono rigiocati.** I video non sono sul Mac: il destro delle 18:13 si sta riscaricando da TeraBox (75 su 530 MB alle 12:03). La prova è fatta sui due giri del 07/12 (5 656 decisioni) e sull'esame del metro.
- **Il rigioco è a tutta velocità**, non a tempo vero: dimostra che le decisioni sono le stesse, non i tempi della catena col limiter.
- **Niente prova di durata** da 20 minuti sul Pi (memoria, file aperti) né l'on-check: va fatta con la v1.2.7 intera.
