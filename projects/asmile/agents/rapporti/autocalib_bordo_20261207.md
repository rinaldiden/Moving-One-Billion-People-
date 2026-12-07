# Autocalibrazione a bordo — proposta (07/12/2026, da promuovere: capo + asmile-calib + asmile-calib-critico)

**Perché (Daniele 07/12: "è per questo che dobbiamo creare py per autocalibrazione a bordo"):** dopo il rimontaggio del
logger02 sulla bici le due camere si sono mosse di +2,8 px in verticale (calibrazione 06/12: <0,4 px). Le distanze sui
marker non ne risentono (usano solo l'orizzontale), la depth densa sì: nel video del giro era quasi vuota. Nessun tabellone
l'avrebbe visto: l'ha visto solo una misura sul giro.

## Provato sul giro 20261207_152309 (logger02, calib 20261206)
1. **Scarto verticale (pitch/roll relativi): FUNZIONA.** SIFT sulle coppie rettificate, modello dy = a + b·x + c·y:
   +2,81 px (+0,19 sul lato, 0 in altezza), 12.616 punti, residuo 0,23 px. Correzione: B spostata di dy prima dell'SGBM.
   Codice: `logger02/depth_giro.py` (`misura_dy`, `--dy auto`).
2. **Scala dall'altezza camere sul piano strada: funziona da vicino.** 2-5,5 m: 0,705 m (metro 0,712). Oltre 7 m il piano
   si confonde con muri/marciapiedi: va fatto solo sui pixel strada (segmentazione).
3. **Convergenza (yaw) dalle montagne: NON funziona ancora.** Le cose a km dovrebbero dare disparità ~0,1 px; danno un
   picco a −1,2/−1,4 px (più negativo a destra), che contraddice marker e strada. Sospetto: sfasamento A/B in curva
   (1-2 ms spostano le cose lontane) o lente estrapolata in alto. Prossimo test: solo tratti dritti (giroscopio A ≈ 0),
   poi encoder/ruota BLE (punto fermo che si avvicina di quanto avanzi, lezione 10/11).
4. SGBM a mezza risoluzione, blocco 7, unicità 5: 90% di punti validi nella metà bassa (58% a piena, blocco 5).

## Come lo vedo a bordo
- Gira sui primi minuti di ogni giro: sul Mac per i logger (dopo lo scarico), sul Pi per Asmile.
- Corregge da solo SOLO lo scarto verticale (sopra 0,5 px avvisa); convergenza e scala: avvisa e basta finché il test 3 non passa.
- Mai sovrascrivere la calibrazione di fabbrica: correzione per sessione nel registro (`logger/depth/registro_calib.json`).
- Giudice: depth per zona 3x3 e per distanza 1-20 m (marker/strada), mai l'RMS. Test: mock con montaggio rovinato apposta
  (B ruotata 0,1-0,5°) → lo script deve ritrovare l'errore.
