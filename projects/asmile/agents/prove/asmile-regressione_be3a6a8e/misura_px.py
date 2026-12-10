import sys, json, os
sys.path.insert(0, "training/virtuale")
import asmile_nuovo as AN
orig = AN.strisce_davanti
REC = []
cur = [None]
def w(R, classi, xcor, lat=1.5, min_px=30):
    r = orig(R, classi, xcor, lat, min_px)
    REC.append((cur[0], r["d"] if r else None, r["px"] if r else 0, r["righe"] if r else 0))
    return r
AN.strisce_davanti = w
out = {}
for s in sys.argv[1:]:
    cur[0] = s
    AN.gira(s, False, "NUOVO", ferma=True)
json.dump(REC, open(os.path.join(os.path.dirname(__file__), "strisce_px.json"), "w"))
