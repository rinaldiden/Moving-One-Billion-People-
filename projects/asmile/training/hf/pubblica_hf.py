#!/usr/bin/env python3
"""pubblica_hf.py — tutto il training di ASMILE su Hugging Face (Daniele 02/12: "mettiamo su HF tutto quello che stiamo facendo
sul training di Asmile, dalla depth a tutto il resto"). Asmile = il modello che guida a bordo; il maestro (Mac) allena Asmile.

UN SOLO repository rinaldiden/asmile (PUBBLICO dal 06/12, Daniele) con tutti gli stack (Daniele 02/12: "un repo singolo asmile con tutti i vari
stack"): modelli/ (ONNX), codice/ (allenamento, esami, bordo, config, calib), dati/ (esame del metro, coppie stereo con le
distanze, con --tutto la segmentazione), risultati/. MAI le immagini da internet con licenza non commerciale (Daniele 02/12:
"lascia fuori immagini non commerciali da HF"). Privato: strade di Tirano con persone riconoscibili.
I file si caricano dai loro posti (niente copie su disco). Si rilancia dopo ogni allenamento: carica solo cio' che cambia.
Uso: ~/.asmile_depth_venv/bin/python training/hf/pubblica_hf.py [--tutto] [--solo-modello]
"""
import argparse, glob, json, os, re, shutil, time
from huggingface_hub import HfApi

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
PI = os.path.expanduser("~/.asmile_seg_models/pi")
REPO_M = REPO_D = "rinaldiden/asmile"   # repository unico

MODELLI = ["asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8.onnx", "asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_fp32.onnx",  # v1 (06/12)
           "asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_export.json",
           "asmile_seg_ddrnet23slim_512x288_61cl_round2_int8.onnx", "asmile_seg_ddrnet23slim_512x288_61cl_round2_fp32.onnx",
           "asmile_seg_ddrnet23slim_512x288_61cl_distanza_B4_int8.onnx", "asmile_piccolino_stereo_leggero.onnx", "asmile_piccolino_stereo_fine4.onnx", "asmile_piccolino_stereo_fine4_v3d.onnx",
           "asmile_piccolino_stereo_A.onnx",
           # 10/12 v1.2 (Daniele: "push su git e su hf della nuova release"): visione dal maestro M3 + c1 con la coda veloce
           "bordo_snello/chirurgia/asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx",
           "bordo_snello/chirurgia/asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8_nhwc_rs.onnx",
           "asmile_piccolino_stereo_fine4_v3d_veloce.onnx",      # 18/12: distanza veloce della v1.2.7-1.2.8 (stessi pesi, -47% calcolo)
           "asmile_piccolino_stereo_d084_S3n.onnx"]              # 26/12: rete stereo piccola S3n della v1.3.0 (D090, dopo il deploy)
# 29/12: dentro sterzo_asmile.py della v1.3.4a c'e' il canale della PILOTA (flag, gruppi, socket): non si pubblica (sicurezza); resta quello della v1.3.1
ESCLUSI_BORDO = ["pi/steering/sterzo_asmile.py"]
MODELLI_PACCHETTO = ["asmile_seg_s4m_e374_v5_stopmask09.onnx"]
CODICE = ["training/segmentation/modello_pi/*.py", "training/segmentation/modello_pi/*.json", "training/segmentation/modello_pi/*.sh",
          "training/segmentation/internet/*.py", "training/segmentation/internet/*.json", "training/segmentation/dataset_corridoio/*.py",
          "training/depth/esame_metro.py", "training/depth/stima_montaggio.py", "training/depth/allineamento_stereo.py",
          "training/depth/ritocca_rettifica.py", "training/depth/taratura_metro_001_20261202.py",
          "training/virtuale/video_piccolino.py", "training/virtuale/confronto_piccolino.py",
          "pi/autonomous/asmile/*.py", "config/asmile_001.json",
          "pi/autonomous/piccolino/*.py", "pi/autonomous/montaggio.py", "pi/autonomous/seg_ombra/servizio.py",
          "config/montaggio_camera_001.json", "config/epoche_camera_001.json", "config/avoid_collision_001.json",
          "config/soglie_attuazione_001.json", "config/policy_001.json", "logger/depth/calib_asmile-001.json",
          "ROADMAP.md", "agents/piani/prova_sterzo_curva_sx_20261203.md", "agents/rapporti/internet_classi_deboli_20261202.md",
          # 06/12 (Daniele: "push anche su git e HF"): regole deterministiche in cima ad Asmile + corridoio + tracce + copia veloce
          "COMPARTI.md", "training/virtuale/esclusioni_daniele.py", "training/virtuale/misura_stop_l1.py",
          "training/virtuale/regole_asmile.py", "training/virtuale/tracce_asmile.py", "training/virtuale/asmile_nuovo.py",
          "training/virtuale/video_asmile_nuovo.py", "training/virtuale/risultati_asmile_nuovo*.json",
          "training/freno/regole_da_daniele.py", "training/freno/regole_da_daniele.json", "training/freno/regole_da_daniele.md",
          "training/traiettoria/corridoio_due_letture.py", "training/traiettoria/corridoio_curva.py",
          "training/traiettoria/sterzo_curvatura_001.json", "training/perception_pipeline/maestro_video.py",
          "training/perception_pipeline/knowledge/*.json", "training/segmentation/copia_veloce/*.py",
          "training/segmentation/copia_veloce/*.md", "training/segmentation/copia_veloce/*.csv",
          "agents/rapporti/REGOLE_DANIELE_dal_maestro_20261205.md", "agents/rapporti/correzioni_daniele_114254/README.md",
          
          "training/virtuale/asmile_v1_ombra.py", "training/virtuale/ferma_asmile.py", "training/virtuale/esclusioni_daniele.py",
          "training/virtuale/correzioni_114254.json", "training/virtuale/parametri_congelati_20261206_sera.json", "config/corridoio_001.json"]

# 18/12 (Daniele: "aggiorna su HF il modello nuovo ... descrivi corretto lo stato dell'arte ... tieni traccia dell'evoluzione"):
# il codice di BORDO della release firmata piu' recente, preso dal pacchetto, SOLO visione/regole/corridoio/sterzo. Fuori di proposito
# (sicurezza non pubblica): firma, A/B, deploy, arbitro e riserva del freno, limiter, avoid collision, controlli all'accensione, scrittura.
RILASCIO = os.path.expanduser("~/asmile_rilasci/asmile-v1.3.4a/files"); BORDO_HF = "codice/bordo_v1_3_4a"   # 29/12 v1.3.4a (su #001, include 1.3.2 e 1.3.3); prima:   # 27/12 v1.3.1 (su #001); 26/12 v1.3.0; 22/12 v1.2.13; 19/12 v1.2.11; prima v1.2.8c
BORDO = ["pi/autonomous/asmile/*.py", "pi/autonomous/policy/*.py", "pi/autonomous/piccolino/*.py", "pi/autonomous/corridoio.py",
         "pi/autonomous/controllo_sterzo.py", "pi/autonomous/object_depth.py", "pi/autonomous/montaggio.py",
         "pi/steering/sterzo_asmile.py", "pi/steering/sterzo_loop_001.py", "pi/steering/sterzo_fluido_001_1a5.py",
         "pi/steering/buzzer_sterzo.py", "pi/steering/sterzo_calib.py", "pi/steering/sterzo_vel_d041.py", "training/virtuale/regole_asmile.py",
         "training/virtuale/tracce_asmile.py", "training/virtuale/asmile_nuovo.py", "training/traiettoria/*.py",
         "training/segmentation/modello_pi/*.json", "config/asmile_001.json", "config/corridoio_001.json", "config/policy_001.json",
         "config/soglie_attuazione_001.json", "config/epoche_sterzo_001.json", "config/epoche_camera_001.json",
         "config/montaggio_camera_001.json", "config/controllo_sterzo_001.json", "config/modello_attuatore_sterzo_001.json",
         "training/virtuale/guida_v1212.py", "training/virtuale/velocita_ruota.py"]          # 22/12: strato di guida v1.2.12-13
# 22/12 (Daniele: «pusha la nuova versione e gli errori della 12 così li abbiamo anche lì»): errori del giro v1.2.12, confronto con la
# v1.2.11, prova a giro chiuso, test, pattern/antipattern di guida
ERRORI_HF = "codice/errori_v1_2_12"
ERRORI = ["training/virtuale/v1_2_12_guida/ERRORI_GIRO_1222.md", "training/virtuale/v1_2_12_guida/confronto_v11_v12_1222.py",
          "training/virtuale/v1_2_12_guida/giro_chiuso_sterzo.py", "training/virtuale/v1_2_12_guida/test_guida_v1212.py",
          "training/virtuale/v1_2_12_guida/riassunto.json", "training/driving_patterns.md"]
TOGLIERE = ["codice/deploy/deploy_asmile_001_20261203.sh"]     # 18/12: script di deploy finito su HF il 03/12 -> via (Daniele: deploy mai su HF)

# 25/12 (capo): UNA sola lista dei percorsi privati per git E per HF. Su HF erano finiti controllo_sterzo.py e config/controllo_sterzo_*
# (bordo_v1_2_8c, _11, _13) mentre per git sono privati. Ogni file da caricare si confronta con percorsi_vietati.txt (stessi regex del
# pre-commit, percorso relativo alla radice del repo): se la lista manca il caricamento NON parte (fail-closed).
VIETATI_F = os.path.expanduser("~/asmile_sicurezza_privata/percorsi_vietati.txt")


def vietati():
    if not os.path.exists(VIETATI_F):
        raise SystemExit("STOP sicurezza: manca %s: senza la lista dei percorsi privati non si pubblica niente" % VIETATI_F)
    return [re.compile(r.strip()) for r in open(VIETATI_F) if r.strip() and not r.lstrip().startswith("#")]


def privato(rel, regole):
    """rel = percorso relativo a projects/asmile (anche dentro un pacchetto di rilascio, stesso albero)"""
    return any(x.search("projects/asmile/" + rel) or x.search(rel) for x in regole)


def privato_su_hf(f, regole):
    """26/12: un file GIA' su HF e' privato se lo e' il suo percorso d'origine: codice/<rel>, codice/bordo_*/<rel>, codice/errori_*/<nome>
    (cosi' i controllo_sterzo di bordo_v1_2_8c/_11/_13 si tolgono da soli, e ogni copia futura che la lista vieta)"""
    if not f.startswith("codice/"):
        return False
    rel = f[len("codice/"):]
    if re.match(r"(bordo|errori)_v[\w]+/", rel):
        rel = rel.split("/", 1)[1]
    return privato(rel, regole)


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
    ap.add_argument("--prova", action="store_true", help="elenca cosa caricherebbe e cosa toglierebbe, senza caricare")
    a = ap.parse_args()
    api = HfApi()
    api.create_repo(REPO_M, private=True, exist_ok=True)
    ops = []
    from huggingface_hub import CommitOperationAdd
    for m in MODELLI:
        p = os.path.join(PI, m)
        if os.path.exists(p):
            ops.append(CommitOperationAdd(f"modelli/{os.path.basename(m)}", p))
    # 29/12: modello di segmentazione della v1.3.3/1.3.4a (E374 v5), preso dal pacchetto installato (D090: solo dopo il deploy)
    for m in MODELLI_PACCHETTO:
        p = os.path.join(RILASCIO, "modelli", m)
        if os.path.exists(p):
            ops.append(CommitOperationAdd(f"modelli/{m}", p))
    sporchi = []; regole = vietati(); saltati = []
    for pat in CODICE:
        for p in glob.glob(os.path.join(ASM, pat)):
            if privato(os.path.relpath(p, ASM), regole):
                saltati.append(os.path.relpath(p, ASM)); continue
            if (dove := controlla_segreti(p)):
                sporchi.append(dove); continue
            ops.append(CommitOperationAdd(f"codice/{os.path.relpath(p, ASM)}", p))
    for pat in BORDO:
        for p in glob.glob(os.path.join(RILASCIO, pat)):
            if privato(os.path.relpath(p, RILASCIO), regole) or os.path.relpath(p, RILASCIO) in ESCLUSI_BORDO:
                saltati.append(os.path.relpath(p, RILASCIO)); continue
            if (dove := controlla_segreti(p)):
                sporchi.append(dove); continue
            ops.append(CommitOperationAdd(f"{BORDO_HF}/{os.path.relpath(p, RILASCIO)}", p))
    for pat in ERRORI:
        for p in glob.glob(os.path.join(ASM, pat)):
            if privato(os.path.relpath(p, ASM), regole):
                saltati.append(os.path.relpath(p, ASM)); continue
            if (dove := controlla_segreti(p)):
                sporchi.append(dove); continue
            ops.append(CommitOperationAdd(f"{ERRORI_HF}/{os.path.basename(p)}", p))
    if saltati:
        print("privati (percorsi_vietati.txt), NON caricati:", ", ".join(sorted(set(saltati))))
    if sporchi:
        raise SystemExit("STOP sicurezza: indirizzi/password/chiavi in " + ", ".join(sporchi) + " -> togliere prima di pubblicare")
    for p in glob.glob(os.path.join(PI, "runs", "*", "risultati.json")) + glob.glob(os.path.join(PI, "runs", "*", "confronto.json")):
        ops.append(CommitOperationAdd(f"risultati/{os.path.basename(os.path.dirname(p))}/{os.path.basename(p)}", p))
    # 06/12: dalla v1 la scheda e' training/hf/scheda_v1.md (scritta a mano, senza dettagli di sicurezza) + la v1 fissata
    sv1 = os.path.join(ASM, "training", "hf", "scheda_v1_3_4a.md")    # 29/12 v1.3.4a (PILOTA, batteria e camere a master OFF, 1.3.2 e 1.3.3 incluse); 27/12 v1.3.1 (corridoio senza giroscopio, ruota primaria, sentinella; stesso modello); 26/12 v1.3.0 (S3n + ciclo a due stadi, su #001); 25/12 v1.2.22 + candidati D084 in prova (solo testo); 22/12 v1.2.13; 19/12 v1.2.11; 18/12 scheda_v1_2_8.md: stato dell'arte (v1.2.8b su #001); prima scheda_v1_2.md
    ops.append(CommitOperationAdd("EVOLUZIONE.md", os.path.join(HERE, "EVOLUZIONE.md")))   # storia versione per versione
    if not os.path.exists(sv1):
        sv1 = os.path.join(ASM, "training", "hf", "scheda_v1.md")
    ops.append(CommitOperationAdd("README.md", open(sv1, "rb").read() if os.path.exists(sv1) else scheda().encode()))
    for nome in ("asmile_v1.json", "asmile_v1_1.json", "asmile_v1_2.json"):            # 07/12: anche la 1.1 (sterzo per epoca)
        v1 = os.path.join(ASM, "training", "virtuale", nome)
        if os.path.exists(v1):
            j = json.load(open(v1)); j.pop("stato", None)          # lo stato parla di firma/installazione: resta sul Mac
            ops.append(CommitOperationAdd(f"v1/{nome}", json.dumps(j, ensure_ascii=False, indent=1).encode()))
    from huggingface_hub import CommitOperationDelete
    presenti = set(api.list_repo_files(REPO_M))
    via = sorted(t for t in presenti if t in TOGLIERE or privato_su_hf(t, regole))
    caricati = {o.path_in_repo for o in ops}
    if (dentro := sorted(x for x in caricati if privato_su_hf(x, regole))):
        raise SystemExit("STOP sicurezza: file privati fra quelli da caricare: " + ", ".join(dentro))
    ops += [CommitOperationDelete(t) for t in via]
    if a.prova:
        print("\n".join(["CARICA " + x for x in sorted(caricati)] + ["TOGLIE " + x for x in via]))
        print(f"prova: {len(caricati)} da caricare, {len(via)} da togliere (niente caricato)"); return
    if via:
        print("tolti da HF (privati):", ", ".join(via))
    api.create_commit(REPO_M, operations=ops, commit_message=f"Asmile: modelli, codice e risultati ({time.strftime('%Y-%m-%d %H:%M')})")
    print(f"{REPO_M}: {len(ops)} file", flush=True)
    if a.solo_modello:
        return
    carica_a_pezzi(api, os.path.join(PI, "dataset_distanza_v2"), "dati/distanza_stereo_v2",
                   "dati: coppie stereo + distanze della stereo tarata col metro (a pezzi .tar)")
    api.upload_folder(repo_id=REPO_M, folder_path=os.path.join(ASM, "logger", "depth", "esame_metro_001_20261202"),
                      path_in_repo="dati/esame_metro_001_20261202", commit_message="dati: esame fisso del metro (5 punti, Daniele 02/12)")
    print(f"{REPO_M}: dati/esame + dati/distanza_stereo_v2", flush=True)
    if a.tutto:                       # segmentazione (SAM 3 + regole di Daniele); le immagini da internet NC restano fuori
        d = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio")
        carica_a_pezzi(api, d, "dati/segmentazione", "dati: segmentazione (SAM 3 + regole di Daniele, a pezzi .tar)",
                       dentro=("img/", "lab/"), sciolti=(".jsonl", ".csv", ".json"))
        print(f"{REPO_M}: dati/segmentazione", flush=True)


def carica_a_pezzi(api, cartella, path_in_repo, messaggio, mb=500, dentro=None, sciolti=None):
    """06/12: HF accetta al massimo 20.000 file per repository e dati/distanza_stereo_v2 da solo ne aveva 19.825: i dati si
    caricano in pezzi .tar da ~mb MB (+ indice dei file) e in un solo commit si tolgono i file sciolti vecchi della cartella."""
    import tarfile
    out = os.path.join(PI, "hf_pezzi", os.path.basename(path_in_repo))
    if os.path.isdir(out):
        for f in os.listdir(out):
            os.remove(os.path.join(out, f))
    os.makedirs(out, exist_ok=True)
    tutti = []
    for radice, _, files in os.walk(cartella):
        for f in sorted(files):
            p = os.path.join(radice, f); rel = os.path.relpath(p, cartella)
            if dentro and not rel.startswith(dentro):
                if sciolti and "/" not in rel and rel.endswith(sciolti):
                    shutil.copy2(p, os.path.join(out, rel))
                continue
            tutti.append((rel, p))
    k, tar, peso, indice = 0, None, 0, []
    for rel, p in sorted(tutti):
        if tar is None or peso > mb * 2**20:
            if tar:
                tar.close()
            nome = f"pezzo_{k:03d}.tar"; k += 1
            tar = tarfile.open(os.path.join(out, nome), "w"); peso = 0
        tar.add(p, arcname=rel); peso += os.path.getsize(p); indice.append(f"{nome}\t{rel}")
    if tar:
        tar.close()
    open(os.path.join(out, "indice_pezzi.tsv"), "w").write("\n".join(indice) + "\n")
    # HF conta i file nuovi PRIMA di togliere i vecchi: se la cartella ha ancora i file sciolti, si tolgono in un commit a parte
    # (restano nella storia di HF e sul Mac), poi si caricano i pezzi
    if sum(x.startswith(path_in_repo + "/") and "/pezzo_" not in x and not x.endswith("indice_pezzi.tsv")
           for x in api.list_repo_files(REPO_M)) > 1000:
        api.delete_folder(path_in_repo, repo_id=REPO_M, commit_message=f"{path_in_repo}: tolti i file sciolti, arrivano a pezzi .tar")
    api.upload_folder(repo_id=REPO_M, folder_path=out, path_in_repo=path_in_repo, delete_patterns="**", commit_message=messaggio)


if __name__ == "__main__":
    main()
