# Arduino UNO Q 4 GB al posto del Pi 5 — esito (17/12)

Esito: **NO per #001**. Va bene solo come banco di misura, senza attuatori.

- Calcolo: il QRB2210 (4× Cortex-A53, niente NPU usabile) è 4-10 volte più lento del Pi 5. La catena camera->decisione arriverebbe a ~850 ms, contro i ~180 ms di oggi.
- Camere: ufficialmente solo IMX219 tramite la Media Carrier; le nostre due OV9281 sincronizzate non sono supportate.
- Hardware: GPIO lato Linux a 1,8 V, una sola USB-C.
- Sicurezza: non regge i requisiti di bordo (dettagli solo in locale).

Rapporti completi (inventario #001, scheda, calcolo, sicurezza, parere Fonderia): in locale, fuori da git.
Seguito: Fonderia hw 15k (scheda nostra, D045).
