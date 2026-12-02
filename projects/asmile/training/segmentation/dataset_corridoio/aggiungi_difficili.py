#!/usr/bin/env python3
"""aggiungi_difficili.py — ESEMPI DIFFICILI salvati da soli (Daniele 02/12: "quando avoid scatta o intervieni tu").

Sul Pi il registratore tiene gia' tutto il video: "salvare" = marcare le finestre attorno agli eventi e metterne i
fotogrammi nel dataset corridoio con priorita' alta (train.py --peso-difficili). Eventi, in ordine di priorita':
  0. DISACCORDO ombra/Daniele (confronto_con_daniele.py): Daniele frena e la policy no, o la policy frena e lui no
  1. emergenza di avoid_collision        (registri avoid_collision_*.jsonl sotto asmile-loggers/asmile-001, anche quelli
  2. frenata di avoid_collision           scaricati da dopo_il_giro.sh dai giri in ombra)
  3. stop di Daniele                      (training/set_manovre/manovre_001.csv: frenata/stop_umano)
  4. frenata forte di Daniele             (frenata/umano con decelerazione di picco >= DEC_FORTE)
  5. sterzata brusca di Daniele           (sterzata con velocita' di sterzo di picco >= STERZO_RAPIDO)
Finestra da PRIMA_S prima a DOPO_S dopo l'evento, a HZ (stessa sessione, lo split per sessione non cambia); eventi a meno
di FINESTRA di distanza = uno solo. Tetto --max-fotogrammi per giro (SAM 3 costa ~3 s a fotogramma): si prendono gli eventi
per priorita'. Righe in fondo a manifest.csv con sorgente 'difficile_<motivo>', elenco in esempi_difficili.csv.
Poi: etichetta_sam3.py --solo-extra (prende extra_stop e difficile_*). Lo lancia aggiorna_modello.sh.
Uso: ~/.asmile_depth_venv/bin/python training/segmentation/dataset_corridoio/aggiungi_difficili.py [--max-fotogrammi 1500] [--prova]
"""
import argparse, bisect, csv, glob, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import costruisci as C      # noqa: E402
import aggiungi_stop as A   # noqa: E402

MANOVRE = os.path.join(C.ASM, "training", "set_manovre", "manovre_001.csv")
ELENCO = os.path.join(HERE, "esempi_difficili.csv")
PRIMA_S, DOPO_S, HZ, FPS = 4.0, 1.0, 3.0, 15
DEC_FORTE, STERZO_RAPIDO = 1.0, 60.0          # m/s^2 di picco; gradi/s di picco
PRIO = {"intervento_daniele": 0, "disaccordo_policy_mancata": 0, "disaccordo_policy_in_piu": 0, "avoid_emergenza": 1, "avoid_frenata": 2, "stop_daniele": 3,
        "frenata_forte_daniele": 4, "sterzata_brusca_daniele": 5}


def sessioni():
    """per sessione #001 del dataset: (sensori, t_ms dei fotogrammi) per tradurre t_ms -> fotogramma."""
    out = {}
    for r in csv.DictReader(open(C.INVENTARIO)):
        if r["unita"] != "asmile-001" or r["esito"] != "ok":
            continue
        fr = os.path.join(C.ASM, r["dir"], "frames_right.csv")
        if os.path.exists(fr):
            out[r["sessione"]] = (os.path.basename(r["sensori"]), C.leggi_tms(fr), r["wall_inizio"][:10])
    return out


def trova(ses, t_ms, sensori=None, giorno=None):
    for s, (sf, t, g) in ses.items():
        if (sensori and sf != sensori) or (giorno and g != giorno) or not t or not (t[0] <= t_ms <= t[-1]):
            continue
        return s, bisect.bisect_left(t, t_ms)
    return None, None


def eventi(ses):
    ev = []
    for p in glob.glob(os.path.join(C.ASM, "asmile-loggers", "asmile-001", "**", "avoid_collision_*.jsonl"), recursive=True):
        ult = {}
        for l in open(p):
            try:
                r = json.loads(l)
            except ValueError:
                continue
            if r.get("cosa") not in ("emergenza", "frenata") or "tengo" in str(r.get("motivo")) or "t_ms" not in r:
                continue
            m = "avoid_" + r["cosa"]
            if r["t_mono"] - ult.get(m, -1e9) < PRIMA_S + DOPO_S:   # stesso episodio
                continue
            ult[m] = r["t_mono"]
            import datetime
            giorno = datetime.datetime.fromtimestamp(r["t_wall"]).strftime("%Y-%m-%d") if r.get("t_wall") else None
            s, f = trova(ses, r["t_ms"], giorno=giorno)
            if s:
                ev.append(dict(motivo=m, sessione=s, frame=f, t_ms=r["t_ms"], fonte=os.path.basename(p)))
    # 0. DISACCORDI fra l'ombra e Daniele (confronto_con_daniele.py, dopo ogni giro): Daniele frena e la policy no, o la
    # policy frena e Daniele no. Priorita' massima (Daniele 02/12: "marca giu' i momenti in cui c'e' differenza")
    for p in glob.glob(os.path.join(C.ASM, "asmile-loggers", "asmile-001", "**", "*_confronto_daniele.json"), recursive=True):
        cd = json.load(open(p)); g = cd.get("giorni") or [None]
        for m, lst in (("disaccordo_policy_mancata", cd.get("policy_mancate_t", [])), ("disaccordo_policy_in_piu", cd.get("policy_in_piu_t", [])),
                       ("intervento_daniele", [x["t"] for x in cd.get("interventi", [])])):
            for t in lst:
                s, f = trova(ses, int(t * 1000), giorno=g[0] if len(g) == 1 else None)
                if s:
                    ev.append(dict(motivo=m, sessione=s, frame=f, t_ms=int(t * 1000), fonte=os.path.basename(p)))
    for r in csv.DictReader(open(MANOVRE)):
        try:
            t_ms = int(float(r["t_ms"]))
        except ValueError:
            continue
        m = None
        if r["tipo"] == "frenata" and r["classe"] == "stop_umano":
            m = "stop_daniele"
        elif r["tipo"] == "frenata" and r["classe"] == "umano" and float(r["dec_picco"] or 0) >= DEC_FORTE:
            m = "frenata_forte_daniele"
        elif r["tipo"] == "sterzata" and float(r["sterzo_vel_picco_dps"] or 0) >= STERZO_RAPIDO:
            m = "sterzata_brusca_daniele"
        if not m:
            continue
        if r["sessione_video"] and r["frame"]:
            s, f = r["sessione_video"], int(float(r["frame"]))
            s = s if s in ses else None
        else:
            s, f = trova(ses, t_ms, sensori=os.path.basename(r["file_sensori"]))
        if s:
            ev.append(dict(motivo=m, sessione=s, frame=f, t_ms=t_ms, fonte="manovre_001.csv"))
    ev.sort(key=lambda e: (PRIO[e["motivo"]], e["sessione"], e["frame"]))
    return ev


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--max-fotogrammi", type=int, default=1500); ap.add_argument("--prova", action="store_true")
    a = ap.parse_args()
    ses = sessioni(); ev = eventi(ses)
    gia = {(r["sessione"], int(r["frame"])) for r in csv.DictReader(open(C.MANIFEST))}
    passo = max(1, round(FPS / HZ)); presi = set(); scelti = []
    for e in ev:
        fr = [f for f in range(e["frame"] - int(PRIMA_S * FPS), e["frame"] + int(DOPO_S * FPS) + 1, passo)
              if f >= 0 and (e["sessione"], f) not in gia and (e["sessione"], f) not in presi]
        if not fr or len(presi) + len(fr) > a.max_fotogrammi:
            continue
        presi.update((e["sessione"], f) for f in fr); e["n"] = len(fr); e["_fr"] = fr; scelti.append(e)
    conta = {}
    for e in scelti:
        conta[e["motivo"]] = conta.get(e["motivo"], 0) + 1
    print(f"eventi trovati {len(ev)}, scelti {len(scelti)} ({json.dumps(conta)}), fotogrammi nuovi {len(presi)}", flush=True)
    nuovo = not os.path.exists(ELENCO)
    with open(ELENCO, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["motivo", "priorita", "sessione", "frame", "t_ms", "n", "fonte"], extrasaction="ignore")
        if nuovo:
            w.writeheader()
        if not a.prova:
            w.writerows(dict(e, priorita=PRIO[e["motivo"]]) for e in scelti)
    if a.prova:
        return
    for m in PRIO:
        evm = {}
        for e in scelti:
            if e["motivo"] == m:
                evm.setdefault(e["sessione"], set()).update(e["_fr"])
        if evm:
            A.aggiungi({s: sorted(v) for s, v in evm.items()}, sorgente="difficile_" + m, cosa=m)


if __name__ == "__main__":
    main()
