# Domanda di Daniele (15/12): allargare l'angolo visto da Asmile

Voglio aumentare l'angolo visto da Asmile senza complicare troppo e senza caricare troppo il Raspberry.
Alternative da valutare (tutte, più quelle migliori che trovate): due camere con angolo diverso, due camere
con assi divergenti, tre camere al posto di due, ecc. Voglio quella che COSTA MENO e MIGLIORA DI PIÙ l'angolo.
- obiettivo 210° (105° per parte dal dritto), 180° accettabile;
- NON perdere stima di profondità e risoluzione;
- NON allungare i tempi di segmentazione e depth a bordo;
- sincronizzazione semplice via software.

## Fatti di #001 oggi (misurati)
- 2x Inno-Maker CAM-MIPI9281RAW-V2 (OV9281, global shutter, mono, 1280x800, pixel 3 µm) su CAM0 e CAM1 del Pi 5
  (le uniche due porte CSI). Sincro software via timestamp (pi/camera/dual_cam_recorder.py).
- Calib logger/depth/calib_asmile-001.20261202.json: fx 1123 px a 1280 -> HFOV ~59°, VFOV ~39°; baseline 196,6 mm;
  camere a 828 mm da terra. Rettificata f~1312 px, f*B ~262 px*m a piena risoluzione.
- A bordo: depth SGBM su 640x400 (e ritagli), segmentazione DDRNet-23-slim int8 512x288 (61 classi).
  Tempi in strada: depth 69->106 ms (max 189), seg 94->170 ms, regole 64 ms; fotogramma->decisione p50 267 ms,
  max 423 ms; obiettivo D023 0,2 s. Il Pi è già al limite (agents/ricerche/bordo_snello/catena_veloce_20261214.md).
- Corridoio 1,30 m, oggetti fino a ~15 m. Bisogno già aperto (06/12): vedere ai lati i segmenti con velocità propria
  che possono entrare nel corridoio, tenerli d'occhio senza agire finché sono fuori.
- Pi 5: 1 porta PCIe (verificare se libera), USB3 x2.
