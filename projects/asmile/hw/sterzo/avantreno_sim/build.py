#!/usr/bin/env python3
"""Inserisce geom.js nella pagina: una sola matematica per pagina e test."""
import pathlib
d = pathlib.Path(__file__).parent
html = (d / "avantreno.src.html").read_text().replace("/*GEOM*/", (d / "geom.js").read_text())
(d / "avantreno.html").write_text(html)
print("avantreno.html", len(html), "byte")
