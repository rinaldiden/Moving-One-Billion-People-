# Avantreno Asmile — simulatore del fuso di sterzo (24/12/2026)

Domanda di Daniele (23/12): oggi l'asse è a incidenza negativa di un clic (6–7°) con la ruota 60 mm dietro l'asse;
il baricentro è troppo avanti e in frenata forte si impunta. Si può specchiare (ruota davanti, angolo positivo come le
bici, spunto dalla 2CV) e tenere il pilota che si piega verso l'interno della curva?

## File
- `geom.py`: cinematica 3D (Rodrigues attorno all'asse del perno, impronta = punto più basso del cerchio ruota).
  Telaio rigido tadpole: l'assetto cambia solo perché le impronte salgono/scendono sterzando.
- `geom.js`: stessa matematica per la pagina. `test_js_py.sh` controlla che JS e PY diano gli stessi numeri.
- `test_geom.py`: 5 casi noti (avancorsa della forcella 700c, effetto KPI, incidenza → telaio che piega fuori, ruote che
  si piegano verso il centro curva come la 2CV, Asmile di oggi).
- `avantreno.src.html` + `build.py` → `avantreno.html` (pubblicata: https://claude.ai/artifact/QjxAiYNyXgBDG1dSNFBKUh).

## Numeri (R 266, carreggiata 926, passo 1150, perno→ruota 63 mm; valori a 30° di sterzo medio)

| config. | avancorsa | impronta vs asse | br. a terra | telaio | ruote int/est |
|---|---|---|---|---|---|
| Oggi (−6,5°, ruota −60) | +30 | −60 | +63 | +0,43° dentro | −3,9° / +2,8° (verso fuori) |
| Specchio puro (+6,5°, +60) | **−30** (sterzo instabile) | +60 | +63 | −0,48° | +3,9° / −2,8° |
| Bici (18°, +45) | +39 | +43 | +63 | −1,18° | +10,7° / −7,5° (verso dentro) |
| Bici + perno 13° (16°, +40, KPI 13°) | +35 | +35 | +6 | −0,47° | +11,7° / −5,4° |

## Cosa dicono
1. Telaio rigido: il rollio dalla geometria è sotto ~1°, impercettibile. Con incidenza negativa piega dentro, con
   positiva piega fuori: è il segno di incidenza × braccio a terra. Il pilota piegato dentro la curva vuole un telaio
   che si inclina (parallelogramma tipo MP3 o attivo), non un angolo dell'asse.
2. Le RUOTE invece si piegano tanto: con incidenza positiva verso il centro curva (2CV 4° → 9°30′), oggi verso fuori.
3. Frenata: impronta da −60 a +35/+45 mm → b +95/105 mm → con h 730 e b 300 (stime) da 0,41 g a ~0,54 g.
4. Specchio puro = avancorsa negativa. Serve incidenza 14–18° con ruota +35/+45 (ricetta forcella).
5. KPI ~12–14° porta il braccio a terra vicino a zero con 63 mm perno→ruota: freni che non tirano lo sterzo.
   Attenzione: con KPI alto l'avancorsa della ruota esterna cala molto a sterzo pieno (3 mm a 30°).

## Da misurare sul mezzo vero (stime nei cursori)
- altezza e posizione del baricentro con pilota (pesata davanti/dietro + inclinazione), angolo vero del clic, foro nuovo.
- geometria aggiornata dal Fusion «Asmile» (il bridge era bloccato il 23/12 notte: da rileggere).
