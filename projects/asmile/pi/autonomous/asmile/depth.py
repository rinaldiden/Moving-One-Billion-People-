"""depth — Asmile STEREO: la distanza dalle DUE camere (Daniele 02/12: "sono due le cam, da sempre"). Il modello esce in
disparita' (pixel dell'ingresso 512, uguale per ogni unita'); la distanza la fa la calib dell'unita': z = f*B*sc / d.
Esame fisso del metro (training/depth/esame_metro.py): fine4 = 1,9% rms (03/12)."""
import numpy as np
import cv2

VERSIONE = "0.1.0"
SC = 512 / 1152


class Depth:
    def __init__(self, modello, fB, thread=2):
        import onnxruntime as ort
        so = ort.SessionOptions(); so.intra_op_num_threads = thread; so.inter_op_num_threads = 1
        so.add_session_config_entry("session.intra_op.allow_spinning", "0")   # niente attesa attiva: CPU libera per camere e limiter
        self.s = ort.InferenceSession(modello, so, providers=["CPUExecutionProvider"])
        self.nomi = [i.name for i in self.s.get_inputs()]
        self.fB = float(fB)

    def disparita(self, rif, altra):
        """rif, altra: 288x512 uint8 -> disparita' (pixel a 512) alla risoluzione d'uscita del modello."""
        x = {self.nomi[0]: rif[None, None].astype(np.float32), self.nomi[1]: altra[None, None].astype(np.float32)}
        return self.s.run(None, x)[0][0, 0]

    def griglia(self, disp, wc, hc):
        """distanza (m) per cella della griglia degli oggetti (wc x hc): media della DISPARITA' nella cella, poi z."""
        d = cv2.resize(disp, (wc, hc), interpolation=cv2.INTER_AREA)
        return (self.fB * SC / np.maximum(d, 0.05)).astype(np.float32)
