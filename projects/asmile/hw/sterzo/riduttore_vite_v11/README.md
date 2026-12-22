# Riduttore sterzo a vite senza fine 1:10, v11 (22/12/2026)

La v11 è la [v10](../riduttore_vite_v10/README.md) corretta dopo il **secondo giro** dei due controagenti
(A2 dimensionamento: VETO; B2 tolleranze: VETO). Daniele, 22/12: «stop alle iterazioni, finite questa poi lo guardo
io». Quindi **niente terzo giro**: questa versione non è passata di nuovo dai controagenti. I punti aperti sono in
fondo, per la tua revisione.

Restano le decisioni di Daniele del 22/12: mozzo in due varianti (V1 anello, V2 in un pezzo), campata corta,
VESC a 80 A. Restano anche la coppia vite-ruota (z6/z60, m1,25, d1 13,1, γ 29,8°, a 44,05) e la forma esterna
della scatola v9d.

## Carico di progetto: 90 Nm, non 75

80 A × Kt 0,068 × 10 diviso il rendimento inverso **allo spunto** (CuAl con grasso, μ fino a 0,18): **90 Nm** alla
ruota. La v10 usava 75 Nm, che vale solo con μ 0,12 (rilievo A2). L'urto a fine corsa non è un caso di questa
scatola. Il **tampone in elastomero ≤ 30 Nm più il rallentamento software sono un'interfaccia obbligatoria**
(nota 6 su RV11-08).

## Cosa cambia rispetto alla v10 (numeri: `calcoli/dimensionamento_v11.py` → `esito_v11.json`)

| | v10 | v11 | perché |
|---|---|---|---|
| spinta della vite | 6002 serie 0 (limite SKF 0,25·C0 = 712 N, sotto i 2400 N) + anelli elastici | **7002AC lato motore + 7000AC lato −X, a O**, registrati con le ghiere **KM02 (M15×1) e KM0 (M10×0,75)** | s0 2,50 / 1,81 a 90 Nm (C0r NSK 7002A5 3,25 kN, 7000A5 2,41 kN). Gioco assiale 0,005–0,015 a freddo, niente gioco degli anelli elastici (che era 0,20–1,04) |
| campata vite | 64,7 | **68,1** | il 7000AC (Ø26) deve stare 2 mm fuori dalla tasca della ruota (legamento 2,01) |
| fianchi della vite nello STEP | 1,884 (della v9) | **1,903 = disegno**: filetto rigenerato, sezione assiale misurata 1,903 | B2: STEP e foglio non coincidevano |
| cuscinetti ruota | 6003 + 6002 incrociati (6002 0,25·C0 superato), catena assiale a 0 nominale | **6203 FISSO** in basso (labbro + DIN 472-40, spessori S), **6002 FLOTTANTE** nel coperchio (luce 0,5) | s0 2,42 / 1,87 a 90 Nm; Fa/C0 0,17 contro un massimo di 0,5. La catena assiale non si chiude più su due battute |
| posizione della ruota | spessori 26×32 (misura non DIN 988) | **spessori DIN 988 17×24**: P (0,3 nominale) centra l'impronta, F toglie il gioco; S Ø40/Ø32 da lamierino sotto l'anello esterno | piano medio a 8,5 ±0,02 dall'asse C, labbro tollerato dall'asse vite |
| attacco motore | D scorrevole senza colla | **D a gioco ~0 + Loctite 641** sulla parte tonda; il motore **si centra sulla vite**, niente centraggio sulla vasca | A2: con il gioco il D sfrega (fretting) |
| viti motore | M4×18, 3,5 mm nel motore | M4×18 con lamatura ↧4,7: **4,5 mm** nel motore, 1,5 Nm + 243 | strappo ~7 kN contro un precarico di ~1,9 kN |
| V2 | anima 6, mozzo 16,5, linguetta B in cava chiusa | **anima 8, mozzo 22,2, linguetta A 6×6×22** in cava fresata a dito | anima 17 MPa (×2 al raccordo) con Fa2 831 N; linguetta 250 MPa da sola (SF 1,12), Loctite 638 + attivatore 112–168 Nm |
| V1 | spine non alesate insieme, flangia g6/k6 | spine **alesate a pezzi montati** 4m6×12, flangia **k6** ovunque | B2: sovra-vincolo fra due fornitori |
| coperchio | contorno «come STEP» | **quotato per intero** (contorno, tutti i fori, ⊕ dalle spine E/F), M3×14 (6 mm in presa) | regola 25 della CARTA |
| uscita Ø16 | oscillazione totale 0,005 | ↗ 0,02 A-B | non serviva tanto, costava |
| vite: alternative | 42CrMo4 nitrurato ≥ 500 HV | **tolta**: solo 16MnCr5 cementato | A2: troppo morbida per il CuAl |
| misura su 3 fili | M 16,107 | **M 16,106 con fili liberi di allinearsi (~28°)**; con i fili a 90° si legge ~18,81 e non vale | B2 |
| assieme | — | **nuova tavola RV11-08**: distinta, catena del gioco, registrazione, collaudo, interfacce obbligatorie | |

**Catena del gioco** (su d2, in mm): denti 0,060–0,102, giochi radiali 0–0,015, vite assiale 0,005–0,015, ruota
assiale 0–0,040. **Totale 0,065–0,172**, cioè 0,10°–0,26° al manubrio. Collaudo: con un braccio di 50 mm
sull'uscita e la vite ferma, il gioco deve stare sotto 0,23 mm.

## File

- `cad/costruisci_v11.py`: FreeCAD/OCC, dai pezzi v9 di Daniele. Produce gli STEP in `cad/step/`: vite (dentata,
  sx1 1,903), alberi V1/V2, vasca, coperchio, grezzi delle ruote V1/V2 prima della dentatura. Controlli:
  nessuna interferenza fra i pezzi montati. Il grezzo della ruota interferisce con la vite (211 mm³), come deve:
  i denti li taglia il creatore.
- `tavole/ASM-STZ-RV11_revD_tutte.pdf` + i PNG: 8 tavole A3 rev D, IT/EN (01 vite, 02 anello V1, 03 albero V1,
  04 ruota V2, 05 albero V2, 06 vasca, 07 coperchio, 08 assieme). Generatore: `tavole/tavole_revD.py`.
- `tavole_cn/ASM-STZ-RV11_revD_CN.pdf` + i PNG: le stesse tavole **per Echo Reducer**, con il punto decimale, i
  richiami `6-M4`, `EQS P.C.D`, le etichette del cartiglio CN/EN, la norma GB tra parentesi, 材质证明 sul materiale
  e la revisione in riquadro in alto.
- `calcoli/dimensionamento_v11.py` + `calcoli/esito_v11.json`.
- Conoscenza: `doppio/conoscenza/meccanica-ingegnere/contatto-ingranaggi.md` §18 corretto (CuAl **Rm 650**, non
  750; fonte F341 in `fonti/FONTI-ingegnere.md`).

## Aperto (per Daniele)

1. **Al piede del dente, a 90 Nm, il margine è 1,05**: τF 155 contro 162 di snervamento a taglio, con b2H 8,47.
   La pressione di Hertz arriva a 544 MPa: sopra ~470 il CuAl prende **segni sul fianco** dopo qualche lotta col
   motore. Il continuo (SF 5) e la spinta del motore a 80 A in avanti (SF 2,2) passano senza problemi. Tre modi per
   avere margine senza toccare la coppia:
   - misurare il μ vero allo spunto al banco;
   - VESC a ~66 A (75 Nm, SF 1,26);
   - accettarlo, visto che è un caso raro.

   Per avere più dente bisognerebbe cambiare la coppia, cioè d1 e il modulo, e non l'ho fatto.
2. **Freccia della vite: 71 µm a 90 Nm e 58 µm col motore a 80 A**, con il nocciolo a Ø9,975 senza contare i
   denti, quindi stima prudente. La guida DIN è 45 µm. Al continuo (14 Nm) è 20 µm. La campata è salita a 68,1
   per far stare il 7000AC.
3. **Gli ammissibili del CuAl (σHlim 660, τFlim 120) sono ancora stime**: la tabella della DIN 3996:2019 non l'ho
   letta.
4. **Motore**: le tavole sono per il 6354 140KV con **albero da 10 mm a D** (piano 8,5). Il 6354 su #001 risulta
   con **albero Ø8 a chiavetta** (`cablaggio_as5048a_vesc.md`, ricerca motore 11/11). Va misurato. Se si usa
   quello, serve un'altra vite (foro Ø8 + chiavetta), oppure va comprato il motore 10 D.
5. **Le ruote dentate STEP (83 MB) sono ancora quelle v10**, fatte da Fusion col creatore della v8 (gioco 0,16).
   Ho rigenerato i grezzi, non i denti. Per Rabbi ed Echo valgono la tabella dei dati e il creatore coniugato, non
   lo STEP dentato.
6. **Grasso**: specifica semifluido NLGI 00 PAO senza EP allo zolfo, ~35 g. Il prodotto d'esempio (Klübersynth
   GE 46-1200) **è da confermare**.
7. **Cuscinetti obliqui**: i C0 sono dei NSK 7002A5 / 7000A5 (25°). Se si comprano i generici 7002AC / 7000AC
   bisogna chiedere la scheda e controllare C0 ≥ 3,2 / 2,4 kN.
8. **Equivalente GB del CuAl** per Echo: sulle tavole CN ho chiesto il certificato 材质证明 con la composizione,
   ma non ho scritto un grado GB. Non sono sicuro dell'equivalente in GB/T 1176.
9. **Gioco assiale della ruota**: il 6203 C2 montato pesa fino a 0,040 su d2. Se il collaudo non sta sotto 0,23 mm,
   la prima cosa da cambiare è il fisso, con due obliqui a O.
10. **Fuori da questa scatola, obbligatori**:
    - il tampone di fine corsa ≤ 30 Nm più il rallentamento software;
    - il mozzo del giunto in acciaio a morsetto sul Ø16.
11. La forma esterna (v9d) è la tua e non l'ho toccata. Il designer della v10 le aveva dato VETO due volte.
12. Nessun terzo giro dei controagenti, per tua scelta: la v11 non è stata rivista da occhi indipendenti.
