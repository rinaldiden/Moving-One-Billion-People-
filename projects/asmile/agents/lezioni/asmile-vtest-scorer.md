# Lezioni di asmile-vtest-scorer

Scritte da palla.py (VETO dei critici + bilanci giusto/sbagliato). Leggile prima di ogni lavoro.

- 2026-12-26 GIUSTO (`agents/prove/verifica_sterzo_20261226`): strato B scritto e provato sui 3 giri (strato_b.py + test_verifica_sterzo.py, 12 s): fallisce 22/12 e 26/12, passa 24/12; ho scoperto che il centro dello sterzo nel log 26/12 (8192) non e' dove sta il manubrio dritto (~10500), quindi centro dal manubrio a >2 m/s
- 2026-12-26 SBAGLIATO (`agents/prove/verifica_sterzo_20261226`): il 'muso 55-60 gradi' del 22/12 non si riproduce (giro_chiuso_sterzo oggi dà 26,5); il muso da encoder non separa i giri (37 vs 41 gradi); le soglie (25% giuste, 0 verso sbagliato) sono tarate su un solo giro buono; per il 24/12 17:26 mancano i sensors (buco hub 17:12-18:13) quindi niente muso ne' giroscopio; mani contro = 45-50% su tutti e tre i giri, non discrimina
