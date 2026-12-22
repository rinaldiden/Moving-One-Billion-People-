#!/usr/bin/env python3
"""test_guida_v1212.py — prove del lavoro GUIDA v1.2.12 (maestro, 21/12 sera). Due parti:
  A) a tavolino (numeri finti, girano ovunque): D058, D060, D055, frenate evitabili (5), STOP (D062), strisce (D061/X1), albero (6),
     SG, semaforo in ombra (D063), e che le frenate GIUSTE non si tocchino mai;
  B) sui 4 giri VERI del 21/12 (registri locali in asmile-loggers, mai su git: se mancano le prove si saltano):
     FALLISCE se una frenata giusta si perde, se torna il ping-pong sulla discesa del 16:55 (37-49 s del video), se l'albero del 10:03
     (384-390 s) non frena, se una sterzata chiesta supera 20 gradi sopra 8 km/h, se lo scarto motore/AMT22 ferma ancora corse.
Uso: python3 -m pytest -q training/virtuale/v1_2_12_guida/test_guida_v1212.py   (o python3 ... test_guida_v1212.py)
"""
import os, subprocess, sys, unittest

QUI = os.path.dirname(os.path.abspath(__file__))
TV = os.path.abspath(os.path.join(QUI, ".."))
sys.path[:0] = [QUI, TV]
import regole_asmile as RA  # noqa: E402
import guida_v1212 as G  # noqa: E402


def muro(d, x0, x1, cls="muri"):
    return dict(classe=cls, d=d, xr0=x0, xr1=x1, tenuto=True)


def st(t, v=3.0, ten=(), k=0.0, **kw):
    return dict(t=t, v=v, k=k, tenuti=list(ten), ferma=False, sterzo_ok=True, **kw)


def niente():
    return dict(azione="niente", regola="-", motivo="libero", decel=0.0, sterzo_lato=None, sterzo_m=0.0)


def s8(lato_muro, mb, v=3.0):
    lato = "dx" if lato_muro == "sx" else "sx"
    return dict(azione="sterzo_correzione", regola="S8", motivo=f"margine {lato_muro} {mb:.2f} m < 0.39", decel=0.0, sterzo_lato=lato,
                sterzo_m=0.3, sterzo_gradi=12.0, s8_lato=lato_muro)


# ------------------------------------------------------------------------------------------------ A) a tavolino
class Margine(unittest.TestCase):
    def test_d058_gradi_proporzionali(self):
        """poco margine che manca = pochi gradi, tanto = di piu'; mai 12 fissi; sopra 8 km/h mai oltre 20."""
        g = []
        G.G["D074"] = False                                       # qui si provano solo i gradi (D074 decide QUANDO e QUANTO dura)
        self.addCleanup(G.G.__setitem__, "D074", True)
        for mb in (0.33, 0.20, 0.05):
            m = G.memoria_nuova()
            d = G.correggi(s8("sx", mb), st(10.0, ten=[muro(2.5, -0.55 - mb - 0.3, -0.55 - mb)]), m)
            self.assertEqual(d["sterzo_lato"], "dx", d)
            g.append(d["sterzo_gradi"])
        self.assertLess(g[0], g[1]); self.assertLess(g[1], g[2] + 1e-9); self.assertLessEqual(max(g), 20.0)
        self.assertLess(g[0], 8.0, g)

    def test_d074_parallelo_al_muro_niente(self):
        """D074.1 «se sto dritto non interviene, in base al corridoio»: muro a sx a 0,20 m dal bordo bici, parallelo per 1 s: niente."""
        m = G.memoria_nuova()
        for i in range(6):
            d = G.correggi(s8("sx", 0.20), st(10.0 + 0.2 * i, ten=[muro(2.5, -0.55 - 0.2 - 0.3, -0.55 - 0.2)]), m)
            self.assertIsNone(d.get("sterzo_lato"), d)

    def test_d074_fuori_dal_corridoio_corregge(self):
        """muro gia' dentro il corridoio (0,05 m dal bordo bici), anche parallelo: corregge."""
        m = G.memoria_nuova()
        d = G.correggi(s8("sx", 0.05), st(10.0, ten=[muro(2.5, -0.55 - 0.05 - 0.3, -0.55 - 0.05)]), m)
        self.assertEqual(d["sterzo_lato"], "dx", d)

    def test_d074_durata_poi_molla(self):
        """giro 22/12 16:00 168-188 s: muro dx che si avvicina, la correzione sx dura quanto serve allo spostamento e poi MOLLA anche se
        il margine misurato resta basso (la bici ha gia' girato il muso); lo stesso lato non riparte subito (niente tenuta fino al muro sx)."""
        m = G.memoria_nuova()
        t, lati = 20.0, []
        for i in range(30):                                       # 6 s a 3 m/s, margine dx che cala da 0,45 a 0,20 e poi resta
            mb = max(0.20, 0.45 - 0.15 * i * 0.2)
            d = G.correggi(s8("dx", mb), st(t, ten=[muro(2.5, 0.55 + mb, 0.55 + mb + 0.3)]), m)
            lati.append(d.get("sterzo_lato")); t += 0.2
        n = sum(1 for x in lati if x == "sx")
        self.assertGreater(n, 0, lati)
        self.assertLessEqual(n, 8, lati)                          # <= 1,6 s di correzione in tutto, non 6 s
        self.assertNotIn("dx", lati)                              # mai verso il muro

    def test_d074_stretto_dritto_niente(self):
        """vicolo stretto, muri ai due lati a 0,20 m, si va dritti: manubrio libero (niente dx/sx alternati)."""
        m = G.memoria_nuova()
        for i in range(8):
            d = G.correggi(niente(), st(10.0 + 0.2 * i, ten=[muro(2.5, -1.05, -0.75), muro(2.5, 0.75, 1.05)]), m)
            self.assertIsNone(d.get("sterzo_lato"), d)

    def test_d058_prima_dal_muro_lontano(self):
        """muro a 6 m che arriva stretto E si avvicina di lato (D073): correzione dolce gia' adesso."""
        m = G.memoria_nuova()
        for i, x1 in enumerate((-0.95, -0.85, -0.75, -0.65)):     # margine previsto 0,40 -> 0,10 in 0,6 s
            d = G.correggi(niente(), st(10.0 + 0.2 * i, ten=[muro(6.0, -1.5, x1)]), m)
        self.assertEqual(d["sterzo_lato"], "dx"); self.assertIn("D058 prima", d["motivo"]); self.assertLess(d["sterzo_gradi"], 6.0)

    def test_d073_muro_lontano_fermo_di_lato_niente(self):
        """D073: muro a 6 m stretto ma che NON si avvicina di lato (parallelo): niente correzione dal lontano."""
        m = G.memoria_nuova()
        for i in range(4):
            d = G.correggi(niente(), st(10.0 + 0.2 * i, ten=[muro(6.0, -1.2, -0.65)]), m)
        self.assertIsNone(d.get("sterzo_lato"), d)

    def test_d073_muro_che_si_avvicina_di_lato(self):
        """D073 «devono cominciare quando il muro si avvicina lateralmente per mantenere la distanza»: margine sx da 0,90 a 0,60 m in
        0,6 s (sopra la soglia 0,39): si sterza a dx subito e si tiene fino alla distanza di prima."""
        m = G.memoria_nuova()
        hb = RA.P["MEZZO_BICI"]
        for i, mb in enumerate((0.90, 0.80, 0.70, 0.60)):
            d = G.correggi(niente(), st(10.0 + 0.2 * i, ten=[muro(2.5, -1.5 - hb, -mb - hb)]), m)
        self.assertEqual(d["sterzo_lato"], "dx", d); self.assertIn("D073", d["motivo"])
        self.assertGreaterEqual(d["sterzo_m"], 0.30 - 1e-6)       # recupera almeno il calo (0,30 m)
        d = G.correggi(niente(), st(10.8, ten=[muro(2.5, -1.5 - hb, -0.65 - hb)]), m)
        self.assertEqual(d["sterzo_lato"], "dx", d)              # 0,65 < 0,90 di prima: tenuta
        d = G.correggi(niente(), st(11.0, ten=[muro(2.5, -1.5 - hb, -0.92 - hb)]), m)
        self.assertIsNone(d.get("sterzo_lato"), d)               # tornata la distanza di prima: molla

    def test_d073_muro_parallelo_niente(self):
        """D073: muro parallelo a 0,60 m che sfarfalla di +-0,1 m (stereo): non si avvicina, niente sterzo."""
        m = G.memoria_nuova()
        hb = RA.P["MEZZO_BICI"]
        for i, mb in enumerate((0.60, 0.70, 0.55, 0.65, 0.58, 0.66)):
            d = G.correggi(niente(), st(10.0 + 0.2 * i, ten=[muro(2.5, -1.5 - hb, -mb - hb)]), m)
            self.assertIsNone(d.get("sterzo_lato"), (i, d))

    def test_d058_tenuta_finche_il_margine_torna(self):
        """un fotogramma senza muro non molla la correzione (il lato si ricorda); molla quando il margine torna sopra l'obiettivo."""
        m = G.memoria_nuova()
        G.correggi(s8("sx", 0.10), st(10.0, ten=[muro(2.5, -1.2, -0.65)]), m)
        d = G.correggi(niente(), st(10.2, ten=[]), m)
        self.assertEqual(d["sterzo_lato"], "dx", d)
        d = G.correggi(niente(), st(10.4, ten=[muro(2.5, -1.4, -1.05)]), m)     # margine 0,50: tornato
        self.assertIsNone(d.get("sterzo_lato"), d)

    def test_d060_centro_e_meta_del_libero(self):
        m = G.memoria_nuova()
        d = G.correggi(s8("sx", 0.10), st(10.0, ten=[muro(2.5, -1.2, -0.65), muro(2.5, 1.05, 1.6)]), m)   # sx 0,10 dx 0,50
        self.assertEqual(d["sterzo_lato"], "dx"); self.assertLessEqual(d["sterzo_m"], 0.25 + 1e-9)          # mai oltre meta' di 0,50

    def test_d060_via_stretta_niente_sterzo(self):
        m = G.memoria_nuova()
        d = G.correggi(s8("sx", 0.12), st(10.0, ten=[muro(2.5, -1.2, -0.67), muro(2.5, 0.70, 1.3)]), m)    # 0,12 + 0,15
        self.assertIsNone(d.get("sterzo_lato"), d)

    def test_d060_niente_ping_pong(self):
        """corretto il muro a sx (0,10); 1 s dopo il muro a dx a 0,20 (non peggiore) -> niente correzione dall'altra parte; il lato
        sx si ricorda, quindi con i due muri si punta al centro."""
        m = G.memoria_nuova()
        G.correggi(s8("sx", 0.10), st(10.0, ten=[muro(2.5, -1.2, -0.65)]), m)
        d = G.correggi(s8("dx", 0.20), st(11.0, ten=[muro(2.5, 0.75, 1.3)]), m)
        self.assertNotEqual(d.get("sterzo_lato"), "sx", d)

    def test_d060_lato_opposto_se_peggiore(self):
        m = G.memoria_nuova()
        G.correggi(s8("sx", 0.25), st(10.0, ten=[muro(2.5, -1.2, -0.80)]), m)
        d = G.correggi(s8("dx", 0.02), st(13.5, ten=[muro(2.5, 0.57, 1.3)]), m)       # dopo 3 s e molto peggio: si corregge
        self.assertEqual(d.get("sterzo_lato"), "sx", d)

    def test_d055_tetti(self):
        self.assertEqual(G.tetto_gradi(1.5), 45.0); self.assertEqual(G.tetto_gradi(2.3), 20.0); self.assertEqual(G.tetto_gradi(None), 20.0)
        self.assertEqual(G.tetto_vel(1.5), 20.0); self.assertEqual(G.tetto_vel(3.0), 20.0)   # D055.1: 20 gradi/s anche sotto 8 km/h
        for v in (0.0, 0.5, 1.5, 2.2, 3.0, None):
            self.assertLessEqual(G.tetto_vel(v), 20.0)
        self.assertLessEqual(G.gradi_cinematica(0.5, 1.0, 3.0), 20.0)
        self.assertLessEqual(G.gradi_cinematica(0.5, 1.0, 1.0), 45.0)


class Freni(unittest.TestCase):
    def test_giuste_mai_toccate(self):
        casi = [dict(azione="frena_dolce", regola="P3", motivo="bici 1.1 m davanti troppo vicino", decel=1.6),
                dict(azione="emergenza", regola="E1", motivo="collisione con persona 0.6 m", decel=2.5),
                dict(azione="frena_dolce", regola="O2", motivo="paletto 2.0 m dentro la sagoma: frena", decel=1.6),
                dict(azione="stop_linea", regola="L1", motivo="STOP a 1.9 m: decel 1.60", decel=1.6),
                dict(azione="frena_dolce", regola="O1", motivo="veicolo 2.8 m fermo al centro: decel 1.60", decel=1.6),
                dict(azione="frena_dolce", regola="B3", motivo="muri 1.3 m RESTA nel corridoio curvo e si avvicina", decel=1.6)]
        passa = dict(azione="allerta", regola="AC", motivo="muri 1.0 m accanto alla curva (k -0.19): il corridoio passa")
        for c in casi:
            m = G.memoria_nuova()
            G.correggi(passa, st(9.8, v=2.0), m, passa)
            d = G.correggi(dict(c, tenuta=True, motivo=c["motivo"] + " (tenuta 0.5 s, causa sparita)"), st(10.0, v=2.0), m, passa)
            self.assertEqual(d["azione"], c["azione"], (c, d["motivo"]))
            if c["regola"] != "O1":                                  # veicolo FERMO: frena ancora, ma lo giudica D065 (non protetto)
                self.assertTrue(G.giusta(c, 2.0), c)

    def test_tenuta_fissa_mollata_se_il_corridoio_passa(self):
        m = G.memoria_nuova()
        raw = dict(azione="allerta", regola="AC", motivo="muri 1.0 m accanto alla curva (k -0.19): il corridoio passa")
        dec = dict(azione="frena_dolce", regola="V1", decel=1.6, tenuta=True,
                   motivo="varco 0.53 m < 1,10 a 2.2 m (tenuta 1.4 s, causa sparita) | prima: " + raw["motivo"])
        d = G.correggi(dec, st(10.0, v=1.5), m, raw)
        self.assertNotIn(d["azione"], G.FRENI, d)

    def test_fissa_nuova_dopo_passa_aspetta_un_fotogramma(self):
        m = G.memoria_nuova()
        passa = dict(azione="allerta", regola="AC", motivo="muri 2.6 m accanto alla curva: il corridoio passa")
        G.correggi(passa, st(10.0, v=1.5), m, passa)
        fr = dict(azione="frena_dolce", regola="B3", decel=1.6, motivo="muri 2.8 m davanti in curva, niente passaggio: frena fino a fermi")
        d1 = G.correggi(dict(fr), st(10.2, v=1.5), m)
        d2 = G.correggi(dict(fr), st(10.4, v=1.5), m)
        self.assertEqual(d1["azione"], "allerta"); self.assertTrue(d1.get("precarica"))
        self.assertEqual(d2["azione"], "frena_dolce")
        m = G.memoria_nuova()                                        # vicino (<= 1,2 m): subito
        G.correggi(passa, st(10.0, v=1.5), m, passa)
        d = G.correggi(dict(fr, motivo="muri 1.1 m davanti in curva, niente passaggio"), st(10.2, v=1.5), m)
        self.assertEqual(d["azione"], "frena_dolce")

    # ---- D072 (Daniele 22/12: «agli stop dobbiamo fermarci appena prima della linea!») ---------------------------------------------
    def _l1(self, d, az="stop_linea", a=1.0):
        return dict(azione=az, regola="L1", decel=a, motivo=f"STOP a {d:.1f} m: decel {a:.2f}" if az == "stop_linea" else
                    f"STOP a {d:.1f} m: rallenta (decel necessaria 0.25 < 0.68)")

    def test_d072_punto_fissato_e_portato_avanti_con_la_ruota(self):
        """la linea vista a 6 m e poi mai piu' (sotto la bici): il punto resta, la distanza cala con l'encoder ruota, si frena fino a fermi."""
        m = G.memoria_nuova()
        d = G.correggi(self._l1(6.0, a=0.9), st(10.0, v=2.5, s_ruota=100.0), m)
        self.assertEqual(d["regola"], "L1"); self.assertAlmostEqual(d["d072"]["d"], 6.0, places=2)
        d = G.correggi(niente(), st(10.4, v=2.3, s_ruota=101.0), m)           # niente L1: la linea non si vede piu'
        self.assertIn(d["azione"], ("stop_linea", "rallenta")); self.assertAlmostEqual(d["d072"]["d"], 5.0, places=2)
        d = G.correggi(niente(), st(12.0, v=0.6, s_ruota=105.2), m)
        self.assertIn(d["azione"], ("stop_linea", "rallenta")); self.assertAlmostEqual(d["d072"]["r"], 0.50, places=2)

    def test_d072_la_distanza_conta_dalla_ruota_non_dalla_camera(self):
        """d della L1 = dalla punta del muso (Z camera - 0,30 m) = davanti della gomma anteriore (Daniele 22/12: «da cam a fine ruota ant
        fa fede»): obiettivo ruota a 0,30 m."""
        self.assertAlmostEqual(G.G["PF_RUOTA_DIETRO_MUSO"], 0.0)
        self.assertAlmostEqual(G.G["PF_RUOTA_OBIETTIVO"] - G.G["PF_RUOTA_DIETRO_MUSO"], 0.30)
        d = G.correggi(self._l1(4.0), st(10.0, v=2.0, s_ruota=0.0), G.memoria_nuova())
        self.assertAlmostEqual(d["d072"]["r"], 3.70, places=2)

    def test_d072_il_rallenta_finisce_sempre_in_fermata(self):
        """10:03 229-231 s e 715-717 s: la L1 a decel necessaria < 0,1 taceva, il freno si apriva a 2 m dalla linea, Daniele ripedalava e
        si finiva oltre. Ora impegnati non si torna MAI a 'niente' finche' la ruota non e' ferma: o si frena o si tiene la pinza pronta."""
        m = G.memoria_nuova()
        G.correggi(self._l1(7.8, a=0.7), st(10.0, v=2.9, s_ruota=0.0), m)
        x, v = 0.0, 2.9
        for i in range(1, 40):
            v = max(0.0, v - 0.25); x += v * 0.2
            d = G.correggi(niente(), st(10.0 + 0.2 * i, v=v, s_ruota=x), m)
            if v < G.G["PF_FERMI_V"]:
                break
            self.assertIn(d["azione"], ("stop_linea", "rallenta", "allerta"), (i, d))
            self.assertTrue(d.get("precarica"), (i, d))                  # la pinza resta pronta: niente latenza da freno aperto
            if d["azione"] == "rallenta":
                self.assertLess(d["v_obiettivo_min"], v)                  # il rallenta frena davvero (v_obiettivo sotto la velocita')
            self.assertLessEqual(d["decel"], RA.P["A_PICCO"] + 1e-9)    # mai oltre il picco di Daniele

    def test_d072_niente_angoli_del_freno(self):
        """il freno lo comandano solo velocita' obiettivo e decelerazione (D: logica del freno), mai gradi."""
        m = G.memoria_nuova()
        for i, (dd, vv) in enumerate(((8.0, 2.5), (5.0, 2.0), (2.0, 1.0), (0.5, 0.4))):
            d = G.correggi(self._l1(dd), st(10.0 + i, v=vv, s_ruota=8.0 - dd), m)
            self.assertFalse([k for k in d if "grad" in k and "sterzo" not in k], d)
            self.assertLessEqual(d.get("decel") or 0.0, RA.P["A_PICCO"] + 1e-9)

    def test_d072_fermi_alla_linea_poi_si_riparte_senza_rifrenare(self):
        """10:03 581,7 s: fermi a 0,4 m dalla linea, alla ripartenza la L1 rivede la stessa linea a 0,3 m e chiedeva 1,6 m/s2."""
        m = G.memoria_nuova()
        G.correggi(self._l1(2.0), st(10.0, v=1.5, s_ruota=0.0), m)
        G.correggi(niente(), st(12.0, v=0.0, s_ruota=1.6), m)               # ferma: muso a 0,4 m
        d = G.correggi(self._l1(0.3, a=1.6), st(13.0, v=0.3, s_ruota=1.7), m)
        self.assertEqual(d["azione"], "allerta"); self.assertTrue(d.get("d072_fatto"))
        self.assertFalse(G.giusta(d, 0.3))

    def test_d072_fermi_prima_per_un_auto_poi_alla_linea(self):
        """fermi 4 m prima (auto davanti, 3000015): alla ripartenza quella linea e' ancora lo stop da rispettare."""
        m = G.memoria_nuova()
        G.correggi(self._l1(6.0), st(10.0, v=2.0, s_ruota=0.0), m)
        G.correggi(niente(), st(12.0, v=0.0, s_ruota=2.0), m)
        d = G.correggi(niente(), st(16.0, v=1.2, s_ruota=3.5), m)
        self.assertIn(d["azione"], ("stop_linea", "rallenta")); self.assertAlmostEqual(d["d072"]["d"], 2.5, places=2)

    def test_d072_semaforo_e_strisce_restano(self):
        """D069: col semaforo presente (stato non noto) la L1 al massimo rallenta, anche col punto di fermata; D061: strisce mai L1."""
        m = G.memoria_nuova()
        sem = [dict(classe="semaforo", d=9.0, xr0=1.0, xr1=1.3, tenuto=True)]
        d = G.correggi(self._l1(4.0, a=1.2), st(10.0, v=2.5, s_ruota=0.0, oggetti_tutti=sem), m)
        self.assertEqual(d["azione"], "rallenta"); self.assertTrue(d.get("d069"))
        d = G.correggi(dict(azione="emergenza", regola="E1", decel=2.5, motivo="strisce 2.5 m: ostacolo"), st(20.0, s_ruota=50.0), m)
        self.assertEqual(d["azione"], "allerta")

    def test_d072_odometro_senza_conteggi(self):
        """sul Pi (senza conteggi nello stato) la strada e' l'integrale della v della ruota + v x 0,25 s (media di 0,5 s)."""
        m = G.memoria_nuova()
        G.correggi(self._l1(5.0), st(10.0, v=2.0), m)
        d = G.correggi(niente(), st(10.5, v=2.0), m)
        self.assertAlmostEqual(d["d072"]["d"], 4.0, places=2)       # 5,0 + 0,5 (lag al primo) - (1,0 + 0,5) = 4,0

    def test_d061_strisce_senza_nessuno(self):
        d = G.correggi(dict(azione="frena_dolce", regola="X1", decel=1.6, motivo="persona 2.2 m sulle strisce (1.2 m): vicina"),
                       st(10.0, v=1.0), G.memoria_nuova())
        self.assertEqual(d["azione"], "frena_dolce")                # X1 con la persona vista prima (tenuta): resta
        d = G.correggi(dict(azione="emergenza", regola="E1", decel=2.5, motivo="strisce 2.5 m: ostacolo"), st(10.0), G.memoria_nuova())
        self.assertEqual(d["azione"], "allerta")                    # vernice mai ostacolo

    def test_x1_persona_di_lato_che_non_entra(self):
        m = G.memoria_nuova()
        p = lambda d, x0: dict(classe="persona", d=d, xr0=x0, xr1=x0 + 0.4, tenuto=True)
        fr = lambda d: dict(azione="frena_dolce", regola="X1", decel=1.6, motivo=f"persona {d} m sulle strisce (2.8 m): precedenza")
        G.correggi(fr(5.7), st(10.0, v=2.7, ten=[p(5.7, 1.11)]), m)
        d = G.correggi(fr(4.8), st(10.5, v=2.7, ten=[p(4.8, 1.15)]), m)
        self.assertEqual(d["azione"], "allerta", d["motivo"])
        m = G.memoria_nuova()                                        # che entra (bordo da 1,3 a 0,9 m in 0,5 s): resta la frenata
        G.correggi(fr(5.7), st(10.0, v=2.7, ten=[p(5.7, 1.3)]), m)
        d = G.correggi(fr(4.8), st(10.5, v=2.7, ten=[p(4.8, 0.95)]), m)
        self.assertEqual(d["azione"], "frena_dolce")
        d = G.correggi(fr(2.2), st(11.0, v=2.0, ten=[p(2.2, 0.5)]), G.memoria_nuova())   # nel corridoio: resta
        self.assertEqual(d["azione"], "frena_dolce")

    def test_d064_1_albero_frena_anche_dai_pezzi_f10(self):
        """10:03 384,9-385,4 s: palo a 3,5 -> 3,1 -> 2,8 m che entra nella sagoma 0,08 -> 0,21 -> 0,15 m, i primi due scartati da F10
        (una misura): confermato dalla zona, la bici non ne esce -> FRENA (Daniele: «deve frenare se sterzo contro un albero»)."""
        m = G.memoria_nuova()
        p = lambda d, x0: dict(classe="palo", d=d, xr0=x0, xr1=x0 + 0.16, tenuto=False, perche="F10")
        r = None
        for t, v, d, x0 in ((10.0, 3.0, 3.54, 0.47), (10.2, 2.5, 3.06, 0.34), (10.47, 1.8, 2.76, 0.40)):
            ten = [dict(p(d, x0), tenuto=True)] if t > 10.4 else []
            r = G.correggi(niente(), st(t, v=v, ten=ten, f10=[] if ten else [p(d, x0)]), m)
        self.assertEqual(r["azione"], "frena_dolce", r["motivo"]); self.assertEqual(r["regola"], "B3V")

    def test_d064_2_sterzare_si_frenare_no_se_il_corridoio_passa(self):
        """10:19:05 / 10:20 (Daniele: frenate inutili): oggetto sul bordo che entra poco, la bici ne esce, dall'altra parte c'e' posto:
        sterza, non frena."""
        m = G.memoria_nuova()
        r = None
        for t, d, x0 in ((10.0, 2.4, 0.35), (10.25, 2.0, 0.40), (10.5, 1.6, 0.48)):
            r = G.correggi(niente(), st(t, v=1.2, ten=[dict(classe="veicolo", d=d, xr0=x0, xr1=1.6, tenuto=True)]), m)
        self.assertNotIn(r["azione"], G.FRENI, r["motivo"])

    def test_d064_4_muro_dritto_davanti_frena_curva_no(self):
        """16:55 85,9-86,9 s: muro che copre il centro 5,5 -> 4,6 -> 3,1 -> 2,1 m, la bici non gira (mancato: «ne' sterzato ne' frenato»)
        -> frena. Stesso muro con la bici che gira gia' verso il lato libero = curva: niente."""
        for k, att in ((0.02, "frena_dolce"), (-0.08, None)):
            m = G.memoria_nuova()
            r = None
            for t, d in ((10.0, 5.5), (10.2, 4.55), (10.73, 3.11), (11.0, 2.11)):
                r = G.correggi(niente(), st(t, v=1.9, k=k, ten=[muro(d, -0.5, 0.6)]), m)
            if att:
                self.assertEqual(r["azione"], att, r["motivo"])
            else:
                self.assertNotIn(r["azione"], G.FRENI, r["motivo"])

    def test_d064_4_sg_segue_chi_si_allontana_e_si_ferma_per_chi_resta(self):
        """10:05: la persona va come noi (distanza 8,1 -> 7,5 m in 1,5 s a 1,7 m/s) -> rallenta e la segue, niente freno.
        16:57 la signora: la distanza cala piu' veloce di noi (non si allontana) -> fino a fermi come prima."""
        m = G.memoria_nuova()
        r = None
        for i, d in enumerate((8.1, 8.0, 7.9, 7.8, 7.7, 7.6, 7.5)):
            r = G.correggi(dict(azione="frena_dolce", regola="SG", decel=0.8,
                                motivo=f"persona {d} m davanti a {d} m, chiudo a 1.7 m/s: tengo 4.2 m (decel 0.8)"), st(10.0 + 0.25 * i, v=1.7), m)
        self.assertEqual(r["azione"], "rallenta", r["motivo"]); self.assertGreater(r["v_obiettivo_min"], 0.5)
        m = G.memoria_nuova()
        for i, d in enumerate((5.3, 4.7, 4.1, 3.7, 3.1)):
            r = G.correggi(dict(azione="frena_dolce", regola="SG", decel=1.6,
                                motivo=f"persona {d} m davanti a {d} m, chiudo a 1.7 m/s: tengo 4.2 m (decel 1.6)"), st(10.0 + 0.27 * i, v=1.6), m)
        self.assertEqual(r["azione"], "frena_dolce"); self.assertIsNone(r.get("v_obiettivo_min"))

    def test_d064_6_niente_tetto_fisso_30(self):
        """sotto 8 km/h la correzione dai muri la decide la situazione fino ai 45 di D055 (niente tetto fisso a 30)."""
        self.assertGreater(G.gradi_cinematica(0.5, 1.5, 1.2), 30.0)
        self.assertLessEqual(G.gradi_cinematica(0.5, 1.5, 1.2), 45.0)
        self.assertNotIn("GRADI_MAX_MARGINE_LENTO", G.G)

    def test_d065_veicolo_che_si_avvicina_non_e_mai_fermo(self):
        """10:03 1041,9 s furgone che entra letto "fermo"; 984-995 s auto in retromarcia: un veicolo la cui distanza cala piu' in fretta
        di noi (o che va verso il corridoio) non e' una causa fissa: niente "manovra", la frenata resta."""
        m = G.memoria_nuova()
        r = None
        for i, d in enumerate((3.2, 3.0, 2.7, 2.4)):
            ven = dict(classe="veicolo", d=d, xr0=-0.4, xr1=0.9, tenuto=True)
            r = G.correggi(dict(azione="frena_dolce", regola="O1", decel=1.6, motivo=f"veicolo {d} m fermo al centro: decel 1.60"),
                           st(10.0 + 0.25 * i, v=0.5, ten=[ven]), m)
        self.assertEqual(r["azione"], "frena_dolce", r["motivo"])
        m = G.memoria_nuova()                                         # D067: anche fermo, bici in manovra: la frenata resta
        for i, d in enumerate((3.2, 3.15, 3.1, 3.05)):
            ven = dict(classe="veicolo", d=d, xr0=-0.4, xr1=0.9, tenuto=True)
            r = G.correggi(dict(azione="frena_dolce", regola="O1", decel=1.6, motivo=f"veicolo {d} m fermo al centro: decel 1.60"),
                           st(10.0 + 0.25 * i, v=0.5, ten=[ven]), m)
        self.assertEqual(r["azione"], "frena_dolce", r["motivo"])

    def test_d065_varco_piu_stretto_della_bici_frena(self):
        """10:03 1340,5 s vicolo a 5 cm: si frena; 103,4 s varco 1,04 m visto in 3 fotogrammi: si frena."""
        d = G.correggi(dict(azione="frena_dolce", regola="V1", decel=1.6, motivo="varco 0.05 m < 1,10 a 2.3 m"), st(10.0, v=2.0), G.memoria_nuova())
        self.assertEqual(d["azione"], "frena_dolce", d["motivo"])
        m = G.memoria_nuova()
        for i, (w, dd) in enumerate(((1.04, 6.3), (1.09, 5.7), (0.58, 5.2))):
            d = G.correggi(dict(azione="frena_dolce", regola="V1", decel=1.6, motivo=f"varco {w} m < 1,10 a {dd} m"), st(10.0 + 0.25 * i, v=2.5), m)
        self.assertEqual(d["azione"], "frena_dolce", d["motivo"])

    def test_d067_manovra_frenata_dolce_mai_tolta(self):
        """D067: «bici quasi ferma: li' andava frenato» -> sotto 5 km/h una frenata per un muro/veicolo fermo RESTA (prima la toglieva
        D065 b); un'emergenza senza contatto diventa frenata DOLCE piena (lezione del maestro), con contatto resta emergenza."""
        d = G.correggi(dict(azione="frena_dolce", regola="O1", decel=1.6, motivo="muri 2.6 m al centro: decel 1.60"), st(10.0, v=0.8), G.memoria_nuova())
        self.assertEqual(d["azione"], "frena_dolce", d["motivo"])
        d = G.correggi(dict(azione="emergenza", regola="E1", decel=2.5, motivo="collisione con muri 2.0 m"), st(10.0, v=1.0), G.memoria_nuova())
        self.assertEqual(d["azione"], "frena_dolce"); self.assertEqual(d["decel"], RA.P["A_PICCO"])
        d = G.correggi(dict(azione="emergenza", regola="E1", decel=2.5, motivo="collisione con muri 0.8 m"), st(10.0, v=1.0), G.memoria_nuova())
        self.assertEqual(d["azione"], "emergenza")

    def test_d067_persone_che_entrano_frena(self):
        """3000034 «persone che entrano nel corridoio: devi frenare» + maestro sulle 13 P5 nuove: frena SOLO se la Persona entra davvero
        (bordo verso il centro >= 0,5 m/s in due intervalli di fila, gia' dentro la sagoma); ferma di lato fuori dalla sagoma = niente;
        sul bordo senza entrare = rallenta (v1.2.11)."""
        p5 = lambda d: dict(azione="rallenta", regola="P5", decel=0.5, motivo=f"persona {d} m a lato a 0.01 m dal corridoio")
        pers = lambda d, x0: dict(classe="persona", d=d, xr0=x0, xr1=x0 + 0.4, tenuto=True)
        m = G.memoria_nuova(); r = None
        for t, d, x0 in ((10.0, 8.7, 1.29), (10.27, 8.6, 1.03), (10.53, 8.5, 0.49)):        # 10:03 1071,3 s
            r = G.correggi(p5(d), st(t, v=3.4, ten=[pers(d, x0)]), m)
        self.assertEqual(r["azione"], "frena_dolce", r["motivo"])
        m = G.memoria_nuova()                                         # ferma di lato, fuori dalla sagoma: niente
        for t, d in ((10.0, 3.0), (10.27, 2.4), (10.53, 1.8)):
            r = G.correggi(p5(d), st(t, v=2.2, ten=[pers(d, 0.70)]), m)
        self.assertEqual(r["azione"], "allerta", r["motivo"])
        m = G.memoria_nuova()                                         # sul bordo, non entra: rallenta come prima
        for t, d in ((10.0, 6.8), (10.27, 6.5), (10.53, 6.2)):
            r = G.correggi(p5(d), st(t, v=2.7, ten=[pers(d, 0.45)]), m)
        self.assertEqual(r["azione"], "rallenta", r["motivo"])

    def test_d067_muro_letto_persona_da_f5(self):
        """16:55 190,9-191,3 s: un muro a 1,0 -> 0,6 m dentro la sagoma, letto "persona" e scartato da F5: confermato dalla zona -> frena."""
        m = G.memoria_nuova()
        r = None
        for t, d in ((10.0, 0.96), (10.19, 0.73), (10.39, 0.58)):
            r = G.correggi(niente(), st(t, v=1.47, f5=[dict(classe="persona", d=d, xr0=-0.04, xr1=0.1, tenuto=False, perche="F5")]), m)
        self.assertEqual(r["azione"], "frena_dolce", r["motivo"])

    def test_d067_ping_pong_mai_oltre_il_centro(self):
        """3000039 «correggere quanto basta e non rimbalzarmi contro il muro, tenere dritto»: con due muri la correzione non porta
        mai la bici oltre il centro (spostamento <= meta' della differenza dei margini) e solo quanto serve a tornare all'obiettivo."""
        for msx, mdx in ((0.10, 0.60), (0.05, 1.20), (0.20, 0.45)):
            m = G.memoria_nuova()
            d = G.correggi(s8("sx", msx), st(10.0, ten=[muro(2.5, -0.55 - msx - 0.3, -0.55 - msx), muro(2.5, 0.55 + mdx, 0.55 + mdx + 0.3)]), m)
            if d.get("sterzo_lato"):
                self.assertEqual(d["sterzo_lato"], "dx")
                self.assertLessEqual(d["sterzo_m"], 0.5 * (mdx - msx) + 1e-6, (msx, mdx, d))
                self.assertLessEqual(d["sterzo_m"], RA.obiettivo_margine(RA.margine_min(3.0)) - msx + 1e-6)

    def test_curva_vera_prima_dell_ostacolo(self):
        """maestro 21/12 sera (percorso vero dopo le fermate): "in curva il muro esce" vale solo se la bici gira DAVVERO, in moto (>= 1 m/s,
        curvatura misurata in piu' fotogrammi) e non subito dopo una fermata. Gira davvero a 7 km/h: rallenta; appena ripartita da ferma
        con la stessa curvatura (manubrio girato, bici che non gira ancora): la frenata resta."""
        fr = lambda d: dict(azione="frena_dolce", regola="B3", decel=1.6, motivo=f"muri {d} m RESTA nel corridoio curvo e si avvicina (k -0.25)")
        m = G.memoria_nuova(); r = None
        for i, d in enumerate((3.6, 3.4, 3.2, 3.0)):
            r = G.correggi(fr(d), st(10.0 + 0.2 * i, v=1.9, k=-0.25), m)
        self.assertEqual(r["azione"], "rallenta", r["motivo"])
        m = G.memoria_nuova()
        for i in range(4):                                            # ferma
            G.correggi(niente(), st(10.0 + 0.2 * i, v=0.0, k=-0.25), m)
        for i, d in enumerate((3.6, 3.4, 3.2)):                       # riparte: entro 2 s la curvatura non conta
            r = G.correggi(fr(d), st(11.0 + 0.2 * i, v=1.9, k=-0.25), m)
        self.assertEqual(r["azione"], "frena_dolce", r["motivo"])

    def test_d069_semaforo_comanda_la_linea(self):
        """D069: con un semaforo presente la linea (L1) non fa frenare forte se lo stato della lampada non e' noto (anche senza testa:
        al massimo rallenta); con la testa firmata VERDE = nessuna frenata per la linea, ROSSO = la linea si rispetta."""
        sem = dict(classe="semaforo", d=9.0, xr0=1.5, xr1=1.7, tenuto=False, perche="F10")
        l1 = dict(azione="stop_linea", regola="L1", decel=1.6, motivo="STOP a 3.0 m: decel 1.60")
        d = G.correggi(dict(l1), st(10.0, v=2.5, oggetti_tutti=[sem]), G.memoria_nuova())
        self.assertEqual(d["azione"], "rallenta", d["motivo"])
        d = G.correggi(dict(l1), st(10.0, v=2.5), G.memoria_nuova())         # senza semaforo: lo stop resta
        self.assertEqual(d["azione"], "stop_linea")
        G.G["SEMAFORO_COMANDA"] = True
        try:
            d = G.correggi(dict(l1), st(10.0, v=2.5, oggetti_tutti=[sem], semaforo=dict(stato="verde", d_linea=3.0, conferme=2)), G.memoria_nuova())
            self.assertNotIn(d["azione"], G.FRENI_E_RALL, d["motivo"])
            d = G.correggi(dict(l1), st(10.0, v=2.5, oggetti_tutti=[sem], semaforo=dict(stato="rosso", d_linea=3.0, conferme=2)), G.memoria_nuova())
            self.assertEqual(d["azione"], "stop_linea")
        finally:
            G.G["SEMAFORO_COMANDA"] = False

    def test_d069_dopo_il_verde_niente_frenata_per_chi_va_via(self):
        """D069 («per poco un signore non mi tampona»): fermi al semaforo, si riparte dietro un veicolo che va via (la sua distanza non
        cala): niente frenata. Un veicolo che si avvicina (retromarcia, distanza che cala) frena sempre; e (D070) un veicolo FERMO al
        centro (O1) non "va via" mai."""
        sem = dict(classe="semaforo", d=9.0, xr0=1.5, xr1=1.7, tenuto=False, perche="F10")
        o1 = lambda d: dict(azione="frena_dolce", regola="SG", decel=1.6, motivo=f"veicolo {d} m davanti a {d} m, chiudo a 0.9 m/s: tengo 3.8 m")
        for dd, att in (((3.0, 3.2, 3.5, 3.8), "rallenta"), ((3.8, 3.3, 2.8, 2.3), "frena_dolce")):
            m = G.memoria_nuova()
            G.correggi(niente(), st(9.0, v=0.0, oggetti_tutti=[sem]), m)
            r = None
            for i, d in enumerate(dd):
                ven = dict(classe="veicolo", d=d, xr0=-0.6, xr1=0.8, tenuto=True)
                r = G.correggi(o1(d), st(10.0 + 0.3 * i, v=0.8, ten=[ven], oggetti_tutti=[sem, ven]), m)
            self.assertEqual(r["azione"], att, (dd, r["motivo"]))

    def test_d063_semaforo_in_ombra(self):
        for stato, att in (("rosso", "stop_linea"), ("giallo", "stop_linea"), ("verde", "allerta")):
            d = G.correggi(niente(), st(10.0, v=2.0, semaforo=dict(stato=stato, d_linea=3.0, conferme=2)), G.memoria_nuova())
            self.assertEqual(d["azione"], "niente")                 # in ombra: l'azione non cambia
            self.assertEqual(d["semaforo_ombra"]["azione"], att, (stato, d["semaforo_ombra"]))
        d = G.correggi(niente(), st(10.0, v=4.0, semaforo=dict(stato="giallo", d_linea=1.5, conferme=2)), G.memoria_nuova())
        self.assertEqual(d["semaforo_ombra"]["azione"], "allerta")  # giallo troppo vicino per fermarsi dolce: si passa
        G.G["SEMAFORO_COMANDA"] = True
        try:
            d = G.correggi(niente(), st(10.0, v=2.0, semaforo=dict(stato="rosso", d_linea=3.0, conferme=2)), G.memoria_nuova())
            self.assertEqual(d["azione"], "stop_linea")
        finally:
            G.G["SEMAFORO_COMANDA"] = False

    def test_v1211_invariata(self):
        """ASMILE_REGOLE=v1211 rifa' la v1.2.11 (lo strato non gira)."""
        r = subprocess.run([sys.executable, "-c", "import regole_asmile as RA; print(RA.V1212)"], cwd=TV,
                           env=dict(os.environ, ASMILE_REGOLE="v1211"), capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "False", r.stderr[-300:])
        self.assertTrue(RA.V1212)


# ------------------------------------------------------------------------------------------------ B) sui 4 giri veri
LOG = os.path.abspath(os.path.join(TV, "..", "..", "asmile-loggers", "asmile-001", "_asmile_bordo"))
CI_SONO = os.path.exists(os.path.join(LOG, "asmile_20261221_165551.jsonl"))


@unittest.skipUnless(CI_SONO, "registri del 21/12 non presenti (stanno solo sul Mac di Daniele)")
class D075(unittest.TestCase):
    """D075 (Daniele 22/12 sera, pagina del giro 16:00) — muretto 184-189 s, auto parcheggiate 142-144 s."""

    def _muretto(self, attivo):
        G.G["D075"] = attivo
        self.addCleanup(G.G.__setitem__, "D075", True)
        m = G.memoria_nuova()
        t = 30.0
        for i in range(6):                                        # muro dx che si avvicina: correzione sx (protegge dx)
            mb = 0.45 - 0.05 * i
            G.correggi(s8("dx", mb), st(t, v=3.2, ten=[muro(2.5, 0.55 + mb, 0.55 + mb + 0.3)]), m); t += 0.2
        t += 0.6                                                  # il muro dx non si vede piu' (resta ricordato 2 s)
        b3 = dict(azione="allerta", regola="B3", motivo="muri 2.3 m davanti in curva: sterza piano dx (passaggio)", decel=0.0,
                  sterzo_lato="dx", sterzo_m=0.5)
        out = None
        for mb in (0.12, -0.35):                                  # il muretto sx arriva addosso
            out = G.correggi(dict(b3), st(t, v=3.2, ten=[muro(1.8, -0.55 - mb - 0.4, -0.55 - mb)]), m, dict(b3)); t += 0.25
        return out

    def test_muretto_ritorno_non_tolto(self):
        """188,2 s: la B3 dx via dal muretto sx MISURATO fuori dal corridoio resta, anche col muro dx ricordato a 0,13 m."""
        self.assertEqual(self._muretto(True).get("sterzo_lato"), "dx")

    def test_muretto_ritorno_tolto_senza_d075(self):
        """controllo del test: con la D074.1 (D075 spento) la correzione di ritorno veniva tolta (giro vero)."""
        self.assertIsNone(self._muretto(False).get("sterzo_lato"))

    def test_b3_curva_di_asmile_frena(self):
        """D075.3 «doveva frenare per non farmelo prendere»: la bici gira a sx per la correzione di Asmile (muro dx) e B3 vede il muretto a
        2,3 m «ma si sta curvando» a 11,5 km/h = frena; la stessa scena con la curva della strada (nessuna correzione di Asmile) = no (14/12)."""
        b3 = dict(azione="sterzo_correzione", regola="B3", motivo="muri 2.3 m davanti in curva: sterza piano dx (passaggio)", decel=0.0,
                  sterzo_lato="dx", sterzo_m=0.5)
        m = G.memoria_nuova()
        t = 30.0
        for i in range(4):                                        # correzione sx di Asmile per il muro dx che si avvicina
            mb = 0.40 - 0.07 * i
            G.correggi(s8("dx", mb), st(t, v=3.2, ten=[muro(2.5, 0.55 + mb, 0.55 + mb + 0.3)]), m); t += 0.2
        self.assertIsNotNone(m.get("ep") or m.get("ep_fine"))
        d = G.correggi(dict(b3), st(t, v=3.2, k=-0.15, ten=[]), m, dict(b3))
        self.assertEqual(d["azione"], "frena_dolce", d); self.assertIn("D075.3", d["motivo"])
        d = G.correggi(dict(b3), st(30.0, v=3.2, k=-0.15, ten=[]), G.memoria_nuova(), dict(b3))
        self.assertNotIn(d["azione"], G.FRENI, d)

    def test_veicolo_fermo_lontano_rallenta(self):
        """D075.4 «inutile. erano distanti e poi il corridoio sterzava»: veicolo fermo a 12,7 m a 11 km/h = prima rallenta; a 4 m resta."""
        o1 = dict(azione="frena_dolce", regola="O1", motivo="veicolo 12.7 m fermo al centro: decel 0.78", decel=0.78, sterzo_lato=None, sterzo_m=0.0)
        d = G.correggi(dict(o1), st(50.0, v=3.06, ten=[]), G.memoria_nuova(), dict(o1))
        self.assertEqual(d["azione"], "rallenta", d)
        vicino = dict(o1, motivo="veicolo 4.0 m fermo al centro: decel 1.2")
        d = G.correggi(dict(vicino), st(50.0, v=3.06, ten=[]), G.memoria_nuova(), dict(vicino))
        self.assertEqual(d["azione"], "frena_dolce", d)


class ControV1211(unittest.TestCase):
    """D075 (22/12 sera, «confronta con le diff della v11»): la guida nuova non deve tenere le correzioni piu' a lungo ne' cambiare lato piu'
    spesso della v1.2.11 sullo STESSO giro vero (22/12 16:00). La v1.2.12 del giro lo faceva (tenute >= 1,5 s 11 contro 6, cambi di lato 16
    contro 12) e un errore gia' corretto il 16/12 (v1.2.8b) e' tornato senza che nessuna prova se ne accorgesse."""

    def test_non_peggio_della_v1211_sul_giro_1222(self):
        import confronto_v11_v12_1222 as C
        if not os.path.exists(C.BORDO):
            self.skipTest("registri del 22/12 non scaricati")
        env = dict(os.environ, ASMILE_REGOLE="v123")
        R = {}
        for modo in ("v11", "v12", "v12c"):
            p = subprocess.run([sys.executable, C.__file__, "--modo", modo], env=env, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr[-500:])
            import json
            fr = json.loads(p.stdout)
            ep = C.corse(fr, lambda f: f["lato"])
            R[modo] = (sum(1 for e in ep if e["b"] - e["a"] >= 1.5), C.pingpong(ep))
        self.assertGreater(R["v12"][0], R["v11"][0], R)            # il test vede l'errore della v1.2.12 del giro
        self.assertLessEqual(R["v12c"][0], R["v11"][0], R)
        self.assertLessEqual(R["v12c"][1], R["v11"][1], R)


class GiroChiuso(unittest.TestCase):
    """prova a GIRO CHIUSO (giro_chiuso_sterzo.py, memoria feedback_sterzo_giro_chiuso): le correzioni spostano la bici e i muri. Sui vicoli,
    sulla strada col muro e sul muretto del 22/12 16:00 e sulla discesa del 16:55: mai piu' fotogrammi col muro oltre il bordo bici ne' piu'
    ping-pong della v1.2.11; nessuna correzione che sposta oltre 1,5 volte quanto chiede; muso mai oltre 12 gradi. La v1.2.12 del giro
    (D074/D075 spenti) deve FALLIRE: 2o vicolo muso 26 gradi e 1,4 m di spostamento."""

    def test_giro_chiuso(self):
        import confronto_v11_v12_1222 as C
        if not os.path.exists(C.BORDO):
            self.skipTest("registri del 22/12 non scaricati")
        import giro_chiuso_sterzo as Z
        res = Z.tutto(("v11", "v12", "v12c"))
        tot = lambda m, k: sum(v[k] for kk, v in res.items() if kk[0] == m)
        self.assertGreater(tot("v12", "urti_sim"), tot("v11", "urti_sim"), res)       # il test vede l'errore della v1.2.12 del giro
        self.assertGreater(res[("v12", "1222", 80, 112)]["psi_max"], 20.0)
        self.assertLessEqual(tot("v12c", "urti_sim"), tot("v11", "urti_sim"), res)
        self.assertLessEqual(tot("v12c", "ping_pong"), tot("v11", "ping_pong"), res)
        self.assertLessEqual(tot("v12c", "oltre_chiesto"), 1, res)
        self.assertLessEqual(max(v["psi_max"] for kk, v in res.items() if kk[0] == "v12c"), 12.0, res)


class GiriVeri(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import rigioca_guida_v1212 as R
        cls.R, cls.giri = R, {}
        for g in R.GIRI:
            G_ = R.carica(g)
            cls.giri[g] = (G_, R.rigioca(G_))

    def test_nessuna_frenata_giusta_persa(self):
        for g, (G_, fot) in self.giri.items():
            m = self.R.misura_frenate(G_, fot)
            self.assertEqual(m["giuste_perse"], [], f"giro {g}: frenate giuste perse")

    def test_niente_ping_pong_discesa_1655(self):
        G_, fot = self.giri["1655"]
        f = self.R.finestra_pp(fot, 37.0, 49.0)
        self.assertGreater(f["prima"]["serie"], 0, "la v1.2.11 aveva il ping-pong: il test deve vederlo")
        self.assertEqual(f["dopo"]["serie"], 0, f)
        self.assertLessEqual(f["dopo"]["cambi_lato"], 1, f)
        fsc = self.R.rigioca(G_, semichiuso=True)
        self.assertEqual(self.R.finestra_pp(fsc, 37.0, 49.0)["dopo"]["serie"], 0)

    def test_albero_1003_frena(self):
        G_, fot = self.giri["1003"]
        a = self.R.albero(fot)
        self.assertFalse(a["prima_frena"]); self.assertTrue(a["dopo_frena"], a)

    def test_d064_albero_prima_e_muro_1657(self):
        G_, fot = self.giri["1003"]
        a = self.R.albero(fot)
        self.assertLessEqual(a["dopo_primo"]["tv"], 385.6, a)                 # D064.1: frenare verso 385 s
        G_, fot = self.giri["1655"]
        fr = [f["tv"] for f in fot if 85.5 <= f["tv"] <= 88.2 and f["dopo"]["azione"] in G.FRENI]
        self.assertTrue(fr and fr[0] <= 87.0, fr)                              # D064.4: prima era O3 a 88,1 s

    def test_d065_negativi_del_maestro(self):
        """D065 + D066 + D067: nei negativi CONFERMATI dal maestro (stato_prova == "confermata", valida_decisioni_maestro.py) la guida non deve
        frenare: errori al massimo 25 % dei confermati; i probabili sono solo avvisi. I casi "frenare" (D064.4, le 4 del 10:03) mai persi,
        qualunque sia lo stato."""
        tot = err = 0
        for g, (G_, fot) in self.giri.items():
            d = self.R.misura_d065(G_, fot)
            tot += d["confermati"]; err += len(d["errori_dopo"])
            self.assertEqual(err >= 0 and all(e["stato"] == "confermata" for e in d["errori_dopo"]), True)
            self.assertEqual(d["positivi_persi"], [], g)
        if tot:
            self.assertLessEqual(err, 0.25 * tot, (err, tot))

    def test_d065_quattro_frenate_giuste_1003(self):
        """il maestro sulle 31 tolte al 10:03: 103,4 s (angolo a 90 gradi), 1038,8 s (auto sulle strisce), 1041,9 s (furgone in moto
        letto fermo), 1340,5 s (vicolo a 5 cm) sono frenate GIUSTE: la v1.2.12 deve frenare."""
        G_, fot = self.giri["1003"]
        for a, b in ((103.4, 104.1), (1038.8, 1039.0), (1041.9, 1043.2), (1340.5, 1341.3)):
            self.assertTrue(any(f["dopo"]["azione"] in G.FRENI for f in fot if a - 0.3 <= f["tv"] <= b + 0.3), (a, b))

    def test_d067_risposte_di_daniele(self):
        """D067: dove Daniele dice "andava frenato" / "il muretto di fronte!" / "un muro!" / "muri!!!" / persone che entrano / frenata per
        la persona, e le 6 "bici quasi ferma" ribaltate dal maestro (10:03 162/196/923 s, 17:01 16,5/64,9 s): la v1.2.12 FRENA.
        Dove dice "niente" (strisce 883 s, nessuno stop a 1109 s, curva a sx 105,5 s, cordolino 487 s): NON frena."""
        frena = {"1003": [(162.0, 163.0), (196.1, 196.1), (923.0, 923.5), (1012.6, 1015.1), (1073.3, 1075.8)],
                 "1134": [(9.6, 12.1), (203.5, 206.5)], "1655": [(189.5, 192.0)],
                 "1701": [(16.5, 17.8), (64.9, 65.5), (53.4, 55.9), (70.2, 72.7), (49.5, 52.5)]}
        no = {"1003": [(881.0, 886.0), (1107.0, 1111.0), (105.0, 106.0), (486.5, 488.0)]}
        for g, w in frena.items():
            G_, fot = self.giri[g]
            for a, b in w:
                self.assertTrue(any(f["dopo"]["azione"] in G.FRENI for f in fot if a - 1.0 <= f["tv"] <= b + 1.0), (g, a))
        for g, w in no.items():
            G_, fot = self.giri[g]
            for a, b in w:
                self.assertFalse(any(f["dopo"]["azione"] in G.FRENI for f in fot if a <= f["tv"] <= b), (g, a))

    def test_p5_maestro_1_giusta_12_inutili(self):
        """maestro sulle 13 frenate nuove della P5: 10:03 1071,3 s FRENA; le altre 12 (Persone ferme ai lati, di lato che vengono incontro
        o gia' passate, stessa direzione, fantasmi) NON frenano per la P5."""
        G_, fot = self.giri["1003"]
        self.assertTrue(any(f["dopo"]["azione"] in G.FRENI and f["dopo"]["regola"] == "P5" for f in fot if 1071.0 <= f["tv"] <= 1072.2))
        inutili = {"1003": [177.9, 203.1, 904.9, 930.5, 1069.1, 1088.8], "1134": [69.5, 77.3, 272.1], "1655": [102.3, 122.7, 158.1],
                   "1701": [86.9, 88.1]}
        for g, ts in inutili.items():
            G_, fot = self.giri[g]
            for t0 in ts:
                self.assertFalse(any(f["dopo"]["azione"] in G.FRENI and f["dopo"]["regola"] == "P5" for f in fot
                                     if t0 - 0.3 <= f["tv"] <= t0 + 0.8), (g, t0))

    def test_d067_troppo_vicino_corregge_prima_o_di_piu(self):
        """3000031/37/38 «troppo vicino»: la v1.2.12 sterza via dal muro almeno quanto e quando la v1.2.11 (o frena)."""
        for g, s_, via in (("1003", 37.9, "dx"), ("1134", 121.8, "dx"), ("1134", 490.7, "sx")):
            G_, fot = self.giri[g]
            w = [f for f in fot if s_ - 2.5 <= f["tv"] <= s_ + 0.3]
            g0 = max([f["prima"].get("sterzo_gradi") or 0 for f in w if f["prima"].get("sterzo_lato") == via] or [0])
            g1 = max([f["dopo"].get("sterzo_gradi") or 0 for f in w if f["dopo"].get("sterzo_lato") == via] or [0])
            self.assertTrue(g1 >= g0 - 0.5 or any(f["dopo"]["azione"] in G.FRENI for f in w), (g, s_, g0, g1))

    def test_1134_596_frena(self):
        """maestro (prova Daniele): 11:34 a 596 s era da FRENARE; la v1.2.12 frena (E1 da 595,9 s)."""
        G_, fot = self.giri["1134"]
        self.assertTrue(any(f["dopo"]["azione"] in G.FRENI for f in fot if 595.6 <= f["tv"] <= 597.0))

    def test_d069_evento_frenata_dopo_il_verde(self):
        """D069: l'evento del 21/12 (frenata pochi secondi dopo il verde, quasi tamponato) NON deve frenare. Il momento lo trova
        l'agente della vista e lo scrive in evento_verde_d069.json ({"giro": "1003", "da": s, "a": s}); finche' non c'e' la prova
        si salta (non si inventa il momento)."""
        f_ev = os.path.join(QUI, "evento_verde_d069.json")
        if not os.path.exists(f_ev):
            self.skipTest("evento_verde_d069.json non ancora scritto dall'agente della vista")
        import json as _j
        ev = _j.load(open(f_ev))
        G_, fot = self.giri[ev["giro"]]
        self.assertFalse(any(f["dopo"]["azione"] in G.FRENI for f in fot if ev["da"] <= f["tv"] <= ev["a"]), ev)

    def test_d070_frenare(self):
        """D070: auto che viene contro nel vicolo (11:34 544-548 s), Persona che cammina verso la bici (16:55 287-290 s), auto in
        retromarcia ferma/che si avvicina dritta davanti (10:03 984-995 s): la v1.2.12 FRENA, e a 990 s "dopo il verde" non la toglie."""
        for g, a, b in (("1134", 544.0, 548.5), ("1655", 287.0, 290.5), ("1003", 984.0, 986.0), ("1003", 989.0, 991.0)):
            G_, fot = self.giri[g]
            self.assertTrue(any(f["dopo"]["azione"] in G.FRENI for f in fot if a <= f["tv"] <= b), (g, a))
        G_, fot = self.giri["1003"]
        self.assertFalse(any("dopo il verde" in (f["dopo"].get("motivo") or "") for f in fot if 984.0 <= f["tv"] <= 995.5))

    def test_mai_oltre_20_gradi_sopra_8_kmh(self):
        for g, (G_, fot) in self.giri.items():
            self.assertEqual(sum(1 for f in fot if (f["dopo"].get("sterzo_gradi") or 0) > 20.0 + 1e-6 and f["v"] >= self.R.V8), 0, g)
            self.assertEqual(sum(1 for f in fot if (f["dopo"].get("sterzo_gradi") or 0) > 45.0 + 1e-6), 0, g)

    def test_d059_lo_scarto_non_ferma_piu(self):
        for g, (G_, fot) in self.giri.items():
            d = self.R.misura_d059(G_)
            self.assertLessEqual(d["dopo_stop_gioco"], 1, (g, d))           # solo dove il manubrio e' andato OLTRE 4 gradi al contrario

    def test_niente_frenate_su_strisce_vuote(self):
        for g, (G_, fot) in self.giri.items():
            for f in fot:
                d = f["dopo"]
                if d["azione"] in G.FRENI and any(w in G.classe_causa(d.get("motivo")) for w in G.VERNICE):
                    self.fail((g, f["tv"], d["motivo"]))


class FermateD072(unittest.TestCase):
    """D072 sulle 11 fermate della tabella D062 (RAPPORTO.md): dove si FERMEREBBE la bici col modello del freno del rigioco
    (rigioca_stop_v1_2_11.ferma: latenza 1,2 / 0,5 / 0,25 s, rampa 3 m/s3) e la guida v1.2.12 + D072, a ruota libera e con Daniele che
    ripedala col freno aperto. Obiettivo: ruota anteriore 0..1 m prima della linea, decel <= 1,6. Dove nemmeno 1,6 dalla prima vista basta
    (linea vista tardi: 10:03 337 s a 4,6 m e 11,8 km/h) si chiede il meglio possibile; 743 s e' la freccia (D064.5), non uno stop."""
    @classmethod
    def setUpClass(cls):
        import rigioca_guida_v1212 as R
        cls.R = R
        try:
            gc = {g: (lambda G_: (G_, R.rigioca(G_)))(R.carica(g)) for g in ("1003", "1134")}
        except (OSError, FileNotFoundError) as e:
            raise unittest.SkipTest(f"registri dei giri non presenti: {e}")
        cls.f = R.fermate_d072(gc)

    def test_undici_fermate(self):
        self.assertEqual(len(self.f), 11)
        for c in self.f:
            for k in ("d072", "d072_pedala"):
                r = c[k]
                self.assertTrue(r["fermo"], (c["tv"], k, r))
                self.assertLessEqual(r["decel_max"], RA.P["A_PICCO"] + 1e-6, (c["tv"], k, r))
                if c["meglio_possibile_m"] >= 0.0:
                    self.assertGreaterEqual(r["ruota_m"], 0.0, (c["giro"], c["tv"], k, r))          # mai oltre
                    self.assertLessEqual(r["ruota_m"], 1.0, (c["giro"], c["tv"], k, r))            # mai piu' di 1 m prima
                else:                                                                              # vista tardi: il meglio possibile
                    self.assertGreaterEqual(r["ruota_m"], c["meglio_possibile_m"] - 0.15, (c["tv"], k, r, c["meglio_possibile_m"]))
                    self.assertGreaterEqual(r["ruota_m"], c[k.replace("d072", "v1212")]["ruota_m"], (c["tv"], k))

    def test_solo_337_vista_tardi(self):
        tardi = [(c["giro"], c["tv"]) for c in self.f if c["meglio_possibile_m"] < 0.0]
        self.assertEqual(tardi, [("1003", 337.0)], tardi)

    def test_media_vicina_all_obiettivo(self):
        rr = sorted(c["d072"]["ruota_m"] for c in self.f if c["meglio_possibile_m"] >= 0.0)
        self.assertLessEqual(abs(rr[len(rr) // 2] - G.G["PF_RUOTA_OBIETTIVO"]), 0.25, rr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
