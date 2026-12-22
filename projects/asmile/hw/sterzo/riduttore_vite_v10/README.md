# Riduttore sterzo a vite senza fine 1:10, v10 (22/12/2026)

La v10 è la v9e di Daniele ([../riduttore_vite_v9](../riduttore_vite_v9/README.md)) corretta dopo due controagenti
(dimensionamento e tolleranze, 22/12). Il 22/12 Daniele ha deciso tre cose:
- mozzo della ruota: «provale entrambe la 1 e la 2 poi vediamo» (V1 anello, V2 in un pezzo);
- vite: «Accorcio la campata ≤55 mm»;
- limite del VESC: «No, dimensiono per 80 A». Quindi tutto deve reggere circa 75 Nm alla ruota.

La coppia vite-ruota resta la stessa: z6/z60, m1,25, d1 13,1, γ 29,8°, a 44,05. La forma esterna della scatola è
quella della v9d.

## Cosa cambia e perché

| | v9e | v10 | perché (numeri in `calcoli/dimensionamento_v10.py`) |
|---|---|---|---|
| materiale ruota | CuSn12 | **CuAl10Fe5Ni5-C (CC333G)** | A 75 Nm il CuSn12 cede. Al piede: τF 109 MPa contro 87 di snervamento a taglio (SF 0,80). Pressione: σH 463 contro 425. Il CuAl regge: SF 1,49 al piede e 1,33 in pressione. Anche col suo attrito più alto (90 Nm) resta a SF 1,2 |
| rendimento inverso | 0,88 / 0,77 dichiarati | **0,73 in moto, 0,60 allo spunto** (stima, μ ×1,2) | Il valore della v9 era con olio e alta velocità. La ruota resta reversibile |
| campata vite | 86,5 | **64,7** (6900 a −31,9…−25,9, 6002 a 31,3…40,3) | Freccia −59 %: 0,012 mm a 14 Nm, 0,062 mm a 75 Nm. **55 non si può** con 6900 e 6002: i loro anelli esterni toccherebbero la tasca R40 della ruota. 64,7 lascia 2 mm di parete |
| 6002 vite | incollato, fermo in un verso | **fisso nei due versi**: spalla Ø18 + DIN 471-15, battuta + DIN 472-32 | La spinta fino a 2000 N non va più sui cuscinetti del motore |
| 6900 vite | in battuta | **flottante**: 2× DIN 471-10 sulla vite, luce 0,5 nella sede | Un cuscinetto fisso e uno flottante |
| attacco motore | foro tondo + Loctite 638 | **foro a D scorrevole, senza colla** | Coppia trasmessa dalla forma (28 MPa sul piano). Niente vincolo di troppo con i 2 cuscinetti del motore |
| albero ruota | 6002 + 6002, uscita Ø12 4×4 | **6003 sotto + 6002 sopra**, uscita **Ø16 h6, chiavetta 5×5×28**, 42CrMo4+QT | Ø12 a 75 Nm: τ 221 MPa. Ø16: τ 93 MPa |
| catena assiale | non tollerata | battute **±0,02 dall'asse vite**, spessori DIN 988 (impronta e gioco 0–0,03), cuscinetti C2 | Il gioco assiale della ruota diventa gioco sui fianchi ×0,57 |
| interasse | non tollerato | **44,05 (+0,03/0)**, sedi nella stessa presa, ⊥ 0,01 | Con ±0,3 (ISO 2768-m) la coppia si pianterebbe |
| gioco | jt 0,08–0,16 sul foglio, 0,063 nel README | **jt 0,06–0,10**: sx1 1,903 (0/−0,02), M 16,107 (0/−0,05), creatore nominale | Si controlla rotolando la ruota con la vite a 44,05 |
| vite | CHD 0,3–0,5 | **CHD 0,2–0,35 a 550 HV1** a pezzo finito; alternativa 42CrMo4 nitrurato | La testa del dente è spessa solo 0,85 |
| grasso | non scritto | semifluido NLGI 00 PAO, senza EP allo zolfo | — |

## V1 contro V2 (mozzo della ruota)

| | **V1 anello su flangia** | **V2 in un pezzo** |
|---|---|---|
| pezzi | anello CuAl RV10-02 + albero con flangia RV10-03 + 6 M4 + 2 spine | ruota CuAl RV10-04 + albero RV10-05 + linguetta |
| massa ruota + albero | ~213 + 288 = **~500 g** | ~339 + 139 = **~480 g** (v9e: 372 + 100) |
| coppia a 75 Nm, collegamento | attrito delle 6 M4: 109 Nm da solo (SF 1,45). Spine Ø4: τ 111 MPa. Labbro: 87 MPa (SF 3,2). **Due vie indipendenti** | Loctite 638 su Ø18×16: 65 Nm a 8 MPa di progetto (SF 0,87), 204 Nm nominali (SF 2,7). Linguetta da sola: 208 MPa sul mozzo (SF 1,35 sullo snervamento). **Si regge sulla colla** |
| denti | uguali | uguali |
| costo (stima, senza preventivi) | più caro: due pezzi di precisione (Ø60 H7/k6, 8 fori con ⊕ Ø0,02 su due fornitori), flangia d'acciaio Ø62 | meno caro: grezzo bronzo Ø80 × 17, albero semplice. La cava nel bronzo si fa con la brocciatrice |
| Rabbi | taglia l'anello su mandrino nel Ø60. Le spine però devono combaciare con l'albero fatto altrove: rischio | ruota completa, interfaccia standard (H7/m6 + linguetta) |
| Echo | fa tutto in casa (anello imbullonato = come i riduttori cinesi grandi) | fa tutto in casa (come i riduttori piccoli) |
| quando conviene | ruota sostituibile senza buttare l'albero; regge l'urto senza contare sulla colla | prototipo veloce, meno pezzi |

**La mia scelta per il prototipo: V2 da Rabbi, V1 da chiedere in preventivo a Echo** (pezzi tutti dallo stesso
fornitore, niente problemi di accoppiamento fra fornitori). Decide Daniele.

## File

- `cad/costruisci_v10.py` (FreeCAD/OCC, fuori da Fusion) → `cad/step/`: vite, alberi V1/V2, vasca, coperchio.
  Controlli: nessuna interferenza; parete di 2 mm fra le sedi della vite e la tasca della ruota.
- Ruote V1/V2: in `cad/step/` ci sono i **grezzi prima della dentatura** (gola R5,30 sull'interasse, fori, cava),
  cioè quello che lavora un'officina di ingranaggi: i denti li taglia il creatore dalla tabella. Le ruote **dentate**
  stanno nello stesso posto, ma fuori da git: `ASM-STZ-RV10-02_anello_V1_dentato.step` (28,1 cm³ = 214 g) e
  `ASM-STZ-RV10-04_ruota_V2_dentata.step` (44,8 cm³ = 340 g), 83 MB ciascuna. Sono fatte in Fusion dalla ruota v8,
  documento in cloud «Riduttore v10 ruote» (cartella riduttore vite reversibile), con `cad/fusion/f_ops.py`
  (una booleana per chiamata). In OpenCascade la ruota v8 non è un solido valido, per questo i denti li ho fatti in Fusion.
- `tavole/ASM-STZ-RV10-0x_revC.png` e `tavole/ASM-STZ-RV10_revC_tutte.pdf`: 7 tavole A3 (01 vite, 02 anello V1,
  03 albero V1, 04 ruota V2, 05 albero V2, 06 vasca, 07 coperchio). Generatore: `tavole/tavole_revC.py`.
- `calcoli/dimensionamento_v10.py` + `calcoli/esito_v10.json`.

## Aperto (per Daniele)

1. **Campata 64,7 e non ≤55.** Con questi cuscinetti 55 non si può. Per arrivarci servirebbe un cuscinetto
   radiale più piccolo, che però non regge i 2000 N di spinta. Va bene 64,7?
2. **Ruota in CuAl10Fe5Ni5 invece del CuSn12** che avevi scelto. È l'unico modo di reggere 80 A senza cambiare
   la coppia. Costa: reversibilità un po' più bassa (allo spunto 0,60 invece di 0,67). Gli ammissibili del CuAl
   (σHlim 660, τFlim 120) sono **stime**: vanno confermati sulla tabella DIN 3996.
3. **Urto a fine corsa** (26–85 Nm con una battuta rigida): serve un tampone in elastomero sul giunto di sterzo
   (≤30 Nm) più il rallentamento software. Non è in questa scatola.
4. **Uscita più lunga:** sporge 32 invece di 19,5, con chiavetta 5×5×28. Il mozzo del giunto deve essere d'acciaio.
5. **Forma esterna:** il designer isolato dà VETO alla scatola v9d («buco della serratura», scatola + tamburo).
   Non l'ho toccata perché è la tua.
6. **Viti del motore:** M4×18 entrano 3,5 mm nei fori del motore (profondi 5). È poco, ma il carico è minimo.
