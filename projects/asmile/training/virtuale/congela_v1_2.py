#!/usr/bin/env python3
"""congela_v1_2.py — scrive training/virtuale/asmile_v1_2.json: la VERSIONE 1.2 di Asmile FISSATA (09/12 sera, Daniele: "domani mattina
deve essere pronto asmile v1.2 migliore e pronto per essere testato in strada").

v1.2 = v1.1 (congela_v1_1.FILE) + regole v1.1c/v1.1e (correzioni di Daniele sui video 08/12, linea di stop a terra, forma del veicolo)
+ visione candidata nhwc_rs CON INTERRUTTORE (default = c1 in uso) + onnxruntime fisso 1.31.1 + lettura dello sterzo con l'encoder
sulla 1:5 (file, non i valori dell'epoca nuova) + pacchetto che parte da una cartella vuota (fix maestro_video).
Numeri rifatti: asmile_nuovo.py --tag v1_2 e prova_banco_v1_ombra.py --tag v1_2 sugli STESSI 5 giri della v1.1 (congela_v1_1.SESS),
confronto_v11.py --tag v12 sui due giri del 07/12 (165941, 171444), e la visione nhwc_rs contro c1 (classi identiche al pixel).
I pesi non vanno su git: qui solo sha256 e byte.
"""
import collections, datetime, json, os, subprocess

import congela_v1 as C
import congela_v1_1 as C11

QUI = C.QUI; ASM = C.ASM
HOME = os.path.expanduser("~")
NHWC = os.path.join(HOME, ".asmile_seg_models/pi/bordo_snello/chirurgia/asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8_nhwc_rs.onnx")
V3D = os.path.join(HOME, ".asmile_seg_models/pi/asmile_piccolino_stereo_fine4_v3d.onnx")
FILE = {k: list(v) for k, v in C11.FILE.items()}
FILE["modello"] = FILE["modello"] + [V3D]
FILE["visione_candidata_con_interruttore"] = [NHWC]
FILE["onnxruntime_fisso"] = ["pi/autonomous/requisiti_venv_seg.txt"]
FILE["sterzo_encoder_1a5"] = ["pi/steering/amt22_spi_sterzo.py", "pi/steering/sterzo_posizione.py",
                              "pi/steering/test_amt22_spi_sterzo.py", "pi/steering/test_sterzo_calib_epoche.py"]
SESS = C11.SESS
GIRI_0712 = ["session_20261207_165941", "session_20261207_171444"]
RUN = os.path.join(HOME, ".asmile_seg_models/pi/runs/tempo_v5")
CONF = os.path.join(ASM, "asmile-loggers", "_confronti_v11")


def chiave(rel):
    return rel.replace(HOME, "~") if os.path.isabs(rel) else rel


def mmss(t):
    return f"{int(t // 60):02d}:{t % 60:04.1f}"


def main():
    git = lambda *a: subprocess.run(["git", "-C", ASM] + list(a), capture_output=True, text=True).stdout.strip()
    commit = git("rev-parse", "HEAD")
    V11 = json.load(open(os.path.join(QUI, "asmile_v1_1.json")))
    files = {}
    for gruppo, lista in FILE.items():
        for rel in lista:
            ab = rel if os.path.isabs(rel) else os.path.join(ASM, rel)
            key = chiave(rel)
            k11 = ("~/.asmile_seg_models/pi/" + os.path.basename(rel)) if os.path.isabs(rel) else rel
            sporco = bool(git("status", "--porcelain", "--", rel)) if not os.path.isabs(rel) else None
            h = C.sha(ab); v = V11["file"].get(k11)
            files[key] = dict(gruppo=gruppo, sha256=h, byte=os.path.getsize(ab),
                              dalla_v1_1=("nuovo" if v is None else "uguale" if v["sha256"] == h else "cambiato"),
                              **({} if sporco is None else {"diverso_dal_commit": sporco}))
    # 10/12 mattina: v1.1 e v1.2 di ieri RICONTATE (riconta_serie.py, nessun rigioco) con le frenate di Daniele di oggi: i casi 102
    # (solo allerta) e 103 (sosta volontaria) escono dal conteggio per tutte le versioni, cosi' il metro e' lo stesso
    R11 = json.load(open(os.path.join(QUI, "risultati_asmile_nuovo_v1_1_riconta.json")))
    RC = json.load(open(os.path.join(QUI, "risultati_asmile_nuovo_v1_2_v12c_riconta.json")))
    R = json.load(open(os.path.join(QUI, "risultati_asmile_nuovo_v1_2.json")))
    B = json.load(open(os.path.join(QUI, "risultati_banco_v1_2_ombra.json")))
    F = json.load(open(os.path.join(QUI, "ferma_v1_misure.json")))
    per_giro, cambi = {}, []
    ra, rb = collections.Counter(), collections.Counter()
    for s in SESS:
        a, b, bb = R11["sessioni"][s], R["sessioni"][s], B["sessioni"][s]
        ra.update(a["regole_per_frenata"]); rb.update(b["regole_per_frenata"])
        per_giro[s] = dict(frenate_daniele=b["dopo"]["frenate_daniele"],
                           v1_1=dict(prese=a["dopo"]["prese"], emergenze=a["dopo"]["emergenze"], in_piu=a["dopo"]["in_piu"]),
                           v1_2=dict(prese=b["dopo"]["prese"], emergenze=b["dopo"]["emergenze"], in_piu=b["dopo"]["in_piu"]),
                           minuti_in_moto=F["sessioni"][s]["minuti_v_sopra_0_3"], regole_us_mac=b["regole_us"],
                           banco_ombra=dict((k, bb[k]) for k in ("stessa_azione", "stesso_frena_si_no", "errori", "ms_passo_mac_mediana",
                                                                 "ms_passo_p99", "comanda_sempre_false", "epoca_sterzo")))
        for x, y in zip(a["frenate_daniele"], b["frenate_daniele"]):
            if x["dopo"] != y["dopo"]:
                cambi.append(dict(giro=s, video=x["video"], v0_kmh=x["v0_kmh"], causa_daniele=x["causa"],
                                  esito="IN PIU' (presa dalla v1.2)" if y["dopo"] == "SI" else "IN MENO (persa dalla v1.2)",
                                  v1_1=x["dopo_regola"], v1_2=y["dopo_regola"]))
    PERCHE = {   # dal registro training/virtuale/registro_correzioni_video.md (v1.1c, 08/12) e dalla serie nuovo_<sess>_v1_2.json (09/12)
        ("session_20261203_171330", "07:13.0"): "V2 varco 2,49 m a 5,6 m a 14 km/h (correzioni v1.1c: fascia vicina allargata)",
        ("session_20261203_171330", "07:57.9"): "caso 101: la v1.1 frenava per C6 su una persona a 13,4 m fuori corridoio; regola di Daniele #2 "
                                                "(08/12): oltre 10 m conta solo il corridoio. Daniele (10/12): «deve riconoscere lo stop a terra! "
                                                "c'e' scritto e linea perpendicolare»: frenata GIUSTA, la c1 non vede ne' la linea ne' la scritta "
                                                "STOP: lavoro di VISIONE per il maestro (registro_correzioni_video.md 10/12 mattina)",
        ("session_20261203_171330", "09:20.6"): "la v1.2 rallenta (P5 persona 7,8 m a 0,13 m dal corridoio) 2,018 s prima: 18 ms fuori dalla "
                                                "finestra di 2 s; poi solo allerta A2/C7. Con la v1.1 P6 (persona 8,7 m che viene contro a 2,1 m/s): "
                                                "la velocita' laterale cambia con l'identita' unica persona/bici (correzione 3 v1.1c)",
        ("session_20261203_173452", "01:23.4"): "X1 'persona 8,4 m sulle strisce': ATTENZIONE presa per il motivo sbagliato (10/12, fotogramma "
                                                "guardato): la 'persona' a 8,4 m e' un pezzo dell'auto parcheggiata a SINISTRA (classe fine 'auto', "
                                                "classe tenuta dalla traccia); le persone vere sono a 13-15 m a destra, OLTRE le strisce (P1 le tiene "
                                                "d'occhio, non frena a 13 m). Da guardare con Daniele",
        ("session_20261203_173452", "05:01.7"): "Daniele frena per un veicolo; la v1.1 la prendeva per caso con P1 'persona 8,7 m nel corridoio'. "
                                                "Con la distanza per gruppo di profondita' (correzione 6 v1.1c) la macchia e' 'bici 12,5 m tenuta "
                                                "d'occhio'; il veicolo a 11 m (O1 nella v1.1 a -0,1 s) non scatta. PERSA: da guardare con Daniele",
        ("session_20261201_151327", "08:42.1"): "la v1.1 la prendeva con uno STOP FALSO (cartello letto come STOP, L1 a 3,5 m); correzione 4 "
                                                "v1.1c: il cartello vale solo con incrocio o riga di stop vista. Giusto non frenare per quel cartello",
        ("session_20261130_155957_39cced83", "27:26.0"): "X1 persona 1,3 m sulle strisce: precedenza, rallenta (a 2,9 km/h: sotto 1 m/s "
                                                         "non conta nel numero ufficiale delle prese)",
    }
    for c in cambi:
        c["perche"] = PERCHE.get((c["giro"], c["video"]), "DA SPIEGARE")
    g0712 = {}
    for s in GIRI_0712:
        a = json.load(open(os.path.join(CONF, f"{s}_v11.json"))); b = json.load(open(os.path.join(CONF, f"{s}_v12.json")))
        g0712[s] = dict(frenate_daniele=len(b["frenate_daniele"]),
                        v1_1=dict(prese=a["v11"]["prese"], in_piu=a["v11"]["in_piu"], emergenze=a["v11"]["emergenze"]),
                        v1_2=dict(prese=b["v11"]["prese"], in_piu=b["v11"]["in_piu"], emergenze=b["v11"]["emergenze"]),
                        vecchia_a_bordo=dict(prese=b["vecchia_bordo"]["prese"], in_piu=b["vecchia_bordo"]["in_piu"],
                                             emergenze=b["vecchia_bordo"]["emergenze"]),
                        frenate_cambiate=[dict(video=x["video"], causa=x["causa"], v1_1=f"{x['v11']} {x['v11_regola'][:70]}",
                                               v1_2=f"{y['v11']} {y['v11_regola'][:70]}")
                                          for x, y in zip(a["frenate_daniele"], b["frenate_daniele"])
                                          if x["v11"] != y["v11"] or x["v11_regola"][:20] != y["v11_regola"][:20]])
    T, T11, TC = R["totale"], R11["totale"], RC["totale"]
    RP = json.load(open(os.path.join(QUI, "risultati_asmile_nuovo_v1_2_prima.json")))["totale"]["dopo"]   # v1.2 fissata il 09/12 sera
    out = dict(
        nome="Asmile", versione="1.2", data=datetime.date.today().isoformat(), commit_codice=commit, deriva_da="training/virtuale/asmile_v1_1.json (1.1)",
        cosa="Asmile v1.1 + regole v1.1c (13 correzioni di Daniele sui video del 07/12) + v1.1e (linea di stop a terra nella regola L1, forma del "
             "veicolo VF) + v1.2c del 10/12 (macchia mista persona/veicolo frena anche come veicolo, X1 ristretta, emergenza solo su oggetto "
             "tenuto anche al fotogramma prima) + v1.2d del 10/12 mattina (X1 a tempo/distanza dopo le risposte di Daniele ai casi 101-106) + v1.2e (STOP a terra: scritta "STOP" a lettere separate presa insieme + riga di arresto oltre la scritta) + visione candidata nhwc_rs con interruttore (default round4 c1 int8 in uso) + onnxruntime==1.31.1 per il venv della "
             "visione + codice dello sterzo con l'encoder sulla 1:5 + pacchetto che parte da una cartella vuota. In OMBRA a bordo: comanda=False.",
        stato="FISSATA sul Mac, da firmare da Daniele. Non installata. Non caricata su Hugging Face.",
        cambiato_dalla_v1_1=[
            "regole_asmile.py / asmile_nuovo.py: v1.1c (e8d1845b) e v1.1e (3e5a0567); ASMILE_REGOLE=v11c rifa' la v1.1c",
            "10/12 sera (VETO di asmile-regressione su be3a6a8e): X1 non usa piu' la soglia fissa di 200 px (cieca oltre 8-10 m, tarata sui "
            "giri di misura) ma la CONFERMA delle strisce in >= 2 fotogrammi negli ultimi 3 s (indipendente dalla distanza); test A di "
            "test_persona_strisce.py riscritto sulle persone vere a 13-15 m; casi da decidere sulla pagina 8765 (clip_casi_v1_2.py)",
            "10/12 v1.2 corretta (ASMILE_REGOLE di default = v12c; v11e rifa' la v1.2 del 09/12 sera, v11c la v1.1c, serie identiche): "
            "(1) MACCHIA MISTA: persona/bici votata ma con >= 30% di celle veicolo, larga >= 1,0 m, ad almeno 5 m, al centro -> anche la "
            "frenata del veicolo P2 (173452 05:01.7 auto coi fari di notte: ripresa); (2) X1 solo persona/bici, strisce viste con >= 200 px, "
            "traccia matura solo se attraversa, strisce confermate in 2 fotogrammi (9 frenate in piu' X1 -> 4); (3) E1 solo su oggetto tenuto anche al fotogramma prima "
            "(151327 08:39.2 fianco del furgone dato per falso da F4 0,2 s prima: frena dolce O1, non emergenza)",
            "10/12 mattina v1.2d (ASMILE_REGOLE di default = v12d; v12c rifa' la v1.2 del 10/12 notte, serie identiche sui 5 giri): "
            "risposte di Daniele ai casi 101-106. X1 decide a tempo/distanza come le persone: di lato conta solo chi si muove verso il "
            "corridoio ed entra prima di noi (fascia C6: oltre 10 m nessuna), se no allerta; nel corridoio, chi lo sta lasciando e ne e' "
            "fuori prima che arriviamo = allerta (106); traccia giovane (moto non ancora misurato) = frena solo a 1,6 m/s2 o TTC 1,5 s, "
            "entro 10 m 'rallenta dolce', oltre 10 m allerta (105, 106: «a 12 m non si frena»); chi attraversa davvero = precedenza come "
            "prima (#6 165941 02:43.3). Conteggio: 102 (solo allerta) e 103 (sosta volontaria) fuori dalle frenate da prendere "
            "(esclusioni_daniele.py, decisioni_daniele.jsonl), per tutte le versioni (riconta_serie.py)",
            "10/12 mattina v1.2e (ASMILE_REGOLE di default = v12e; v12d = senza, serie identiche): Daniele «deve riconoscere lo stop a "
            "terra! c'e' scritto e linea perpendicolare». asmile_nuovo.scritta_stop: le lettere della scritta STOP (classe 'linea di stop a "
            "terra', ognuna scartata per la forma) prese insieme + la riga di arresto cercata oltre la scritta (spesso dipinta 'freccia a "
            "terra'); senza riga non vale. c1: numeri uguali (31/75/6), frena fino alla linea a 114254 05:05.7 e 173452 01:28.6; con la "
            "visione s4m_s0 il caso 101 parte 0,1 s prima di Daniele (era 1,5 s dopo), 151327 07:21.4 1,0 s prima, nessuno stop falso in "
            "piu' (misura_stop_l1.py)",
            "asmile_v1_ombra.py: VERSIONE 1.2 (solo la scritta)",
            "visione: nhwc_rs nel pacchetto come CANDIDATO; si usa solo se /data/asmile_seg_candidato contiene 'nhwc_rs' (aggancio in "
            "__main__.py nella copia, deploy/rilascio_v1/crea_sorgente_v1_2.py); il registro scrive 'seg_modello' con lo sha256 caricato",
            "pi/autonomous/requisiti_venv_seg.txt: onnxruntime==1.31.1 (il venv di #001 NON si cambia da solo: decide Daniele dopo banco_pi)",
            "sterzo: amt22_spi_sterzo.py, sterzo_posizione.py, sterzo_calib.py (sorgente_angolo, rapporto_encoder_manubrio 2,25), epoca "
            "'08/12 encoder su 1:5' in config/epoche_sterzo_001.json con dal/al ancora null",
            "pacchetto: file_extra_v1_2.txt + prova da cartella vuota con python -I che COSTRUISCE AsmileV1Ombra (07/12 la v1.1 non partiva: "
            "copia a mano nel git del Pi senza training/perception_pipeline/maestro_video.py)",
        ],
        file=files,
        numeri_di_prova=dict(
            come="rigioco sul Mac (asmile_nuovo.py --tag v1_2) sugli stessi 5 giri della v1.1, stessa catena ricca (ricca_<sess>.npz, la "
                 "stessa della v1.1), stesse esclusioni del registro. Presa = Asmile frena da 2 s prima a 0,5 s dopo l'inizio della frenata di "
                 "Daniele; in piu' = episodi di frenata in moto lontani da Daniele. Banco ombra: prova_banco_v1_ombra.py --tag v1_2. Giri 07/12: "
                 "confronto_v11.py --tag v12 (catena ricca dai video grezzi). Visione nhwc_rs: classi di ricca_<sess>_snnhwc.npz contro c1 "
                 "sugli stessi ingressi e rigioco ASMILE_RICCA=snnhwc vs c1v su 114254 e 173452.",
            totale=dict(frenate_daniele=T["dopo"]["frenate_daniele"],
                        v1_1=dict(prese=T11["dopo"]["prese"], emergenze=T11["dopo"]["emergenze"], in_piu=T11["dopo"]["in_piu"],
                                  in_piu_al_minuto=T11["dopo"]["in_piu_al_minuto"]),
                        v1_2_prima_0912=dict(prese=RP["prese"], emergenze=RP["emergenze"], in_piu=RP["in_piu"],
                                             in_piu_al_minuto=RP["in_piu_al_minuto"], nota="su 60 frenate (prima dei casi 102/103)"),
                        v1_2_v12c_1012_notte=dict(prese=TC["dopo"]["prese"], emergenze=TC["dopo"]["emergenze"], in_piu=TC["dopo"]["in_piu"],
                                                  in_piu_al_minuto=TC["dopo"]["in_piu_al_minuto"],
                                                  nota="la v1.2 del 10/12 notte (32/74/6 su 60) ricontata sulle 58 di oggi"),
                        v1_2=dict(prese=T["dopo"]["prese"], emergenze=T["dopo"]["emergenze"], in_piu=T["dopo"]["in_piu"],
                                  in_piu_al_minuto=T["dopo"]["in_piu_al_minuto"]),
                        policy_vecchia=dict(prese=T["prima"]["prese"], emergenze=T["prima"]["emergenze"], in_piu=T["prima"]["in_piu"]),
                        minuti_in_moto=T["dopo"]["minuti_in_moto"]),
            frenate_di_daniele_cambiate=cambi,
            frenate_in_piu_per_regola=dict(v1_1=dict(ra), v1_2=dict(rb)),
            correzioni_114254=f"{sum(1 for c in R['sessioni']['session_20261203_114254']['correzioni'] if c['esito'] == 'ok')}/22 ok",
            per_giro=per_giro,
            giri_0712=g0712,
            visione_nhwc_rs=dict(pixel_diversi_da_c1="0 su 6 giri (114254, 171330, 173452, 151327 contro c1v; 165941, 171444 contro c1 dai grezzi); "
                                                     "155957 non estratto",
                                 rigioco="serie di azioni IDENTICHE a c1 su 114254 (1245 passi) e 173452 (1619 passi)",
                                 ms="Mac 1 thread p50 34,4 -> 21,7 ms, p99 36,1 -> 22,2 (asmile-bordo-misura). Pi: NON MISURATO"),
            giri_non_visti="02/12 (113802, 115849, 144304, 154213, 154400) e 07/12 145707: video NON sul Mac (pacco TeraBox 02/12 in scarico): "
                           "non rigiocati"),
        limiti=V11["limiti"] + [
            f"su {T['dopo']['frenate_daniele']} frenate di Daniele (102 e 103 fuori per le sue risposte): v1.1 {T11['dopo']['prese']} prese / "
            f"{T11['dopo']['in_piu']} in piu' / {T11['dopo']['emergenze']} emergenze; v1.2 del 10/12 notte {TC['dopo']['prese']} / "
            f"{TC['dopo']['in_piu']} / {TC['dopo']['emergenze']}; v1.2 di oggi {T['dopo']['prese']} / {T['dopo']['in_piu']} / "
            f"{T['dopo']['emergenze']}. Rispetto alla v1.1: in piu' 171330 07:13.0 (V2 varco), in meno 171330 07:57.9 (caso 101, lo stop a "
            "terra che la c1 non vede: visione). Rispetto alla v1.2 di ieri: in meno 173452 01:23.4 (caso 104), che ieri era presa per il "
            "motivo SBAGLIATO (pezzo d'auto letto 'persona 8,4 m sulle strisce'); Daniele rallenta per persone e auto in movimento vicino a "
            "un incrocio con uno stop: le persone vere sono a 12-14 m, tracce appena viste, OLTRE le strisce (regola 106: a 12 m non si "
            "frena); l'incrocio e lo stop la c1 non li vede: visione",
            "X1 v1.2d (10/12 mattina): frenate in piu' X1 4 -> 3. 171330 09:00.4 (caso 106) X1 non frena piu'; resta un 'rallenta' di "
            "P1 (sorpasso a sinistra, 0,2 s) e P5 (la persona cammina a 0,1-0,3 m dal corridoio): regole di Daniele per chi e' appena di lato. "
            "171330 07:21.6 (caso 105, riflessi di notte presi per strisce): ora prima 'rallenta dolce' (persone appena viste a 6,7 m nel "
            "passaggio stretto), poi frena V1 (varco 0,98 m) e X1 solo a 3,5 m; i riflessi sono VISIONE (maestro). 171330 09:41.4 ora "
            "allerta (bici di lato che non entra), frena solo a 3,4 m (09:42.2). 151327 07:13.2: 'rallenta dolce' invece di frena_dolce",
            "nhwc_rs: ms e 0 pixel diversi verificati solo sul Mac. Resta SPENTA finche' asmile-bordo-misura non da' il PASSA con banco_pi.sh",
            "STERZO: l'epoca '08/12 encoder su 1:5' ha centro 14489, dx 2654, sx 9764 ma dal/al null e la corsa attraversa il salto 16383->0. "
            "A bordo Asmile in ombra prende l'ULTIMA epoca (calib=None) e oltre ~18,5 gradi a destra leggerebbe l'angolo sbagliato "
            "(passa il salto); il corridoio della guida legge /data/steering_limits_asmile-001.json (zeri del 07/12, encoder sul piantone): "
            "con l'encoder spostato quell'angolo e' SBAGLIATO del tutto. Da chiudere prima della strada (vedi V1_2_CANDIDATI.md)",
            "a bordo oggi (cartella git del Pi) la segmentazione e' round2 (config/asmile_001.json del repo), non round4 c1: il deploy della "
            "v1.2 col manifesto del pacchetto la porta a c1, che e' quella su cui la v1.x e' tarata",
        ],
    )
    json.dump(out, open(os.path.join(QUI, "asmile_v1_2.json"), "w"), indent=1, ensure_ascii=False)
    print("->", os.path.join(QUI, "asmile_v1_2.json"), "commit", commit[:10], len(files), "file")
    print("cambiati dalla 1.1:", [k for k, v in files.items() if v["dalla_v1_1"] == "cambiato"])
    print("nuovi:", [k for k, v in files.items() if v["dalla_v1_1"] == "nuovo"])
    print("diversi dal commit:", [k for k, v in files.items() if v.get("diverso_dal_commit")])
    print("totale v1.1", out["numeri_di_prova"]["totale"]["v1_1"], "v1.2", out["numeri_di_prova"]["totale"]["v1_2"])
    for c in cambi:
        print(" ", c["giro"][-6:], c["video"], c["esito"], "|", c["perche"][:90])


if __name__ == "__main__":
    main()
