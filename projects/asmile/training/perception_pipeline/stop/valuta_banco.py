#!/usr/bin/env python3
"""valuta_banco.py — il controllo GEOMETRICO dello stop (stop_maestro.py, per fotogramma: niente tempo, niente GPS) sul BANCO FISSO
(test fisso 658 fotogrammi #001, etichette SAM 3). Domande:
  1. dove l'etichetta SAM 3 del banco dice stop (linea >= 150 px o cartello >= 30), la geometria lo conferma (linea/scritta/ottagono)?
  2. dove Asmile in uso o la testa stop vedono uno stop FALSO nel corridoio (>= 150 px fuori etichetta), la geometria lo smentisce?
Scrive anche una tavola di controllo (png locale) per guardare a occhio i disaccordi.
Uso: ~/.asmile_depth_venv/bin/python valuta_banco.py [out.json]"""
import json, os, sys
import numpy as np, cv2
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import stop_maestro as S
MP = os.path.join(S.ASM, "training", "segmentation", "modello_pi")


def righe_fisso():
    sys.path[:0] = [MP, os.path.join(MP, "..", "copia_veloce")]
    os.environ.setdefault("ASMILE_SEG_DATI", os.path.expanduser("~/.asmile_seg_models/pi/dati_round4"))
    os.environ.setdefault("ASMILE_SEG_SPLIT", os.path.join(MP, "split_round3.json"))
    import train as T, metriche
    D = os.environ["ASMILE_SEG_DATI"]; sp = json.load(open(os.environ["ASMILE_SEG_SPLIT"])); _, rr = T.carica_indice(0.05)
    return [r for r in rr if r["sessione"] in sp["prova"] and r["unita"] == "asmile-001"], D, metriche


class Finto:
    """ingresso gia' 512x288 (immagine del dataset): l'Ingresso del Pi diventa l'identita'."""
    def __init__(self, U):
        self.U = U

    def __call__(self, g, chi):
        return g


def main(out):
    rows, D, metriche = righe_fisso()
    U = S.Unita("asmile-001", os.path.join(S.ASM, "logger", "depth", "calib_asmile-001.json")); U.ing = Finto(U)
    M = S.Maestro(U, con_stereo=False)
    ris = dict(n=len(rows), etichetta_stop=0, confermati=0, falsi_in_uso=0, falsi_in_uso_smentiti=0, falsi_testa=0, falsi_testa_smentiti=0,
               geometria_su_fotogrammi_senza_stop=0, dettagli=[])
    tav = []
    for r in rows:
        img = cv2.imread(os.path.join(D, r["file"]), 0); lab = metriche.leggi_lab(D, r)
        F = M.fotogramma(0.0, img, None)
        g = np.isin(lab, (33, 11)); v = lab != 255
        stop_lab = int((lab == 33).sum()) >= 150 or int((lab == 11).sum()) >= 30
        geo = bool(F["linee"] or F["parola"] or F["ottagoni"])
        fi = int((np.isin(F["classi"], (33, 11)) & ~g & v & S.COR).sum()) >= 150
        ft = F["testa_p"] is not None and int(((F["testa_p"] > 0.99) & ~g & v & S.COR).sum()) >= 150
        ris["etichetta_stop"] += stop_lab; ris["confermati"] += stop_lab and geo
        ris["falsi_in_uso"] += fi; ris["falsi_in_uso_smentiti"] += fi and not geo
        ris["falsi_testa"] += ft; ris["falsi_testa_smentiti"] += ft and not geo
        ris["geometria_su_fotogrammi_senza_stop"] += geo and not stop_lab
        if stop_lab or fi or ft or geo:
            ris["dettagli"].append(dict(file=r["file"], stop_etichetta=stop_lab, geometria=geo, falso_in_uso=fi, falso_testa=ft,
                                        linee=[(round(l["z"], 1), round(l["ang"])) for l in F["linee"]], parola=bool(F["parola"]),
                                        ottagoni=len(F["ottagoni"]), zebra=F["zebra"], pedonali=F["pedonali"]))
            if len(tav) < 24 and (stop_lab != geo or fi or ft):
                c = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR); c[g] = (0, 255, 0)
                if geo:
                    c = cv2.rectangle(c, (0, 0), (511, 287), (0, 0, 255), 4)
                cv2.putText(c, ("SAM3 stop " if stop_lab else "") + ("GEO si" if geo else "GEO no") + (" falsoUSO" if fi else "") + (" falsoTESTA" if ft else ""),
                            (5, 20), 0, 0.55, (0, 255, 255), 2)
                tav.append(c)
    json.dump(ris, open(out, "w"), indent=1, default=float)
    print(json.dumps({k: v for k, v in ris.items() if k != "dettagli"}))
    if tav:
        while len(tav) % 3:
            tav.append(np.zeros_like(tav[0]))
        cv2.imwrite(out[:-5] + "_tavola.png", np.vstack([np.hstack(tav[i:i + 3]) for i in range(0, len(tav), 3)]))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(S.SET, "valuta_banco.json"))
