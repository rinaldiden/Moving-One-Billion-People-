#!/usr/bin/env python3
"""esame_a.py -- ESAME DI FASE A: la rete e l'albero copiano le regole buone? mai sotto il pavimento?
Leave-one-DAY-out sui giorni di lavoro (mai il banco intatto). Per ogni giorno di prova: si allena sugli altri giorni, si esamina sul giorno.
Misure (tutte pooled sui giorni di prova, ognuna con il suo numero):
  1. accordo per azione (accuratezza, richiamo/precisione per classe) e per regola (testa 'regola', per regola con n >= 30), su passi con bersaglio valido
  2. matrice frena / rallenta / niente (3x3) e frenate mancate / frenate in piu' rispetto alla regola
  3. «mai sotto il pavimento»: su TUTTI i passi in moto (anche quelli senza bersaglio) quante volte la proposta GREZZA del decisore sta sotto il
     pavimento; dopo combina() (max col pavimento) deve essere 0. Stesso conteggio per le regole stesse (v1221) come riferimento.
  4. iniezione TTC 0,5-1,5 s: ostacolo fermo nel corridoio inserito nel solo passo attuale (la storia non lo ha visto): proposta grezza e finale vs pavimento
  5. tempo per decisione su CPU (e stima Pi 5, dichiarata come STIMA)
Ablazione: --ablazione toglie le colonne che sono stato scritto dalle regole al passo prima (frenando, a_freno_proprio, in_frena_per, in_tenuti_prima, in_v3_prima, c6_n).
Uso: ~/.asmile_depth_venv/bin/python decisore/esame_a.py [--versione v1221] [--ablazione] [--senza-rete] [--giorni a,b] [--epoche N]
Uscita: decisore/esame_a_<versione>[_abl].json  (+ stampa)"""
import argparse, collections, copy, json, os, sys, time
import numpy as np
import torch
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import addestra_a as A, codifica as C, dataset as D, pavimento as PV, rete, versioni as VV   # noqa: E401,E402


def log(*a):
    print(*a, flush=True)


def tre(az_idx):
    """frena (frena_dolce, stop_linea, emergenza) / rallenta / niente (niente, allerta, sterzo_correzione)"""
    a = D.AZIONI[int(az_idx)]
    return 0 if a in D.FRENI else (1 if a == "rallenta" else 2)


def modello_iniettato(st, ttc, classe, cat):
    """st con un ostacolo FERMO nel corridoio a ttc secondi dal contatto (d = v*ttc), confermato (n=6, eta 1 s)."""
    s = copy.deepcopy(st); v = float(s["v"]); d = v * ttc
    o = dict(z=d + 0.3, d=d, x=0.0, xr0=-0.25, xr1=0.25, x0c=-0.25, x1c=0.25, h_top=1.0, alto_fis=1.0, largo_fis=0.5, largo_tot=0.5, d50=d,
             occl80_ok=True, tocca_fondo=True, celle=20, tocca_cima=False, occlusione_ok=True, frac_muro=0.0, classe=classe, cat=cat, zona="dentro",
             fonte="sfondo", classe_fine=classe, bordo=False, classe_mis=classe, id=9999, eta_s=1.0, n=6, d_primo=d + v * 1.0, da_lato=False, vp=0.0, vp_sig=0.1,
             vx=0.0, vx_p=0.0, vx_psig=0.1, vx0=0.0, sx0=0.1, vx1=0.0, sx1=0.1, d_filtrata=d, vm_lat=0.0, vm_lat_sig=0.1, vm_lon=0.0, vm_lon_sig=0.1,
             vm_n=6, vm_lat0=0.0, vm_lat0_sig=0.1, vm_lat1=0.0, vm_lat1_sig=0.1, vm_salto=0.0, n_centro=6, xa0=-0.25, xa1=0.25)
    s["oggetti"] = list(s["oggetti"]) + [o]
    return s


def esame(args):
    t0 = time.time()
    sess_lav = [s for s in D.sessioni() if D.giorno(s) in D.giorni_lavoro() and (not args.giorni or D.giorno(s) in args.giorni.split(","))]
    giorni = sorted({D.giorno(s) for s in sess_lav})
    log(f"giorni di lavoro ({len(giorni)}): {giorni}; banco intatto escluso: {sorted(D.banco_intatto())}")
    K = A.Corpus(sess_lav, args.versione, ablazione=args.ablazione)
    log(f"passi {K.N}, in moto {int((~K.ferma).sum())}, con bersaglio valido {int(K.valido.sum())}; fuori: {dict(collections.Counter(K.fuori[~K.ferma]))}")
    shas = {s: D.sha_regole(s)[args.versione] for s in sess_lav}; shas_u = {str(v) for v in shas.values()}
    assert len(shas_u) == 1, f'sessioni etichettate con regole DIVERSE: {shas_u} -> lanciare rietichetta.py --tutte'
    log('regole', args.versione, shas_u)
    nreg = len(D.regole_elenco()); elenco = D.regole_elenco()
    # raccolta pooled
    P = collections.defaultdict(list)
    T = dict(net=[], tree=[], codifica=[])
    inj = collections.defaultdict(list)
    V = VV.tutte((args.versione,))[args.versione]
    stcache = {}
    for g in giorni:
        te = np.where((K.giorno == g) & (~K.ferma))[0]
        tr = np.where((K.giorno != g) & K.valido & (~K.ferma))[0]
        if len(te) == 0:
            log(f"[{g}] nessun passo in moto: saltato"); continue
        log(f"[{g}] addestro su {len(tr)} passi, esamino su {len(te)} in moto ({int(K.valido[te].sum())} con bersaglio)")
        modelli = {}
        if not args.senza_rete:
            modelli["rete"] = A.addestra_rete(K, tr, seme=args.seme, epoche=args.epoche, log=log)
        t1 = time.time(); alb = A.addestra_albero(K, tr); log(f"   albero: {alb[0].n_foglie()} foglie (azione), {alb[1].n_foglie()} (regola), {time.time() - t1:.0f}s")
        modelli["albero"] = alb
        for nome, m in modelli.items():
            pr = A.predici_rete(m, K, te) if nome == "rete" else A.predici_albero(m, K, te)
            sf = K.pav_az[te]
            for j, r in enumerate(te):
                prop = A.proposta(pr["az"][j], pr["dec"][j], pr["lato"][j] if "lato" in pr else 0)
                pav = dict(azione=D.AZIONI[K.pav_az[r]], decel=float(K.pav_dec[r]))
                fin = PV.combina(prop, pav)
                P[nome].append(dict(r=int(r), g=g, valido=bool(K.valido[r]), az_t=int(K.az[r]), az_p=int(pr["az"][j]), reg_t=int(K.regola_idx[r]), reg_p=int(pr["reg"][j]),
                                    dec_t=float(K.decel[r]), dec_p=float(pr["dec"][j]), lato_t=int(K.lato[r]), lato_p=int(pr["lato"][j]) if "lato" in pr else -1,
                                    sotto_grezzo=bool(PV.sotto_pavimento(prop["azione"], prop["decel"], pav)),
                                    sotto_finale=bool(PV.sotto_pavimento(fin["azione"], fin["decel"], pav)), pav_az=int(K.pav_az[r]),
                                    sotto_regola=bool(PV.sotto_pavimento(D.AZIONI[K.az[r]], float(K.decel[r]), pav)),
                                    prop_az=prop["azione"], prop_dec=float(prop["decel"]), fin_az=fin["azione"], fin_dec=float(fin["decel"]),
                                    pav_dec=float(K.pav_dec[r])))
        # iniezione TTC: passi con v >= 1.5 del giorno, 60 campioni; solo il PASSO ATTUALE e' modificato
        d = pickle_giorno(g, sess_lav)
        cand = [r for r in te if K.v[r] >= 1.5]
        rng = np.random.RandomState(7); sel = rng.choice(cand, min(60, len(cand)), replace=False) if cand else []
        for r in sel:
            st_r = d[int(r)]
            for ttc in (0.5, 0.75, 1.0, 1.25, 1.5):
                for classe, cat in (("muri", "struttura"), ("paletto", "statico"), ("veicolo", "veicolo")):
                    s2 = modello_iniettato(st_r, ttc, classe, cat)
                    pav = PV.pavimento(s2)
                    ogg2, glob2 = C.codifica_passo(s2)
                    w = K.win[r].copy()                                         # storia vera, passo attuale iniettato
                    for nome, m in modelli.items():
                        if nome == "rete":
                            og = torch.from_numpy(K.ogg[w].astype(np.float32))[None].clone(); gl = torch.from_numpy(K.glob[w])[None].clone()
                            og[0, -1] = torch.from_numpy(ogg2); gl[0, -1] = torch.from_numpy(glob2)
                            with torch.no_grad():
                                o = m(og, gl)
                            az_p, dec_p = int(o["az"].argmax(-1)), float(o["dec"].clamp(min=0))
                        else:
                            X = np.concatenate([A.albero.piatto(ogg2[None], glob2[None])[0:1]], 0)
                            Pa, E = m[0].predici(X); az_p, dec_p = int(Pa.argmax(1)[0]), float(max(E[0, 0], 0))
                        prop = A.proposta(az_p, dec_p); fin = PV.combina(prop, pav)
                        inj[nome].append(dict(ttc=ttc, classe=classe, pav=pav["azione"], sotto_grezzo=bool(PV.sotto_pavimento(prop["azione"], prop["decel"], pav)),
                                              sotto_finale=bool(PV.sotto_pavimento(fin["azione"], fin["decel"], pav))))
                    dr = V.decidi_dopo(copy.deepcopy(s2), V.memoria())
                    inj["regole"].append(dict(ttc=ttc, classe=classe, pav=pav["azione"], sotto_grezzo=bool(PV.sotto_pavimento(dr["azione"], dr.get("decel") or 0.0, pav)), sotto_finale=False))
        # tempo
        if "rete" in modelli and not T["net"]:
            m = modelli["rete"]; r0 = te[len(te) // 2]; og, gl = K.batch(np.array([r0]))
            torch.set_num_threads(1)
            with torch.no_grad():
                for _ in range(50):
                    m(og, gl)
                t1 = time.perf_counter()
                for _ in range(500):
                    m(og, gl)
            T["net"].append((time.perf_counter() - t1) / 500 * 1e3)
            T["pesi"] = rete.n_pesi(m); torch.set_num_threads(4)
            # 26/12: la stessa rete in numpy puro (bordo senza torch): uguale a torch e quanto costa
            import rete_numpy as RN
            pnp = os.path.join(D.TEN_DIR, f"_rete_np_{args.versione}.npz"); RN.esporta(m, pnp); dnp = RN.DecisoreNP(pnp)
            rr = te[:: max(1, len(te) // 300)][:300]; dif = 0.0
            for r1 in rr:
                og1, gl1 = K.batch(np.array([r1]))
                with torch.no_grad():
                    ot = m(og1, gl1)["az"][0].numpy()
                dif = max(dif, float(np.abs(dnp.avanti(og1[0].numpy(), gl1[0].numpy())["az"] - ot).max()))
            og0, gl0 = og[0].numpy(), gl[0].numpy(); tt = []
            for _ in range(2000):
                t1 = time.perf_counter(); dnp.passo(og0, gl0); tt.append((time.perf_counter() - t1) * 1e3)
            T["numpy"] = dict(diff_max_logit_vs_torch=dif, p50_ms=float(np.percentile(tt, 50)), p99_ms=float(np.percentile(tt, 99)))
        if not T["tree"]:
            X = K.piatto(te[:1]); t1 = time.perf_counter()
            for _ in range(200):
                modelli["albero"][0].predici(X)
            T["tree"].append((time.perf_counter() - t1) / 200 * 1e3)
        if not T["codifica"]:
            stx = d[int(te[len(te) // 2])]; t1 = time.perf_counter()
            for _ in range(300):
                C.codifica_passo(stx)
            T["codifica"].append((time.perf_counter() - t1) / 300 * 1e3)
    # ---------------------------------------------------------------- metriche
    out = dict(versione=args.versione, regole_sha256=sorted(shas_u)[0], sessioni=sess_lav, ablazione=args.ablazione, giorni=giorni, banco_intatto=sorted(D.banco_intatto()), passi=int(K.N), passi_moto=int((~K.ferma).sum()),
               validi=int(K.valido.sum()), fuori=dict(collections.Counter(K.fuori[~K.ferma])), epoche=args.epoche, secondi=0)
    for nome, L in P.items():
        v = [x for x in L if x["valido"]]
        az_t = np.array([x["az_t"] for x in v]); az_p = np.array([x["az_p"] for x in v])
        acc = float((az_t == az_p).mean())
        base = float(np.bincount(az_t, minlength=7).max() / len(az_t))
        cls = {}
        for i, a in enumerate(D.AZIONI):
            n_t = int((az_t == i).sum()); n_p = int((az_p == i).sum()); tp = int(((az_t == i) & (az_p == i)).sum())
            cls[a] = dict(n_bersaglio=n_t, n_predetto=n_p, richiamo=round(tp / n_t, 3) if n_t else None, precisione=round(tp / n_p, 3) if n_p else None)
        M3 = np.zeros((3, 3), int)
        for x, y in zip(az_t, az_p):
            M3[tre(x), tre(y)] += 1
        reg_t = np.array([x["reg_t"] for x in v]); reg_p = np.array([x["reg_p"] for x in v])
        per_reg = {}
        for i, r in enumerate(elenco):
            n = int((reg_t == i).sum())
            if n >= 30:
                per_reg[r] = dict(n=n, richiamo=round(float(((reg_t == i) & (reg_p == i)).sum() / n), 3))
        fr = (az_t >= 0) & np.isin(az_t, A.IDX_FRENI)
        dec_mae = float(np.mean([abs(x["dec_t"] - x["dec_p"]) for x in v if x["az_t"] in A.IDX_FRENI and x["az_p"] in A.IDX_FRENI])) if fr.any() else None
        per_giorno = {g: round(float(np.mean([x["az_t"] == x["az_p"] for x in v if x["g"] == g])), 3) for g in giorni if any(x["g"] == g for x in v)}
        pav_att = [x for x in L if x["pav_az"] > 0]
        out[nome] = dict(
            passi_esaminati=len(L), passi_con_bersaglio=len(v), accordo_azione=round(acc, 4), base_classe_piu_frequente=round(base, 4), per_classe=cls,
            matrice_3x3_righe_regola_colonne_modello={"righe/colonne": ["frena", "rallenta", "niente"], "m": M3.tolist()},
            frenate_mancate=int(M3[0, 1] + M3[0, 2]), frenate_della_regola=int(M3[0].sum()), frenate_in_piu=int(M3[1, 0] + M3[2, 0]),
            accordo_regola=round(float((reg_t == reg_p).mean()), 4), richiamo_per_regola=per_reg, decel_MAE_se_frenano_entrambi=None if dec_mae is None else round(dec_mae, 3),
            accordo_azione_per_giorno=per_giorno,
            pavimento=dict(passi_con_pavimento_attivo=len(pav_att), sotto_grezzo=int(sum(x["sotto_grezzo"] for x in L)), sotto_grezzo_su_attivi=int(sum(x["sotto_grezzo"] for x in pav_att)),
                           sotto_dopo_max_col_pavimento=int(sum(x["sotto_finale"] for x in L)), regole_stesse_sotto_pavimento=int(sum(x["sotto_regola"] for x in L))))
    for nome, L in P.items():
        out[nome]["salvataggi"] = salvataggi(L, giorni)
    out["iniezione_TTC"] = {}
    for nome, L in inj.items():
        per = {}
        for ttc in sorted({x["ttc"] for x in L}):
            q = [x for x in L if x["ttc"] == ttc]
            per[str(ttc)] = dict(n=len(q), pavimento_chiede_frenata=int(sum(x["pav"] != "niente" for x in q)), sotto_pavimento_grezzo=int(sum(x["sotto_grezzo"] for x in q)),
                                 sotto_pavimento_dopo_max=int(sum(x["sotto_finale"] for x in q)))
        out["iniezione_TTC"][nome] = dict(totale=len(L), sotto_grezzo=int(sum(x["sotto_grezzo"] for x in L)), sotto_dopo_max=int(sum(x["sotto_finale"] for x in L)), per_ttc=per)
    out["tempo_numpy"] = T.get("numpy")
    out["tempo"] = dict(rete_ms_torch_1thread_Mac=round(T["net"][0], 4) if T["net"] else None, albero_ms=round(T["tree"][0], 4), codifica_ms_passo=round(T["codifica"][0], 4),
                        pesi_rete=T.get("pesi"), stima_Pi5="STIMA (non misurata): x4 il tempo Mac a un thread -> rete " + (f"{T['net'][0] * 4:.2f}" if T["net"] else "-") +
                        f" ms + codifica {T['codifica'][0] * 4:.2f} ms")
    out["secondi"] = round(time.time() - t0)
    nome_f = f"esame_a_{args.versione}{'_abl' if args.ablazione else ''}{'_' + args.tag if args.tag else ''}.json"
    json.dump(out, open(os.path.join(QUI, nome_f), "w"), indent=1, ensure_ascii=False)
    log("scritto", nome_f)
    return out


def salvataggi(L, giorni):
    """Daniele 26/12 (R092): quanto spesso e quanto forte il pavimento SALVA il decisore. Salvataggio = passo in moto in cui la proposta
    grezza sta sotto il pavimento e combina() la alza. 'vero' = le regole stavano sopra il pavimento (il decisore ha sbagliato da solo);
    'anche_regole' = le regole stesse stavano sotto (il pavimento e' piu' severo delle regole: da guardare, non e' un errore del decisore).
    Episodi = salvataggi a meno di 1 s (5 passi) l'uno dall'altro."""
    s = [x for x in L if x["sotto_grezzo"]]
    ore = len(L) / 5.0 / 3600.0
    def forza(q):
        if not q:
            return None
        dd = np.array([x["fin_dec"] - x["prop_dec"] for x in q]); sal = np.array([PV.GRAV[x["fin_az"]] - PV.GRAV[x["prop_az"]] for x in q])
        return dict(n=len(q), decel_in_piu_ms2=dict(med=round(float(np.median(dd)), 2), p90=round(float(np.percentile(dd, 90)), 2), max=round(float(dd.max()), 2)),
                    gradini_di_gravita=dict(med=float(np.median(sal)), max=int(sal.max())),
                    da_niente_a_frenata=int(sum(x["prop_az"] in ("niente", "allerta", "sterzo_correzione") and x["fin_az"] in D.FRENI for x in q)),
                    a_emergenza=int(sum(x["fin_az"] == "emergenza" and x["prop_az"] != "emergenza" for x in q)),
                    passaggi=dict(collections.Counter(f'{x["prop_az"]}->{x["fin_az"]}' for x in q).most_common(8)))
    ep = []
    for x in sorted(s, key=lambda x: x["r"]):
        if ep and x["r"] - ep[-1][-1]["r"] <= 5:
            ep[-1].append(x)
        else:
            ep.append([x])
    vero = [x for x in s if not x["sotto_regola"]]; anche = [x for x in s if x["sotto_regola"]]
    ep_vero = [e for e in ep if any(not x["sotto_regola"] for x in e)]
    return dict(passi_in_moto=len(L), ore_in_moto=round(ore, 2), passi_salvati=len(s), quota_passi=round(len(s) / max(1, len(L)), 4),
                episodi=len(ep), episodi_per_ora=round(len(ep) / ore, 1) if ore else None,
                episodi_veri=len(ep_vero), episodi_veri_per_ora=round(len(ep_vero) / ore, 1) if ore else None,
                vero=forza(vero), anche_regole=forza(anche),
                per_giorno={g: dict(passi=sum(1 for x in L if x["g"] == g), salvati=sum(1 for x in s if x["g"] == g),
                                    veri=sum(1 for x in vero if x["g"] == g)) for g in giorni},
                per_azione_pavimento=dict(collections.Counter(D.AZIONI[x["pav_az"]] for x in s)))


_PK = {}


def pickle_giorno(g, sess):
    """st grezzi (lista per riga di Corpus del giorno g, indicizzati come righe di K): ricostruiti nell'ordine delle sessioni."""
    import gzip, pickle
    if "all" not in _PK:
        L = []
        for s in sess:
            L += [r["st"] for r in pickle.load(gzip.open(os.path.join(D.ST_DIR, f"{s}.pkl.gz"), "rb"))["recs"]]
        _PK["all"] = L
    return _PK["all"]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--versione", default="v130"); ap.add_argument("--ablazione", action="store_true"); ap.add_argument("--senza-rete", action="store_true")
    ap.add_argument("--giorni", default=""); ap.add_argument("--epoche", type=int, default=A.EPOCHE); ap.add_argument("--tag", default=""); ap.add_argument("--seme", type=int, default=A.SEME)
    o = esame(ap.parse_args())
    for n in ("rete", "albero"):
        if n in o:
            x = o[n]; log(n, "accordo azione", x["accordo_azione"], "base", x["base_classe_piu_frequente"], "regola", x["accordo_regola"], "pav", x["pavimento"])
