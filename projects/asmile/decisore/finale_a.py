#!/usr/bin/env python3
"""finale_a.py -- addestra la rete e l'albero di fase A su TUTTI i giorni di lavoro (mai il banco intatto), salva in decisore/modelli/ e prova ONNX.
NON e' il modello da promuovere: e' la catena provata (pesi, ONNX, dimensione, latenza). Il giudizio sta in esame_a.py (leave-one-day-out)."""
import json, os, pickle, sys, time
import numpy as np, torch
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import addestra_a as A, dataset as D, rete, codifica as C   # noqa: E401,E402
sess = [s for s in D.sessioni() if D.giorno(s) in D.giorni_lavoro()]
K = A.Corpus(sess, "v1221")
tr = np.where(K.valido & ~K.ferma)[0]
t = time.time(); m = A.addestra_rete(K, tr, log=print); alb = A.addestra_albero(K, tr)
os.makedirs(os.path.join(QUI, "modelli"), exist_ok=True)
torch.save(dict(stato=m.state_dict(), n_regole=len(D.regole_elenco()), regole=D.regole_elenco(), azioni=D.AZIONI, F_OGG=C.F_OGG, G_GLOB=C.G_GLOB,
                giorni=D.giorni_lavoro(), sessioni=sess, regole_sha=D.sha_regole(sess[0])["v1221"], nota="fase A: copia delle regole buone, dati con distanze D084 sbagliate"),
           os.path.join(QUI, "modelli", "fase_a_v1221_rete.pt"))
pickle.dump(alb, open(os.path.join(QUI, "modelli", "fase_a_v1221_albero.pkl"), "wb"))
out = dict(pesi=rete.n_pesi(m), addestramento_s=round(time.time() - t, 1), passi_train=int(len(tr)), pt_KB=round(os.path.getsize(os.path.join(QUI, "modelli", "fase_a_v1221_rete.pt")) / 1024, 1),
           foglie_albero=alb[0].n_foglie())
try:
    class Wrap(torch.nn.Module):
        def __init__(s, m):
            super().__init__(); s.m = m
        def forward(s, ogg, glob):
            o = s.m(ogg, glob); return o["az"], o["dec"], o["lato"], o["sm"], o["reg"]
    ex = (torch.zeros(1, 5, C.N_OGG, C.F_OGG), torch.zeros(1, 5, C.G_GLOB))
    p = os.path.join(QUI, "modelli", "fase_a_v1221_rete.onnx")
    torch.onnx.export(Wrap(m).eval(), ex, p, input_names=["ogg", "glob"], output_names=["az", "dec", "lato", "sm", "reg"], opset_version=17, dynamo=False)
    import onnxruntime as ort
    so = ort.SessionOptions(); so.intra_op_num_threads = 1
    s = ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])
    og, gl = K.batch(np.array([tr[len(tr) // 2]]))
    a = s.run(None, {"ogg": og.numpy(), "glob": gl.numpy()})
    with torch.no_grad():
        b = m(og, gl)
    out["onnx_KB"] = round(os.path.getsize(p) / 1024, 1); out["onnx_vs_torch_max_diff"] = float(np.abs(a[0] - b["az"].numpy()).max())
    for _ in range(50):
        s.run(None, {"ogg": og.numpy(), "glob": gl.numpy()})
    t1 = time.perf_counter(); n = 1000
    for _ in range(n):
        s.run(None, {"ogg": og.numpy(), "glob": gl.numpy()})
    out["onnx_ms_1thread_Mac"] = round((time.perf_counter() - t1) / n * 1e3, 4)
except Exception as e:
    out["onnx_errore"] = repr(e)[:300]
json.dump(out, open(os.path.join(QUI, "modelli", "fase_a_v1221_info.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
