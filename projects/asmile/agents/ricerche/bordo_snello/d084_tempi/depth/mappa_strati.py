"""D084.2 A: mappa nodo ONNX -> pezzo della rete stereo (feature / correlazione 1/8 / aggregazione / ritocco 1/4 / ritocco locale).
Il Pi non ha il pacchetto onnx: la mappa si fa sul Mac e va al Pi in JSON. Ordine topologico dell'esportazione:
nodi con nome dello strato (f4, f8, agg, rit, p4, r4) = quel pezzo; nodi senza nome = il pezzo in cui si trovano.
Uso: ~/.asmile_depth_venv/bin/python mappa_strati.py modello.onnx out.json"""
import json, sys, onnx

PEZZO = {"f4.0": "1_feature", "f4.1": "1_feature", "f8": "1_feature", "agg": "3_aggregazione", "rit": "4_ritocco_1/4",
         "p4": "5_ritocco_locale", "p4_1": "5_ritocco_locale", "r4": "5_ritocco_locale"}
DOPO = {"1_feature": "2_correlazione_1/8", "3_aggregazione": "3_aggregazione", "4_ritocco_1/4": "5_ritocco_locale",
        "5_ritocco_locale": "5_ritocco_locale", "0_ingresso": "0_ingresso"}


def mappa(path):
    m = onnx.load(path); out = {}; cur = "0_ingresso"; visti = set()
    for n in m.graph.node:
        k = n.name.split("/")[1] if n.name.count("/") >= 2 else None
        if k in PEZZO:
            cur = PEZZO[k]; visti.add(cur); out[n.name] = cur
        else:
            # dopo l'ultima feature senza nome = correlazione; dopo rit = locale; il resto resta nel pezzo corrente
            out[n.name] = DOPO[cur] if cur in DOPO and cur != "3_aggregazione" else cur
            if cur == "1_feature":
                pass
    return out


if __name__ == "__main__":
    r = mappa(sys.argv[1]); json.dump(r, open(sys.argv[2], "w"), indent=0)
    import collections; print(collections.Counter(r.values()))
