"""segmentazione — cosa sono le cose (61 classi del maestro, regole di Daniele: ombre/linee/porfido = strada) dall'immagine
di riferimento 512x288."""
import numpy as np

VERSIONE = "0.1.0"


class Segmentazione:
    def __init__(self, modello, thread=2):
        import onnxruntime as ort
        so = ort.SessionOptions(); so.intra_op_num_threads = thread; so.inter_op_num_threads = 1
        so.add_session_config_entry("session.intra_op.allow_spinning", "0")   # niente attesa attiva: CPU libera per camere e limiter
        self.s = ort.InferenceSession(modello, so, providers=["CPUExecutionProvider"])
        self.nome = self.s.get_inputs()[0].name

    def classi(self, rif):
        """rif 288x512 uint8 -> classi 288x512 (indici delle 61 classi)."""
        return self.s.run(None, {self.nome: rif[None, None].astype(np.float32)})[0][0]
