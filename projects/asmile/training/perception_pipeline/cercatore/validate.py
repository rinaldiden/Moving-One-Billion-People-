#!/usr/bin/env python3
"""validate.py — controlla il catalogo unico dei segmenti (aiinformationarchitect.md §6). Da lanciare prima di ogni commit e alla
fine di ogni giro del cercatore. Esce con 1 se qualcosa non va (e dice cosa).

Controlli:
  1. ogni riga ha id unico 'seg_...', stato fra quelli ammessi, storia coerente (l'ultimo a_stato = stato, date in ordine);
  2. 'molto_bene' e 'bene_non_benissimo' hanno la misura con i numeri (n, ok, Wilson, versione di Asmile) e n sufficiente;
     'molto_bene' mai sotto n_min di soglie.json (con pochi dati una media bella e' una bugia);
  3. nessuna prova con percorsi di file, immagini, GPS, t_wall: il repo e' PUBBLICO (solo sessione + fotogramma + secondo);
  4. classe_idx, se c'e', esiste fra le 61 classi di Asmile (modello_pi/classi_pi.json);
  5. conferme di Daniele/stereo/vocale hanno 'chi' e 'riferimento'.
Uso: validate.py [catalogo.jsonl]
"""
import json, os, re, sys

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
STATI = {"da_misurare", "nuovo", "da_confermare", "confermata", "bene_non_benissimo", "molto_bene", "poco", "pochi_dati", "scartato"}
VIETATI_CHIAVI = {"t_wall", "lat", "lon", "gps", "gps_lat", "gps_lon", "immagine", "ritaglio", "percorso", "path", "file"}
VIETATO_TESTO = re.compile(r"(/Users/|asmile-loggers|\.jpe?g\b|\.png\b|\.npz\b|\.h264\b|\.mp4\b|~/)", re.I)


def controlla(righe, soglie, classi_ok):
    err = []
    visti = set()
    for k, r in enumerate(righe, 1):
        rid = r.get("id")
        dove = f"riga {k} ({rid})"
        if not rid or not str(rid).startswith("seg_"):
            err.append(f"{dove}: id mancante o non 'seg_...'")
        if rid in visti:
            err.append(f"{dove}: id ripetuto")
        visti.add(rid)
        st = r.get("stato")
        if st not in STATI:
            err.append(f"{dove}: stato '{st}' non ammesso")
        if st in ("molto_bene", "bene_non_benissimo"):
            m = r.get("misura") or {}
            for c in ("n", "ok", "wilson_basso", "versione_asmile", "sessioni"):
                if c not in m:
                    err.append(f"{dove}: stato {st} senza misura.{c}")
            n_min = soglie["molto_bene"]["n_min"] if st == "molto_bene" else soglie["bene_non_benissimo"]["n_min"]
            if m.get("n", 0) < n_min:
                err.append(f"{dove}: stato {st} con n={m.get('n')} < {n_min}")
            if st == "molto_bene" and m.get("wilson_basso", 0) < soglie["molto_bene"]["wilson_min"]:
                err.append(f"{dove}: molto_bene con Wilson {m.get('wilson_basso')} < {soglie['molto_bene']['wilson_min']}")
        ci = r.get("classe_idx")
        if ci is not None and ci not in classi_ok:
            err.append(f"{dove}: classe_idx {ci} non e' fra le classi di Asmile")
        for p in r.get("prove") or []:
            if not p.get("sessione") or "t_video_s" not in p:
                err.append(f"{dove}: prova senza sessione/t_video_s")
        storia = r.get("storia") or []
        if storia:
            if storia[-1].get("a_stato") != st:
                err.append(f"{dove}: l'ultima riga della storia ({storia[-1].get('a_stato')}) non e' lo stato ({st})")
            date = [s.get("quando", "") for s in storia]
            if date != sorted(date):
                err.append(f"{dove}: storia non in ordine di data (e' solo da aggiungere, mai da riscrivere)")
        for c in r.get("conferme") or []:
            if not c.get("chi") or not c.get("riferimento"):
                err.append(f"{dove}: conferma senza chi/riferimento")

        def guarda(x, via):
            if isinstance(x, dict):
                for kk, vv in x.items():
                    if str(kk).lower() in VIETATI_CHIAVI:
                        err.append(f"{dove}: campo vietato '{kk}' in {via} (niente percorsi/GPS/t_wall su git)")
                    guarda(vv, f"{via}.{kk}")
            elif isinstance(x, list):
                for vv in x:
                    guarda(vv, via)
            elif isinstance(x, str) and VIETATO_TESTO.search(x):
                err.append(f"{dove}: testo con percorso o file in {via}: {x[:60]}")
        guarda(r, "riga")
    return err


def main():
    p = sys.argv[1] if len(sys.argv) > 1 else os.path.join(QUI, "catalogo_segmenti.jsonl")
    soglie = json.load(open(os.path.join(QUI, "soglie.json")))
    classi_ok = {c["id"] for c in json.load(open(os.path.join(ASM, "training", "segmentation", "modello_pi", "classi_pi.json")))["classi"]}
    righe = []
    for k, l in enumerate(open(p), 1):
        if l.strip():
            try:
                righe.append(json.loads(l))
            except ValueError as e:
                print(f"KO riga {k}: non e' JSON ({e})"); sys.exit(1)
    err = controlla(righe, soglie, classi_ok)
    if err:
        print(f"KO {len(err)} problemi nel catalogo ({len(righe)} righe):")
        for e in err[:50]:
            print("  -", e)
        sys.exit(1)
    st = {}
    for r in righe:
        st[r["stato"]] = st.get(r["stato"], 0) + 1
    print(f"OK catalogo: {len(righe)} righe, stati {st}")


if __name__ == "__main__":
    main()
