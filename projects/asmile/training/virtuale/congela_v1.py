#!/usr/bin/env python3
"""congela_v1.py — scrive training/virtuale/asmile_v1.json: la VERSIONE 1.0 di Asmile FISSATA (06/12, Daniele: "come prima v1 reale
di Asmile ... con regole e tutto"). Elenco esatto dei file con sha256 (modello ONNX, catena, regole, tracce, corridoio, bici ferma,
parametri, config di bordo) e i numeri di prova misurati (rigioco sui 5 giri con le esclusioni del registro). Se un file cambia,
lo sha256 non torna: e' un'altra versione."""
import datetime, hashlib, json, os, subprocess

QUI = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(QUI, "..", ".."))
MOD = os.path.expanduser("~/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8.onnx")
FILE = {
    "modello": [MOD],
    "catena": ["training/virtuale/asmile_nuovo.py", "training/virtuale/asmile_v1_ombra.py", "training/virtuale/rigioca_corridoio_v5.py",
               "training/virtuale/rigioca_moto_relativo.py", "training/perception_pipeline/maestro_video.py", "logger/depth/stereo_common.py"],
    "regole": ["training/virtuale/regole_asmile.py", "training/virtuale/parametri_congelati_20261206_sera.json",
               "training/virtuale/correzioni_114254.json"],
    "tracce": ["training/virtuale/tracce_asmile.py"],
    "bici_ferma": ["training/virtuale/ferma_asmile.py"],
    "corridoio": ["training/traiettoria/corridoio_curva.py", "training/traiettoria/corridoio_due_letture.py", "training/traiettoria/prove_corridoio.py",
                  "training/traiettoria/sterzo_curvatura_001.json", "training/traiettoria/risultati_linea_tesla.json"],
    "config_di_bordo": ["config/soglie_attuazione_001.json", "config/corridoio_001.json", "config/montaggio_camera_001.json",
                        "config/avoid_collision_001.json", "logger/depth/calib_asmile-001.json", "fleet/001/data/steering_limits_asmile-001.json",
                        "training/segmentation/modello_pi/classi_pi.json"],
    "percezione_di_bordo_usata_dal_rigioco": ["pi/autonomous/piccolino/oggetti.py", "pi/autonomous/avoid_collision/percezione.py",
                                              "pi/autonomous/corridoio.py"],
    "esclusioni_e_controlli": ["training/virtuale/esclusioni_daniele.py", "training/virtuale/frenate_sospette.py",
                               "training/virtuale/prova_banco_v1_ombra.py"],
}


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    git = lambda *a: subprocess.run(["git", "-C", ASM] + list(a), capture_output=True, text=True).stdout.strip()
    commit = git("rev-parse", "HEAD")
    files = {}
    for gruppo, lista in FILE.items():
        for rel in lista:
            ab = rel if os.path.isabs(rel) else os.path.join(ASM, rel)
            key = ("~/.asmile_seg_models/pi/" + os.path.basename(rel)) if os.path.isabs(rel) else rel
            sporco = bool(git("status", "--porcelain", "--", rel)) if not os.path.isabs(rel) else None
            files[key] = dict(gruppo=gruppo, sha256=sha(ab), byte=os.path.getsize(ab), **({} if sporco is None else {"diverso_dal_commit": sporco}))
    R = json.load(open(os.path.join(QUI, "risultati_asmile_nuovo_v1.json")))
    R0 = json.load(open(os.path.join(QUI, "risultati_asmile_nuovo_v1_senza_ferma.json")))
    B = json.load(open(os.path.join(QUI, "risultati_banco_v1_ombra.json")))
    S = json.load(open(os.path.join(ASM, "agents", "rapporti", "frenate_sospette_20261206.json")))
    F = json.load(open(os.path.join(QUI, "ferma_v1_misure.json")))
    num = {}
    for s, v in R["sessioni"].items():
        fm = F["sessioni"][s]
        num[s] = dict(frenate_daniele=v["dopo"]["frenate_daniele"], escluse_dal_registro=v["frenate_escluse_dal_registro"],
                      prima=dict(prese=v["prima"]["prese"], emergenze=v["prima"]["emergenze"], in_piu=v["prima"]["in_piu"],
                                 in_piu_al_minuto_in_moto=fm["in_piu_al_minuto_vero_prima"]),
                      v1=dict(prese=v["dopo"]["prese"], emergenze=v["dopo"]["emergenze"], in_piu=v["dopo"]["in_piu"],
                              in_piu_al_minuto_in_moto=fm["in_piu_al_minuto_vero_dopo"]),
                      minuti_in_moto=fm["minuti_v_sopra_0_3"], frenate_vere_perse_rispetto_a_prima=v["frenate_vere_perse_rispetto_a_prima"],
                      bici_ferma=dict((k, fm[k]) for k in ("fotogrammi_ruota_ferma", "riconosciuti_fermi", "ferma_mentre_v_sopra_0_3",
                                                           "emergenze_da_fermi_prima", "emergenze_da_fermi_dopo",
                                                           "azionamenti_da_fermi_prima", "azionamenti_da_fermi_dopo")),
                      regole_us_mac=v["regole_us"], banco_ombra=dict((k, B["sessioni"][s][k]) for k in ("stessa_azione", "stesso_frena_si_no", "errori", "ms_passo_mac_mediana")) if s in B["sessioni"] else None)
    T = R["totale"]; ft = F["totale"]
    out = dict(
        nome="Asmile", versione="1.0", data=datetime.date.today().isoformat(), commit_codice=commit,
        cosa="Prima versione reale di Asmile (#001): segmentazione round4 c1 INT8 + distanza dalle DUE camere (stereo) + oggetti ricchi + "
             "tracce con gating + filtri F* + linea di stop (classi + riga trasversale, incrocio/cartello, confermata da lontano) + corridoio "
             "NUOVO (linea Tesla T4 con soglia curva) + regole deterministiche di Daniele (regole_asmile.TABELLA, parametri congelati 06/12 sera) "
             "+ bici ferma = nessun azionamento (Z0, correzione 26). In OMBRA a bordo: comanda=False.",
        stato="FISSATA, da firmare da Daniele. Non installata (#001 spento). Non caricata su Hugging Face (dopo il test su un giro nuovo).",
        file=files,
        numeri_di_prova=dict(
            come="rigioco sul Mac (training/virtuale/asmile_nuovo.py --tag v1) sui 5 giri, con le frenate escluse dal registro di Daniele "
                 "(solo_freno_come, non_daniele). PRIMA = catena di bordo + corridoio arancione + policy di oggi. Una frenata 'presa' = Asmile "
                 "frena da 2 s prima a 0,5 s dopo l'inizio della frenata di Daniele. 'in piu'' = episodi di frenata in moto lontani da ogni "
                 "frenata di Daniele. Minuti in moto = fotogrammi (5 Hz) con la ruota sopra 0,3 m/s.",
            giri_di_taratura=["session_20261203_114254", "session_20261203_171330", "session_20261203_173452", "session_20261201_151327 (guardato da Daniele)"],
            giro_di_prova="session_20261130_155957_39cced83 (semi-pulito: le sue frenate erano fra quelle usate per regole_da_daniele; e' sospetto che molte siano del primo modello, vedi frenate_sospette)",
            totale=dict(frenate_daniele=T["dopo"]["frenate_daniele"], prima=dict(prese=T["prima"]["prese"], emergenze=T["prima"]["emergenze"], in_piu=T["prima"]["in_piu"]),
                        v1=dict(prese=T["dopo"]["prese"], emergenze=T["dopo"]["emergenze"], in_piu=T["dopo"]["in_piu"]),
                        minuti_in_moto=round(ft["pm"], 1), in_piu_al_minuto_in_moto=dict(prima=round(ft["pi"] / ft["pm"], 2), v1=round(ft["di"] / ft["pm"], 2)),
                        emergenze_da_fermi=dict(prima=ft["e0"], v1=ft["e1"]), azionamenti_da_fermi=dict(prima=ft["a0"], v1=ft["a1"])),
            correzioni_114254=f"{sum(1 for c in R['sessioni']['session_20261203_114254']['correzioni'] if c['esito'] == 'ok')}/22 ok (la 15 ancora sbagliata: frena per un veicolo a 8,8 m al centro)",
            effetto_correzione_26_in_moto="nessuna azione cambiata con la bici sopra 0,3 m/s (stessi numeri di senza_ferma)",
            per_giro=num),
        frenate_sospette=dict(file="agents/rapporti/frenate_sospette_20261206.json",
                              riassunto={s["sessione"]: dict(sospette=s["n_sospette"], non_decise=s["n_sospette_non_decise"]) for s in S["sessioni"]}),
        limiti=["segmentazione a macchie (bordi a blocchi, classi che saltano fra fotogrammi)", "stop debole: linee di stop viste tardi o non viste",
                "giro nuovo pulito ancora da fare (155957 e' semi-pulito e con frenate sospette)",
                "a bordo la distanza viene dal modello depth (fine4-v3d), nel rigioco dallo stereo SGBM: in ombra va confrontato",
                f"frenate di Daniele prese {T['dopo']['prese']}/{T['dopo']['frenate_daniele']} (prima {T['prima']['prese']}/{T['prima']['frenate_daniele']}): la v1 frena meno spesso ma ne perde di piu' (155957: le 4 perse sono tutte fra le frenate sospette del primo modello); in ombra si misura, non si comanda",
                "regole tarate a 5 Hz (conferme in fotogrammi): rigioco e bordo a 5 Hz; il giro 155957 era estratto a 10 Hz ed e' preso a 5 Hz",
                "sterzo solo come numero nel registro (zeri sterzo da rifare, motore solo con Daniele alla bici)",
                "tempo per passo sul Pi 5 NON VERIFICATO (sul Mac ~5-6 ms la catena sopra la percezione, 13-18 us le sole regole)"],
    )
    json.dump(out, open(os.path.join(QUI, "asmile_v1.json"), "w"), indent=1, ensure_ascii=False)
    print("->", os.path.join(QUI, "asmile_v1.json"), "commit", commit[:10], len(files), "file")


if __name__ == "__main__":
    main()
