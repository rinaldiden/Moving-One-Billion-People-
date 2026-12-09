#!/usr/bin/env python3
"""chirurgia_uscita.py — asmile-bordo-snello, 09/12. Prende l'ONNX int8 IN USO (v1.1: c1_guaina_int8, stessa quantizzazione,
stessi pesi, bit per bit) e cambia SOLO la coda: oggi Resize bilineare dei 61 logit a 512x288 -> ArgMax.
  q2: Resize bilineare a 256x144 -> ArgMax (uint8) -> Resize nearest x2 a 512x288   (stessa uscita 1x288x512 uint8)
  q4: ArgMax a 1/4 (128x72) -> Resize nearest x4 a 512x288
  q2p: come q2 ma le classi PICCOLE/SOTTILI di sicurezza (PROTETTE: persone, bici, animali, pali, paletti, cartelli, sbarre,
       catene, coni, strisce, linea di stop) si decidono a PIENA risoluzione: i loro logit (K canali) salgono bilineari a
       512x288 e competono col massimo delle altre classi (preso a 256x144 e salito bilineare). Se vince una protetta esce lei,
       se no esce la classe di q2. Nato dal PASSA parziale di asmile-bordo-misura (09/12): in 173452 01:23.4 una persona
       larga 0,23 m a 8,4 m (~9 px) con q2 diventava 'veicolo' (la regola X1 persona sulle strisce non scattava).
Uscita: ~/.asmile_seg_models/pi/bordo_snello/chirurgia/<nome>_q2.onnx (mai accanto al modello in uso).
Uso: chirurgia_uscita.py [modello_int8.onnx]"""
import os, sys
import numpy as np, onnx
from onnx import helper, numpy_helper, TensorProto

IN = os.path.expanduser("~/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8.onnx")
OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/chirurgia")


PROTETTE = [0, 1, 20, 21, 58,            # persona, bambino, passeggino, carrozzina, persona
            2, 3, 9, 56,                  # bici, moto, cane, animale
            11, 14, 15, 16, 27, 28, 59,   # cartello stop, cono, paletto, palo, catena, sbarra, palo_cartello
            33, 44]                       # linea di stop, strisce


PROTETTE_V = PROTETTE + [4, 5, 6, 7, 8, 57]   # + veicoli (q2pv): 171444 01:35.5 la traccia del veicolo lontano a 19 m si spezzava


def opera(var, prot=PROTETTE):
    if var in ("q2pv", "q2pw", "q2px"):
        prot = PROTETTE_V
    m = onnx.load(IN); g = m.graph
    nodi = list(g.node)
    rs = [n for n in nodi if n.op_type == "Resize" and n.output[0] == "/Resize_output_0"][0]
    am = [n for n in nodi if n.op_type == "ArgMax" and n.input[0] == "/Resize_output_0"][0]
    ca = [n for n in nodi if n.op_type == "Cast" and n.output[0] == "classi"][0]
    logit = rs.input[0]
    for n in (rs, am, ca):
        g.node.remove(n)
    H, W = 288, 512
    new = []
    if var == "nhwc_rs":
        # 09/12 sera: la STESSA decisione dell'in uso, pixel per pixel (0 pixel diversi su 6 789 fotogrammi di 6 giri): i 61 logit
        # a 1/4 (72x128, piccoli) si girano in NHWC, il bilineare a 512x288 e l'argmax lavorano sull'asse delle classi CONTIGUO
        # in memoria. Nel grafo in uso Resize (24%) e ArgMax (23%) erano quasi meta' del tempo (profilo ORT, Mac, 1 thread):
        # l'argmax su 61 canali NCHW salta in memoria di 147 456 posti a ogni classe.
        g.initializer.append(numpy_helper.from_array(np.array([1, H, W, 61], np.int64), "sn_sz_nhwc"))
        g.node.extend([helper.make_node("Transpose", [logit], ["sn_lt"], perm=[0, 2, 3, 1]),
                       helper.make_node("Resize", ["sn_lt", "", "", "sn_sz_nhwc"], ["sn_r"], mode="linear",
                                        coordinate_transformation_mode="half_pixel"),
                       helper.make_node("ArgMax", ["sn_r"], ["sn_am"], axis=3, keepdims=0),
                       helper.make_node("Cast", ["sn_am"], ["classi"], to=TensorProto.UINT8)])
        onnx.checker.check_model(m)
        os.makedirs(OUT, exist_ok=True)
        p = os.path.join(OUT, os.path.basename(IN)[:-5] + f"_{var}.onnx"); onnx.save(m, p)
        return p
    if var == "u8":
        # 09/12 sera: STESSA decisione dell'in uso (bilineare di TUTTE le 61 classi a 512x288 + argmax), ma fatta sui logit
        # gia' quantizzati uint8 dell'ultimo Add (la rete li porta comunque su quella griglia) invece che sui float dequantizzati:
        # 4x meno memoria da muovere. Differenze solo nei quasi-pareggi (arrotondamento del bilineare).
        q = logit.replace("_DequantizeLinear_Output", "_QuantizeLinear_Output")
        assert any(q in n.output for n in g.node), q
        g.initializer.append(numpy_helper.from_array(np.array([1, 61, H, W], np.int64), "sn_sz_piena61"))
        g.initializer.append(numpy_helper.from_array(np.array([1], np.int64), "sn_ax1"))
        g.node.extend([helper.make_node("Resize", [q, "", "", "sn_sz_piena61"], ["sn_u8_piena"], mode="linear",
                                        coordinate_transformation_mode="half_pixel"),
                       helper.make_node("ArgMax", ["sn_u8_piena"], ["sn_am"], axis=1, keepdims=0),
                       helper.make_node("Cast", ["sn_am"], ["classi"], to=TensorProto.UINT8)])
        onnx.checker.check_model(m)
        os.makedirs(OUT, exist_ok=True)
        p = os.path.join(OUT, os.path.basename(IN)[:-5] + f"_{var}.onnx"); onnx.save(m, p)
        return p
    if var in ("q2", "q2p", "q2pl", "q2pv", "q2pw", "q2px"):
        g.initializer.append(numpy_helper.from_array(np.array([1, 61, H // 2, W // 2], np.int64), "sn_sz_mezza"))
        new.append(helper.make_node("Resize", [logit, "", "", "sn_sz_mezza"], ["sn_logit_mezza"], mode="linear",
                                    coordinate_transformation_mode="half_pixel"))
        src = "sn_logit_mezza"
    else:
        src = logit
    new.append(helper.make_node("ArgMax", [src], ["sn_am"], axis=1, keepdims=1))
    new.append(helper.make_node("Cast", ["sn_am"], ["sn_am_u8"], to=TensorProto.UINT8))
    g.initializer.append(numpy_helper.from_array(np.array([1, 1, H, W], np.int64), "sn_sz_piena"))
    new.append(helper.make_node("Resize", ["sn_am_u8", "", "", "sn_sz_piena"], ["sn_piena"], mode="nearest",
                                coordinate_transformation_mode="asymmetric", nearest_mode="floor"))
    g.initializer.append(numpy_helper.from_array(np.array([1], np.int64), "sn_ax1"))
    if var == "q2pl":
        # leggera: delle protette si porta a piena risoluzione solo il MIGLIOR logit (1 canale, bilineare) e quale classe e'
        # (nearest da 1/4): 2 canali invece di K.
        resto = [c for c in range(61) if c not in prot]
        g.initializer.append(numpy_helper.from_array(np.array(resto, np.int64), "sn_idx_resto"))
        g.initializer.append(numpy_helper.from_array(np.array(prot, np.int64), "sn_idx_prot"))
        g.initializer.append(numpy_helper.from_array(np.array([1, 1, H, W], np.int64), "sn_sz_piena1"))
        g.initializer.append(numpy_helper.from_array(np.array(list(prot), np.uint8), "sn_tab"))
        new += [
            helper.make_node("Gather", ["sn_logit_mezza", "sn_idx_resto"], ["sn_resto_m"], axis=1),
            helper.make_node("ReduceMax", ["sn_resto_m"], ["sn_resto_max_m"], axes=[1], keepdims=1),
            helper.make_node("Resize", ["sn_resto_max_m", "", "", "sn_sz_piena1"], ["sn_resto_max"], mode="linear",
                             coordinate_transformation_mode="half_pixel"),
            helper.make_node("Gather", [logit, "sn_idx_prot"], ["sn_prot_q"], axis=1),
            helper.make_node("ReduceMax", ["sn_prot_q"], ["sn_pmax_q"], axes=[1], keepdims=1),
            helper.make_node("ArgMax", ["sn_prot_q"], ["sn_pidx_q"], axis=1, keepdims=1),
            helper.make_node("Resize", ["sn_pmax_q", "", "", "sn_sz_piena1"], ["sn_pmax"], mode="linear",
                             coordinate_transformation_mode="half_pixel"),
            helper.make_node("Cast", ["sn_pidx_q"], ["sn_pidx_qu8"], to=TensorProto.UINT8),
            helper.make_node("Resize", ["sn_pidx_qu8", "", "", "sn_sz_piena1"], ["sn_pidx_u8"], mode="nearest",
                             coordinate_transformation_mode="asymmetric", nearest_mode="floor"),
            helper.make_node("Cast", ["sn_pidx_u8"], ["sn_pidx"], to=TensorProto.INT64),
            helper.make_node("Gather", ["sn_tab", "sn_pidx"], ["sn_prot_lab"], axis=0),
            helper.make_node("Greater", ["sn_pmax", "sn_resto_max"], ["sn_vince_p"]),
            helper.make_node("Where", ["sn_vince_p", "sn_prot_lab", "sn_piena"], ["sn_lab"]),
            helper.make_node("Squeeze", ["sn_lab", "sn_ax1"], ["classi"]),
        ]
    elif var not in ("q2p", "q2pv", "q2pw", "q2px"):
        new.append(helper.make_node("Squeeze", ["sn_piena", "sn_ax1"], ["classi"]))
    else:
        resto = [c for c in range(61) if c not in prot]
        K = len(prot)
        g.initializer.append(numpy_helper.from_array(np.array(resto, np.int64), "sn_idx_resto"))
        g.initializer.append(numpy_helper.from_array(np.array(prot, np.int64), "sn_idx_prot"))
        g.initializer.append(numpy_helper.from_array(np.array([1, 1, H, W], np.int64), "sn_sz_piena1"))
        g.initializer.append(numpy_helper.from_array(np.array([1, K, H, W], np.int64), "sn_sz_pienaK"))
        g.initializer.append(numpy_helper.from_array(np.array([0] + list(prot), np.uint8), "sn_tab"))
        g.initializer.append(numpy_helper.from_array(np.array(0, np.int64), "sn_zero"))
        if var in ("q2pw", "q2px"):       # (q2px = q2pv + solo questa correzione) dove vincono le altre classi, l'etichetta e' la migliore delle ALTRE (mai una di sicurezza)
            g.initializer.append(numpy_helper.from_array(np.array(resto, np.uint8), "sn_tab_resto"))
            new += [helper.make_node("Gather", ["sn_logit_mezza", "sn_idx_resto"], ["sn_resto_h"], axis=1),
                    helper.make_node("ArgMax", ["sn_resto_h"], ["sn_ri"], axis=1, keepdims=1),
                    helper.make_node("Gather", ["sn_tab_resto", "sn_ri"], ["sn_rl_h"], axis=0),
                    helper.make_node("Resize", ["sn_rl_h", "", "", "sn_sz_piena"], ["sn_piena_resto"], mode="nearest",
                                     coordinate_transformation_mode="asymmetric", nearest_mode="floor")]
        new += [
            # q2pw (09/12 sera, asmile-bordo-misura: fari presi per persona): il massimo delle altre classi si prende a 1/4 e
            # sale con UN solo bilineare, come i logit dell'in uso. Il bilineare del massimo e' >= del massimo dei bilineari:
            # una classe di sicurezza vince solo dove vinceva anche nell'in uso (niente pixel di sicurezza in piu').
            # q2p/q2pv lo prendevano a 1/2 (due ricampionamenti che smussano i picchi delle altre classi: +3% di pixel 'persona').
            helper.make_node("Gather", [logit if var == "q2pw" else "sn_logit_mezza", "sn_idx_resto"], ["sn_resto_m"], axis=1),
            helper.make_node("ReduceMax", ["sn_resto_m"], ["sn_resto_max_m"], axes=[1], keepdims=1),
            helper.make_node("Resize", ["sn_resto_max_m", "", "", "sn_sz_piena1"], ["sn_resto_max"], mode="linear",
                             coordinate_transformation_mode="half_pixel"),
            helper.make_node("Gather", [logit, "sn_idx_prot"], ["sn_prot_q"], axis=1),
            helper.make_node("Resize", ["sn_prot_q", "", "", "sn_sz_pienaK"], ["sn_prot"], mode="linear",
                             coordinate_transformation_mode="half_pixel"),
            helper.make_node("Concat", ["sn_resto_max", "sn_prot"], ["sn_gara"], axis=1),
            helper.make_node("ArgMax", ["sn_gara"], ["sn_vince"], axis=1, keepdims=1),          # 0 = resto, k = protetta k-1
            helper.make_node("Gather", ["sn_tab", "sn_vince"], ["sn_prot_lab"], axis=0),
            helper.make_node("Equal", ["sn_vince", "sn_zero"], ["sn_e_resto"]),
            helper.make_node("Where", ["sn_e_resto", "sn_piena_resto" if var in ("q2pw", "q2px") else "sn_piena", "sn_prot_lab"], ["sn_lab"]),
            helper.make_node("Squeeze", ["sn_lab", "sn_ax1"], ["classi"]),
        ]
    g.node.extend(new)
    onnx.checker.check_model(m)
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, os.path.basename(IN)[:-5] + f"_{var}.onnx")
    onnx.save(m, p)
    return p


if __name__ == "__main__":
    import onnxruntime as ort
    if len(sys.argv) > 1 and sys.argv[1] != "-":
        IN = sys.argv[1]
    X = np.load(os.path.expanduser("~/.asmile_seg_models/pi/prova_pi/fotogrammi_200.npy"))
    s0 = ort.InferenceSession(IN, providers=["CPUExecutionProvider"])
    ref = np.stack([s0.run(None, {"gray": x[None, None].astype(np.float32)})[0][0] for x in X])
    for v in (sys.argv[2].split(",") if len(sys.argv) > 2 else ("q2", "q4", "q2p", "q2pl", "q2pv", "q2pw", "q2px", "u8", "nhwc_rs")):
        p = opera(v)
        s = ort.InferenceSession(p, providers=["CPUExecutionProvider"])
        y = np.stack([s.run(None, {"gray": x[None, None].astype(np.float32)})[0][0] for x in X])
        assert y.shape == ref.shape and y.dtype == ref.dtype, (y.shape, y.dtype)
        print(p, "accordo con l'in uso", round(float((y == ref).mean()), 4))
