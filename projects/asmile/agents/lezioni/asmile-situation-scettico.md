# Lezioni di asmile-situation-scettico

Scritte da palla.py (VETO dei critici + bilanci giusto/sbagliato). Leggile prima di ogni lavoro.

- 2026-11-25 GIUSTO (`training/set_manovre/perche_frenate_001_20261125.csv`): Rifatti i fotogrammi dei 7 casi certi: 5 veri su 7
- 2026-11-25 SBAGLIATO (`training/set_manovre/perche_frenate_001_20261125.csv`): Avrei dovuto contare prima quante curve alta della regola sbagliano (4/9) e cercare i casi con due motivi
- 2026-12-03 GIUSTO (`training/perception_pipeline/registro_situazioni.py`): rilanciare con python3.14 (numpy) e confrontare file; guardare i fotogrammi del seg_left.mp4 per le classi piccole (animale)
- 2026-12-03 SBAGLIATO (`training/perception_pipeline/registro_situazioni.py`): avrei dovuto controllare prima la regola 'vicino = posizione nel fotogramma' che nei vicoli stretti scambia lontano per vicino; i numeri solidi sono un massimo
- 2026-12-03 GIUSTO (`training/perception_pipeline/registro_situazioni.py`): ricontrollare coi dati sorgente: stop (linea+v~0) e gruppi (4-9 persone) reali; box minimo verificabile da box_h_px
- 2026-12-03 SBAGLIATO (`training/perception_pipeline/registro_situazioni.py`): non avevo previsto che un_evento con episodi lunghi inghiotte eventi brevi: guardare la durata massima degli episodi
