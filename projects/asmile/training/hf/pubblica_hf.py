#!/usr/bin/env python3
"""pubblica_hf.py — tutto il training di ASMILE su Hugging Face (Daniele 02/12: "mettiamo su HF tutto quello che stiamo facendo
sul training di Asmile, dalla depth a tutto il resto"). Asmile = il modello che guida a bordo; il maestro (Mac) allena Asmile.

Due repository PRIVATI dell'account rinaldiden (dentro ci sono strade di Tirano con persone riconoscibili e immagini da
internet con licenza non commerciale: pubblici solo se Daniele lo decide):
  - modello  rinaldiden/asmile        : ONNX in uso e candidati, configurazioni, codice di allenamento, risultati ed esami
  - dataset  rinaldiden/asmile-dati   : esame del metro, coppie stereo con le distanze, (con --tutto) segmentazione e internet
I file si caricano dai loro posti (niente copie su disco). Si rilancia dopo ogni allenamento: carica solo cio' che cambia.
Uso: ~/.asmile_depth_venv/bin/python training/hf/pubblica_hf.py [--tutto] [--solo-modello]
"""
import argparse, glob, json, os, time
from huggingface_hub import HfApi

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
PI = os.path.expanduser("~/.asmile_seg_models/pi")
REPO_M, REPO_D = "rinaldiden/asmile", "rinaldiden/asmile-dati"

MODELLI = ["asmile_seg_ddrnet23slim_512x288_61cl_round2_int8.onnx", "asmile_seg_ddrnet23slim_512x288_61cl_round2_fp32.onnx",
           "asmile_seg_ddrnet23slim_512x288_61cl_distanza_B4_int8.onnx", "asmile_piccolino_stereo_leggero.onnx",
           "asmile_piccolino_stereo_A.onnx"]
CODICE = ["training/segmentation/modello_pi/*.py", "training/segmentation/modello_pi/*.json", "training/segmentation/modello_pi/*.sh",
          "training/segmentation/internet/*.py", "training/segmentation/internet/*.json", "training/segmentation/dataset_corridoio/*.py",
          "training/depth/esame_metro.py", "training/depth/stima_montaggio.py", "training/depth/allineamento_stereo.py",
          "training/depth/ritocca_rettifica.py", "training/depth/taratura_metro_001_20261202.py",
          "training/virtuale/video_piccolino.py", "training/virtuale/confronto_piccolino.py",
          "pi/autonomous/piccolino/*.py", "pi/autonomous/montaggio.py", "pi/autonomous/seg_ombra/servizio.py",
          "config/montaggio_camera_001.json", "config/epoche_camera_001.json", "config/avoid_collision_001.json",
          "config/soglie_attuazione_001.json", "config/policy_001.json", "logger/depth/calib_asmile-001.json",
          "ROADMAP.md", "agents/piani/prova_sterzo_curva_sx_20261203.md", "agents/rapporti/internet_classi_deboli_20261202.md"]


def scheda():
    esame = os.path.join(ASM, "training", "depth", "esame_metro_ultimo.md")
    righe = open(esame).read() if os.path.exists(esame) else "_(esame non ancora fatto sull'ultima versione)_"
    stato = open(os.path.join(ASM, "ROADMAP.md")).read().split("## Dove siamo", 1)[-1].split("\n## ", 1)[0]
    return f"""---
license: other
tags: [autonomous-driving, bicycle, stereo-depth, semantic-segmentation, raspberry-pi, accessibility]
---
# Asmile — la guida autonoma che democratizza la libertà di movimento

**Asmile** è il modello che guida a bordo della bici (Raspberry Pi 5, due camere OV9281 a 20 cm): vede con le DUE camere,
sa cosa sono le cose (61 classi) e a che distanza, e decide freno e sterzo. Lo allena **il maestro**: i modelli grandi sul
Mac (SAM 3 per le classi, la stereo tarata col metro per le distanze, il perché delle frenate di Daniele).
Progetto: Moving One Billion People — mobilità autonoma per Persone che non possono guidare da sole.

## Dove siamo
{stato}

## Esame fisso del metro (depth)
Cinque distanze misurate col metro da Daniele (1,69-11,85 m) su fotogrammi mai visti in allenamento
(`dati: esame_metro_001_20261202`, codice `training/depth/esame_metro.py`).

{righe}

## File
- `modelli/` — ONNX: segmentazione in uso (round2, INT8 ~150 ms sul Pi 5), candidati depth (Asmile stereo leggero).
- `codice/` — allenamento, esami, modulo degli oggetti nel corridoio, configurazioni e calibrazione di #001.
- `risultati/` — risultati e confronti di ogni allenamento.
Aggiornato: {time.strftime("%Y-%m-%d %H:%M")} (training/hf/pubblica_hf.py).
"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tutto", action="store_true"); ap.add_argument("--solo-modello", action="store_true")
    a = ap.parse_args()
    api = HfApi()
    api.create_repo(REPO_M, private=True, exist_ok=True)
    api.create_repo(REPO_D, repo_type="dataset", private=True, exist_ok=True)
    ops = []
    from huggingface_hub import CommitOperationAdd
    for m in MODELLI:
        p = os.path.join(PI, m)
        if os.path.exists(p):
            ops.append(CommitOperationAdd(f"modelli/{m}", p))
    for pat in CODICE:
        for p in glob.glob(os.path.join(ASM, pat)):
            ops.append(CommitOperationAdd(f"codice/{os.path.relpath(p, ASM)}", p))
    for p in glob.glob(os.path.join(PI, "runs", "*", "risultati.json")) + glob.glob(os.path.join(PI, "runs", "*", "confronto.json")):
        ops.append(CommitOperationAdd(f"risultati/{os.path.basename(os.path.dirname(p))}/{os.path.basename(p)}", p))
    ops.append(CommitOperationAdd("README.md", scheda().encode()))
    api.create_commit(REPO_M, operations=ops, commit_message=f"Asmile: modelli, codice e risultati ({time.strftime('%Y-%m-%d %H:%M')})")
    print(f"{REPO_M}: {len(ops)} file", flush=True)
    if a.solo_modello:
        return
    api.upload_folder(repo_id=REPO_D, repo_type="dataset", folder_path=os.path.join(ASM, "logger", "depth", "esame_metro_001_20261202"),
                      path_in_repo="esame_metro_001_20261202", commit_message="esame fisso del metro (5 punti, Daniele 02/12)")
    readme = ("# asmile-dati — i dati con cui il maestro allena Asmile\n\n"
              "- `esame_metro_001_20261202/`: fotogrammi grezzi delle due camere di #001 + 5 distanze misurate col metro (esame della depth).\n"
              "- `distanza_stereo_v2/`: coppie rettificate 512x288 (img = riferimento, imgB = altra camera) + distanze della stereo tarata col "
              "metro (dist, uint16 mm, 256x144, mediana per cella), calib dell'epoca di ogni sessione. indice.jsonl.\n"
              "- `segmentazione/` (se presente): dataset corridoio con etichette SAM 3 + regole di Daniele.\n"
              "- `internet/` (se presente): immagini da Mapillary/sidewalk-semantic/COCO convertite nella visuale di #001 — "
              "LICENZE NON COMMERCIALI (CC BY-NC-SA / CC BY-NC): solo ricerca.\n\nPRIVATO: strade con persone riconoscibili.\n")
    api.upload_file(path_or_fileobj=readme.encode(), path_in_repo="README.md", repo_id=REPO_D, repo_type="dataset", commit_message="scheda")
    # coppie stereo: cartella grande di file piccoli -> upload_folder in un commit (resumibile rilanciando)
    api.upload_folder(repo_id=REPO_D, repo_type="dataset", folder_path=os.path.join(PI, "dataset_distanza_v2"),
                      path_in_repo="distanza_stereo_v2", commit_message="coppie stereo + distanze della stereo tarata col metro")
    print(f"{REPO_D}: esame + distanza_stereo_v2", flush=True)
    if a.tutto:
        api.upload_folder(repo_id=REPO_D, repo_type="dataset", folder_path=os.path.join(PI, "internet"), path_in_repo="internet",
                          ignore_patterns=["_scaricati/*"], commit_message="immagini da internet nella visuale di #001 (licenze NC)")
        d = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio")
        api.upload_folder(repo_id=REPO_D, repo_type="dataset", folder_path=d, path_in_repo="segmentazione",
                          allow_patterns=["img/**", "lab/**", "*.jsonl", "*.csv", "*.json"], commit_message="dataset segmentazione (SAM 3 + regole di Daniele)")
        print(f"{REPO_D}: internet + segmentazione", flush=True)


if __name__ == "__main__":
    main()
