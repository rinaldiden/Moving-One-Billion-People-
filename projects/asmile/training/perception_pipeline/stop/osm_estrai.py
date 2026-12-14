#!/usr/bin/env python3
"""osm_estrai.py — maestro 14/12: dal file .osm di OpenStreetMap (scaricato UNA volta dall'API 0.6, bbox di Tirano) tiene solo
cio' che serve al modulo stop: segnali (highway=stop/give_way/traffic_signals/crossing) e INCROCI (nodi condivisi da >= 2 strade
carrabili, con quante strade si incontrano). Uscita: osm_stop_tirano.json (piccolo, su git). Fonte: (c) OpenStreetMap, ODbL.
Uso: python3 osm_estrai.py <file.osm> [out.json]"""
import json, sys, xml.etree.ElementTree as ET
from collections import defaultdict
CARRABILI = {"primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "service", "primary_link",
             "secondary_link", "tertiary_link", "trunk", "trunk_link", "road", "track", "pedestrian"}
t = ET.parse(sys.argv[1]).getroot()
nodi = {n.get("id"): (float(n.get("lat")), float(n.get("lon")), {k.get("k"): k.get("v") for k in n.findall("tag")}) for n in t.findall("node")}
uso = defaultdict(set); b = t.find("bounds")
for w in t.findall("way"):
    tg = {k.get("k"): k.get("v") for k in w.findall("tag")}
    if tg.get("highway") in CARRABILI:
        nd = [x.get("ref") for x in w.findall("nd")]
        for i, r in enumerate(nd):
            uso[r].add((w.get("id"), tg.get("highway"), tg.get("name", ""), i in (0, len(nd) - 1)))
segnali, incroci = [], []
for i, (la, lo, tg) in nodi.items():
    if tg.get("highway") in ("stop", "give_way", "traffic_signals", "crossing"):
        segnali.append(dict(id=int(i), lat=la, lon=lo, tipo=tg["highway"], dir=tg.get("direction", "")))
    s = uso.get(i, ())
    if len({x[0] for x in s}) >= 2:
        incroci.append(dict(id=int(i), lat=la, lon=lo, strade=len({x[0] for x in s}), nomi=sorted({x[2] for x in s if x[2]})))
out = dict(fonte="api.openstreetmap.org/api/0.6/map (c) OpenStreetMap contributors, ODbL", bbox={k: float(v) for k, v in b.attrib.items()},
           scaricato="2026-12-14", segnali=segnali, incroci=incroci)
json.dump(out, open(sys.argv[2] if len(sys.argv) > 2 else "osm_stop_tirano.json", "w"), indent=0)
from collections import Counter
print(len(segnali), Counter(s["tipo"] for s in segnali), "incroci", len(incroci))
