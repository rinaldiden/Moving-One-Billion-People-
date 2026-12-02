#!/usr/bin/env python3
"""fai_mappa.py — scrive mappa_classi.json: per ogni sorgente internet, classe loro -> classe nostra (chiave di classi_pi.json).
Quello che non mappa con certezza va a null (= 255, ignora): mai inventare. La tabella e' QUI, leggibile; il json e' generato.
Scelte (02/12):
  - fra i doppioni nostri (road marking/linee_stradali, pothole/buca, person/sfondo:persona...) si usa quello che SAM 3
    produce davvero nel dataset corridoio (road marking 1,08 M px contro linee_stradali 0,05 M; buca, sfondo:persona = 0);
  - "pedestrian area" -> strada: regola di Daniele 02/12 "porfido/pave' sotto la bici = strada";
  - ciclisti e motociclisti -> persona (SAM 3 da noi etichetta la persona sopra la bici come persona);
  - "wheeled slow" (Mapillary: carrozzine, passeggini MA anche carrelli) -> ignora: non e' certo quale dei tre;
  - "ground animal" -> animale (altro): puo' essere cane, gatto, cavallo, non si sa quale;
  - edifici interi -> edifici anche se dentro hanno porte/vetrine (da noi classi a parte): limite noto, scritto nel rapporto.
Uso: python3 fai_mappa.py   (riscrive mappa_classi.json accanto)
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
CL = json.load(open(os.path.join(HERE, "..", "modello_pi", "classi_pi.json")))["classi"]
ID = {v["chiave"]: v["id"] for v in CL}

MAPILLARY_V2 = {   # Mapillary Vistas v2.0, nome della classe -> chiave nostra (None = ignora)
    "animal--bird": "cose:bird", "animal--ground-animal": "cose:animal",
    "construction--barrier--ambiguous": None, "construction--barrier--concrete-block": "cose:barrier",
    "construction--barrier--curb": "sfondo:cordolo", "construction--barrier--fence": "cose:fence",
    "construction--barrier--guard-rail": "cose:barrier", "construction--barrier--other-barrier": "cose:barrier",
    "construction--barrier--road-median": None, "construction--barrier--road-side": None,
    "construction--barrier--separator": "cose:barrier", "construction--barrier--temporary": "cose:barrier",
    "construction--barrier--wall": "sfondo:muri",
    "construction--flat--bike-lane": "sfondo:strada", "construction--flat--crosswalk-plain": None,
    "construction--flat--curb-cut": None, "construction--flat--driveway": None,
    "construction--flat--parking": "sfondo:strada", "construction--flat--parking-aisle": "sfondo:strada",
    "construction--flat--pedestrian-area": "sfondo:strada", "construction--flat--rail-track": None,
    "construction--flat--road": "sfondo:strada", "construction--flat--road-shoulder": "sfondo:strada",
    "construction--flat--service-lane": "sfondo:strada", "construction--flat--sidewalk": "sfondo:marciapiede",
    "construction--flat--traffic-island": None,
    "construction--structure--bridge": None, "construction--structure--building": "sfondo:edifici",
    "construction--structure--garage": "sfondo:edifici", "construction--structure--tunnel": None,
    "human--person--individual": "cose:person", "human--person--person-group": "cose:person",
    "human--rider--bicyclist": "cose:person", "human--rider--motorcyclist": "cose:person", "human--rider--other-rider": "cose:person",
    "marking--continuous--dashed": "cose:road marking", "marking--continuous--solid": "cose:road marking",
    "marking--continuous--zigzag": "cose:road marking", "marking--discrete--ambiguous": "cose:road marking",
    "marking--discrete--arrow--left": "cose:arrow road marking", "marking--discrete--arrow--other": "cose:arrow road marking",
    "marking--discrete--arrow--right": "cose:arrow road marking",
    "marking--discrete--arrow--split-left-or-straight": "cose:arrow road marking",
    "marking--discrete--arrow--split-right-or-straight": "cose:arrow road marking",
    "marking--discrete--arrow--straight": "cose:arrow road marking",
    "marking--discrete--crosswalk-zebra": "sfondo:strisce",
    "marking--discrete--give-way-row": "cose:road marking", "marking--discrete--give-way-single": "cose:road marking",
    "marking--discrete--hatched--chevron": "cose:road marking", "marking--discrete--hatched--diagonal": "cose:road marking",
    "marking--discrete--other-marking": "cose:road marking", "marking--discrete--stop-line": "cose:stop line",
    "marking--discrete--symbol--bicycle": "cose:road marking", "marking--discrete--symbol--other": "cose:road marking",
    "marking--discrete--text": "cose:road marking",
    "marking-only--continuous--dashed": "cose:road marking", "marking-only--discrete--crosswalk-zebra": "sfondo:strisce",
    "marking-only--discrete--other-marking": "cose:road marking", "marking-only--discrete--text": "cose:road marking",
    "nature--mountain": None, "nature--sand": None, "nature--sky": "sfondo:cielo", "nature--snow": None,
    "nature--terrain": "sfondo:prato", "nature--vegetation": "sfondo:alberi", "nature--water": None,
    "object--banner": None, "object--bench": "cose:bench", "object--bike-rack": None, "object--catch-basin": "sfondo:tombino",
    "object--cctv-camera": None, "object--fire-hydrant": None, "object--junction-box": None, "object--mailbox": None,
    "object--manhole": "sfondo:tombino", "object--parking-meter": None, "object--phone-booth": None,
    "object--pothole": "cose:pothole",
    "object--sign--advertisement": None, "object--sign--ambiguous": None, "object--sign--back": None,
    "object--sign--information": None, "object--sign--other": None, "object--sign--store": None,
    "object--street-light": "cose:street lamp", "object--support--pole": "cose:pole", "object--support--pole-group": "cose:pole",
    "object--support--traffic-sign-frame": "cose:pole", "object--support--utility-pole": "cose:pole",
    "object--traffic-cone": "cose:traffic cone",
    "object--traffic-light--general-single": "cose:traffic light", "object--traffic-light--pedestrians": "cose:traffic light",
    "object--traffic-light--general-upright": "cose:traffic light", "object--traffic-light--general-horizontal": "cose:traffic light",
    "object--traffic-light--cyclists": "cose:traffic light", "object--traffic-light--other": "cose:traffic light",
    "object--traffic-sign--ambiguous": "cose:traffic sign", "object--traffic-sign--back": "cose:traffic sign",
    "object--traffic-sign--direction-back": "cose:traffic sign", "object--traffic-sign--direction-front": "cose:traffic sign",
    "object--traffic-sign--front": "cose:traffic sign", "object--traffic-sign--information-parking": "cose:traffic sign",
    "object--traffic-sign--temporary-back": "cose:traffic sign", "object--traffic-sign--temporary-front": "cose:traffic sign",
    "object--trash-can": "cose:trash can", "object--vehicle--bicycle": "cose:bicycle", "object--vehicle--boat": None,
    "object--vehicle--bus": "cose:bus", "object--vehicle--car": "cose:car", "object--vehicle--caravan": "sfondo:veicolo",
    "object--vehicle--motorcycle": "cose:motorcycle", "object--vehicle--on-rails": "sfondo:veicolo",
    "object--vehicle--other-vehicle": "sfondo:veicolo", "object--vehicle--trailer": "sfondo:veicolo",
    "object--vehicle--truck": "cose:truck", "object--vehicle--vehicle-group": "sfondo:veicolo",
    "object--vehicle--wheeled-slow": None, "object--water-valve": None,
    "void--car-mount": None, "void--dynamic": None, "void--ego-vehicle": None, "void--ground": None,
    "void--static": None, "void--unlabeled": None,
}

SIDEWALK = {   # segments/sidewalk-semantic (id2label.json)
    "unlabeled": None, "flat-road": "sfondo:strada", "flat-sidewalk": "sfondo:marciapiede", "flat-crosswalk": "sfondo:strisce",
    "flat-cyclinglane": "sfondo:strada", "flat-parkingdriveway": None, "flat-railtrack": None, "flat-curb": "sfondo:cordolo",
    "human-person": "cose:person", "human-rider": "cose:person", "vehicle-car": "cose:car", "vehicle-truck": "cose:truck",
    "vehicle-bus": "cose:bus", "vehicle-tramtrain": "sfondo:veicolo", "vehicle-motorcycle": "cose:motorcycle",
    "vehicle-bicycle": "cose:bicycle", "vehicle-caravan": "sfondo:veicolo", "vehicle-cartrailer": "sfondo:veicolo",
    "construction-building": "sfondo:edifici", "construction-door": "cose:door", "construction-wall": "sfondo:muri",
    "construction-fenceguardrail": "cose:fence", "construction-bridge": None, "construction-tunnel": None,
    "construction-stairs": "cose:step", "object-pole": "cose:pole", "object-trafficsign": "cose:traffic sign",
    "object-trafficlight": "cose:traffic light", "nature-vegetation": "sfondo:alberi", "nature-terrain": "sfondo:prato",
    "sky": "sfondo:cielo", "void-ground": None, "void-dynamic": None, "void-static": None, "void-unclear": None,
}

COCO_PANOPTIC = {  # COCO panoptic 2017 (category_id: nome) -> chiave nostra; le categorie non scritte = ignora
    1: ("person", "cose:person"), 2: ("bicycle", "cose:bicycle"), 3: ("car", "cose:car"), 4: ("motorcycle", "cose:motorcycle"),
    6: ("bus", "cose:bus"), 8: ("truck", "cose:truck"), 10: ("traffic light", "cose:traffic light"),
    13: ("stop sign", "cose:stop sign"), 15: ("bench", "cose:bench"), 16: ("bird", "cose:bird"), 17: ("cat", "cose:cat"),
    18: ("dog", "cose:dog"), 19: ("horse", "cose:horse"), 20: ("sheep", "cose:animal"), 21: ("cow", "cose:animal"),
    112: ("door-stuff", "cose:door"), 128: ("house", "sfondo:edifici"), 149: ("road", "sfondo:strada"),
    171: ("wall-brick", "sfondo:muri"), 175: ("wall-stone", "sfondo:muri"), 184: ("tree-merged", "sfondo:alberi"),
    185: ("fence-merged", "cose:fence"), 187: ("sky-other-merged", "sfondo:cielo"), 191: ("pavement-merged", "sfondo:marciapiede"),
    193: ("grass-merged", "sfondo:prato"), 197: ("building-other-merged", "sfondo:edifici"), 199: ("wall-other-merged", "sfondo:muri"),
}


def risolvi(m):
    return {k: (None if v is None else ID[v]) for k, v in m.items()}


def main():
    out = {
        "_nota": "generato da fai_mappa.py: classe della sorgente -> id nostro (classi_pi.json); null = 255 (ignora). Non modificare a mano.",
        "mapillary_v2": {"licenza": "CC BY-NC-SA 4.0 (Mapillary Vistas Research Use License: NO uso commerciale)",
                         "fonte": "https://www.mapillary.com/dataset/vistas (copia HF candylion/mapillary-vistas-v2, zip ufficiale v2.0)",
                         "mappa": risolvi(MAPILLARY_V2), "chiavi": MAPILLARY_V2},
        "sidewalk": {"licenza": "CC BY-NC 4.0 (NO uso commerciale)", "fonte": "https://huggingface.co/datasets/segments/sidewalk-semantic",
                     "mappa": risolvi(SIDEWALK), "chiavi": SIDEWALK},
        "coco_panoptic": {"licenza": "annotazioni CC BY 4.0; immagini Flickr con licenze varie (cocodataset.org/#termsofuse)",
                          "fonte": "https://cocodataset.org/#panoptic-2017 (copia HF nielsr/coco-panoptic-val2017)",
                          "mappa": {str(k): ID[v[1]] for k, v in COCO_PANOPTIC.items()},
                          "chiavi": {str(k): list(v) for k, v in COCO_PANOPTIC.items()}},
    }
    json.dump(out, open(os.path.join(HERE, "mappa_classi.json"), "w"), indent=1, ensure_ascii=False)
    for k in ("mapillary_v2", "sidewalk", "coco_panoptic"):
        m = out[k]["mappa"]; print(k, len(m), "classi,", sum(v is not None for v in m.values()), "mappate")


if __name__ == "__main__":
    main()
