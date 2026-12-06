#!/usr/bin/env python3
"""crea_sorgente_v1.py — prepara la SORGENTE del pacchetto Asmile v1 FUORI dal repo (06/12). pi/ del repo NON viene toccato.

1. copia in <out> (default ~/asmile_rilasci/v1_sorgente) quello che prepara_versione.py raccoglie (pi/, deploy/giro_001, config/,
   training/hf/pubblica_hf.py per il controllo segreti, fleet/001/data) + i file di file_extra_v1.txt;
2. applica nella COPIA l'aggancio in ombra di Asmile v1 a pi/autonomous/asmile/guida.py (e salva il diff in <out>/guida_v1_ombra.patch);
3. nella COPIA del manifesto config/asmile_001.json: segmentazione = modello della v1 (round4 c1 int8), voce asmile_v1 (ombra).
Poi:  python3 deploy/firma/prepara_versione.py --repo <out> --commit-da . --extra deploy/rilascio_v1/file_extra_v1.txt \
          --versione asmile-v1.0 --out ~/asmile_rilasci/v1
"""
import difflib, json, os, shutil, sys

QUI = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(QUI, "..", ".."))
OUT = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/asmile_rilasci/v1_sorgente")
MODELLO_SEG_V1 = "asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8.onnx"
IGNORA = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", ".DS_Store", "*.pt", "*.onnx", "*.h264", "*.mp4")


def copia(rel):
    src, dst = os.path.join(ASM, rel), os.path.join(OUT, rel)
    if os.path.isdir(src):
        shutil.copytree(src, dst, ignore=IGNORA, symlinks=True)
    elif os.path.isfile(src):
        os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copy2(src, dst)
    else:
        raise SystemExit(f"manca {rel}")


AGGANCI = [
    # Guida.__init__: Asmile v1 in ombra accanto alla policy (mai bloccante)
    ('''        self.seq = 0
        self.wc, self.hc = len(self.ogg.u), len(self.ogg.v)''',
     '''        self.seq = 0
        self.wc, self.hc = len(self.ogg.u), len(self.ogg.v)
        self.v1 = None                               # 06/12: Asmile v1 (regole + tracce + corridoio + bici ferma) in OMBRA, comanda=False
        try:
            import sys as _s
            _root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
            _p = os.path.join(_root, "training", "virtuale")
            if _p not in _s.path:
                _s.path.insert(0, _p)
            from asmile_v1_ombra import AsmileV1Ombra
            self.v1 = AsmileV1Ombra(reg, f, cx, cy, montaggio_path, unita)
        except Exception as e:                       # v1 assente o rotta: la guida lavora lo stesso, e lo scrive
            self.v1 = None; reg.scrivi("asmile_v1_spento", motivo=f"{e!r}"[:300])'''),
    # Guida.passo: dopo la policy
    ('''            except Exception:
                pass
        return x, blobs''',
     '''            except Exception:
                pass
        if self.v1 is not None:
            try:                                    # Asmile v1 in ombra non puo' fermare la guida (errori nel registro, poi si spegne)
                self.v1.passo(self.seq, t_ms, v, classi, zgriglia)
            except Exception:
                pass
        return x, blobs'''),
    # Veicolo: ogni riga del hub anche ad Asmile v1 (bici ferma: ruota, IMU, GPS; corridoio)
    ('''        self.lock, self.t_ult, self.v = threading.Lock(), None, 0.0''',
     '''        self.lock, self.t_ult, self.v = threading.Lock(), None, 0.0
        self.v1 = None                               # 06/12: Asmile v1 in ombra (lo collega Visione dopo aver creato la Guida)'''),
    ('''                    m_prec = m; d = json.load(open(self.path))''',
     '''                    m_prec = m; d = json.load(open(self.path))
                    if self.v1 is not None:
                        try:
                            self.v1.sensore(d)
                        except Exception:
                            pass'''),
]
AGGANCI_MAIN = [
    ('''                               montaggio_path=os.path.join(ROOT, M["montaggio"]))''',
     '''                               montaggio_path=os.path.join(ROOT, M["montaggio"]))
        self.veic.v1 = getattr(self.gui, "v1", None)  # 06/12: Asmile v1 in ombra riceve il sensor_hub (anche nel replay)'''),
    ('''                self.veic.aggiorna(*self.sens[self.si]); self.si += 1''',
     '''                self.veic.aggiorna(*self.sens[self.si]); self.si += 1
                if self.veic.v1 is not None and len(self.sens[self.si - 1]) >= 4:     # replay: le stesse colonne del hub che servono
                    q = self.sens[self.si - 1]
                    self.veic.v1.sensore({"t_ms": q[0] * 1000.0, "enc_steer_raw": q[1], "enc_wheel_cum": q[2], "imu_gz_dps": q[3]})'''),
]


def aggancia(rel, agganci, diff):
    p = os.path.join(OUT, rel); prima = open(p).read(); s = prima
    for a, b in agganci:
        if s.count(a) != 1:
            raise SystemExit(f"{rel}: punto d'aggancio non trovato una sola volta:\n{a[:120]}")
        s = s.replace(a, b)
    open(p, "w").write(s)
    diff += difflib.unified_diff(prima.splitlines(True), s.splitlines(True), f"a/projects/asmile/{rel}", f"b/projects/asmile/{rel}")


def main():
    if os.path.exists(OUT):
        raise SystemExit(f"{OUT} esiste gia': toglila a mano se vuoi rifarla")
    os.makedirs(OUT)
    for rel in ["pi", "deploy/giro_001", "config", "training/hf/pubblica_hf.py", "fleet/001/data"]:
        copia(rel)
    # i file che il manifesto dell'unita' nomina (prepara_versione li prende dalla sorgente: senza, la visione a bordo non parte)
    Mu = json.load(open(os.path.join(ASM, "config", "asmile_001.json")))
    for k in ("calib", "montaggio", "limiti_sterzo"):
        if Mu.get(k) and not os.path.exists(os.path.join(OUT, Mu[k])):
            copia(Mu[k])
    for l in open(os.path.join(QUI, "file_extra_v1.txt")):
        l = l.strip()
        if l and not l.startswith("#"):
            copia(l)
    for nome in ("config/chiave_pubblica_rilascio.pub",):           # mai nel pacchetto: va installata a parte (LEGGIMI firma §3)
        q = os.path.join(OUT, nome)
        if os.path.exists(q):
            os.remove(q)
    diff = []
    aggancia("pi/autonomous/asmile/guida.py", AGGANCI, diff)
    aggancia("pi/autonomous/asmile/__main__.py", AGGANCI_MAIN, diff)
    open(os.path.join(OUT, "guida_v1_ombra.patch"), "w").writelines(diff)
    mp = os.path.join(OUT, "config", "asmile_001.json"); M = json.load(open(mp))
    seg = M["pacchetti"]["segmentazione"]
    seg.update(modello=MODELLO_SEG_V1, versione_modello="round4-c1-guaina-int8 (Asmile v1, 06/12)")
    M["asmile_v1"] = dict(versione="1.0", ombra=True, comanda=False, scheda="training/virtuale/asmile_v1.json",
                          _cosa="Asmile v1 in OMBRA dentro la guida (asmile_v1_ombra.py): registra azione+regola, non comanda niente")
    json.dump(M, open(mp, "w"), indent=1, ensure_ascii=False); open(mp, "a").write("\n")
    print(f"sorgente v1 pronta in {OUT} (patch: {OUT}/guida_v1_ombra.patch)")


if __name__ == "__main__":
    main()
