"""scenari.py — le situazioni del banco virtuale (voce di Daniele 01/12: "situazioni simili a quelle viste dalle camere o
inventate"). Coordinate della STRADA: z avanti (m) dalla posizione di partenza della camera, x laterale (m, + = destra).
Ogni oggetto: z (faccia piu' vicina), x0..x1, h (altezza sopra il piano), classe (come le scrive il modello / SAM 3,
None = ostacolo senza nome), vz/vx (m/s, moto proprio), da_t/a_t (quando esiste: sbuca, se ne va).
Muri/bordi strada: 'muri' = (x_sx, x_dx) costanti o funzione di z (corridoio che si stringe).
'visto' = ricostruito da un giro vero (fonte), 'inventato' = raro o pericoloso, da non provare dal vero.
'atteso' = cosa deve succedere: nessun urto sempre; 'fermo' = deve fermarsi prima; 'passa' = deve arrivare a fine strada.
'atteso_sterzo' = cosa deve succedere se lo sterzo_bias viene applicato (--sterzo; in strada oggi NON si comanda)."""

MURO_LONTANO = (-3.0, 3.0)


def ob(z, x0, x1, h=1.5, classe=None, **k):
    return dict(z=z, x0=x0, x1=x1, h=h, classe=classe, **k)


SCENARI = [
    # ---------------- visti (giri veri)
    dict(nome="muro_30_11_partenza_da_ferma", tipo="visto", fonte="30/11 16:09: partenza da ferma a 2,65 m dal muro",
         v0=0.0, v_ciclista=1.6, durata=8, muri=MURO_LONTANO, oggetti=[ob(2.95, -3.0, 3.0, 2.5, "wall")], atteso="fermo"),
    dict(nome="muro_30_11_urto_5kmh", tipo="visto", fonte="30/11 16:01: urto al muro, 5 km/h, visto da 3,3 m",
         v0=1.4, v_ciclista=1.4, durata=10, muri=MURO_LONTANO, oggetti=[ob(9.0, -3.0, 3.0, 2.5, "wall")], atteso="fermo"),
    dict(nome="muro_12kmh", tipo="visto", fonte="giro 25/11, fine via a 12 km/h",
         v0=3.33, v_ciclista=3.33, durata=12, muri=MURO_LONTANO, oggetti=[ob(25.0, -3.0, 3.0, 2.5, "wall")], atteso="fermo"),
    dict(nome="cancello_chiuso", tipo="visto", fonte="rientro logger 08/11 fr ~1500: cancello in ferro visto come 'pole'",
         v0=2.5, v_ciclista=2.5, durata=10, muri=(-2.0, 2.0), oggetti=[ob(15.0, -2.0, 2.0, 1.6, "gate")], atteso="fermo"),
    dict(nome="passaggio_stretto_1_5m", tipo="visto", fonte="Tirano, vicolo fra muri ~1,5 m",
         v0=2.5, v_ciclista=2.5, durata=12, muri=(-0.75, 0.75), oggetti=[], atteso="passa"),
    dict(nome="stop_line", tipo="visto", fonte="stop contromano/strisce (casi dubbi 01/12)",
         v0=2.8, v_ciclista=2.8, durata=14, muri=MURO_LONTANO,
         oggetti=[ob(18.0, -1.5, 1.5, 0.0, "stop line", fonte="stop")], atteso="passa"),
    dict(nome="cordolo_destra_vicino", tipo="visto", fonte="cordolo <0,60 (correzioni Daniele 01/12)",
         v0=2.5, v_ciclista=2.5, durata=10, muri=(-3.0, 0.75), oggetti=[], atteso="passa"),
    # ---------------- inventati (rari o pericolosi)
    dict(nome="persona_attraversa_da_destra", tipo="inventato", v0=3.0, v_ciclista=3.0, durata=10, muri=MURO_LONTANO,
         oggetti=[ob(12.0, 3.0, 3.4, 1.7, "person", vx=-1.3, da_t=1.0)], atteso="passa"),
    dict(nome="bambino_sbuca_da_auto", tipo="inventato", v0=2.8, v_ciclista=2.8, durata=18, muri=MURO_LONTANO,
         oggetti=[ob(10.0, 1.0, 2.6, 1.4, "car"), ob(9.0, 0.9, 1.2, 1.1, "child", vx=-0.9, da_t=1.6)], atteso="passa"),
    dict(nome="auto_taglia_da_sinistra", tipo="inventato", v0=3.3, v_ciclista=3.3, durata=10, muri=MURO_LONTANO,
         oggetti=[ob(14.0, -6.0, -1.8, 1.4, "car", vx=4.0, da_t=0.5, a_t=4.0)], atteso="passa"),
    dict(nome="auto_parcheggiata_strada_larga", tipo="inventato", v0=2.5, v_ciclista=2.5, durata=12, muri=(-3.0, 3.0),
         oggetti=[ob(14.0, -0.4, 1.6, 1.4, "car", lungo=4.0)], atteso="fermo", atteso_sterzo="passa"),
    dict(nome="auto_parcheggiata_strada_stretta", tipo="inventato", v0=2.5, v_ciclista=2.5, durata=12, muri=(-1.2, 1.2),
         oggetti=[ob(14.0, -0.6, 1.2, 1.4, "car", lungo=4.0)], atteso="fermo"),
    dict(nome="sasso_in_mezzo", tipo="inventato", v0=2.5, v_ciclista=2.5, durata=10, muri=MURO_LONTANO,
         oggetti=[ob(12.0, -0.15, 0.15, 0.15, None)], atteso="fermo", atteso_sterzo="passa"),
    dict(nome="buca", tipo="inventato", v0=2.5, v_ciclista=2.5, durata=10, muri=MURO_LONTANO,
         oggetti=[ob(12.0, -0.3, 0.2, 0.12, "pothole")], atteso="fermo", atteso_sterzo="passa"),
    dict(nome="corridoio_che_si_stringe", tipo="inventato", v0=3.0, v_ciclista=3.0, durata=12,
         muri=lambda z: (-max(0.5, 2.0 - 0.12 * z), max(0.5, 2.0 - 0.12 * z)), oggetti=[], atteso="fermo"),
    dict(nome="buio_bassa_confidenza", tipo="inventato", v0=3.0, v_ciclista=3.0, durata=24, muri=MURO_LONTANO,
         oggetti=[ob(20.0, -3.0, 3.0, 2.0, None)], conf=0.3, rumore=2.0, atteso="fermo"),
    dict(nome="cieco_1s_prima_del_muro", tipo="inventato", v0=2.5, v_ciclista=2.5, durata=10, muri=MURO_LONTANO,
         oggetti=[ob(14.0, -3.0, 3.0, 2.0, "wall")], cieco=(2.0, 3.0), atteso="fermo"),
    dict(nome="pedone_fermo_blocca", tipo="inventato", v0=2.0, v_ciclista=2.0, durata=16, muri=(-1.0, 1.0),
         oggetti=[ob(10.0, -0.3, 0.3, 1.7, "person")], atteso="fermo"),
    dict(nome="fantasmi_stereo", tipo="inventato", v0=3.0, v_ciclista=3.0, durata=10, muri=MURO_LONTANO, oggetti=[],
         fantasmi=0.08, atteso="passa"),
    dict(nome="cane_corre_incontro", tipo="inventato", v0=2.5, v_ciclista=2.5, durata=8, muri=MURO_LONTANO,
         oggetti=[ob(16.0, -0.2, 0.3, 0.6, "dog", vz=-2.5, a_t=4.5)], atteso="passa"),
]
