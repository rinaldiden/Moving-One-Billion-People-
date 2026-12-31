#!/usr/bin/env python3
"""modello.src.html + cinematica.js -> modello_grafici.html (autonomo, nessuna libreria esterna)."""
import os
q = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(q, "modello.src.html")).read()
js = open(os.path.join(q, "cinematica.js")).read()
assert "/*CIN*/" in src
open(os.path.join(q, "modello_grafici.html"), "w").write(src.replace("/*CIN*/", js))
print("modello_grafici.html scritto")
v = open(os.path.join(q, "vista3d.src.html")).read()
assert "/*CIN*/" in v
open(os.path.join(q, "vista3d.html"), "w").write(v.replace("/*CIN*/", js))
open(os.path.join(q, "modello.html"), "w").write(v.replace("/*CIN*/", js))
print("vista3d.html e modello.html (= vista 3D) scritti")
