#!/usr/bin/env python3
"""descrivi.py — un "modello che descrive le immagini" (VLM, in locale sul Mac) affiancato al maestro (SAM 3 + stereo)
per capire PERCHE' Daniele frena o sterza.

Modello: Qwen3-VL-8B-Instruct 4 bit (mlx-community) via mlx-vlm, venv dedicato ~/.asmile_vlm_venv.
Entrano 4-6 fotogrammi attorno alla manovra (default t-4,-3,-2,-1,0,+1 s), esce un JSON validato:
  scena, oggetti [{nome, posizione sx/centro/dx, distanza a parole}], motivo (fra le opzioni), confidenza,
  perche (una frase), cose_nuove (oggetti non presenti in segmentation/classi.json).

Due tassonomie:
  v1 = le opzioni dei casi dubbi (casi_frenate_001.py), quelle che Daniele vedeva come bottoni.
  v2 = v1 + i motivi nuovi venuti dalle risposte di Daniele del 25/11 (curva cieca, auto ferma SULLA traiettoria,
       linea di stop a terra, passaggio stretto, veicolo in manovra, arrivo a destinazione).

Uso:
  ~/.asmile_vlm_venv/bin/python training/vlm/descrivi.py uno --sessione session_20261125_095037 --frame 617 [--tassonomia v2]
  ~/.asmile_vlm_venv/bin/python training/vlm/descrivi.py frenate_001          # 30 frenate, v1 e v2 -> vlm_frenate_001_20261125.csv
  ~/.asmile_vlm_venv/bin/python training/vlm/descrivi.py sessione --sessione session_X [--escludi 3,7]   # maestro automatico
  ~/.asmile_vlm_venv/bin/python training/vlm/descrivi.py confronta --risposte training/set_manovre/perche_daniele_frenate_001_20261125.csv
    (CSV con colonne frenata,motivo_daniele; motivi multipli con '+'; 'frenata_di_prova' esce dall'accuratezza e si
     misura a parte quante volte il VLM dice 'nessun motivo visibile')
Solo Mac: non tocca Pi, logger, freno o servizi.
"""
import argparse, csv, json, os, re, sys, tempfile, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "training", "set_manovre"))
MODELLO = "mlx-community/Qwen3-VL-8B-Instruct-4bit"
FPS = 15
LOGS = os.path.join(ROOT, "asmile-loggers")
CLASSI = os.path.join(ROOT, "training", "segmentation", "classi.json")
NUOVE = os.path.join(ROOT, "training", "segmentation", "classi_nuove.jsonl")
FRENATE_CSV = os.path.join(ROOT, "training", "set_manovre", "perche_frenate_001_20261125.csv")
DANIELE_CSV = os.path.join(ROOT, "training", "set_manovre", "perche_daniele_frenate_001_20261125.csv")
OUT_CSV = os.path.join(ROOT, "training", "set_manovre", "vlm_frenate_001_20261125.csv")
SESS_001 = "session_20261125_095037"

MOTIVI_V1 = {
    "curva": "curva / svolta",
    "incrocio_immissione": "incrocio o immissione",
    "auto_in_arrivo": "auto in arrivo",
    "persona_bici": "persona o bici",
    "auto_ferma_laterale": "auto ferma di lato (passaggio)",
    "ostacolo_traiettoria": "ostacolo sulla traiettoria",
    "stop_segnale": "stop / semaforo",
    "nessun_motivo_visibile": "nessun motivo visibile",
    "altro": "altro",
}
MOTIVI_V2 = dict(MOTIVI_V1, **{
    "curva_cieca": "curva cieca, senza visuale su chi arriva",
    "auto_ferma_sulla_traiettoria": "auto parcheggiata/ferma proprio davanti, sulla traiettoria della bici",
    "stop_linea_a_terra": "linea di stop bianca dipinta a terra prima di un incrocio",
    "passaggio_stretto": "passaggio stretto fra paletti, auto, panchine o muri (pochi cm)",
    "veicolo_in_manovra": "veicolo che fa manovra davanti",
    "arrivo_destinazione": "arrivo a destinazione (la bici si ferma del tutto)",
})
TASSONOMIE = {"v1": MOTIVI_V1, "v2": MOTIVI_V2}
SUGGERIMENTI_V2 = "le linee di stop bianche dipinte a terra, i passaggi stretti fra paletti, le curve cieche, "

# Per confrontare con regola/lettura visiva (tassonomia del CSV frenate) e con Daniele: ogni motivo fine -> motivi
# grossi equivalenti. Un VLM/regola che dice uno dei grossi conta giusto anche se Daniele ha scritto quello fine.
GROSSO = {
    "nessun_motivo_visibile": {"rallentamento_libero_altro"}, "altro": {"rallentamento_libero_altro"},
    "frenata_di_prova": {"rallentamento_libero_altro"}, "arrivo_destinazione": {"rallentamento_libero_altro"},
    "curva_cieca": {"curva"}, "svolta": {"curva"}, "incrocio_cieco": {"incrocio_immissione"},
    "auto_ferma_sulla_traiettoria": {"ostacolo_traiettoria", "auto_ferma_laterale"},
    "stop_linea_a_terra": {"stop_segnale"},
    "passaggio_stretto": {"ostacolo_traiettoria", "auto_ferma_laterale"},
    "veicolo_in_manovra": {"auto_in_arrivo", "ostacolo_traiettoria"},
    "auto_che_passa": {"auto_in_arrivo", "incrocio_immissione"}, "persone": {"persona_bici"},
}


def grossi(k):
    return GROSSO.get(k, {k})


POSIZIONI = ("sx", "centro", "dx")
CONF = ("alta", "media", "bassa")

# Sinonimi comuni del VLM che NON sono cose nuove (puntano a una classe gia' in classi.json).
SINONIMI = {"macchina", "automobile", "veicolo", "pedone", "pedoni", "ciclista", "cassonetto", "cestino", "lampione",
            "palazzo", "casa", "edificio", "parete", "albero", "vegetazione", "siepe", "erba", "asfalto", "carreggiata",
            "via", "vicolo", "segnale stradale", "segnale", "cartello", "striscia", "linea", "attraversamento pedonale",
            "camioncino", "motorino", "scooter", "parapetto", "recinto", "transenna", "paletti", "dissuasore",
            "linea di stop", "stop", "passaggio pedonale", "strisce pedonali",
            # situazioni, non cose (vanno nel motivo, non nel registro delle classi)
            "incrocio", "passaggio stretto", "curva", "svolta", "immissione",
            # sfondo lontano scartato il 25/11
            "collina", "montagna", "finestra"}


# ---------------------------------------------------------------- classi
def nomi_classi():
    d = json.load(open(CLASSI))
    nomi = set(SINONIMI)
    for c in d["cose"]:
        nomi.add(c["it"].lower()); nomi.add(c["prompt"].lower())
    for s in d["sfondo"]:
        nomi.add(s["nome"].lower().replace("_", " "))
    return nomi


def _norm(s):
    s = s.lower().strip()
    s = re.sub(r"[^a-zàèéìòù0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _radice(w):
    return w[:-1] if len(w) > 3 and w[-1] in "aeio" else w     # cartelli/cartello, strade/strada


def gia_nota(nome, nomi):
    """True se il nome corrisponde (anche al plurale o dentro una frase) a una classe di classi.json."""
    n = _norm(nome)
    if not n or n in nomi: return True
    toks = [_radice(t) for t in n.split()]
    for c in nomi:
        ct = [_radice(t) for t in _norm(c).split()]
        if ct and all(t in toks for t in ct): return True       # "auto parcheggiata" contiene "auto"
    return False


# ---------------------------------------------------------------- fotogrammi
def video_di(unita, sessione):
    """Camera DESTRA fisica di #001 = file _left.h264 (vedi casi_frenate_001.py)."""
    if unita == "asmile-001":
        return os.path.join(LOGS, "asmile-001", f"{sessione}_left.h264"), None
    if unita.startswith("asmile-logger"):
        return os.path.join(LOGS, unita, f"{sessione}.h264"), "sx"
    raise SystemExit(f"unita' {unita}: percorso video da aggiungere in video_di()")


def fotogrammi(video, frame0, offs_s, meta=None, larg=640, cartella=None):
    import cv2, fotogrammi as F
    idx = [frame0 + round(o * FPS) for o in offs_s]
    got = F.grab(video, [i for i in idx if i >= 0], meta=meta)
    cartella = cartella or tempfile.mkdtemp(prefix="vlm_")
    out = []
    for o, i in zip(offs_s, idx):
        img = got.get(i)
        if img is None: continue
        img = cv2.resize(img, (larg, int(larg * img.shape[0] / img.shape[1])))
        p = os.path.join(cartella, f"f{i:06d}.jpg")
        cv2.imwrite(p, img, [cv2.IMWRITE_JPEG_QUALITY, 90])
        out.append((o, i, p))
    return out


# ---------------------------------------------------------------- prompt
def prompt(offs, contesto, classi_it, tass="v1"):
    tempi = ", ".join(f"{o:+g} s" for o in offs)
    opz = "\n".join(f'  - "{k}": {v}' for k, v in TASSONOMIE[tass].items())
    extra = SUGGERIMENTI_V2 if tass == "v2" else ""
    return f"""Sei l'occhio di Asmile, una bici che impara a guidare da sola per Persone che non possono guidare.
Le {len(offs)} immagini sono fotogrammi in bianco e nero della camera frontale, in ordine di tempo: {tempi}
rispetto all'istante 0 in cui il guidatore {contesto['azione']}. {contesto.get('sensori', '')}
Guarda tutte le immagini e capisci PERCHE' il guidatore {contesto['azione']}.
Guarda soprattutto: {extra}auto lontane (anche a 15-20 m) che arrivano o escono, incroci e immissioni laterali, curve e svolte,
persone e bici, auto ferme ai lati che stringono il passaggio, cartelli (stop, precedenza, pericolo, limiti), semafori,
passaggi stretti, ostacoli sulla traiettoria.

Opzioni per il motivo (scegli UNA chiave):
{opz}

Classi gia' conosciute: {classi_it}.

Rispondi SOLO con un JSON valido, senza testo prima o dopo, con questa forma:
{{"scena": "descrizione breve (max 25 parole)",
 "oggetti": [{{"nome": "nome in italiano", "posizione": "sx|centro|dx", "distanza": "a parole, es. vicino 2-5 m, medio 5-15 m, lontano oltre 15 m", "rilevante": true}}],
 "motivo": "una chiave fra quelle sopra",
 "confidenza": "alta|media|bassa",
 "perche": "una frase che spiega il motivo",
 "cose_nuove": ["oggetti visti che NON sono nelle classi gia' conosciute, nome in italiano"]}}
Massimo 8 oggetti, solo quelli che contano per la guida. Se non vedi un motivo chiaro usa "nessun_motivo_visibile" con confidenza bassa."""


# ---------------------------------------------------------------- modello
_M = {}


def carica():
    if not _M:
        from mlx_vlm import load
        from mlx_vlm.utils import load_config
        _M["model"], _M["proc"] = load(MODELLO)
        _M["config"] = load_config(MODELLO)
    return _M["model"], _M["proc"], _M["config"]


def estrai_json(testo):
    testo = re.sub(r"<think>.*?</think>", "", testo, flags=re.S)
    testo = re.sub(r"```(json)?", "", testo)
    a, b = testo.find("{"), testo.rfind("}")
    if a < 0 or b <= a: raise ValueError("nessun JSON")
    return json.loads(testo[a:b + 1])


def valida(d, nomi, tass="v1"):
    """Controlla e normalizza il JSON. Solleva ValueError se il motivo non e' fra le opzioni."""
    motivi = TASSONOMIE[tass]
    if not isinstance(d, dict): raise ValueError("non e' un oggetto")
    mot = str(d.get("motivo", "")).strip().lower()
    if mot not in motivi:
        mot = {v.lower(): k for k, v in motivi.items()}.get(mot, mot)
        if mot not in motivi: raise ValueError(f"motivo fuori lista: {d.get('motivo')}")
    conf = str(d.get("confidenza", "bassa")).strip().lower()
    conf = conf if conf in CONF else "bassa"
    ogg = []
    for o in (d.get("oggetti") or [])[:8]:
        if not isinstance(o, dict) or not o.get("nome"): continue
        pos = str(o.get("posizione", "")).lower().replace("sinistra", "sx").replace("destra", "dx")
        pos = pos if pos in POSIZIONI else "centro"
        ogg.append(dict(nome=str(o["nome"]).strip(), posizione=pos, distanza=str(o.get("distanza", "")).strip(),
                        rilevante=bool(o.get("rilevante", True)), in_classi=gia_nota(str(o["nome"]), nomi)))
    nuove = []
    for n in list(d.get("cose_nuove") or []) + [o["nome"] for o in ogg if not o["in_classi"]]:
        n = _norm(str(n))
        if n and not gia_nota(n, nomi) and n not in nuove: nuove.append(n)
    return dict(scena=str(d.get("scena", "")).strip(), oggetti=ogg, motivo=mot, confidenza=conf,
                perche=str(d.get("perche", "")).strip(), cose_nuove=nuove)


def descrivi(immagini, offs, contesto, tass="v1", max_tokens=700):
    """immagini: percorsi jpg in ordine di tempo. Ritorna (json validato, secondi, testo grezzo)."""
    from mlx_vlm import generate
    from mlx_vlm.prompt_utils import apply_chat_template
    model, proc, config = carica()
    nomi = nomi_classi()
    d = json.load(open(CLASSI))
    classi_it = ", ".join([c["it"] for c in d["cose"]] + [s["nome"].replace("_", " ") for s in d["sfondo"]])
    p = prompt(offs, contesto, classi_it, tass)
    t0 = time.time()
    ultimo, err = "", None
    for tent in range(2):
        testo = p if tent == 0 else p + f"\nATTENZIONE: la risposta precedente non era valida ({err}). Solo JSON, motivo fra le chiavi date."
        fp = apply_chat_template(proc, config, testo, num_images=len(immagini))
        r = generate(model, proc, fp, image=immagini, max_tokens=max_tokens, temperature=0.0, verbose=False)
        ultimo = r.text
        try:
            return valida(estrai_json(ultimo), nomi, tass), time.time() - t0, ultimo
        except (ValueError, json.JSONDecodeError) as e:
            err = str(e)[:120]
    return dict(scena="", oggetti=[], motivo="nessun_motivo_visibile", confidenza="bassa", perche=f"JSON non valido: {err}",
                cose_nuove=[], errore=True), time.time() - t0, ultimo


def descrivi_manovra(unita, sessione, frame, offs=(-4, -3, -2, -1, 0, 1), azione="ha frenato", sensori="",
                     tassonomie=("v1",), cartella=None):
    video, meta = video_di(unita, sessione)
    fr = fotogrammi(video, frame, offs, meta=meta, cartella=cartella)
    if not fr: raise SystemExit(f"nessun fotogramma da {video} attorno a {frame}")
    out = {}
    for t in tassonomie:
        res, sec, raw = descrivi([p for _, _, p in fr], [o for o, _, _ in fr], dict(azione=azione, sensori=sensori), tass=t)
        res.update(unita=unita, sessione=sessione, frame=frame, tassonomia=t, fotogrammi=[i for _, i, _ in fr],
                   secondi=round(sec, 1), grezzo=raw)
        out[t] = res
    return out


# ---------------------------------------------------------------- registro cose nuove
def registra_nuove(viste):
    """viste: {nome: [esempio,...]}. Aggiunge a classi_nuove.jsonl solo i nomi non gia' presenti (nessun duplicato)."""
    righe = [json.loads(l) for l in open(NUOVE) if l.strip()]
    esistenti = {_norm(r.get("nome_proposto", "")) for r in righe if r.get("nome_proposto")}
    nomi = nomi_classi()
    aggiunte = []
    tr = str.maketrans("àèéìòù", "aeeiou")
    with open(NUOVE, "a") as f:
        for nome, es in sorted(viste.items()):
            n = _norm(nome)
            if not n or n in esistenti or gia_nota(n, nomi): continue
            rec = dict(id="cn_vlm_" + re.sub(r"[^a-z0-9]+", "_", n.translate(tr)).strip("_"), stato="da_confermare",
                       nome_proposto=n, fonte_nome=f"VLM {MODELLO.split('/')[-1]} (training/vlm/descrivi.py)",
                       volte_viste=len(es), esempi=es[:5],
                       nota="proposta dal VLM, non guardata a occhio: Daniele conferma dalla coda casi dubbi",
                       registrato=time.strftime("%Y-%m-%d"))
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            esistenti.add(n); aggiunte.append(n)
    return aggiunte


# ---------------------------------------------------------------- 30 frenate #001 25/11
def frenate_001(args):
    rows = list(csv.DictReader(open(FRENATE_CSV)))
    if args.solo: rows = [r for r in rows if r["n"] in set(args.solo.split(","))]
    dan = {r["frenata"]: r["motivo_daniele"] for r in csv.DictReader(open(DANIELE_CSV))} if os.path.exists(DANIELE_CSV) else {}
    cart = tempfile.mkdtemp(prefix="vlm_frenate_")
    tass = tuple(args.tassonomie.split(","))
    out, viste = [], {}
    for r in rows:
        f0 = int(r["frame"])
        sens = f"Velocita': da {float(r['v0_kmh']):.0f} a {float(r['v1_kmh']):.0f} km/h in {float(r['durata_s']):.1f} s."
        res = descrivi_manovra("asmile-001", SESS_001, f0, sensori=sens, tassonomie=tass, cartella=cart)
        riga = dict(n=r["n"], frame=f0, t_video_s=r["t_video_s"], v0_kmh=r["v0_kmh"], v1_kmh=r["v1_kmh"],
                    perche_regola=r["perche_regola"], perche_visivo=r["perche_visivo"], conf_visivo=r["conf_visivo"],
                    motivo_daniele=dan.get(r["n"], ""))
        for t, x in res.items():
            g = grossi(x["motivo"])
            riga.update({f"motivo_vlm_{t}": x["motivo"], f"conf_vlm_{t}": x["confidenza"],
                         f"accordo_vlm_{t}_visivo": r["perche_visivo"] in g, f"accordo_vlm_{t}_regola": r["perche_regola"] in g,
                         f"perche_vlm_{t}": x["perche"], f"secondi_{t}": x["secondi"], f"json_ok_{t}": not x.get("errore", False)})
        x1 = res[tass[0]]
        riga.update(scena_vlm=x1["scena"], oggetti_vlm="; ".join(f"{o['nome']} {o['posizione']} {o['distanza']}" for o in x1["oggetti"]),
                    cose_nuove_vlm="; ".join(sorted(set(sum((x["cose_nuove"] for x in res.values()), [])))),
                    fotogrammi=" ".join(map(str, x1["fotogrammi"])), nota_visiva=r["nota_visiva"])
        out.append(riga)
        for x in res.values():
            for n in x["cose_nuove"]:
                es = viste.setdefault(n, [])
                if not any(e["frenata"] == int(r["n"]) for e in es):
                    es.append(dict(unita="asmile-001", sessione=SESS_001, frame=f0, frenata=int(r["n"]),
                                   video=f"asmile-loggers/asmile-001/{SESS_001}_left.h264 (camera destra fisica, non rettificata)"))
        msg = "  ".join(f"{t}={res[t]['motivo']}({res[t]['secondi']}s)" for t in tass)
        print(f"#{r['n']:>2} {msg} | visivo={r['perche_visivo']} regola={r['perche_regola']} daniele={dan.get(r['n'], '-')} | {x1['perche'][:80]}", flush=True)
        if args.grezzo:
            for t in tass: print("   ", t, res[t]["grezzo"].replace("\n", " ")[:600])
    if not args.solo:
        with open(OUT_CSV, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
        print("scritto", OUT_CSV)
        if not args.no_registro: print("cose nuove aggiunte al registro:", registra_nuove(viste))
    n = len(out)
    for t in tass:
        av = sum(o[f"accordo_vlm_{t}_visivo"] for o in out); ar = sum(o[f"accordo_vlm_{t}_regola"] for o in out)
        print(f"[{t}] accordo VLM-occhio {av}/{n}  VLM-regola {ar}/{n}  tempo medio {sum(o[f'secondi_{t}'] for o in out)/n:.1f} s/caso")
    print(f"regola-occhio {sum(o['perche_regola'] == o['perche_visivo'] for o in out)}/{n}")
    if dan and not args.solo: confronta(DANIELE_CSV, OUT_CSV)


# ---------------------------------------------------------------- una sessione qualsiasi (maestro automatico)
def frenate_sessione(sessione, unita="asmile-001", escludi=()):
    """frenate di Daniele di una sessione dall'indice set_manovre.jsonl, numerate in ordine di tempo (1, 2, ...): lo stesso
    numero usano casi_sessione_001.py, la pagina delle risposte e il registro. escludi = numeri delle frenate di prova."""
    p = os.path.join(ROOT, "training", "set_manovre", "set_manovre.jsonl")
    fr = [r for r in map(json.loads, open(p)) if r.get("unita") == unita and r.get("sessione_video") == sessione
          and r.get("tipo") == "frenata" and r.get("chi") == "Daniele" and r.get("frame") is not None]
    fr.sort(key=lambda r: float(r["t_ms"]))
    return [dict(r, n=i) for i, r in enumerate(fr, 1) if i not in set(escludi)]


def vlm_sessione(args):
    """VLM (tassonomia v2) sulle frenate di Daniele di una sessione -> training/set_manovre/vlm_<sessione>.csv; si riprende
    da dove era arrivato (righe gia' scritte saltate). Le cose nuove vanno nel registro come per le 30 del 25/11."""
    esc = [int(x) for x in args.escludi.split(",") if x.strip()] if args.escludi else []
    rows = frenate_sessione(args.sessione, args.unita, esc)
    out_csv = os.path.join(ROOT, "training", "set_manovre", f"vlm_{args.sessione}.csv")
    fatte = {r["n"] for r in csv.DictReader(open(out_csv))} if os.path.exists(out_csv) else set()
    cart = tempfile.mkdtemp(prefix="vlm_sess_")
    viste, nuove = {}, 0
    campi = ["n", "frame", "t_ms", "v0_kmh", "v1_kmh", "perche_regola", "motivo_vlm_v2", "conf_vlm_v2", "accordo_vlm_regola",
             "perche_vlm_v2", "scena_vlm", "oggetti_vlm", "cose_nuove_vlm", "fotogrammi", "secondi"]
    for r in rows:
        if str(r["n"]) in fatte: continue
        if args.max is not None and nuove >= args.max: break
        f0 = int(float(r["frame"]))
        sens = f"Velocita': da {float(r['v0_kmh']):.0f} a {float(r['v1_kmh'] or 0):.0f} km/h in {float(r['durata_s'] or 0):.1f} s."
        x = descrivi_manovra(args.unita, args.sessione, f0, sensori=sens, tassonomie=("v2",), cartella=cart)["v2"]
        riga = dict(n=r["n"], frame=f0, t_ms=r["t_ms"], v0_kmh=r["v0_kmh"], v1_kmh=r["v1_kmh"], perche_regola=r.get("perche") or "",
                    motivo_vlm_v2=x["motivo"], conf_vlm_v2=x["confidenza"], accordo_vlm_regola=(r.get("perche") or "") in grossi(x["motivo"]),
                    perche_vlm_v2=x["perche"], scena_vlm=x["scena"],
                    oggetti_vlm="; ".join(f"{o['nome']} {o['posizione']} {o['distanza']}" for o in x["oggetti"]),
                    cose_nuove_vlm="; ".join(x["cose_nuove"]), fotogrammi=" ".join(map(str, x["fotogrammi"])), secondi=x["secondi"])
        nuovo = not os.path.exists(out_csv)
        with open(out_csv, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=campi)
            if nuovo: w.writeheader()
            w.writerow(riga)
        nuove += 1
        for n in x["cose_nuove"]:
            viste.setdefault(n, []).append(dict(unita=args.unita, sessione=args.sessione, frame=f0, frenata=r["n"],
                                                video=f"asmile-loggers/{args.unita}/{args.sessione}_left.h264 (camera destra fisica, non rettificata)"))
        print(f"#{r['n']:>2} f{f0} vlm={x['motivo']}({x['confidenza']}) regola={riga['perche_regola']} | {x['perche'][:80]}", flush=True)
    print(f"{nuove} frenate descritte, {len(rows)} in tutto -> {out_csv}")
    if viste and not args.no_registro: print("cose nuove aggiunte al registro:", registra_nuove(viste))


# ---------------------------------------------------------------- confronto con le risposte di Daniele
def _chiavi(m):
    """'auto_in_arrivo+svolta' o testo di un bottone -> insieme di chiavi."""
    m = (m or "").strip().lower()
    testi = {v.lower(): k for k, v in MOTIVI_V2.items()}
    testi.update({"rallentamento senza un motivo visibile": "nessun_motivo_visibile", "non so": "unknown"})
    if m in testi: return {testi[m]}
    return {testi.get(x.strip(), x.strip()) for x in re.split(r"[+|;]", m) if x.strip()}


def confronta(risposte_csv, vlm_csv=OUT_CSV):
    """Accordo con Daniele di VLM (v1, v2), regola e lettura visiva, sulle frenate VERE (fuori le 'frenata_di_prova').
    esatto = stessa chiave fine (solo v2 puo'); largo = stessa famiglia (curva_cieca~curva, stop_linea_a_terra~stop...).
    Con due motivi di Daniele basta indovinarne uno. Le frenate di prova: conta quante volte si dice 'nessun motivo'."""
    risp = {str(r["frenata"]).strip().lstrip("#"): _chiavi(r["motivo_daniele"]) for r in csv.DictReader(open(risposte_csv))}
    vlm = {r["n"]: r for r in csv.DictReader(open(vlm_csv))}
    cols = [c for c in ("motivo_vlm_v1", "motivo_vlm_v2", "perche_regola", "perche_visivo") if c in next(iter(vlm.values()))]
    vere = [n for n in risp if n in vlm and "frenata_di_prova" not in risp[n]]
    prova = [n for n in risp if n in vlm and "frenata_di_prova" in risp[n]]
    ris = {c: dict(esatto=0, largo=0) for c in cols}
    righe = []
    for n in vere:
        d = risp[n]; dg = set().union(*(grossi(k) for k in d))
        e = dict(frenata=n, daniele="+".join(sorted(d)))
        for c in cols:
            k = vlm[n][c]; e[c] = k
            es = k in d; lg = es or bool(grossi(k) & dg)
            ris[c]["esatto"] += es; ris[c]["largo"] += lg; e[f"ok_{c}"] = "esatto" if es else ("largo" if lg else "no")
        righe.append(e)
    for e in righe: print(e)
    print(f"Frenate vere con risposta di Daniele: {len(vere)}")
    for c in cols: print(f"  {c:<15} esatto {ris[c]['esatto']}/{len(vere)}   largo {ris[c]['largo']}/{len(vere)}")
    nm = {c: sum(grossi(vlm[n][c]) == {"rallentamento_libero_altro"} for n in prova) for c in cols}
    print(f"Frenate di prova ({len(prova)}): dicono 'nessun motivo/altro' -> " + ", ".join(f"{c} {v}/{len(prova)}" for c, v in nm.items()))
    return ris, righe, nm


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    u = sp.add_parser("uno"); u.add_argument("--unita", default="asmile-001"); u.add_argument("--sessione", required=True)
    u.add_argument("--frame", type=int, required=True); u.add_argument("--azione", default="ha frenato")
    u.add_argument("--offs", default="-4,-3,-2,-1,0,1"); u.add_argument("--tassonomia", default="v2")
    f = sp.add_parser("frenate_001"); f.add_argument("--solo", help="es. 4,8,11 (prova, non scrive il CSV)")
    f.add_argument("--tassonomie", default="v1,v2"); f.add_argument("--grezzo", action="store_true")
    f.add_argument("--no-registro", action="store_true")
    s_ = sp.add_parser("sessione"); s_.add_argument("--sessione", required=True); s_.add_argument("--unita", default="asmile-001")
    s_.add_argument("--escludi", default="", help="numeri delle frenate di prova (mai al maestro)"); s_.add_argument("--no-registro", action="store_true")
    s_.add_argument("--max", type=int, default=None, help="al massimo N frenate (prova)")
    c = sp.add_parser("confronta"); c.add_argument("--risposte", default=DANIELE_CSV); c.add_argument("--vlm", default=OUT_CSV)
    a = ap.parse_args()
    if a.cmd == "uno":
        res = descrivi_manovra(a.unita, a.sessione, a.frame, offs=[float(x) for x in a.offs.split(",")], azione=a.azione,
                               tassonomie=(a.tassonomia,))
        r = res[a.tassonomia]; r.pop("grezzo")
        print(json.dumps(r, ensure_ascii=False, indent=1))
    elif a.cmd == "frenate_001":
        frenate_001(a)
    elif a.cmd == "sessione":
        vlm_sessione(a)
    else:
        confronta(a.risposte, a.vlm)


if __name__ == "__main__":
    main()
