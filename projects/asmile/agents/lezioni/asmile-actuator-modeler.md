# Lezioni di asmile-actuator-modeler

Scritte da palla.py (VETO dei critici + bilanci giusto/sbagliato). Leggile prima di ogni lavoro.

- 2026-12-19 GIUSTO (`/Users/danielerinaldi/asmile_sicurezza_privata/albero_v1_2_11_modifiche/sterzo/ESITO.md`): punti 1,2,3,17 con test 27/27 nuovi, stessi falliti vecchi della base, rigioco 18:05 e 14:46, catena intera VERDE 2/2 sul VESC finto, pyflakes 0
- 2026-12-19 SBAGLIATO (`/Users/danielerinaldi/asmile_sicurezza_privata/albero_v1_2_11_modifiche/sterzo/ESITO.md`): prima versione del verso troppo larga (segno invertito a -3,8: preso dai test di base); harness di catena: socket troppo lungo e monotonic per processo sul Mac (corretto con orologio da parete)
- 2026-12-24 GIUSTO (`projects/asmile/agents/rapporti/stima_angolo_sterzo_senza_encoder_20261224.md`): Dati veri di #001 (14 blocchi in moto, leave-one-file-out), tre insiemi PURO/CIRC/ANOM per non mescolare zeri circolari; errore misurato per fascia di velocita' e angolo, shortfall al finecorsa invece della sola mediana; casi veri 23/12 + iniezione di slittamenti; buco dati dichiarato (sterzo grande quasi solo da fermo, nulla > 2 m/s a >= 40 gradi)
- 2026-12-24 SBAGLIATO (`projects/asmile/agents/rapporti/stima_angolo_sterzo_senza_encoder_20261224.md`): Prima cache npz da 1,5 GB che ha riempito il disco (tolta, rilette in 30 s senza cache); all'inizio avevo scartato i file con orologio finto 30/10 e perso quasi tutti i giri: data ricostruita da mtime (verificata solo su 2 file); sed -i su macOS senza ''
