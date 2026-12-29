"""26/12 (Daniele: «che non ricapiti più»): i file privati per git non arrivano mai su HF, neanche dentro codice/bordo_*.
Uso: ~/.asmile_depth_venv/bin/python training/hf/test_privati_hf.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pubblica_hf as P

R = P.vietati()
PRIVATI = ["codice/bordo_v1_2_8c/pi/autonomous/controllo_sterzo.py", "codice/bordo_v1_2_11/config/controllo_sterzo_001.json",
           "codice/bordo_v1_3_0/pi/autonomous/controllo_sterzo.py", "codice/bordo_v1_3_1/pi/autonomous/controllo_sterzo.py",
           "codice/bordo_v1_3_1/config/controllo_sterzo_001.json", "codice/bordo_v1_3_4a/pi/autonomous/controllo_sterzo.py",
           "codice/bordo_v1_3_4a/config/controllo_sterzo_001.json", "codice/pi/autonomous/controllo_sterzo.py",
           "codice/config/controllo_sterzo_001.json", "codice/deploy/firma/firma_versione.sh"]
PUBBLICI = ["codice/bordo_v1_3_0/pi/autonomous/asmile/__main__.py", "codice/bordo_v1_3_0/config/asmile_001.json", "codice/bordo_v1_3_1/pi/autonomous/asmile/riga_st.py", "codice/bordo_v1_3_4a/pi/autonomous/asmile/riga_st.py",
            "codice/training/virtuale/regole_asmile.py", "modelli/asmile_piccolino_stereo_d084_S3n.onnx", "README.md"]
ko = [f for f in PRIVATI if not P.privato_su_hf(f, R)] + [f for f in PUBBLICI if P.privato_su_hf(f, R)]
print("KO:", ko) if ko else print(f"ok: {len(PRIVATI)} privati riconosciuti, {len(PUBBLICI)} pubblici lasciati")
sys.exit(1 if ko else 0)
