"""versioni.py -- carica OGNI versione delle regole in isolamento (regole_asmile + guida_v1212 della STESSA cartella).
Il problema: regole_asmile.dopo() fa `import guida_v1212` e guida_v1212 fa `import regole_asmile`: per nome, dal sys.modules. Con due
versioni nello stesso processo si mescolerebbero (regole 1.2.21 + guida 1.2.16). Qui ogni versione ha i suoi due moduli e, a ogni
chiamata, sys.modules punta ai suoi. Sola lettura sui file delle versioni."""
import importlib.util, os, sys

QUI = os.path.dirname(os.path.abspath(__file__))
CARTELLE = {
    "v1216": os.path.join(QUI, "_v1216"),                                            # symlink alla 1.2.16 (proposte/asmile_v1_2_16)
    "v1221": os.path.expanduser("~/asmile_rilasci/sorgente_v1221/training/virtuale"),   # il capo ci mette le regole D082
    "v130": os.path.expanduser("~/asmile_rilasci/sorgente_v130/training/virtuale"),     # 26/12: regole della 1.3.0 (= 1.2.22), su #001
}
_NOMI = ("regole_asmile", "guida_v1212")


def _carica(nome_mod, path):
    sp = importlib.util.spec_from_file_location(nome_mod, path)
    m = importlib.util.module_from_spec(sp); sys.modules[nome_mod] = m; sp.loader.exec_module(m)
    return m


class Versione:
    def __init__(self, nome, cartella, agganciata=False):
        self.nome, self.cartella = nome, cartella
        salvati = {k: sys.modules.get(k) for k in _NOMI}
        try:
            if not agganciata:
                for k in _NOMI:
                    sys.modules.pop(k, None)
            self.R = _carica("regole_asmile", os.path.join(cartella, "regole_asmile.py"))
            gp = os.path.join(cartella, "guida_v1212.py")
            self.G = _carica("guida_v1212", gp) if os.path.exists(gp) else None
            self.mods = {"regole_asmile": self.R, "guida_v1212": self.G}
        finally:
            for k, v in salvati.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v

    def memoria(self):
        return self.R.memoria_nuova()

    def decidi_dopo(self, st, mem):
        """decidi + dopo con i MIEI moduli in sys.modules; st viene consumato (passare una copia)."""
        salvati = {k: sys.modules.get(k) for k in _NOMI}
        try:
            for k, m in self.mods.items():
                if m is not None:
                    sys.modules[k] = m
            return self.R.dopo(self.R.decidi(st), st, mem)
        finally:
            for k, v in salvati.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v

    def sha(self):
        import hashlib
        return {os.path.basename(m.__file__): hashlib.sha256(open(m.__file__, "rb").read()).hexdigest()[:16] for m in self.mods.values() if m}


def tutte(nomi=None):
    """nomi=None: tutte quelle presenti; altrimenti solo quelle chieste (es. ("v130",) per gli st della catena 1.3.0)."""
    V = {}
    for n, c in CARTELLE.items():
        if (nomi is None or n in nomi) and os.path.exists(os.path.join(c, "regole_asmile.py")):
            V[n] = Versione(n, c)
    return V
