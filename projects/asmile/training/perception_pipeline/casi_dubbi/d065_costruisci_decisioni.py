#!/usr/bin/env python3
"""d065_costruisci_decisioni.py — come il maestro ha deciso i 127 casi "Asmile frena, Daniele no" dei giri del 21/12 (D065).
Legge d065_misure_20261221.json (maestro_ombra_d065.py misura), applica le regole sulle misure e le correzioni che il maestro
ha fatto guardando i fotogrammi chiave (OVR), scrive d065_decisioni_20261221.json per maestro_ombra_d065.py registra."""
import os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import json, collections
m = json.load(open('d065_misure_20261221.json'))
MOT = {
 "curva_ostacolo_esce_dal_corridoio_vero": ("non_frenare", "in curva/svolta il corridoio di Asmile (sterzo dell'istante) punta il muro all'esterno della curva o in fondo alla via; Daniele gira e l'ostacolo esce dal corridoio vero (D020)"),
 "ostacolo_vero_fuori_traiettoria_vera": ("non_frenare", "ostacolo vero (muro, auto ferma, paletto) ma di lato: sul percorso vero (ruota+giroscopio) Daniele ci passa a piu' di 10 cm dal bordo del corridoio"),
 "passaggio_stretto_daniele_passa": ("non_frenare", "vicolo/passaggio stretto: muro o auto di lato, Daniele ci passa vicino (meno di 10 cm oltre il corridoio 1,30 m); serve tenere il centro/sterzare (D058, D060), non frenare"),
 "ostacolo_che_non_c_era": ("non_frenare", "l'ostacolo non c'era: Daniele passa proprio dove Asmile lo vedeva (pave', 'vetro' a terra, riflesso, muro in fondo messo troppo vicino)"),
 "ostacolo_basso_ci_passa_sopra": ("non_frenare", "oggetto basso (< 25 cm: pave', tombino, bordo) su cui Daniele passa senza rallentare (D048)"),
 "persona_o_veicolo_fuori_traiettoria_o_si_allontana": ("non_frenare", "Persona o veicolo di lato o che si allontana: Daniele passa senza frenare (D064.4: chi si allontana si segue rallentando)"),
 "bici_quasi_ferma_manovra": ("non_frenare", "bici a passo d'uomo in manovra (parcheggio, tornante): emergenza inutile, al massimo rallentare"),
 "tornante_daniele_si_ferma_da_solo": ("rallentare_non_emergenza", "tornante stretto in salita/vicolo: Daniele si ferma da solo subito dopo; serviva rallentare, non l'emergenza a 1,4 m/s2"),
 "frenata_giusta_D064": ("frenare", "gia' deciso da Daniele in D064.4 (muro dritto davanti 16:57 a 86,9 s; la signora che viene incontro: fermarsi)"),
 "daniele_si_ferma_subito_dopo": ("frenare_ok", "Daniele si ferma da solo 0,3 s dopo (arrivo accanto alle bici parcheggiate): la frenata di Asmile anticipa la sua"),
}
OVR = {  # dal mio esame dei fotogrammi (frame chiave, striscia -1/+3,5 s)
 1: ("curva_ostacolo_esce_dal_corridoio_vero", "angolo: corridoio di Asmile curva a sinistra nella casa, Daniele va dritto (non e' la guaina)"),
 6: ("curva_ostacolo_esce_dal_corridoio_vero", "angolo a 100 gradi, muro davanti all'esterno della curva"),
 7: ("persona_o_veicolo_fuori_traiettoria_o_si_allontana", "Persona che attraversa a destra ed esce dalla strada; Daniele passa a sinistra"),
 18: ("ostacolo_vero_fuori_traiettoria_vera", "parcheggio: pick-up fermo davanti, Daniele gira a sinistra fra le auto; la bici la ferma il freno di Asmile (34 gradi)"),
 22: ("curva_ostacolo_esce_dal_corridoio_vero", "muretto in fondo al parcheggio, Daniele gira; fermata dal freno di Asmile"),
 23: ("curva_ostacolo_esce_dal_corridoio_vero", "muretto, curva a 68 gradi"),
 25: ("ostacolo_vero_fuori_traiettoria_vera", "parcheggio: auto ferme, Daniele gira a destra attorno; fermata dal freno di Asmile"),
 27: ("curva_ostacolo_esce_dal_corridoio_vero", "transenna davanti, Daniele gira a destra; fermata dal freno di Asmile"),
 29: ("bici_quasi_ferma_manovra", "pick-up parcheggiato, Daniele lo aggira a destra a 4 km/h"),
 51: ("curva_ostacolo_esce_dal_corridoio_vero", "aiuola/muretto rotondo, Daniele gira a sinistra"),
 59: None, 60: None, 117: None,   # dubbi
 74: ("bici_quasi_ferma_manovra", "bici ferma/indietro davanti al muro"),
 78: ("persona_o_veicolo_fuori_traiettoria_o_si_allontana", "Persona lontana (~13 m) che cammina nella stessa direzione: Daniele rallenta appena (8,8->7 km/h), D064.4 segui rallentando"),
 79: ("persona_o_veicolo_fuori_traiettoria_o_si_allontana", "Persona che viene incontro sul lato destro del vicolo, Daniele passa a sinistra senza rallentare"),
 82: ("ostacolo_che_non_c_era", "ostacolo a 3,9 m sul pave' al centro, strada libera"),
 87: ("ostacolo_che_non_c_era", "sagoma trasparente al centro (riflesso/ghosting di notte, luci di Natale): Daniele ci passa attraverso a 12,9 km/h"),
 90: ("frenata_giusta_D064", "muro dritto davanti prima della signora (D064.4, 16:55 86,9 s)"),
 91: ("frenata_giusta_D064", "la signora che viene incontro (16:57:20-40): D064.4 «con la signora dovevi fermarti»"),
 94: ("persona_o_veicolo_fuori_traiettoria_o_si_allontana", "due signore ferme davanti a un negozio a sinistra, Daniele passa a destra a 5 km/h"),
 95: ("bici_quasi_ferma_manovra", "Panda ferma con portiera aperta: Daniele la aggira a 2-5 km/h"),
 97: ("bici_quasi_ferma_manovra", "DA FERMO 2,9 km/h, spigolo di una porta"),
 105: ("tornante_daniele_si_ferma_da_solo", "tornante, Daniele si ferma contro il muro e riparte"),
 106: ("tornante_daniele_si_ferma_da_solo", "tornante, Daniele si ferma e riparte"),
 110: ("curva_ostacolo_esce_dal_corridoio_vero", "pannello informativo sul muro davanti, Daniele gira a sinistra"),
 119: ("bici_quasi_ferma_manovra", "auto parcheggiata e muro, 4,5 km/h, Daniele gira a destra"),
 120: ("ostacolo_che_non_c_era", "paletto bianco-rosso a sinistra (fuori), 'animale' e ostacolo a 4,5 m al centro che non c'erano"),
 122: ("tornante_daniele_si_ferma_da_solo", "tornante, Daniele si ferma (DA FERMO)"),
 124: ("curva_ostacolo_esce_dal_corridoio_vero", "muro a destra, Daniele curva a sinistra"),
 45: ("ostacolo_che_non_c_era", "ostacolo a 4,7 m sul pave' al centro della via, strada libera"),
 84: ("ostacolo_che_non_c_era", "'vetro' a 5,8 m e ostacolo a 3,6 m sul pave' al centro: strada libera"),
 88: ("ostacolo_che_non_c_era", "ostacolo al centro della via vuota, sera"),
 103: ("curva_ostacolo_esce_dal_corridoio_vero", "angolo: muro a destra, Daniele gira a sinistra"),
 126: ("daniele_si_ferma_subito_dopo", "vicolo di notte con bici parcheggiate: Daniele si ferma 0,3 s dopo accanto alle bici"),
}
DUBBI = {
 59: "Auto che VIENE CONTRO nel vicolo stretto (11:34, 544-548 s): Asmile frena a 10 m e poi (546 s) la bici si ferma col freno di Asmile (32 gradi). Tu non hai frenato, ma la bici e' stata fermata da Asmile: non so se avresti accostato a passo d'uomo o se fermarsi era giusto. Nessuna regola copre l'auto che viene contro in un vicolo largo come lei (D064.2 parla di un veicolo fermo/di lato).",
 60: "Stesso momento del caso 544 s: auto che viene contro nel vicolo, emergenza di Asmile e bici ferma col freno di Asmile. Rispondi una volta per entrambi.",
 117: "Persona che cammina VERSO di te in mezzo al vicolo (16:55, 287-290 s): Asmile frena e ferma la bici (44 gradi). D065 dice 'non hai frenato = non frenare', D064.4 dice 'fermati se la Persona non si allontana': qui la Persona viene incontro e poi passa a destra. Non trovo un motivo credibile per dire che la frenata era inutile.",
}
dec, dub, righe = {}, {}, []
for i, x in enumerate(m):
    tr = x.get('trigger') or {}; h = tr.get('h') or 9; g = x.get('gap_centro_m'); v = x.get('v0_kmh') or 0
    turn = abs(x.get('yaw_tot_deg') or 0)
    nota = None
    if i in OVR and OVR[i] is None:
        dub[x['id']] = DUBBI[i]; righe.append((i, 'DUBBIO')); continue
    if i in OVR:
        mot, nota = OVR[i]; fid = 0.75
    elif h < 0.25 and turn < 20:
        mot, fid = "ostacolo_basso_ci_passa_sopra", 0.8
    elif turn >= 20 or (turn >= 15 and (g is None or g >= 0.35)):
        mot, fid = "curva_ostacolo_esce_dal_corridoio_vero", 0.8
    elif v < 5.0:
        mot, fid = "bici_quasi_ferma_manovra", 0.7
    elif g is not None and g >= 0.65:
        mot, fid = "ostacolo_vero_fuori_traiettoria_vera", 0.85
    elif g is not None and g >= 0.35:
        mot, fid = "passaggio_stretto_daniele_passa", 0.7
    elif g is not None:
        mot, fid = "ostacolo_che_non_c_era", 0.7
    else:
        mot, fid = "bici_quasi_ferma_manovra", 0.5
    ma = (x.get('motivi_asmile') or [[None]])[0][0]
    prove = []
    prove.append(f"registro di bordo: {x.get('livello_trigger')} «{x.get('motivo_trigger') or ma}»; oggetto {tr.get('classe')} ({tr.get('fonte')}, {tr.get('moto')}) a {tr.get('d')} m, alto {tr.get('h')} m")
    if g is not None:
        prove.append(f"percorso vero (ruota+giroscopio): all'oggetto Daniele e' a x={x.get('x_vero_a_Z')} m, oggetto fra {x.get('X_obj')} m -> {g} m dal centro bici (bordo bici {x.get('margine_bordo_bici_m')} m)")
    else:
        prove.append("percorso vero: la bici non arriva all'oggetto (si ferma o gira prima)")
    prove.append(f"sensori: {v} km/h, minimo {x.get('vmin_kmh')}, decel max {x.get('dec_max')} m/s2, giro {x.get('yaw_tot_deg')} gradi in 3 s, sterzo {x.get('sterzo_deg')} gradi, freno servo max {x.get('freno_out_deg_max')} gradi")
    sg = x.get('seg') or {}
    if sg:
        prove.append(f"segmentazione maestro: cose {list((sg.get('cose') or {}).keys())[:4]}, sfondo {[s[0] for s in (sg.get('stuff') or [])[:3]]}")
    prove.append("fotogramma chiave guardato dal maestro" + (f": {nota}" if nota else ""))
    if (x.get('freno_out_deg_max') or 0) > 21 and (x.get('vmin_kmh') if x.get('vmin_kmh') is not None else 9) < 1.5:
        prove.append("nota: la bici l'ha fermata il freno di Asmile (servo > 21 gradi), non Daniele")
        fid = min(fid, 0.65)
    dec[x['id']] = dict(motivo=mot, decisione=MOT[mot][0], spiegazione=MOT[mot][1], prove=prove, fiducia=fid,
                        gruppo=f"{x['sessione'][-6:]}:{mot}")
    righe.append((i, mot))
json.dump(dict(decisi=dec, dubbi=dub), open('d065_decisioni_20261221.json', 'w'), indent=1, ensure_ascii=False)
c = collections.Counter(r[1] for r in righe); print(c, sum(c.values()))
for s in ('113424', '165542', '170120'):
    print(s, collections.Counter(d['motivo'] for k, d in dec.items() if d['gruppo'].startswith(s)))
