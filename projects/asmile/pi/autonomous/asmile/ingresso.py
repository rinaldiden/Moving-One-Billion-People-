"""ingresso — dal fotogramma grezzo delle camere (1280x800) all'ingresso di Asmile: rettificato con la calib dell'unita',
ritagliato (1152x648 da y0 = 152, centrato) e ridotto a 512x288, come nel training. Un solo remap dall'immagine dimezzata
(mappe composte una volta all'avvio) invece di rettificare a piena risoluzione e poi ridurre: pochi ms per camera."""
import numpy as np
import cv2

VERSIONE = "0.1.0"
W, H = 1280, 800
W_IN, H_IN = 512, 288
CROP = (1152, 648, 152)


class Ingresso:
    def __init__(self, R):
        cw, ch, y0 = CROP; x0 = (W - cw) // 2; sc = W_IN / cw
        u = ((np.arange(W_IN) + 0.5) / sc - 0.5 + x0).astype(np.float32)
        v = ((np.arange(H_IN) + 0.5) / sc - 0.5 + y0).astype(np.float32)
        gx, gy = np.meshgrid(u, v)
        self.m = {}
        for k, (mx, my) in {"rif": (R["m1x"], R["m1y"]), "altra": (R["m2x"], R["m2y"])}.items():
            sx = cv2.remap(mx.astype(np.float32), gx, gy, cv2.INTER_LINEAR)
            sy = cv2.remap(my.astype(np.float32), gx, gy, cv2.INTER_LINEAR)
            self.m[k] = cv2.convertMaps((sx + 0.5) / 2 - 0.5, (sy + 0.5) / 2 - 0.5, cv2.CV_16SC2)   # coordinate nella grezza dimezzata

    def __call__(self, grezza, chi):
        """grezza 800x1280 uint8, chi = 'rif' (camera 'right', m1) o 'altra' ('left', m2) -> 288x512 uint8."""
        h = cv2.resize(grezza, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
        return cv2.remap(h, self.m[chi][0], self.m[chi][1], cv2.INTER_LINEAR)
