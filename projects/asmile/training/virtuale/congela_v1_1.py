#!/usr/bin/env python3
"""congela_v1_1.py — scrive training/virtuale/asmile_v1_1.json: la VERSIONE 1.1 di Asmile FISSATA (07/12).

Perche' una 1.1: dopo la v1.0 (asmile_v1.json, 06/12) e' arrivata la FONTE UNICA dello sterzo per epoca (d8ef9cda, Daniele 07/12:
encoder rimontato il 04/12 col verso INVERTITO, centro 2440, dx 344, sx 4520, trasmissione 1:18,75). Sono cambiati file della v1
(corridoio di bordo, rigioco, limiti sterzo) e gli sha256 della 1.0 non tornano piu'.
La 1.1 = gli STESSI pezzi della 1.0 (congela_v1.FILE) + lo sterzo per epoca (config/epoche_sterzo_001.json, pi/steering/sterzo_calib.py)
+ gli script VESC corretti + i test che lo controllano. I numeri di prova sono rifatti (asmile_nuovo.py --tag v1_1, prova_banco_v1_ombra.py
--tag v1_1) e confrontati con la 1.0: i 5 giri sono tutti dell'epoca 13/11-04/12, quindi devono essere IDENTICI.
"""
import datetime, json, os, subprocess

import congela_v1 as C

QUI = C.QUI; ASM = C.ASM
FILE = {k: list(v) for k, v in C.FILE.items()}
FILE["sterzo_per_epoca"] = ["config/epoche_sterzo_001.json", "pi/steering/sterzo_calib.py", "config/zeri_sterzo_001.json"]
FILE["script_vesc_corretti"] = ["pi/steering/vesc_return_centro_001.py", "pi/steering/sterzo_fluido_001.py", "pi/steering/sterzo_vel_001.py",
                                "pi/steering/sterzo_campo_001.py", "pi/steering/sterzo_rpm_001.py", "pi/steering/sterzo_vel_daniele_001.py",
                                "pi/steering/sterzo_vel_semplice.py", "pi/steering/tieni_handbrake_001.py", "pi/steering/tach_encoder_map.py",
                                "pi/steering/calibrate_steering_limits.py", "pi/steering/safety_001.py", "pi/steering/vesc_mcconf_limiti_001.py"]
FILE["esclusioni_e_controlli"] += ["pi/steering/test_vesc_001_rifiuti.py", "pi/autonomous/test_corridoio.py",
                                   "training/traiettoria/test_corridoio_due_letture.py"]
SESS = ["session_20261203_114254", "session_20261203_171330", "session_20261203_173452", "session_20261201_151327",
        "session_20261130_155957_39cced83"]


def main():
    git = lambda *a: subprocess.run(["git", "-C", ASM] + list(a), capture_output=True, text=True).stdout.strip()
    commit = git("rev-parse", "HEAD")
    V1 = json.load(open(os.path.join(QUI, "asmile_v1.json")))
    files = {}
    for gruppo, lista in FILE.items():
        for rel in lista:
            ab = rel if os.path.isabs(rel) else os.path.join(ASM, rel)
            key = ("~/.asmile_seg_models/pi/" + os.path.basename(rel)) if os.path.isabs(rel) else rel
            sporco = bool(git("status", "--porcelain", "--", rel)) if not os.path.isabs(rel) else None
            h = C.sha(ab)
            v1 = V1["file"].get(key)
            files[key] = dict(gruppo=gruppo, sha256=h, byte=os.path.getsize(ab),
                              dalla_v1=("nuovo" if v1 is None else "uguale" if v1["sha256"] == h else "cambiato"),
                              **({} if sporco is None else {"diverso_dal_commit": sporco}))
    R1 = json.load(open(os.path.join(QUI, "risultati_asmile_nuovo_v1.json")))
    R = json.load(open(os.path.join(QUI, "risultati_asmile_nuovo_v1_1.json")))
    B1 = json.load(open(os.path.join(QUI, "risultati_banco_v1_ombra.json")))
    B = json.load(open(os.path.join(QUI, "risultati_banco_v1_1_ombra.json")))
    F = json.load(open(os.path.join(QUI, "ferma_v1_misure.json")))
    RUN = os.path.expanduser("~/.asmile_seg_models/pi/runs/tempo_v5")
    num, confronto = {}, {}
    for s in SESS:
        v, v1, fm = R["sessioni"][s], R1["sessioni"][s], F["sessioni"][s]
        serie = json.load(open(os.path.join(RUN, f"nuovo_{s}_v1_1.json"))); serie1 = json.load(open(os.path.join(RUN, f"nuovo_{s}_v1.json")))
        uguale = {k: v[k] == v1[k] for k in ("prima", "dopo", "frenate_vere_perse_rispetto_a_prima", "frenate_daniele", "in_piu_dopo",
                                             "conteggi", "regole_per_frenata", "correzioni")}
        uguale["serie_azioni"] = serie["serie"] == serie1["serie"]
        uguale["corridoio_XC"] = serie["XC"] == serie1["XC"]
        bb, bb1 = B["sessioni"][s], B1["sessioni"][s]
        uguale["banco_ombra"] = all(bb[k] == bb1[k] for k in ("stessa_azione", "stesso_frena_si_no", "emergenze_bordo", "errori", "azioni"))
        confronto[s] = dict(epoca_sterzo=bb.get("epoca_sterzo"), **uguale)
        num[s] = dict(frenate_daniele=v["dopo"]["frenate_daniele"], escluse_dal_registro=v["frenate_escluse_dal_registro"],
                      prima=dict(prese=v["prima"]["prese"], emergenze=v["prima"]["emergenze"], in_piu=v["prima"]["in_piu"],
                                 in_piu_al_minuto_in_moto=fm["in_piu_al_minuto_vero_prima"]),
                      v1_1=dict(prese=v["dopo"]["prese"], emergenze=v["dopo"]["emergenze"], in_piu=v["dopo"]["in_piu"],
                                in_piu_al_minuto_in_moto=fm["in_piu_al_minuto_vero_dopo"]),
                      v1_0=dict(prese=v1["dopo"]["prese"], emergenze=v1["dopo"]["emergenze"], in_piu=v1["dopo"]["in_piu"]),
                      minuti_in_moto=fm["minuti_v_sopra_0_3"], frenate_vere_perse_rispetto_a_prima=v["frenate_vere_perse_rispetto_a_prima"],
                      regole_us_mac=v["regole_us"],
                      banco_ombra=dict((k, bb[k]) for k in ("stessa_azione", "stesso_frena_si_no", "errori", "ms_passo_mac_mediana")))
    T, T1 = R["totale"], R1["totale"]; ft = F["totale"]
    tutto_uguale = all(all(x for k, x in c.items() if k != "epoca_sterzo") for c in confronto.values())
    out = dict(
        nome="Asmile", versione="1.1", data=datetime.date.today().isoformat(), commit_codice=commit, deriva_da="training/virtuale/asmile_v1.json (1.0)",
        cosa="Asmile v1.0 (segmentazione round4 c1 INT8 + stereo due camere + oggetti ricchi + tracce + filtri F* + linea di stop + corridoio NUOVO "
             "linea Tesla T4 + regole deterministiche di Daniele + bici ferma = nessun azionamento) con lo STERZO PER EPOCA: una sola fonte "
             "(config/epoche_sterzo_001.json + pi/steering/sterzo_calib.py) per corridoio di bordo, rigioco, maestro e script VESC. Dal 07/12 "
             "(rimontaggio encoder 04/12): centro 2440, dx 344, sx 4520, il valore SALE verso SX (verso invertito), trasmissione motore:piantone "
             "1:18,75; i giri vecchi restano letti con la loro epoca. In OMBRA a bordo: comanda=False.",
        stato="FISSATA, da firmare da Daniele. Non installata (#001 spento). Non caricata su Hugging Face.",
        cambiato_dalla_v1_0=[
            "sterzo per epoca: config/epoche_sterzo_001.json, pi/steering/sterzo_calib.py (nuovi)",
            "pi/autonomous/corridoio.py e training/traiettoria/corridoio_due_letture.py: gradi dallo sterzo_calib (verso dell'epoca), linea Tesla "
            "in gradi dal dritto vero dell'epoca",
            "rigioco (asmile_nuovo, rigioca_corridoio_v5, maestro_video, prove_corridoio): ogni giro con la calib della SUA epoca; corrette due righe "
            "finite in un commento in d8ef9cda (il rigioco non partiva)",
            "asmile_v1_ombra.py: VERSIONE 1.1, calib opzionale per il banco (a bordo: ultima epoca)",
            "fleet/001/data/steering_limits_asmile-001.json: zeri 07/12 (centro 2440, dx 344, sx 4520, sale verso SX)",
            "script VESC: centro/finecorsa/verso/segno motore/giri elettrici dall'epoca, nessun numero scritto nel codice; guadagni e tetti NON "
            "toccati (da decidere con Daniele per 1:18,75)",
        ],
        file=files,
        numeri_di_prova=dict(
            come=V1["numeri_di_prova"]["come"].replace("--tag v1", "--tag v1_1") + " Banco ombra: prova_banco_v1_ombra.py --tag v1_1 "
                 "(AsmileV1Ombra riga per riga del sensor_hub, calib sterzo dell'epoca del giro). Minuti in moto e bici ferma da ferma_v1_misure.json "
                 "(le serie di azioni sono identiche alla v1.0, quindi anche queste misure).",
            giri_di_taratura=V1["numeri_di_prova"]["giri_di_taratura"], giro_di_prova=V1["numeri_di_prova"]["giro_di_prova"],
            totale=dict(frenate_daniele=T["dopo"]["frenate_daniele"],
                        prima=dict(prese=T["prima"]["prese"], emergenze=T["prima"]["emergenze"], in_piu=T["prima"]["in_piu"]),
                        v1_1=dict(prese=T["dopo"]["prese"], emergenze=T["dopo"]["emergenze"], in_piu=T["dopo"]["in_piu"]),
                        v1_0=dict(prese=T1["dopo"]["prese"], emergenze=T1["dopo"]["emergenze"], in_piu=T1["dopo"]["in_piu"]),
                        minuti_in_moto=round(ft["pm"], 1), in_piu_al_minuto_in_moto=dict(prima=round(ft["pi"] / ft["pm"], 2), v1_1=round(ft["di"] / ft["pm"], 2)),
                        emergenze_da_fermi=dict(prima=ft["e0"], v1_1=ft["e1"]), azionamenti_da_fermi=dict(prima=ft["a0"], v1_1=ft["a1"])),
            confronto_con_v1_0=dict(
                identico=tutto_uguale,
                perche="i 5 giri sono tutti dell'epoca sterzo 13/11-04/12 (centro 4112, sale verso DX, dritto vero +55 passi): con la calib per epoca "
                       "vengono letti esattamente come nella 1.0 (che usava il file fleet/ di allora, cioe' gli stessi zeri). L'epoca nuova (dal 04/12) "
                       "cambia solo i giri registrati da oggi in poi. Unica differenza: i microsecondi delle regole sul Mac (tempo, non decisioni).",
                per_giro=confronto),
            correzioni_114254=f"{sum(1 for c in R['sessioni']['session_20261203_114254']['correzioni'] if c['esito'] == 'ok')}/22 ok (come la 1.0)",
            per_giro=num),
        frenate_sospette=V1["frenate_sospette"],
        limiti=V1["limiti"] + [
            "epoca sterzo nuova (dal 04/12) MAI vista dal rigioco: nessun giro registrato con l'encoder rimontato. Il dritto vero dell'epoca nuova "
            "e' da rimisurare (fino ad allora 0 = centro segnato da Daniele): il primo giro va guardato col corridoio (manubrio dritto ~0 gradi, "
            "a destra gradi positivi)",
            "giri elettrici per giro di piantone dell'epoca nuova = STIMA (36,5 x 3,75 = 136,9): da rimisurare col tach del VESC prima di usare "
            "erpm/angolo elettrico",
            "guadagni e tetti di corrente degli script VESC ancora tarati per 1:5: con 1:18,75 la coppia al manubrio e' x3,75 a pari corrente",
        ],
    )
    json.dump(out, open(os.path.join(QUI, "asmile_v1_1.json"), "w"), indent=1, ensure_ascii=False)
    print("->", os.path.join(QUI, "asmile_v1_1.json"), "commit", commit[:10], len(files), "file; identico alla 1.0:", tutto_uguale)
    print("cambiati dalla 1.0:", [k for k, v in files.items() if v["dalla_v1"] == "cambiato"])
    print("diversi dal commit:", [k for k, v in files.items() if v.get("diverso_dal_commit")])


if __name__ == "__main__":
    main()
