# 02/12 — scaletta (Daniele 07:00: "di queste fai tutto, un punto alla volta"; 07:40 policy: "così va bene")

Ogni punto: prova di fine punto → commit → push. Il giro di #001 in ombra (deploy_giro_001_20261202.sh) resta la priorità
appena #001 è acceso: interrompe la scaletta, poi si riprende.

| # | punto | prova | stato |
|---|---|---|---|
| 1 | SAM 3 solo dove serve (maestro) | taratura su 1000 fotogrammi di prova #001 + prova a vuoto sul video vero | ✅ d5a35754 — incertezza del piccolino: round2 troppo debole (spento, si riaccende con --tara); scena ferma: attivo |
| 2 | policy ridotta al freno: 4 stati (NORMALE, CAUTO, STOP, EMERGENZA) + regole 1-6 (distanza libera vs spazio d'arresto, TTC/avvicinamento con previsione, margini per classe, isteresi+conferma in secondi, poca confidenza = rallenta, frenata dolce/emergenza); muro = ostacolo solo se resta nel corridoio e si avvicina | rigioco 30/11 (+ giro di oggi): frena per niente ≤ avoid; banco virtuale 0 urti | ✅ 77994e4e→faa3dd66: decel chiesta 15% vs avoid 21%, banco 40 semi 0 urti (cane: limite fisico), redteam VETO→corretto→PASSA PARZIALE→fotogrammi guardati |
| 3 | esempi difficili salvati da soli: 10 s attorno a ogni scatto di avoid / intervento di Daniele (freno a mano, interruttore) → priorità alta nel dataset | prova sul Mac su un registro avoid vero; sul Pi in ombra solo con deploy | ✅ d183340d: 104 eventi, 1498 fotogrammi (peso x3), anche dai giri in ombra |
| 4 | camere simulate: numpy vale Unity/Godot? se no rifare. Scene con texture vere delle nostre strade, oggetti veri ritagliati (SAM 3), buche, luce/ombre/pioggia; 5-10 mila fotogrammi | confronto statistico sintetico vs reale + SGBM sul sintetico | ✅ 2a1c… reale aumentato (8000 in 1 min); mondo a piani = aspetto da videogioco, solo geometria; camera simulata: segno del beccheggio corretto |
| 5 | mix 30-50% sintetico nel training (round3) + OHEM, Dice, curriculum, una variabile alla volta | confronta.py sul test fisso: non peggiora | ⏳ prova controllo vs +30% aumentato in corso |
| 6 | metriche: precisione/richiamo su ostacolo e pericolo, falsi positivi nel corridoio, "avoid sarebbe scattato giusto" sui video veri | nel gate di confronta.py | ✅ adee4660 |
| 7 | pila di 3 fotogrammi nel modello | ms sul Pi + metriche punto 6 | ⏳ 2666c805 dati (10232 fotogrammi precedenti), allenamento in coda |
| 8 | behavioral cloning (freno, poi sterzo) con la segmentazione come ingresso | rigioco vs Daniele | ✅ ab284534: a parità di velocità AUC 0,54 → non va in ombra; serve allenare sulle frenate col perché = ostacolo |

Rimandato a dopo la prova del modello sul Pi: [[TODO_sterzo_speed_policy.md]] (agents/piani/).

Pagina per Daniele: https://claude.ai/artifact/HbA78phHWsfiRRnTRmuVW6 (mondo virtuale di test e apprendimento)
