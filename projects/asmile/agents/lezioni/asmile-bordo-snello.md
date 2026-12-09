# Lezioni di asmile-bordo-snello

Scritte da palla.py (VETO dei critici + bilanci giusto/sbagliato). Leggile prima di ogni lavoro.

- 2026-12-09 GIUSTO (`projects/asmile/agents/ricerche/bordo_snello/PIANO.md`): Misurato prima di allenare: la coda dell'ONNX (61 logit ricampionati a 512x288) e' ~1/3 dei ms; q2 sull'ONNX in uso bit per bit = stessa vista (BF3 0,452/0,456, rigioco 20/21 prese) con -37% ms Mac. Ho controllato col rigioco quale modello gira davvero a bordo (c1_guaina_int8, non l'esclusi). Fusione seg+stereo valutata coi MAC veri (~3% max) invece che a intuito.
- 2026-12-09 SBAGLIATO (`projects/asmile/agents/ricerche/bordo_snello/PIANO.md`): Ho preso per buono che l'in uso fosse l'int8 'esclusi' del registro round4: invece v1.1 usa c1_guaina_int8; due giri di misure (P2) fatti contro il modello sbagliato prima del controllo col rigioco. Il conteggio GMAC dal grafo ONNX dava 0 (shape inference): rifatto coi hook di torch. Avviato tre Monitor uguali per aspettare la stessa cosa.
