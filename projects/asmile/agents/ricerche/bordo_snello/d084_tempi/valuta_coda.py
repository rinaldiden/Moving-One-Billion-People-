"""D084: valuta_onnx.py sulle varianti della coda, con le classi riportate a 288x512 NEAREST (come farebbe il bordo) PRIMA
dell'accordo e delle metriche. Stessi argomenti di valuta_onnx.py."""
import os, sys
import cv2, onnxruntime as ort
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "training", "segmentation", "modello_pi"))
import valuta_onnx as V

_IS = ort.InferenceSession


class Su(_IS):
    def run(self, out, ins, *a, **k):
        r = _IS.run(self, out, ins, *a, **k)
        y = r[0]
        if y.ndim == 3 and y.shape[1:] != (288, 512):
            y = cv2.resize(y[0], (512, 288), interpolation=cv2.INTER_NEAREST)[None]
        return [y] + list(r[1:])


ort.InferenceSession = Su
V.main()
