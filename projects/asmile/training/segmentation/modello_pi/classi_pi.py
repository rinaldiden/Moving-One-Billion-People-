#!/usr/bin/env python3
"""classi_pi.py — tabella delle classi del MODELLO PER IL PI (indice STABILE), costruita da classi.json.

Regola (Daniele 01/12): il modello del Pi riconosce TUTTE le voci di classi.json (cose + sfondo) e quelle che si
aggiungeranno. L'indice di uscita della rete NON cambia mai:
  - la prima volta: 0..41 = cose nell'ordine di classi.json, poi sfondo nell'ordine di classi.json;
  - una voce NUOVA (in fondo a cose o in fondo a sfondo di classi.json) prende il PRIMO INDICE LIBERO IN CODA,
    qualunque sia la sezione. Cosi' la testa si allunga in fondo e si fa fine-tuning (train.py --da <pesi vecchi>)
    copiando i pesi delle classi vecchie, senza ripartire da zero.
Ogni voce: id, chiave ("cose:<prompt>" | "sfondo:<nome>"), it, prompt SAM 3 (lista; vuota = alias di un'altra classe che
SAM 3 etichetta gia', vedi 'alias_di'), macro (12 gruppi per avoid, tabella a parte: macro_avoid.json).
Uso: python3 training/segmentation/modello_pi/classi_pi.py   (aggiorna classi_pi.json, non riordina mai)
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
CLASSI = os.path.join(HERE, "..", "classi.json")
OUT = os.path.join(HERE, "classi_pi.json")
MACRO_OUT = os.path.join(HERE, "macro_avoid.json")

# Sfondo: Daniele 01/12 niente pesi Mapillary (licenza non commerciale) -> frasi SAM 3. Le voci dello sfondo che
# duplicano una "cosa" (gruppi Mapillary) restano nella testa con il loro indice ma senza frase propria: alias.
PROMPT_SFONDO = {
    "strada": ["road"], "strisce": ["crosswalk"], "marciapiede": ["sidewalk"], "cordolo": ["curb"],
    "prato": ["grass"], "alberi": ["tree"], "edifici": ["building"], "muri": ["wall"], "cielo": ["sky"],
    "tombino": ["manhole cover"], "buca": [], "linee_stradali": ["lane line"], "ringhiera": ["guard rail"],
    "animale": [], "veicolo": ["vehicle"], "persona": [], "palo_cartello": [], "bidone": [],
}
ALIAS_SFONDO = {"buca": "cose:pothole", "animale": "cose:animal", "persona": "cose:person",
                "palo_cartello": "cose:pole", "bidone": "cose:trash can"}

# 12 macro-classi per avoid (solo raggruppamento a valle, la rete esce con tutte le classi)
MACRO = ["ostacolo", "veicolo", "persona", "bici", "animale", "strada", "marciapiede_cordolo", "linee",
         "linea_stop", "strisce", "vetro", "sfondo"]
MACRO_COSE = {
    "person": "persona", "child": "persona", "stroller": "persona", "wheelchair": "persona",
    "bicycle": "bici", "motorcycle": "bici",
    "car": "veicolo", "van": "veicolo", "truck": "veicolo", "bus": "veicolo", "tractor": "veicolo",
    "dog": "animale", "cat": "animale", "bird": "animale", "horse": "animale", "animal": "animale",
    "glass door": "vetro", "shop window": "vetro", "glass storefront": "vetro", "door": "vetro",
    "road marking": "linee", "arrow road marking": "linee", "stop line": "linea_stop",
    "arch": "sfondo",
}
MACRO_SFONDO = {"strada": "strada", "tombino": "strada", "strisce": "strisce", "marciapiede": "marciapiede_cordolo",
                "cordolo": "marciapiede_cordolo", "linee_stradali": "linee", "prato": "sfondo", "cielo": "sfondo",
                "animale": "animale", "veicolo": "veicolo", "persona": "persona"}
NOTE_MACRO = {"edifici": "muro/edificio = ostacolo vero (Daniele 26/11: 'il muro dietro e' l'ostacolo')",
              "muri": "idem", "alberi": "tronco solido = ostacolo", "arch": "contesto (Daniele 26/11), non pericolo se piu' alto della bici",
              "door": "porta di casa: distanza dalla cornice come le vetrate (depth non affidabile)"}


def costruisci():
    c = json.load(open(CLASSI))
    voci = [("cose:" + x["prompt"], x) for x in c["cose"]] + [("sfondo:" + x["nome"], x) for x in c["sfondo"]]
    old = json.load(open(OUT))["classi"] if os.path.exists(OUT) else []
    by_key = {v["chiave"]: v for v in old}
    out = list(old)
    for k, x in voci:
        if k in by_key or x.get("pi") is False:      # pi=false: solo maestro, non nel modello del Pi (es. insegna, Daniele 01/12)
            continue
        sez, nome = k.split(":", 1)
        if sez == "cose":
            pr, macro, alias = [nome], MACRO_COSE.get(nome, "ostacolo"), None
        else:
            pr, macro, alias = PROMPT_SFONDO.get(nome, [nome]), MACRO_SFONDO.get(nome, "ostacolo"), ALIAS_SFONDO.get(nome)
        v = dict(id=len(out), chiave=k, it=x.get("it", nome), prompt=pr, macro=macro)
        if alias:
            v["alias_di"] = alias
        if x.get("depth_affidabile") is False:
            v["depth_affidabile"] = False
        if nome in NOTE_MACRO:
            v["nota"] = NOTE_MACRO[nome]
        out.append(v)
    doc = dict(_nota="Indice STABILE delle uscite del modello Pi. Non riordinare mai: le voci nuove vanno in coda "
                     "(rilancia classi_pi.py). 255 = ignora (pixel senza etichetta sicura). Generato da classi.json.",
               versione_classi=c.get("versione"), n=len(out), classi=out)
    json.dump(doc, open(OUT, "w"), indent=1, ensure_ascii=False)
    json.dump(dict(_nota="Raggruppamento per avoid: macro -> id del modello Pi. Solo tabella a valle, la rete esce con tutte le classi.",
                   macro=MACRO, mappa={m: [v["id"] for v in out if v["macro"] == m] for m in MACRO},
                   id_a_macro={v["id"]: MACRO.index(v["macro"]) for v in out}),
              open(MACRO_OUT, "w"), indent=1, ensure_ascii=False)
    return doc


if __name__ == "__main__":
    d = costruisci()
    print(d["n"], "classi;", sum(1 for v in d["classi"] if "alias_di" in v), "alias")
