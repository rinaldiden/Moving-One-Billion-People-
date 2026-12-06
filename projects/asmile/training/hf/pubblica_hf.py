#!/usr/bin/env python3
"""pubblica_hf.py — tutto il training di ASMILE su Hugging Face (Daniele 02/12: "mettiamo su HF tutto quello che stiamo facendo
sul training di Asmile, dalla depth a tutto il resto"). Asmile = il modello che guida a bordo; il maestro (Mac) allena Asmile.

UN SOLO repository PRIVATO rinaldiden/asmile con tutti gli stack (Daniele 02/12: "un repo singolo asmile con tutti i vari
stack"): modelli/ (ONNX), codice/ (allenamento, esami, bordo, config, calib), dati/ (esame del metro, coppie stereo con le
distanze, con --tutto la segmentazione), risultati/. MAI le immagini da internet con licenza non commerciale (Daniele 02/12:
"lascia fuori immagini non commerciali da HF"). Privato: strade di Tirano con persone riconoscibili.
I file si caricano dai loro posti (niente copie su disco). Si rilancia dopo ogni allenamento: carica solo cio' che cambia.
Uso: ~/.asmile_depth_venv/bin/python training/hf/pubblica_hf.py [--tutto] [--solo-modello]
"""
import argparse, glob, json, os, re, time
from huggingface_hub import HfApi

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
PI = os.path.expanduser("~/.asmile_seg_models/pi")
REPO_M = REPO_D = "rinaldiden/asmile"   # repository unico

MODELLI = ["asmile_seg_ddrnet23slim_512x288_61cl_round2_int8.onnx", "asmile_seg_ddrnet23slim_512x288_61cl_round2_fp32.onnx",
           "asmile_seg_ddrnet23slim_512x288_61cl_distanza_B4_int8.onnx", "asmile_piccolino_stereo_leggero.onnx", "asmile_piccolino_stereo_fine4.onnx", "asmile_piccolino_stereo_fine4_v3d.onnx",
           "asmile_piccolino_stereo_A.onnx"]
CODICE = ["training/segmentation/modello_pi/*.py", "training/segmentation/modello_pi/*.json", "training/segmentation/modello_pi/*.sh",
          "training/segmentation/internet/*.py", "training/segmentation/internet/*.json", "training/segmentation/dataset_corridoio/*.py",
          "training/depth/esame_metro.py", "training/depth/stima_montaggio.py", "training/depth/allineamento_stereo.py",
          "training/depth/ritocca_rettifica.py", "training/depth/taratura_metro_001_20261202.py",
          "training/virtuale/video_piccolino.py", "training/virtuale/confronto_piccolino.py",
          "pi/autonomous/asmile/*.py", "config/asmile_001.json", "deploy/deploy_asmile_001_20261203.sh",
          "pi/autonomous/piccolino/*.py", "pi/autonomous/montaggio.py", "pi/autonomous/seg_ombra/servizio.py",
          "config/montaggio_camera_001.json", "config/epoche_camera_001.json", "config/avoid_collision_001.json",
          "config/soglie_attuazione_001.json", "config/policy_001.json", "logger/depth/calib_asmile-001.json",
          "ROADMAP.md", "agents/piani/prova_sterzo_curva_sx_20261203.md", "agents/rapporti/internet_classi_deboli_20261202.md",
          # 06/12 (Daniele: "push anche su git e HF"): regole deterministiche in cima ad Asmile + corridoio + tracce + copia veloce
          "training/virtuale/regole_asmile.py", "training/virtuale/tracce_asmile.py", "training/virtuale/asmile_nuovo.py",
          "training/virtuale/video_asmile_nuovo.py", "training/virtuale/risultati_asmile_nuovo*.json",
          "training/freno/regole_da_daniele.py", "training/freno/regole_da_daniele.json", "training/freno/regole_da_daniele.md",
          "training/traiettoria/corridoio_due_letture.py", "training/traiettoria/corridoio_curva.py",
          "training/traiettoria/sterzo_curvatura_001.json", "training/perception_pipeline/maestro_video.py",
          "training/perception_pipeline/knowledge/*.json", "training/segmentation/copia_veloce/*.py",
          "training/segmentation/copia_veloce/*.md", "training/segmentation/copia_veloce/*.csv",
          "agents/rapporti/REGOLE_DANIELE_dal_maestro_20261205.md", "agents/rapporti/correzioni_daniele_114254/README.md",
          "agents/rapporti/proposta_regole_asmile_bordo_20261205.md"]

# SICUREZZA FIRST (Daniele 03/12: "sui repo nessun indirizzo deve comparire"): un file di codice con indirizzi IP privati o
# Tailscale, password o sudo con password, chiavi o token NON si carica (il caricamento si ferma e dice dove).
SEGRETI = re.compile(r"((?<![\d.])(192\.168|10\.\d{1,3}|172\.(1[6-9]|2\d|3[01])|100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.\d{1,3}\.\d{1,3}(?![\d.]))"
                     r"|echo \S+ *\| *sudo|tskey-|hf_[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|PRIVATE KEY", re.I)


def controlla_segreti(path):
    try:
        for i, l in enumerate(open(path, errors="ignore"), 1):
            if SEGRETI.search(l):
                return f"{os.path.relpath(path, ASM)}:{i}"
    except (OSError, UnicodeDecodeError):
        pass
    return None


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
- `dati/` — esame del metro, coppie stereo con le distanze, segmentazione (SAM 3 + regole di Daniele). Niente immagini con licenza non commerciale.
- `risultati/` — risultati e confronti di ogni allenamento.
Aggiornato: {time.strftime("%Y-%m-%d %H:%M")} (training/hf/pubblica_hf.py).
"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tutto", action="store_true"); ap.add_argument("--solo-modello", action="store_true")
    a = ap.parse_args()
    api = HfApi()
    api.create_repo(REPO_M, private=True, exist_ok=True)
    ops = []
    from huggingface_hub import CommitOperationAdd
    for m in MODELLI:
        p = os.path.join(PI, m)
        if os.path.exists(p):
            ops.append(CommitOperationAdd(f"modelli/{m}", p))
    sporchi = []
    for pat in CODICE:
        for p in glob.glob(os.path.join(ASM, pat)):
            if (dove := controlla_segreti(p)):
                sporchi.append(dove); continue
            ops.append(CommitOperationAdd(f"codice/{os.path.relpath(p, ASM)}", p))
    if sporchi:
        raise SystemExit("STOP sicurezza: indirizzi/password/chiavi in " + ", ".join(sporchi) + " -> togliere prima di pubblicare")
    for p in glob.glob(os.path.join(PI, "runs", "*", "risultati.json")) + glob.glob(os.path.join(PI, "runs", "*", "confronto.json")):
        ops.append(CommitOperationAdd(f"risultati/{os.path.basename(os.path.dirname(p))}/{os.path.basename(p)}", p))
    ops.append(CommitOperationAdd("README.md", scheda().encode()))
    api.create_commit(REPO_M, operations=ops, commit_message=f"Asmile: modelli, codice e risultati ({time.strftime('%Y-%m-%d %H:%M')})")
    print(f"{REPO_M}: {len(ops)} file", flush=True)
    if a.solo_modello:
        return
    api.upload_folder(repo_id=REPO_M, folder_path=os.path.join(ASM, "logger", "depth", "esame_metro_001_20261202"),
                      path_in_repo="dati/esame_metro_001_20261202", commit_message="dati: esame fisso del metro (5 punti, Daniele 02/12)")
    api.upload_folder(repo_id=REPO_M, folder_path=os.path.join(PI, "dataset_distanza_v2"), path_in_repo="dati/distanza_stereo_v2",
                      commit_message="dati: coppie stereo + distanze della stereo tarata col metro")
    print(f"{REPO_M}: dati/esame + dati/distanza_stereo_v2", flush=True)
    if a.tutto:                       # segmentazione (SAM 3 + regole di Daniele); le immagini da internet NC restano fuori
        d = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio")
        api.upload_folder(repo_id=REPO_M, folder_path=d, path_in_repo="dati/segmentazione",
                          allow_patterns=["img/**", "lab/**", "*.jsonl", "*.csv", "*.json"], commit_message="dati: segmentazione (SAM 3 + regole di Daniele)")
        print(f"{REPO_M}: dati/segmentazione", flush=True)


if __name__ == "__main__":
    main()
