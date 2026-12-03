"""ritmo — quanti fotogrammi al secondo dare a ogni compito (Daniele 03/12: "deve girare dentro Asmile, come usare i fps").
La depth (sicurezza: distanza di cio' che c'e' davanti) ha la precedenza e prende ogni coppia che riesce; la segmentazione va
al suo ritmo (le classi cambiano piu' piano della distanza). Si rallenta da soli con 5V basso (regola 4,80/4,75 V del Pololu)
o Pi caldo; con 5V sotto 4,75 V niente calcolo (la registrazione continua)."""
import time

VERSIONE = "0.1.0"
SALUTE = "/data/asmile_health.csv"
TEMP = "/sys/class/thermal/thermal_zone0/temp"


def _tensione():
    try:
        with open(SALUTE, "rb") as f:
            f.seek(0, 2); n = f.tell(); f.seek(max(0, n - 600))
            r = f.read().decode(errors="ignore").strip().splitlines()[-1].split(",")
        t = time.mktime(time.strptime(r[0][:19], "%Y-%m-%dT%H:%M:%S"))
        return float(r[10]) if time.time() - t < 10 else None
    except Exception:
        return None


def _temperatura():
    try:
        return int(open(TEMP).read()) / 1000.0
    except Exception:
        return None


class Ritmo:
    def __init__(self, hz_depth, hz_seg, v_lento=4.80, v_ferma=4.75, t_calda=78.0, controlla_ogni_s=1.0):
        self.hz = {"depth": hz_depth, "seg": hz_seg}; self.v_lento, self.v_ferma, self.t_calda = v_lento, v_ferma, t_calda
        self.ogni = controlla_ogni_s; self.t_contr = -1e9; self.fattore, self.stato = 1.0, "normale"
        self.prossimo = {"depth": 0.0, "seg": 0.0}; self.v5 = self.temp = None

    def _controlla(self, adesso):
        if adesso - self.t_contr < self.ogni:
            return
        self.t_contr = adesso; self.v5, self.temp = _tensione(), _temperatura()
        if self.v5 is not None and self.v5 < self.v_ferma:
            self.stato, self.fattore = "ferma_5v", 0.0
        elif (self.v5 is not None and self.v5 < self.v_lento) or (self.temp or 0) > self.t_calda:
            self.stato, self.fattore = "lento", 0.5
        else:
            self.stato, self.fattore = "normale", 1.0

    def tocca(self, compito, t_s):
        """True se al tempo t_s (orologio dello scatto) tocca a questo compito; aggiorna il prossimo turno."""
        self._controlla(time.monotonic())
        hz = self.hz[compito] * self.fattore
        if hz <= 0 or t_s < self.prossimo[compito]:
            return False
        self.prossimo[compito] = max(self.prossimo[compito], t_s - 1.0 / hz) + 1.0 / hz     # in ritardo: niente raffiche
        return True
