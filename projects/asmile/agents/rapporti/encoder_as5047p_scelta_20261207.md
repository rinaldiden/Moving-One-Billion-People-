# Encoder sul motore sterzo #001 — scelta 07/12/2026

Domanda di Daniele: quale versione del breakout AS5047 (Amazon, AS5047P-TS_EK_AB 12 € / AS5047D 14 €), quali magneti, come si monta, oppure un encoder già assemblato stile Same Sky.

- **Scelta: AS5047P** (non la D). VESC fw 5.x lo legge in SPI (Sensor Port = AS5047 SPI). La P regge giri più alti e costa meno.
- **Magnete**: DIAMETRALE (poli sui lati, non sulle facce), NdFeB Ø6 × 2,5 mm, grado N35SH meglio di N35 (caldo del motore). È quello del kit ams (AS5000-MD6H-2). Distanza dal chip 1–2 mm, centrato ±0,3 mm. Esempio: DigiKey Radial Magnets 9049 (N35SH, 6×2,5).
- **Montaggio**: magnete in un portamagnete stampato sulla coda dell'albero Ø8 dietro la flangia; scheda su un cappuccio stampato avvitato alla flangia. Cavo corto schermato. Schema: `encoder_as5047p_montaggio_20261207.png`.
- **Cablaggio da forum (H1=CLK, H2=MISO, H3=CSn, MOSI a VDD)**: DA VERIFICARE su hw_60.h / pinout ufficiale prima di saldare (le fonti non sono d'accordo).
- **Same Sky AMT102-V**: incrementale (ABI). Ad ogni accensione cerca l'indice → il motore deve girare fino a 1 giro (~19° di manubrio con 1:18,75, ~32° con 1:11,25). Si infila sull'albero: serve una coda abbastanza lunga. Sconsigliato rispetto all'AS5047P assoluto. AMT22 (assoluto Same Sky) la VESC 5.02 non lo legge.

Fonti: forum VESC (vesc-project.com/node/950, /comment/3578), datasheet AS5047P di Infineon, kit ams AS5047P-TS-EK-AB su Farnell, DigiKey Radial Magnets 9049, Future Electronics AMT102-V.
