#!/usr/bin/env python3
"""test_giudica_stop.py — controlli del giudice dello stop (D071). Gira in un attimo, senza modelli:
  1. Asmile in uso (numeri misurati: 2/10, zebratura no, 3 falsi sul fisso) NON passa, e solo per S2.
  2. Una proposta allenata anche sul giorno del banco (vecchio split per tratto) NON passa S1 anche con numeri perfetti.
  3. Soglia scelta guardando il banco: NON passa S1.
  4. Filtro con GPS senza la misura sui giorni tenuti fuori: NON passa S5.
  5. Una proposta pulita sopra le soglie passa; +6% di ms non passa S6.
Se esiste il risultato vero (d071_stop/valuta.json) controlla anche che il giudizio di Asmile in uso calcolato li' non passi.
Uso: python3 test_giudica_stop.py"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import giudica_d071 as GD

IN_USO = dict(nome="in uso", split="giro", sessioni_allenamento=[], soglia_scelta_su="prima", presi=2, zebratura_presa=False,
              falsi_fisso=3, usa_gps=False, ms_rel_p50=1.0, ms_rel_p99=1.0)
BUONA = dict(nome="buona", split="giro", sessioni_allenamento=["train", "asmile-001/session_20261221_100308"], soglia_scelta_su="set_lodo",
             presi=6, zebratura_presa=False, falsi_fisso=3, usa_gps=True, falsi_gps=10, falsi_gps_in_uso=12, ms_rel_p50=1.03, ms_rel_p99=1.04)


def no(v):
    return {c["id"] for c in v["criteri"] if not c["ok"]}


def main():
    v = GD.giudica_stop(IN_USO); assert not v["passa"] and no(v) == {"S2"}, v
    v = GD.giudica_stop(BUONA); assert v["passa"], v
    v = GD.giudica_stop(dict(BUONA, sessioni_allenamento=["giro_B", "giro_D", "giro_F"], split="tratto")); assert "S1" in no(v), v
    v = GD.giudica_stop(dict(BUONA, sessioni_allenamento=["asmile-001/session_20261211_145544"])); assert "S1" in no(v), v
    v = GD.giudica_stop(dict(BUONA, soglia_scelta_su="banco")); assert "S1" in no(v), v
    v = GD.giudica_stop(dict(BUONA, falsi_gps=None)); assert "S5" in no(v), v
    v = GD.giudica_stop(dict(BUONA, falsi_gps=13)); assert "S5" in no(v), v
    v = GD.giudica_stop(dict(BUONA, zebratura_presa=True)); assert no(v) == {"S3"}, v
    v = GD.giudica_stop(dict(BUONA, falsi_fisso=5)); assert no(v) == {"S4"}, v
    v = GD.giudica_stop(dict(BUONA, ms_rel_p99=1.06)); assert no(v) == {"S6"}, v
    p = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/d071_stop/valuta.json")
    if os.path.exists(p):
        r = json.load(open(p)); assert not r["in_uso_giudizio"]["passa"], r["in_uso_giudizio"]
        print("in uso misurato:", r["in_uso"]["banco"]["presi"], "/10, falsi fisso", r["in_uso"]["falsi_fisso"], "->", r["in_uso_giudizio"]["verdetto"])
    print("test giudica_stop: OK")


if __name__ == "__main__":
    main()
