# Asmile — i 7 comparti (riferimento unico, Daniele 10/12/2026)

«Comparti», «blocchi», «gradini»: sono sempre questi. Sono i gradini che compongono Asmile, il sistema di guida autonoma.
Fissati con la v1 su Hugging Face (training/hf/scheda_v1.md, «Come è fatto»). Ogni cosa nuova si aggiunge partendo da qui,
con priorità e dipendenze decise da Daniele.

| # | comparto | cosa fa | si giudica su |
|---|---|---|---|
| 1 | Segmentazione | rete DDRNet-23-slim 512x288, 61 classi per pixel, ONNX INT8 | classe per classe (stop a terra, persone, strisce, veicoli, riflessi), ms sul Pi |
| 2 | Distanza dalle due camere | stereo, distanza per cella 36x64, mai da una camera sola | errore di distanza col metro, ms |
| 3 | Oggetti | macchie dentro/accanto al corridoio → oggetti con distanza, larghezza, altezza fisiche | oggetti giusti, niente fusioni |
| 4 | Tracce | ogni oggetto seguito nel tempo: velocità propria e laterale | distanza che non salta, velocità giuste |
| 5 | Filtri | tolgono ciò che non è ostacolo (cose a terra, riflessi, distanze impossibili, manubrio) | falsi ostacoli tolti, veri tenuti |
| 6 | Corridoio | dove va la bici, da sterzo e ruota (linea Tesla) | scarto dal percorso vero |
| 7 | Regole | le regole di Daniele, deterministiche | frenate di Daniele prese, frenate in più, emergenze, correzioni |

Regole dure:
- Ogni comparto si migliora e si giudica SOLO sulle sue misure.
- Se un comparto migliora e a valle cambia qualcosa, la lista va al comparto a valle: non è un no al comparto migliorato.
- La visione = comparti 1 e 2. Il rigioco della guida, per la visione, è solo informativo.
- Non sono comparti la scaletta autopilot A→B (agents/piani/autopilot_A_B.md: come funziona la guida e le dipendenze dei
  servizi) né le teste allenabili della rete.
