# Lezioni di asmile-pi-001

Scritte da palla.py (VETO dei critici + bilanci giusto/sbagliato). Leggile prima di ogni lavoro.

- 2026-11-12 GIUSTO (`agents/rapporti/L0.encoder_ruota_20261112.md`): Confermata la rotolata coi 3 candidati: gli altri due sono marcia (GPS 2.7-3.7 m/s), la spinta e' a 1 m/s con fermo prima e dopo
- 2026-11-12 GIUSTO (`agents/rapporti/L0.encoder_ruota_20261112.md`): Accel valutata con Delta-v per evento (1.012) invece del rapporto selezionato sul GPS, che e' distorto dal rumore
- 2026-11-12 GIUSTO (`agents/rapporti/L0.encoder_ruota_20261112.md`): Capito che il lag 0.0 dello script e' il fit causale 0.3 s che compensa il ritardo GPS
- 2026-11-12 SBAGLIATO (`agents/rapporti/L0.encoder_ruota_20261112.md`): Primo tentativo flusso ottico: ffmpeg senza -f h264/passthrough decodificava 3 frame su 10066; poi il flusso ottico non ha risolto il lag (NON VERIFICATO sotto 0.5 s)
- 2026-11-12 SBAGLIATO (`agents/rapporti/L0.encoder_ruota_20261112.md`): Segno del lag in b_accel_imu.py inizialmente ambiguo, corretto leggendo roll e rifacendo la prova con la convenzione dello script ufficiale
- 2026-12-17 GIUSTO (`agents/rapporti/uno_q_inventario_001_20261217.md`): Numeri di tempo presi dai registri di bordo del 16/12 (giro vero v1.2.8b) e non da stime; MAC/GFLOP calcolati dal file ONNX; ogni voce con fonte e NON VERIFICATO dove manca la misura
- 2026-12-17 GIUSTO (`agents/rapporti/uno_q_inventario_001_20261217.md`): Trovate 7 discrepanze doc-realta (encoder Briter vs AMT22+Arduino, freno 60 vs 50, buzzer GPIO5 vs 4, depth 15 Hz vs 4,3 decisioni/s, core, DEPLOY_LOG senza 8b, chip GPIO 0/4)
- 2026-12-17 SBAGLIATO (`agents/rapporti/uno_q_inventario_001_20261217.md`): #001 spento: niente free/top/pip list/lsusb, quindi RAM totale, CPU per core, versioni Python/numpy/opencv e USB completi NON VERIFICATI
- 2026-12-17 SBAGLIATO (`agents/rapporti/uno_q_inventario_001_20261217.md`): ms separati per i comparti 3-7 non esistono sul Pi (solo 'regole' in blocco); il registro carico copre tutta la sessione, non un giro per volta; pochi campioni di frenata (33-35) per la latenza al freno; nome esatto del deploy di domani non confermato
