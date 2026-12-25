"""Caso minimo asmile-regressione D084.2: ScenaCambiata dopo un fotogramma che solleva eccezione NON aggiorna il 'fotogramma di prima'
(prima: asmile_v1_ombra.passo aggiornava classi_prec anche se la catena falliva). Uso: python test_scena_dopo_errore.py <radice dopo>"""
import sys, os, numpy as np
R = os.path.abspath(sys.argv[1]); sys.path.insert(0, os.path.join(R, "training", "virtuale"))
import ferma_asmile as FA
ids = [1, 2, 3]
rs = np.random.RandomState(0)
f = lambda: rs.randint(0, 20, (288, 512)).astype(np.uint8)
A, B, Cc, D = f(), f(), f(), f()
S = FA.ScenaCambiata(ids); S.passo(A); S.passo(B)
try: S.passo(Cc.astype(np.float32))      # input non valido: solleva
except Exception as e: print("eccezione attesa:", type(e).__name__)
nuovo = S.passo(D); vecchio = FA.scena_cambiata(Cc.astype(np.float32), D, ids)   # il prima: il fotogramma di prima e' quello che ha fallito
print("scena dopo errore: nuovo=%s vecchio=%s" % (nuovo, vecchio))
sys.exit(0 if nuovo == vecchio else 1)
