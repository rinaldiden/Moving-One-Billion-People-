#!/usr/bin/env python3
"""test_percorso_vero.py — il percorso vero (percorso_vero.py) FINISCE dove la bici si ferma. Caso vero di Daniele 21/12/2026 22:13:
11:34 a 596,1 s (session_20261221_113424) «qui sembra che il muro ci sono andato dritto».
Dati: dati_test/percorso_vero_113424_596.csv = t_ms, wall, imu_gz_dps, enc_wheel_cum copiati dal file sensori di #001
asmile-loggers/asmile-001/_sensors/sensors/sensors_20261030_180022_6824f070.csv (585-615 s del video; aggancio t_ms + wall:
fotogramma 0 della left a t_ms 239403, t0 = 239403 + 596100 ms, wall 2026-12-21T11:44:2x). Se il file grande c'e', si controlla
che la copia sia uguale.
Il giroscopio dice 2,3 gradi fra 596,1 e 599,9 s (come il maestro); la bici si ferma dopo ~2,2 s e ~3,7 m, a ~0,8 m dal muro, e
gira a sinistra solo DOPO, da ferma. Il percorso NON deve curvare: deve finire alla fermata, quasi dritto.
Controllo del controllo: con la regola della fermata spenta (come prima: 8 s nel maestro, 15 m/30 s in video_confronto) il percorso
curva a sinistra di oltre 1 m: il test lo deve vedere, altrimenti non distingue il giusto dallo sbagliato.
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/test_percorso_vero.py
"""
import csv, math, os, sys
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
from velocita_ruota import velocita_ruota      # noqa: E402
from percorso_vero import percorso_vero, fine_percorso, bias_giro, bias_giro_file, x_su_z, xz_dopo, BIAS_CONFIG   # noqa: E402

FIX = os.path.join(QUI, "dati_test", "percorso_vero_113424_596.csv")
GRANDE = os.path.join(QUI, "..", "..", "asmile-loggers", "asmile-001", "_sensors", "sensors", "sensors_20261030_180022_6824f070.csv")
T_FRAME0_MS = 239403          # frames_left.csv di session_20261221_113424, fotogramma 0
T_VIDEO_S = 596.1             # il caso (registro maestro 6f173facb603)
BIAS_GZ = 1.94                # gradi/s: mediana di gz da fermo su TUTTO il giro 11:34 (35742 campioni); nei 30 s del caso da
                              # soli verrebbe 6,1 (la bici gira da ferma: il bias va preso su una finestra lunga)


def leggi(path):
    R = [r for r in csv.DictReader(open(path)) if r["imu_gz_dps"] and r["enc_wheel_cum"]]
    tms = [int(r["t_ms"]) for r in R]; cum = [int(float(r["enc_wheel_cum"])) for r in R]
    v = np.array([np.nan if a is None else a for a in velocita_ruota(tms, cum)])
    yaw = -(np.array([float(r["imu_gz_dps"]) for r in R]) - BIAS_GZ)          # #001: gz negativo = destra
    return np.array(tms) / 1000.0, v, yaw, R


def controlla_copia():
    if not os.path.exists(GRANDE):
        print("  (file sensori grande assente: controllo della copia saltato)"); return
    fx = {r["t_ms"]: r for r in csv.DictReader(open(FIX))}
    rd = csv.reader(open(GRANDE)); h = next(rd); ix = [h.index(k) for k in ("t_ms", "wall", "imu_gz_dps", "enc_wheel_cum")]
    n = 0
    for x in rd:
        if x and x[0] in fx:
            r = fx[x[0]]
            assert [x[i] for i in ix] == [r["t_ms"], r["wall"], r["imu_gz_dps"], r["enc_wheel_cum"]], x[0]
            n += 1
    assert n == len(fx), (n, len(fx))
    print(f"  copia = file vero ({n} righe, t_ms + wall)")


def caso_vero():
    t, v, yaw, R = leggi(FIX)
    t0 = (T_FRAME0_MS + T_VIDEO_S * 1000) / 1000.0
    i = int(np.searchsorted(t, t0)); assert R[i]["wall"].startswith("2026-12-21T11:44:2"), R[i]["wall"]   # aggancio t_ms + wall
    j = int(np.searchsorted(t, t0 + 3.8)); giro = float(np.sum(yaw[i:j] * np.diff(t[i:j + 1])))
    assert abs(giro - 2.3) < 0.5, giro                                                   # "il giroscopio dice 2,3 gradi"
    P = percorso_vero(t, v, yaw, t0)                                                    # parametri di default (15 m, 30 s)
    print("  nuovo:", P, f"dopo {P.t_fine - t0:.1f} s")
    assert P.fermata, P
    assert P.t_fine - t0 < 3.0 and P.s[-1] < 4.5, P                                       # si ferma davanti al muro
    assert abs(P.x[-1]) < 0.3 and abs(math.degrees(P.psi[-1])) < 10, P                   # NON curva: dritto al muro
    tf, perche = fine_percorso(t, v, t0); assert perche == "fermata" and abs(tf - P.t_fine) < 1e-9
    # controllo del controllo: senza la fermata (come prima) il percorso "gira" via dal muro e il test lo prenderebbe
    for kw in (dict(tmax=8.0, smax=14.0), dict(tmax=30.0, smax=15.0)):
        Q = percorso_vero(t, v, yaw, t0, t_fermo=1e9, **kw)
        print("  come prima", kw, Q)
        assert not (abs(Q.x[-1]) < 0.3 and abs(math.degrees(Q.psi[-1])) < 10 and Q.s[-1] < 4.5), Q
        assert abs(Q.x[-1]) > 1.0, Q


def bias():
    """bias del giroscopio sull'INTERO giro (Daniele/coordinatore 21/12): ~1,94 sul giro, non 6,1 (30 s del caso) ne' -5,6 (finestra
    del maestro): le svolte fatte da fermo non entrano."""
    t, v, _, R = leggi(FIX); gz = np.array([float(r["imu_gz_dps"]) for r in R])
    fermo = np.nan_to_num(v, nan=1) < 0.05
    assert abs(float(np.median(gz[fermo])) - 6.1) < 0.2                      # il modo sbagliato: mediana da fermo sulla finestra corta
    b, n = bias_giro(t, v, gz)
    assert n == 0 and b == BIAS_CONFIG and abs(b - 1.94) < 0.5, (b, n)      # nessuna fermata stabile nei 30 s: non 6,1
    if os.path.exists(GRANDE):
        b, n = bias_giro_file(GRANDE)
        print(f"  bias sull'intero giro {b:.2f} gradi/s da {n} fermate lunghe e stabili")
        assert abs(b - BIAS_GZ) < 0.15 and n >= 3, (b, n)
    # sintetico: fermata lunga ferma (bias 2) + fermata con svolta da fermo (gz 15 che varia): la seconda non conta
    tt = np.arange(0, 30, 0.02); vv = np.where((tt < 10) | ((tt >= 11) & (tt < 20)), 0.0, 1.0)
    g = np.where(tt < 10, 2.0, 15.0 + 8 * np.sin(tt * 3)) + 0.1 * np.sin(tt * 50)
    b, n = bias_giro(tt, vv, g); assert abs(b - 2.0) < 0.2 and n == 1, (b, n)


def etichette():
    t = np.arange(0, 12, 0.02); v = np.where((t >= 3) & (t < 6), 0.0, 1.0); yaw = np.where((t >= 3) & (t < 6), 40.0, 0.0)
    P = percorso_vero(t, v, yaw, 0.0)
    x = x_su_z(P, np.array([1.0, 2.5, 5.0])); assert abs(x[0]) < 1e-6 and abs(x[1]) < 1e-6 and np.isnan(x[2]), x
    assert xz_dopo(P, 1.0) == (0.0, 1.0) or abs(xz_dopo(P, 1.0)[1] - 1.0) < 0.03
    assert abs(xz_dopo(P, 5.0)[1] - P.z[-1]) < 1e-9 and abs(xz_dopo(P, 5.0)[0]) < 1e-6      # dopo la fermata: la bici e' li'
    Q = percorso_vero(t, np.ones_like(t), np.zeros_like(t), 0.0, smax=3.0); assert xz_dopo(Q, 5.0) is None   # finito per distanza


def sintetici():
    t = np.arange(0, 12, 0.02)
    # ferma a t0 per 2 s, poi parte dritta: il percorso parte con la bici (non e' una "fermata")
    v = np.where(t < 2, 0.0, 1.0); P = percorso_vero(t, v, np.zeros_like(t), 0.0, smax=5.0)
    assert P.fine == "distanza" and abs(P.s[-1] - 5.0) < 0.05, P
    # rallenta sotto 0,1 m/s per 0,3 s soltanto: non e' una fermata
    v = np.where((t > 2) & (t < 2.3), 0.05, 1.0); P = percorso_vero(t, v, np.zeros_like(t), 0.0, smax=6.0)
    assert P.fine == "distanza", P
    # velocita' mancante (None da velocita_ruota) per 1 s = ferma: il percorso non inventa strada
    v = np.where((t > 3) & (t < 4), np.nan, 1.0); P = percorso_vero(t, v, np.zeros_like(t), 0.0)
    assert P.fermata and abs(P.s[-1] - 3.0) < 0.05, P
    # buco di 2 s nei sensori: finisce li'
    tb = np.concatenate([np.arange(0, 3, 0.02), np.arange(5, 9, 0.02)])
    P = percorso_vero(tb, np.ones_like(tb), np.zeros_like(tb), 0.0); assert P.fine == "buco", P


if __name__ == "__main__":
    controlla_copia(); caso_vero(); bias(); etichette(); sintetici()
    print("ok: il percorso vero finisce alla fermata (caso 11:34 a 596 s)")
