# Asmile v1.2.11 — da fare

1. **Asmile comanda la velocita' della sterzata** (<= 20 gradi/s), piu' bassa quando basta a spostare la traiettoria (Daniele 19/12).
   Oggi la velocita' la decide solo il servizio dello sterzo (profilo fisso, tetto duro 20 gradi/s dalla v1.2.10). Cambia il canale
   delle richieste Asmile -> sterzo: serve la **catena intera** (D035, skill asmile-capo §7 punto 10) sul mock prima della firma.
