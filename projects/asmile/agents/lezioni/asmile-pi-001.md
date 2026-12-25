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
- 2026-12-24 GIUSTO: BLE: btmon passivo dal Mac (output in scratchpad, non sul Pi) ha catturato il telefono vero e provato la causa in 1 minuto: Pairing not supported = adattatore non bondable fuori finestra
- 2026-12-24 SBAGLIATO: btmon con pipe grep sul Pi perde le righe al timeout: catturare grezzo sul Mac e filtrare li'
- 2026-12-24 GIUSTO: sblocco I2C: prima letto il device tree vero (i2c@74000 senza scl-gpios = il kernel non manda i 9 clock) e pinctrl get (funzione I2C1 = a3 sul Pi 5, non a2 come nel brief): il codice ripristina la funzione LETTA all'avvio, mai una costante; datasheet INA219 (timeout SMBus 28 ms) = chi tiene SDA e' la MPU6050
- 2026-12-24 SBAGLIATO: test: limite 'un controllo del piedino al secondo' ritardava anche il caso errori_lunghi oltre i 3 s; il test sda_alta l'ha preso, corretto prima della consegna
- 2026-12-24 GIUSTO: indagine I2C: tabella di contingenza (tempo con/senza suono, motore senza suono, freno senza suono) invece della sola coincidenza; confronto del tasso di errori A RIPOSO fra boot = separa due fenomeni (cicalino vs MPU guasta per un boot intero); firma dei valori corrotti (byte basso 0xFF) ritrovata il 03/12
- 2026-12-24 SBAGLIATO: nella prima correlazione avevo contato la sirena come suono e nella seconda no (11 vs 12): unificare la definizione di 'suono' (bip + sirena) prima di dare i numeri
