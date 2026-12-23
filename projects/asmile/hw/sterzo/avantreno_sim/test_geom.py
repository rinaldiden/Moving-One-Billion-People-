#!/usr/bin/env python3
"""Casi noti che geom.py deve rispettare (gira con /usr/bin/python3 test_geom.py)."""
import math
from geom import Ruota, Veicolo

# 1) forcella da bici 700c: sterzo 72°, offset 45, R 340 -> avancorsa (R sin t - e)/cos t = 63,2 mm
w = Ruota(R=340, tau=18, sigma=0, e=45, s=0, T=900)
t = w.stato(0)['trail']
assert abs(t - (340 * math.sin(math.radians(18)) - 45) / math.cos(math.radians(18))) < 0.1, t

# 2) solo KPI con perno dentro la ruota: sterzando il telaio SALE da entrambi i lati (effetto centrante del peso)
w = Ruota(R=266, tau=0, sigma=10, e=0, s=60, T=926)
assert w.stato(25)['dh'] > 0 and w.stato(-25)['dh'] > 0

# 3) incidenza positiva + braccio a terra positivo: il lato interno sale, il telaio piega verso FUORI (fonti generali)
v = Veicolo(Ruota(R=266, tau=10, sigma=0, e=0, s=60, T=926), 1150)
assert v.curva(20)['lean_in'] < 0

# 4) incidenza positiva: le ruote si piegano verso il centro curva (2CV: 4° -> 9°30' a fondo)
c = v.curva(30)
assert c['inn']['camber'] > 0 and c['out']['camber'] < 0

# 5) Asmile oggi (incidenza -6,5°, ruota 60 dietro): avancorsa positiva ~30 mm, impronta 60 dietro l'asse
s0 = Ruota(R=266, tau=-6.5, sigma=0, e=-60, s=63, T=926).stato(0)
assert 25 < s0['trail'] < 35 and abs(s0['px'] + 60) < 2
print("test_geom: 5/5 OK")
