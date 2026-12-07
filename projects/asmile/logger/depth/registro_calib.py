#!/usr/bin/env python3
"""registro_calib.py — quale calibrazione vale per una sessione, e quali sessioni sono di calibrazione (Daniele 05/12).

Regola: ogni calibrazione si salva in un file CON LA DATA (mai sovrascritto) e si registra in registro_calib.json con
l'ora da cui vale. A ogni sessione si lega quella valida quando è stata girata: l'ultima voce con 'da' <= ora della
sessione (nome <data>_<ora>, ora locale). Le sessioni davanti al tabellone sono CALIBRAZIONE, non giri: chi costruisce
manovre, situazioni o dataset di guida le salta (sessione_di_calibrazione).

Uso da codice:
    from registro_calib import calib_per_sessione, sessione_di_calibrazione
    path, voce = calib_per_sessione("logger02", "clip_20261205_093000_A_00003.h264")
Uso da riga di comando:
    registro_calib.py <unita> <sessione>                       quale calib vale, ed è una sessione di calibrazione?
    registro_calib.py aggiungi <unita> <file.json> --da 2026-12-05T09:30 --altezza 0.712 --nota "..."
    registro_calib.py segna-calibrazione <unita> <sessione> [--scheda A] --nota "..."
"""
import argparse, datetime, json, os, re, sys

QUI = os.path.dirname(os.path.abspath(__file__))
REGISTRO = os.path.join(QUI, "registro_calib.json")
_RE = re.compile(r"(20\d{6})_(\d{6})")


def _carica():
    return json.load(open(REGISTRO))


def _salva(r):
    tmp = REGISTRO + ".tmp"
    with open(tmp, "w") as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, REGISTRO)


def sessione_id(nome):
    """'clip_20261205_093000_A_00003.h264' / 'session_20261202_101500' / '20261205_093000' -> '20261205_093000'"""
    m = _RE.search(os.path.basename(str(nome)))
    return f"{m[1]}_{m[2]}" if m else None


def ora_sessione(nome):
    s = sessione_id(nome)
    return datetime.datetime.strptime(s, "%Y%m%d_%H%M%S") if s else None


def calib_per_sessione(unita, nome):
    """(percorso del json, voce del registro) della calibrazione valida quando la sessione è stata girata.
    (None, motivo) se la sessione è prima di ogni calibrazione registrata o il nome non ha data/ora."""
    t = ora_sessione(nome)
    if t is None:
        return None, f"nessuna data/ora nel nome {nome!r}"
    voci = _carica()["calibrazioni"].get(unita)
    if not voci:
        return None, f"nessuna calibrazione registrata per {unita}"
    sel = None
    for v in sorted(voci, key=lambda v: v["da"]):
        if datetime.datetime.fromisoformat(v["da"]) <= t:
            sel = v
    if sel is None:
        return None, f"{unita} {sessione_id(nome)}: prima della prima calibrazione ({voci[0]['da']})"
    return os.path.join(QUI, sel["file"]), sel


def sessione_di_calibrazione(unita, nome):
    """la voce se la sessione è di calibrazione (tabellone), altrimenti None."""
    s = sessione_id(nome)
    if not s:
        return None
    lst = _carica().get("sessioni_calibrazione", {}).get(unita, [])
    for v in lst:
        if v["sessione"] == s:
            return v
    if "_B_" in os.path.basename(str(nome)):        # B non segnata (non raggiungibile): stessa regola di abbinamento A/B
        t = ora_sessione(s)                          # del monitor: la B parte da 1 min prima a 5 min dopo la A
        for v in lst:
            if v.get("scheda") == "A" and -60 <= (t - ora_sessione(v["sessione"])).total_seconds() <= 300:
                return dict(v, nota=v["nota"] + f" (camera B {s}, abbinata alla A per l'ora)")
    return None


def aggiungi(unita, file, da, nota, altezza=None):
    if not os.path.exists(os.path.join(QUI, file)):
        sys.exit(f"{file} non esiste in {QUI}")
    if not re.search(r"20\d{6}", file):
        sys.exit(f"{file}: il nome deve avere la data (es. calib_{unita}.20261205.json)")
    datetime.datetime.fromisoformat(da)
    r = _carica()
    voci = r["calibrazioni"].setdefault(unita, [])
    if any(v["file"] == file for v in voci):
        sys.exit(f"{file} già nel registro")
    v = {"da": da, "file": file, "nota": nota}
    if altezza:
        v["altezza_camere_m"] = altezza               # misurata col metro per questo montaggio
    voci.append(v)
    voci.sort(key=lambda v: v["da"])
    _salva(r)


def segna_calibrazione(unita, sessione, scheda, nota):
    s = sessione_id(sessione)
    if not s:
        sys.exit(f"nessuna data/ora in {sessione!r}")
    r = _carica()
    lst = r.setdefault("sessioni_calibrazione", {}).setdefault(unita, [])
    if any(v["sessione"] == s for v in lst):
        return
    v = {"sessione": s, "nota": nota}
    if scheda:
        v["scheda"] = scheda
    lst.append(v)
    _salva(r)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "aggiungi":
        ap = argparse.ArgumentParser(prog="registro_calib.py aggiungi")
        ap.add_argument("cmd"); ap.add_argument("unita"); ap.add_argument("file")
        ap.add_argument("--da", required=True); ap.add_argument("--nota", required=True)
        ap.add_argument("--altezza", type=float, help="altezza camere col metro, m")
        a = ap.parse_args(); aggiungi(a.unita, a.file, a.da, a.nota, a.altezza); return
    if len(sys.argv) > 1 and sys.argv[1] == "segna-calibrazione":
        ap = argparse.ArgumentParser(prog="registro_calib.py segna-calibrazione")
        ap.add_argument("cmd"); ap.add_argument("unita"); ap.add_argument("sessione")
        ap.add_argument("--scheda", default=""); ap.add_argument("--nota", required=True)
        a = ap.parse_args(); segna_calibrazione(a.unita, a.sessione, a.scheda, a.nota); return
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("unita"); ap.add_argument("sessione")
    a = ap.parse_args()
    p, v = calib_per_sessione(a.unita, a.sessione)
    print(f"calibrazione: {os.path.basename(p)} — {v['nota']}" if p else f"calibrazione: nessuna ({v})")
    c = sessione_di_calibrazione(a.unita, a.sessione)
    print(f"sessione di CALIBRAZIONE (non un giro): {c['nota']}" if c else "sessione normale (giro)")


if __name__ == "__main__":
    main()
