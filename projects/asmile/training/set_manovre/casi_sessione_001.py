#!/usr/bin/env python3
"""casi_sessione_001.py — casi dubbi delle frenate di UNA sessione #001 qualsiasi, per il maestro automatico (26/11).

Per ogni frenata di Daniele della sessione (numerate 1, 2, ... in ordine di tempo, come descrivi.py sessione):
  - perche' della regola: dall'indice set_manovre.jsonl (build_set.py, stesse regole di perche_frenate_001)
  - perche' del VLM: training/set_manovre/vlm_<sessione>.csv (descrivi.py sessione), se c'e'
  - DUBBIO se regola e VLM non sono d'accordo, se la regola non trova un motivo, o se il VLM ha confidenza bassa
  - MAI: le frenate di prova (registro: uso solo_freno_come / motivo frenata_di_prova) e le frenate che Daniele ha gia'
    deciso (registro: stessa sessione e stesso numero)
Uscite:
  asmile-loggers/_clip_casi_001/<sessione>/frenata_NN.mp4 (6 s prima, 3 s dopo, come clip_frenate.py) + casi.json + index.html
  training/perception_pipeline/casi_dubbi/queue/<id>.json (uno per caso; contesto.frenata = NN per registra_decisioni.py)
Le risposte arrivano dalla pagina http://localhost:8765/casi/<sessione>/ (pagina_risposte.py) in
training/set_manovre/risposte_daniele_<sessione>.csv; maestro_auto.py le mette nel registro.

Uso: python3 casi_sessione_001.py --sessione session_X [--prova]
"""
import argparse, csv, hashlib, html, json, os, sys, time
import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import perche_frenate_001 as P
from clip_frenate import scrivi_clip, PRIMA, DOPO, FPS, W, H

LOGS = os.path.join(ROOT, "asmile-loggers", "asmile-001")
CLIP = os.path.join(ROOT, "asmile-loggers", "_clip_casi_001")
QUEUE = os.path.join(ROOT, "training", "perception_pipeline", "casi_dubbi", "queue")
REG = os.path.join(ROOT, "training", "perception_pipeline", "casi_dubbi", "decisioni_daniele.jsonl")
SET = os.path.join(HERE, "set_manovre.jsonl")
DEBOLI = {"rallentamento_libero_altro", "unknown", None, ""}
# risposte pronte (stesse chiavi della tassonomia v2 del VLM + frenata di prova, che va solo al COME del freno)
RISPOSTE = [("curva", "curva / svolta"), ("curva_cieca", "curva cieca"), ("incrocio_immissione", "incrocio o immissione"),
            ("auto_in_arrivo", "auto in arrivo"), ("auto_ferma_sulla_traiettoria", "auto ferma davanti"),
            ("auto_ferma_laterale", "auto ferma di lato"), ("persona_bici", "persona o bici"),
            ("ostacolo_traiettoria", "ostacolo sulla traiettoria"), ("passaggio_stretto", "passaggio stretto"),
            ("stop_linea_a_terra", "linea di stop a terra"), ("stop_segnale", "stop / semaforo"),
            ("veicolo_in_manovra", "veicolo in manovra"), ("arrivo_destinazione", "arrivo a destinazione"),
            ("frenata_di_prova", "frenata di prova (senza motivo)"), ("unknown", "non so")]


def registro(sess):
    """{numero frenata: ultima riga} per questa sessione (l'ultima riga per caso vince)"""
    out = {}
    if os.path.exists(REG):
        for r in map(json.loads, filter(str.strip, open(REG))):
            if r.get("sessione") == sess and r.get("frenata") is not None:
                out[int(r["frenata"])] = r
    return out


def frenate(sess):
    fr = [r for r in map(json.loads, open(SET)) if r.get("unita") == "asmile-001" and r.get("sessione_video") == sess
          and r.get("tipo") == "frenata" and r.get("chi") == "Daniele" and r.get("frame") is not None]
    fr.sort(key=lambda r: float(r["t_ms"]))
    return [dict(r, n=i) for i, r in enumerate(fr, 1)]


def vlm(sess):
    p = os.path.join(HERE, f"vlm_{sess}.csv")
    return {int(r["n"]): r for r in csv.DictReader(open(p))} if os.path.exists(p) else {}


def dubbio(r, v):
    """(e' dubbio?, perche')"""
    reg = r.get("perche")
    if not v:
        return (reg in DEBOLI), "regola senza motivo, VLM non ancora passato" if reg in DEBOLI else "solo regola"
    sys.path.insert(0, os.path.join(ROOT, "training", "vlm"))
    from descrivi import grossi
    acc = reg in grossi(v["motivo_vlm_v2"])
    if reg in DEBOLI: return True, "la regola non trova un motivo"
    if not acc: return True, f"regola '{reg}' e VLM '{v['motivo_vlm_v2']}' non d'accordo"
    if v.get("conf_vlm_v2") == "bassa": return True, "VLM poco sicuro"
    return False, "regola e VLM d'accordo"


def pagina(sess, meta):
    """pagina semplice: video, risposte pronte, nota; POST /casi/<sess>/risposta (pagina_risposte.py)"""
    bott = "".join(f'<button data-m="{k}">{html.escape(t)}</button>' for k, t in RISPOSTE)
    blocchi = []
    for m in meta:
        blocchi.append(f'''<section id="c{m["n"]}"><h2>Frenata {m["n"]} &middot; {m["t_video_s"]:.0f} s dall'inizio</h2>
<video src="{m["video"]}" controls preload="metadata" playsinline></video>
<p class="info">Da {m["v0"]} a {m["v1"]} km/h. Regola: <b>{html.escape(str(m["perche_regola"]))}</b>. VLM: <b>{html.escape(str(m["perche_vlm"]))}</b>.
{html.escape(m["dubbio"])}.</p><p class="vlm">{html.escape(m["vlm_testo"])}</p>
<div class="b" data-n="{m["n"]}">{bott}</div><textarea data-n="{m["n"]}" placeholder="nota (facoltativa)"></textarea>
<p class="ok" id="ok{m["n"]}"></p></section>''')
    giorno = f"{sess[14:16]}/{sess[12:14]} {sess[17:19]}:{sess[19:21]}"
    return f'''<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Casi dubbi #001</title><style>
:root{{--bg:#fafaf7;--fg:#1d1d1b;--mut:#6b6b66;--acc:#2f6fdb;--card:#fff;--bd:#e3e3dd}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151514;--fg:#ecece8;--mut:#9a9a94;--acc:#7aa7ff;--card:#1f1f1d;--bd:#33332f}}}}
body{{background:var(--bg);color:var(--fg);font:16px/1.45 system-ui,sans-serif;margin:0 auto;max-width:760px;padding:16px}}
section{{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:14px;margin:14px 0}}
video{{width:100%;border-radius:6px;background:#000}} .info,.vlm{{color:var(--mut);font-size:14px}}
button{{margin:3px;padding:7px 10px;border:1px solid var(--bd);border-radius:16px;background:transparent;color:var(--fg);cursor:pointer}}
button.sel{{background:var(--acc);color:#fff;border-color:var(--acc)}} textarea{{width:100%;box-sizing:border-box;margin-top:6px;min-height:46px;
background:transparent;color:var(--fg);border:1px solid var(--bd);border-radius:6px;padding:6px}} .ok{{color:var(--acc);font-size:14px}}
</style></head><body><h1>Asmile #001 &middot; giro del {giorno}</h1>
<p class="info">{len(meta)} frenate dove il maestro non e' sicuro. Guarda il video, tocca il motivo, aggiungi una nota se serve.</p>
<p class="ok" id="conta">risposte salvate: ...</p>
{"".join(blocchi)}
<script>
const base=location.pathname.replace(/[^/]*$/,"");
async function manda(n,m){{const t=document.querySelector('textarea[data-n="'+n+'"]').value;
 const r=await fetch(base+"risposta",{{method:"POST",headers:{{"Content-Type":"application/json"}},body:JSON.stringify({{frenata:n,motivo:m,nota:t}})}});
 document.getElementById("ok"+n).textContent=r.ok?("salvato"+(m?": "+m:" (nota)")):"errore nel salvataggio";conta();}}
document.querySelectorAll(".b").forEach(d=>d.addEventListener("click",e=>{{const b=e.target.closest("button");if(!b)return;
 d.querySelectorAll("button").forEach(x=>x.classList.remove("sel"));b.classList.add("sel");manda(+d.dataset.n,b.dataset.m);}}));
// 27/11: la nota si salva SEMPRE, anche senza aver toccato un motivo (prima andava persa), mentre scrivi (dopo 1 s) e quando esci
const notaT={{}};
function mandaNota(t){{const s=document.querySelector('.b[data-n="'+t.dataset.n+'"] .sel');manda(+t.dataset.n,s?s.dataset.m:null);}}
document.querySelectorAll("textarea").forEach(t=>{{t.addEventListener("input",()=>{{clearTimeout(notaT[t.dataset.n]);notaT[t.dataset.n]=setTimeout(()=>mandaNota(t),1000);}});
 t.addEventListener("change",()=>{{clearTimeout(notaT[t.dataset.n]);mandaNota(t);}});}});
function conta(){{fetch(base+"risposte").then(r=>r.json()).then(R=>{{document.getElementById("conta").textContent=
 "risposte salvate: "+Object.keys(R).length+" su {len(meta)}";}}).catch(()=>{{document.getElementById("conta").textContent="il Mac non risponde: le risposte NON si salvano";}});}}
conta();
fetch(base+"risposte").then(r=>r.json()).then(R=>{{for(const n in R){{const d=document.querySelector('.b[data-n="'+n+'"]');if(!d)continue;
 const b=d.querySelector('button[data-m="'+R[n].motivo+'"]');if(b)b.classList.add("sel");
 const t=document.querySelector('textarea[data-n="'+n+'"]');if(t&&R[n].nota)t.value=R[n].nota;}}}}).catch(()=>{{}});
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--sessione", required=True)
    ap.add_argument("--prova", action="store_true", help="elenca i casi, non scrive clip/coda")
    a = ap.parse_args(); sess = a.sessione
    reg, V = registro(sess), vlm(sess)
    tutte = frenate(sess)
    casi = []
    for r in tutte:
        d = reg.get(r["n"])
        if d and (d.get("uso") == "solo_freno_come" or d.get("motivo") == "frenata_di_prova"):
            continue                                            # frenata di prova: mai al maestro
        if d:
            continue                                            # gia' decisa da Daniele: non si richiede
        si, why = dubbio(r, V.get(r["n"]))
        if si: casi.append((r, V.get(r["n"]), why))
    print(f"{sess}: {len(tutte)} frenate di Daniele, gia' decise {len(reg)}, dubbie {len(casi)}")
    for r, v, why in casi:
        print(f"  #{r['n']} f{int(float(r['frame']))} regola={r.get('perche')} vlm={(v or {}).get('motivo_vlm_v2', '-')} -> {why}")
    if a.prova or not casi:
        return
    out = os.path.join(CLIP, sess); os.makedirs(out, exist_ok=True)
    sd = os.path.join(LOGS, sess)
    off = json.load(open(os.path.join(sd, "metadata.json")))["clock_map_start"]["wall_minus_boottime_s"]
    tms = [int(x["t_ms"]) for x in csv.DictReader(open(os.path.join(sd, "frames_left.csv")))]
    files = sorted({os.path.join(ROOT, r["file_sensori"]) for r, _, _ in casi})
    cen = next((int(k) for k in ("6606", "4112") if str(casi[0][0].get("centro_sterzo", "")).startswith(k)), None)
    d, _ = P.carica_sensori(files, off=off, center=cen)
    tw, vv, st = d.tw.values, d.v.values * 3.6, d.steer.values
    lav = []
    for r, v, why in casi:
        f0 = int(float(r["frame"]))
        lav.append(dict(r=r, v=v, why=why, f0=f0, a=max(0, f0 - int(PRIMA * FPS)), b=f0 + int(DOPO * FPS), frames=[]))
    cap = cv2.VideoCapture(os.path.join(LOGS, f"{sess}_left.h264"))          # camera destra fisica, pulita
    i, fine = 0, max(c["b"] for c in lav)
    while i <= fine:
        ok, img = cap.read()
        if not ok: break
        for c in lav:
            if c["a"] <= i <= c["b"]: c["frames"].append((i, cv2.resize(img, (W, H))))
        i += 1
    meta, nuovi = [], 0
    for c in lav:
        r, v, n = c["r"], c["v"], c["r"]["n"]
        t_br = tms[c["f0"]] / 1000 + off if c["f0"] < len(tms) else float(r["t_wall"])
        path = os.path.join(out, f"frenata_{n:02d}.mp4")
        if not os.path.exists(path):
            scrivi_clip(path, c["frames"], c["f0"], t_br, tw, vv, st, float(r.get("durata_s") or 0), n)
        meta.append(dict(n=n, video=os.path.basename(path), frame=c["f0"], t_video_s=(tms[c["f0"]] - tms[0]) / 1000 if c["f0"] < len(tms) else 0,
                         v0=r.get("v0_kmh"), v1=r.get("v1_kmh"), durata_s=r.get("durata_s"), perche_regola=r.get("perche"),
                         perche_vlm=(v or {}).get("motivo_vlm_v2", "-"), vlm_testo=(v or {}).get("perche_vlm_v2", ""), dubbio=c["why"]))
        cid = hashlib.sha1(f"frenata|asmile-001|{sess}|{n}".encode()).hexdigest()[:12]
        qp = os.path.join(QUEUE, cid + ".json")
        if os.path.exists(qp): continue
        json.dump({"id": cid, "session": sess, "frame_range": [str(c["a"]), str(c["b"])], "stage": "perche",
                   "created": time.strftime("%Y-%m-%d"),
                   "scene_summary": {"classes": sorted((r.get("classi") or {}).keys()),
                                     "sensors": {k: r.get(k) for k in ("v0_kmh", "v1_kmh", "durata_s", "dec_media", "dec_picco")}},
                   "frame_ref": None,
                   "candidate_interpretations": [{"reading": f"regola: {r.get('perche')} ({r.get('regole_scattate') or 'nessuna'})", "confidence": 0.3},
                                                 {"reading": f"VLM: {(v or {}).get('motivo_vlm_v2', '-')} - {(v or {}).get('perche_vlm_v2', '')}", "confidence": 0.5}],
                   "question": f"Giro #001 del {sess[14:16]}/{sess[12:14]}, frenata {n} (fotogramma {c['f0']}): perche' hai frenato?",
                   "options": [t for _, t in RISPOSTE], "is_general": False, "status": "open",
                   "contesto": {"unita": "asmile-001", "frenata": n, "video": f"asmile-loggers/asmile-001/{sess}_left.h264",
                                "clip": os.path.relpath(path, ROOT), "pagina": f"http://localhost:8765/casi/{sess}/"}},
                  open(qp, "w"), ensure_ascii=False, indent=1)
        nuovi += 1
    json.dump(meta, open(os.path.join(out, "casi.json"), "w"), ensure_ascii=False, indent=1)
    open(os.path.join(out, "index.html"), "w").write(pagina(sess, meta))
    print(f"{len(meta)} clip in {out}, casi nuovi in coda {nuovi}, pagina http://localhost:8765/casi/{sess}/")


if __name__ == "__main__":
    main()
