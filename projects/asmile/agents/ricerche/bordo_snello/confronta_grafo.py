#!/usr/bin/env python3
"""confronta_grafo.py — asmile-bordo-snello 10/12 (cancello punto 7): lo studente ha lo STESSO grafo dell'Asmile di riferimento?
Confronta due ONNX: stessi operatori (tipo e numero), stesse forme dei pesi, stessi ingressi/uscite. Se e' tutto uguale, i ms sul
Pi sono gli stessi per costruzione (cambiano solo i valori dei pesi); resta NON VERIFICATO sul Pi finche' banco_pi.sh non gira.
Uso: confronta_grafo.py rif.onnx nuovo.onnx"""
import collections, sys
import onnx
from onnx import numpy_helper


def firma(p):
    m = onnx.load(p); g = m.graph
    ops = collections.Counter(n.op_type for n in g.node)
    pesi = sorted(tuple(numpy_helper.to_array(t).shape) for t in g.initializer)
    io = ([(i.name, [d.dim_value for d in i.type.tensor_type.shape.dim]) for i in g.input],
          [(o.name, [d.dim_value for d in o.type.tensor_type.shape.dim]) for o in g.output])
    return ops, pesi, io, len(g.node)


a, b = firma(sys.argv[1]), firma(sys.argv[2])
uguale = a[0] == b[0] and a[1] == b[1] and a[2] == b[2]
print(f"nodi {a[3]} / {b[3]}; operatori uguali: {a[0] == b[0]}; forme dei pesi uguali: {a[1] == b[1]}; ingressi/uscite uguali: {a[2] == b[2]}")
if a[0] != b[0]:
    print("differenze operatori:", {k: (a[0].get(k, 0), b[0].get(k, 0)) for k in set(a[0]) | set(b[0]) if a[0].get(k, 0) != b[0].get(k, 0)})
print("STESSO GRAFO" if uguale else "GRAFO DIVERSO")
sys.exit(0 if uguale else 1)
