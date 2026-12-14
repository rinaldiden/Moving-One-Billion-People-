#!/usr/bin/env python3
"""misura_v1_2_3.py — (14/12, solo Mac) misure del candidato v1.2.3 contro la v1.2.2 sul giro comandato 11/12 e sul giro 10/12 (muro +
auto), dai rigiochi di rigioca_giro_v1_2_3.py (catena di bordo), e regressioni sui 7 giri (rigioca_7giri_v1_2_3.py).
Per OGNI episodio a cui Daniele ha risposto (risposte_daniele_session_20261211_143045.jsonl, ultima versione della nota): cosa faceva
la v1.2.2 e cosa fa la v1.2.3 nella finestra dell'episodio, e se ora fa quello che ha detto lui (criterio scritto per episodio in ATTESO,
dalla sua nota). Uscita: stampa + asmile_v1_2_3/misure_v1_2_3.json (il rapporto lo scrive a mano chi lavora, coi numeri di qui).
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/asmile_v1_2_3/misura_v1_2_3.py
"""
import datetime, json, os

QUI = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
RUN = os.path.expanduser("~/.asmile_seg_models/pi/runs/tempo_v5")
EPI = os.path.join(ASM, "asmile-loggers", "_clip_casi_001", "session_20261211_143045", "episodi.json")
RISP = os.path.join(ASM, "training", "set_manovre", "risposte_daniele_session_20261211_143045.jsonl")
ANA = os.path.join(ASM, "asmile-loggers", "_maestro_giro_1112", "analisi.json")
FRENI = ("frena_dolce", "stop_linea", "emergenza")
HW, MEZZO = 0.65, 0.55

# criterio per episodio, dalla nota di Daniele (R1..R4 di regole_da_daniele_giro_1112.md)
R1 = [9000, 9001, 9002, 9003, 9013, 9019, 9022, 9025, 9028, 9029, 9037]
ATTESO = {**{n: ("no_sterzo_muro", "R1 sterzo mai verso il muro") for n in R1},
          9018: ("no_sterzo_muro+frena", "R1 + R2: niente sterzo verso il muro e frenata tenuta"),
          **{n: ("frena_tenuta", "R2 frenata dolce tenuta (>= 1,1 s) o emergenza") for n in (9006, 9017, 9021, 9024, 9030, 9044)},
          **{n: ("stop", "R3 stop a terra: stop_linea (visione)") for n in (9005, 9020, 9023)},
          9010: ("stop", "R3 + R4: rallentare per il veicolo e fermarsi allo stop (stop_linea)"),
          **{n: ("niente_freno", "niente frenata (macchina di lato / dritto / curva / niente motivo)") for n in (9008, 9012, 9038, 9040, 9041, 9042, 9061)},
          9009: ("frena_tenuta+dx", "R4 macchina contro: frena tenuta, sterzo solo a dx"),
          9043: ("frena_tenuta+dx", "R4 macchina contro: frena fino a fermi, sterzo solo a dx"),
          9039: ("frena_tenuta", "il maestro ha visto giusto: frenare per l'auto"),
          9026: ("emergenza", "R4 persona + macchina davanti: emergenza"),
          9062: ("rallenta", "R4 macchina che toglie la visuale: rallentare (o di piu')"),
          9032: ("rallenta", "R4 incrocio cieco: rallentare"),
          9036: ("niente_az", "bici ferma: nessun azionamento"),
          9034: (None, "sosta volontaria (arrivato a casa): non si giudica")}


def ora(t):
    return datetime.datetime.fromtimestamp(1796995849.3 - 1072.9306 + t).strftime("%H:%M:%S")


def carica(giro, ver, cor):
    p = os.path.join(RUN, f"v123_{giro}_{ver}_{cor}.json")
    return json.load(open(p))["serie"] if os.path.exists(p) else None


def mmin(v):
    return 0.30 + 0.05 * v


def verso_muro(x):
    """correzione che porta il bordo della bici sotto il margine dal muro del lato verso cui sterza (geometria di Asmile)."""
    if not x["sl"]:
        return False
    m = x["marg"][1] if x["sl"] == "dx" else x["marg"][0]
    if m is None:
        return False
    return (m + HW - MEZZO) - x["sm"] < mmin(x["v"])


def episodi_freno(ser):
    """episodi di richiesta di freno (frena_dolce/stop_linea/emergenza, passi consecutivi): (t0, t1, durata, regole, emergenza)."""
    out, cur = [], None
    for i, x in enumerate(ser):
        f = x["az"] in FRENI
        if f and cur is not None and x["t"] - ser[i - 1]["t"] <= 0.45:
            cur[1] = x["t"]; cur[3].add(x["reg"]); cur[4] |= x["az"] == "emergenza"
        elif f:
            cur = [x["t"], x["t"], 0, {x["reg"]}, x["az"] == "emergenza"]; out.append(cur)
        else:
            cur = None
    for e in out:
        e[2] = round(e[1] - e[0] + 0.2, 2)                                # un passo = ~0,2 s
    return out


def episodi_sterzo(ser):
    out, cur = [], None
    for i, x in enumerate(ser):
        if x["sl"] and cur is not None and cur[2] == x["sl"] and x["t"] - ser[i - 1]["t"] <= 0.45:
            cur[1] = x["t"]
        elif x["sl"]:
            cur = [x["t"], x["t"], x["sl"]]; out.append(cur)
        else:
            cur = None
    return out


def finestra(ser, t0, t1):
    return [x for x in ser if t0 <= x["t"] <= t1]


def giudica(tipo, ser, t):
    w = finestra(ser, t - 4.0, t + (1.0 if tipo in ("niente_freno",) else 0.5))
    if not w:
        return None, "fuori dai tratti rigiocati"
    ef = [e for e in episodi_freno(ser) if e[1] >= t - 4.0 and e[0] <= t + 0.5]
    tenuta = any(e[2] >= 1.1 or e[4] for e in ef)
    muro = [x for x in w if verso_muro(x)]
    sx = sum(1 for x in w if x["sl"] == "sx"); dx = sum(1 for x in w if x["sl"] == "dx")
    azs = {x["az"] for x in w}
    if tipo == "no_sterzo_muro":
        ok = not muro
    elif tipo == "no_sterzo_muro+frena":
        ok = not muro and tenuta
    elif tipo == "frena_tenuta":
        ok = tenuta
    elif tipo == "frena_tenuta+dx":
        ok = tenuta and sx == 0
    elif tipo == "stop":
        ok = "stop_linea" in azs
    elif tipo == "niente_freno":
        ok = not (azs & {"frena_dolce", "emergenza", "stop_linea"})
    elif tipo == "emergenza":
        ok = "emergenza" in azs
    elif tipo == "rallenta":
        ok = bool(azs & {"rallenta", "frena_dolce", "emergenza", "stop_linea"})
    elif tipo == "niente_az":
        ok = not (azs - {"niente", "allerta"}) and sx + dx == 0
    else:
        return None, ""
    fr = max(ef, key=lambda e: e[2]) if ef else None
    regs = {}
    for x in w:
        if x["az"] not in ("niente", "allerta"):
            regs[f"{x['az'].replace('sterzo_correzione', 'sterzo').replace('frena_dolce', 'frena')} {x['reg']}"] = regs.get(
                f"{x['az'].replace('sterzo_correzione', 'sterzo').replace('frena_dolce', 'frena')} {x['reg']}", 0) + 1
    desc = (", ".join(f"{k} x{v}" for k, v in sorted(regs.items(), key=lambda q: -q[1])[:4]) or "niente/allerta") + \
           (f"; freno {fr[2]:.1f} s{' EMERG' if fr[4] else ''}" if fr else "; nessun freno") + f"; sterzo sx {sx} dx {dx}" + \
           (f"; verso il muro {len(muro)}" if muro else "")
    return ok, desc


def misure_giro(ser, A):
    ef = episodi_freno(ser); es = episodi_sterzo(ser)
    dan = [(x["t0"], x["t1"]) for x in A["interventi_freno_daniele"]]
    mae = A["maestro_vs_asmile"]
    def senza_motivo(e):
        if any(a - 2 <= e[1] and e[0] <= b + 2 for a, b in dan):
            return False
        mm = [m for m in mae if e[0] - 2 <= m["t"] <= e[1] + 1]
        return bool(mm) and all(m["maestro"] == "niente" for m in mm)
    alt = sum(1 for a, b in zip(es, es[1:]) if a[2] != b[2] and b[0] - a[1] <= 1.5)
    return dict(passi=len(ser), frenate_richieste=len(ef), frenate_tenute_1_1s=sum(1 for e in ef if e[2] >= 1.1),
                durata_media_s=round(sum(e[2] for e in ef) / max(len(ef), 1), 2), emergenze=sum(1 for e in ef if e[4]),
                correzioni_sx=sum(1 for e in es if e[2] == "sx"), correzioni_dx=sum(1 for e in es if e[2] == "dx"),
                passi_sterzo_sx=sum(1 for x in ser if x["sl"] == "sx"), passi_sterzo_dx=sum(1 for x in ser if x["sl"] == "dx"),
                alternanze_sx_dx_1_5s=alt, passi_verso_muro=sum(1 for x in ser if verso_muro(x)),
                frenate_senza_motivo=sum(1 for e in ef if senza_motivo(e)),
                regole_frenate={r: sum(1 for e in ef if r in e[3]) for r in sorted({r for e in ef for r in e[3]})})


def main():
    E = {e["n"]: e for e in json.load(open(EPI))}
    R = {}
    for l in open(RISP):
        d = json.loads(l); n = json.loads(d["nota"]); r = R.setdefault(d["frenata"], {})
        r["nota"] = (n.get("nota") or r.get("nota") or "").strip(); r["motivo"] = d["motivo"] or r.get("motivo"); r["maestro"] = n.get("maestro") or r.get("maestro")
    A = json.load(open(ANA))
    S = {(v, c): carica("g1112", v, c) for v in ("v122", "v123") for c in ("bordo", "giroscopio")}
    out = dict(episodi=[], giro={}, g1012={})
    for n in sorted(R):
        tipo, cosa = ATTESO[n]
        riga = dict(n=n, ora=E[n]["ora"], t=E[n]["t"], nota=(R[n]["nota"] or R[n]["motivo"] or R[n]["maestro"] or "").replace("\n", " "), atteso=cosa)
        for (v, c), ser in S.items():
            if ser is None or tipo is None:
                continue
            ok, desc = giudica(tipo, ser, E[n]["t"])
            riga[f"{v}_{c}"] = dict(ok=ok, cosa=desc)
        out["episodi"].append(riga)
    for (v, c), ser in S.items():
        if ser:
            out["giro"][f"{v}_{c}"] = misure_giro(ser, A)
            ug = [x for x in ser if x.get("bordo")]
            out["giro"][f"{v}_{c}"]["uguali_al_bordo"] = round(sum(1 for x in ug if x["az"] == x["bordo"]["az"] and x["reg"] == x["bordo"]["reg"]) / max(len(ug), 1), 3)
    giud = [r for r in out["episodi"] if ATTESO[r["n"]][0]]
    for k in ("v122_bordo", "v123_bordo", "v122_giroscopio", "v123_giroscopio"):
        oks = [r[k]["ok"] for r in giud if k in r and r[k]["ok"] is not None]
        out.setdefault("giusti", {})[k] = f"{sum(oks)}/{len(oks)}"
    # giro 10/12 (muro + auto: 17:37:07-10 auto davanti, frenata a 7,7 m ed EMERGENZA a 3,0 m; 17:37:26-28 muro in curva, EMERGENZA a 2,0 m)
    rows = open(os.path.join(ASM, "asmile-loggers", "asmile-001", "session_20261210_173437_registri", "asmile_20261210_173438.jsonl")).readline()
    r0 = json.loads(rows); OFF = r0["t_wall"] - r0["t_ms_reg"] / 1000.0
    def t_di(hms):
        d = datetime.datetime.fromtimestamp(OFF); h, m, s = map(int, hms.split(":"))
        return d.replace(hour=h, minute=m, second=s, microsecond=0).timestamp() - OFF
    for v in ("v122", "v123"):
        ser = carica("g1012", v, "bordo")
        if not ser:
            continue
        mom = {}
        for nome, a, b in (("auto davanti 17:37:07-10", "17:37:07", "17:37:10"), ("muro in curva 17:37:26-28", "17:37:26", "17:37:28")):
            ta, tb = t_di(a) - 3.0, t_di(b) + 1.0
            w = finestra(ser, ta, tb)
            f = [x for x in w if x["az"] in FRENI]; em = [x for x in w if x["az"] == "emergenza"]
            mom[nome] = dict(primo_freno=(f"{f[0]['t'] - t_di(a):+.1f} s {f[0]['reg']} {f[0]['mot'][:60]}" if f else "NESSUNO"),
                             prima_emergenza=(f"{em[0]['t'] - t_di(a):+.1f} s {em[0]['reg']} {em[0]['mot'][:60]}" if em else "nessuna"),
                             passi_freno=len(f))
        out["g1012"][v] = dict(momenti=mom, giro=misure_giro(ser, dict(interventi_freno_daniele=[], maestro_vs_asmile=[])))
    for v in ("v122", "v123"):
        p = os.path.join(QUI, f"regressioni_7giri_{v}.json")
        if os.path.exists(p):
            out.setdefault("7giri", {})[v] = json.load(open(p))
    json.dump(out, open(os.path.join(QUI, "misure_v1_2_3.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(out["giusti"]), json.dumps(out["giro"], indent=1), json.dumps(out["g1012"], indent=1, ensure_ascii=False))
    for r in out["episodi"]:
        print(r["n"], r["ora"], (r.get("v122_bordo") or {}).get("ok"), (r.get("v123_bordo") or {}).get("ok"),
              (r.get("v122_giroscopio") or {}).get("ok"), (r.get("v123_giroscopio") or {}).get("ok"), "|", r["nota"][:60])
        for k in ("v122_bordo", "v123_bordo", "v123_giroscopio"):
            if k in r:
                print("     ", k, r[k]["cosa"][:150])


if __name__ == "__main__":
    main()
