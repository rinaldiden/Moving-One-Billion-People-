#!/usr/bin/env python3
"""coppie_stereo_indice.py — INDICE delle sessioni di #001 sul Mac: sfasamento sinistra/destra per tratto (09/12).
Legge tutti i frames_*.csv (asmile-001, _terabox/*, _solo_movimento) e, se i video ci sono, controlla che le righe del CSV
corrispondano ai fotogrammi (registratore vecchio/orologio finto: no). Scrive:
  agents/prove/coppie_sfasate_20261209/indice_sessioni.json  (tutto, con i tratti)
  agents/prove/coppie_sfasate_20261209/indice_sessioni.csv   (una riga per sessione)
Uso: ~/.asmile_depth_venv/bin/python training/coppie_stereo_indice.py"""
import csv, glob, json, os, sys
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import coppie_stereo as CS

ASM = os.path.dirname(QUI)
LOGS = os.path.join(ASM, "asmile-loggers")
OUT = os.path.join(ASM, "agents", "prove", "coppie_sfasate_20261209")


def main():
    dirs = {}
    for f in sorted(glob.glob(os.path.join(LOGS, "**", "frames_left.csv"), recursive=True)):
        d = os.path.dirname(f); n = os.path.basename(d)
        if "/logger" in d or "asmile-logger/" in d:
            continue
        dirs.setdefault(n, []).append(d)
    righe, tutto = [], []
    for n, ds in sorted(dirs.items()):
        d = sorted(ds, key=lambda x: (CS.video_sessione(x) is None, len(x)))[0]   # preferisco la copia coi video
        try:
            c = CS.Coppie(d)
        except Exception as e:
            continue
        if len(c.tsL) == 0:
            continue
        r = c.riassunto(); r["cartella"] = os.path.relpath(d, ASM)
        r["video_sul_mac"] = CS.video_sessione(d) is not None
        r["csv_indicizza_video"] = CS.csv_indicizza_video(d) if r["video_sul_mac"] else None
        if r["video_sul_mac"] is False and abs(r["n_sinistri"] - r["n_destri"]) > CS.TOLL_RIGHE:
            r["csv_indicizza_video"] = "dubbio (righe L/R molto diverse)"
        r["tratti"] = [t for t in r["tratti"] if t["n"] >= 15 or t["off"] not in (0, None)]
        tocca = r["sfasate"] > 0
        stato = ("SFASATA" if tocca else "ok") if r["csv_indicizza_video"] is not False else "CSV NON INDICIZZA IL VIDEO"
        r["stato"] = stato
        tutto.append(r)
        righe.append(dict(sessione=n, stato=stato, sinistri=r["n_sinistri"], destri=r["n_destri"], coppie_valide=r["coppie_valide"],
                          scartate_oltre_5ms=r["scartate"], sfasate=r["sfasate"], pct_sfasate=r["pct_sfasate"],
                          offset_visti=json.dumps(r["offset_visti"]), scarto_ms_mediana=r["scarto_ms_mediana"],
                          video_sul_mac=r["video_sul_mac"], csv_indicizza_video=r["csv_indicizza_video"],
                          n_tratti_sfasati=sum(1 for t in r["tratti"] if t["off"] not in (0, None)), cartella=r["cartella"]))
        print(n, stato, r["pct_sfasate"], r["offset_visti"], flush=True)
    os.makedirs(OUT, exist_ok=True)
    json.dump(dict(regola="coppia valida se gli scatti (sensor_ts_ns) distano < 5 ms, come camere.py; off = destro - sinistro",
                   sessioni=tutto), open(os.path.join(OUT, "indice_sessioni.json"), "w"), indent=1)
    with open(os.path.join(OUT, "indice_sessioni.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(righe[0])); w.writeheader(); w.writerows(righe)
    print(f"{len(righe)} sessioni, sfasate {sum(1 for r in righe if r['stato'] == 'SFASATA')}")


if __name__ == "__main__":
    main()
