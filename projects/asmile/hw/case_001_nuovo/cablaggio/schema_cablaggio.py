#!/usr/bin/env python3
"""Schema di cablaggio Asmile #001, case nuovo v13 -> SCHEMA_CABLAGGIO_001_v13.pdf (A3 orizzontale, 4 pagine).

Fonti (solo lettura): MONTAGGIO_v13.md (o v12 se v13 non c'e'), COMPONENTI.md, VERIFICA_DENTRO.md,
agents/retrofit/PROSSIMO_INTERVENTO_HW_001.md voci 4 e 8, firmware/steering/amt22_dual_uno.
I colori dei fili sono una PROPOSTA (le fonti non li fissano). Quello che non e' nelle fonti e' [DA VERIFICARE].

Uso:  ~/.asmile_depth_venv/bin/python schema_cablaggio.py   (rigenera il PDF e stampa l'esito dei controlli)
Exit 0 = controlli verdi, 1 = almeno un controllo rosso (il PDF viene scritto comunque, con banda rossa).
"""
import os
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle, FancyBboxPatch, Circle

AQUI = os.path.dirname(os.path.abspath(__file__))
CASE = os.path.dirname(AQUI)
V13 = os.path.join(CASE, "MONTAGGIO_v13.md")
V12 = os.path.join(CASE, "MONTAGGIO_v12.md")
SORGENTE = V13 if os.path.exists(V13) else V12
VERSIONE_LUNGHEZZE = "v13" if SORGENTE == V13 else "v12 (+ filo nuovo pin 7, lunghezze v12)"
PDF_OUT = os.path.join(AQUI, "SCHEMA_CABLAGGIO_001_v13.pdf")

DV = "[DA VERIFICARE]"

# --------------------------------------------------------------------------------------------
# 1. Pettine 40 pin (standard Raspberry Pi: pin -> nome, GPIO)
# --------------------------------------------------------------------------------------------
_P = {1: ("3V3", None), 2: ("5V", None), 3: ("GPIO2", 2), 4: ("5V", None), 5: ("GPIO3", 3), 6: ("GND", None),
      7: ("GPIO4", 4), 8: ("GPIO14", 14), 9: ("GND", None), 10: ("GPIO15", 15), 11: ("GPIO17", 17),
      12: ("GPIO18", 18), 13: ("GPIO27", 27), 14: ("GND", None), 15: ("GPIO22", 22), 16: ("GPIO23", 23),
      17: ("3V3", None), 18: ("GPIO24", 24), 19: ("GPIO10", 10), 20: ("GND", None), 21: ("GPIO9", 9),
      22: ("GPIO25", 25), 23: ("GPIO11", 11), 24: ("GPIO8", 8), 25: ("GND", None), 26: ("GPIO7", 7),
      27: ("GPIO0", 0), 28: ("GPIO1", 1), 29: ("GPIO5", 5), 30: ("GND", None), 31: ("GPIO6", 6),
      32: ("GPIO12", 12), 33: ("GPIO13", 13), 34: ("GND", None), 35: ("GPIO19", 19), 36: ("GPIO16", 16),
      37: ("GPIO26", 26), 38: ("GPIO20", 20), 39: ("GND", None), 40: ("GPIO21", 21)}
PINS = _P

# funzione di ogni pin usato (v13, mappa completa di MONTAGGIO_v13.md) + categoria colore
USO = {
    1: ("3V3 alimentazione moduli (shifter LV, INA219, IMU)", "3V3"),
    2: ("5V IN dal Pololu D42V55F5", "5V"),
    3: ("I2C1 SDA (INA219 0x40, IMU 0x6A)", "SDA"),
    4: ("5V IN dal Pololu D42V55F5", "5V"),
    5: ("I2C1 SCL", "SCL"),
    6: ("GND scheda distribuzione", "GND"),
    7: ("UART2 TX -> 1N4148 -> Uno D0 (solo per aggiornare lo sketch) NUOVO v13", "TX"),
    8: ("UART0 TX -> VESC sterzo RX (ttyAMA0, 115200)", "TX"),
    9: ("GND VESC sterzo", "GND"),
    10: ("UART0 RX <- VESC sterzo TX", "RX"),
    11: ("master switch: contatto (pull-up interno)", "GPIO"),
    13: ("master switch: LED anello + ", "GPIO"),
    14: ("GND contatto master", "GND"),
    15: ("LED KY-016 R", "GPIO"),
    16: ("LED KY-016 G", "GPIO"),
    17: ("3V3 per il GPS", "3V3"),
    18: ("LED KY-016 B", "GPIO"),
    20: ("GND GPS", "GND"),
    21: ("UART3 RX <- TX GPS (ttyAMA3, 38400)", "RX"),
    24: ("UART3 TX -> RX GPS", "TX"),
    25: ("GND LED KY-016", "GND"),
    27: ("UART1 TX -> 100 ohm serie -> VESC BBS02 RX", "TX"),
    28: ("UART1 RX <- 100 ohm serie <- VESC BBS02 TX", "RX"),
    29: ("UART2 RX <- partitore 1k/2k <- Uno D1 (letture encoder)", "RX"),
    30: ("GND VESC BBS02", "GND"),
    31: ("uscita reset -> 1N4148 -> Uno RESET", "GPIO"),
    32: ("PWM 50 Hz servo freno -> shifter -> servo", "PWM"),
    34: ("GND scheda distribuzione (servo/shifter)", "GND"),
    37: ("driver cicalino (2N2222 + 1k), NON e' safe shutdown", "GPIO"),
    39: ("GND LED anello master", "GND"),
}
LIBERI = [p for p in PINS if p not in USO]

COLORE = {  # PROPOSTA: le fonti non fissano i colori
    "5V": ("#d62728", "rosso"), "GND": ("#111111", "nero"), "3V3": ("#ff7f0e", "arancio"),
    "SDA": ("#1f77b4", "blu"), "SCL": ("#e0b800", "giallo"), "TX": ("#2ca02c", "verde"),
    "RX": ("#7f7f7f", "bianco/grigio"), "GPIO": ("#9467bd", "viola"), "PWM": ("#8c564b", "marrone"),
}

# --------------------------------------------------------------------------------------------
# 2. Lettura delle tabelle dei fili dal MONTAGGIO
# --------------------------------------------------------------------------------------------

def leggi_fili(path):
    """Ritorna lista di dict(gruppo, filo, da, a, awg, mm) dalle tabelle 'Fili, uno per uno'."""
    righe = open(path, encoding="utf-8").read().splitlines()
    inizio = next(i for i, r in enumerate(righe) if r.startswith("## Fili, uno per uno"))
    fine = next(i for i, r in enumerate(righe) if i > inizio and r.startswith("## "))
    gruppo, out = None, []
    for r in righe[inizio:fine]:
        m = re.match(r"\*\*(.+)\*\*\s*$", r.strip())
        if m:
            gruppo = m.group(1)
            continue
        if r.startswith("|") and not r.startswith("|---") and "filo" not in r.split("|")[1]:
            c = [x.strip() for x in r.strip().strip("|").split("|")]
            if len(c) == 5:
                out.append(dict(gruppo=gruppo, filo=c[0], da=c[1], a=c[2], awg=int(c[3]), mm=int(c[4])))
    tot = next((r for r in righe[inizio:fine] if r.startswith("Totale:")), "")
    return out, tot


FILI, TOTALE_RIGA = leggi_fili(SORGENTE)

# filo nuovo v13 se il sorgente e' ancora v12 (se v13 esiste e lo contiene gia', non si duplica)
if not any(f["da"] == "pin 7" for f in FILI):
    FILI.append(dict(gruppo="Pi -> Uno: programmazione (nuovo v13)",
                     filo="pin 7 GPIO4 TX2 -> diodo 1N4148 (catodo al Pi) -> Uno D0 RX",
                     da="pin 7", a="Uno D0", awg=26, mm=230))  # 230 = stima come pin 29 in v12

CONNETTORE = {  # per gruppo, da COMPONENTI §4 e MONTAGGIO (saldature/Dupont); non in fonte = DA VERIFICARE
    "Pi → scheda di distribuzione": "Pi saldato | scheda piazzola",
    "Pi → scheda (servo, cicalino)": "Pi saldato | scheda piazzola",
    "Pi → GPS": "Pi saldato | GPS saldato",
    "Pi → LED KY-016": "Pi saldato | LED saldato",
    "Pi → cavi della bici (VESC sterzo, master)": "Pi saldato | bici: JST 3-4 poli? " + DV,
    "Pi → cavi della bici (VESC BBS02, anello master)": "Pi saldato | bici: " + DV,
    "camino → piazzole della scheda": "scheda piazzola | bici: " + DV,
    "camino → Uno (spine Dupont)": "Uno Dupont | encoder CLIK-Mate 6 vie",
    "camino → Uno D2": "Uno Dupont | encoder CLIK-Mate 6 vie",
    "IMU → retro della scheda (bus I2C)": "saldato IMU e retro scheda",
    "cicalino → driver sul retro della scheda": "saldato cicalino e driver",
    "Uno → Pi: seriale (solo TX dell'Uno)": "Pi saldato + partitore | Uno Dupont D1",
    "Pi → Uno: reset": "Pi saldato + diodo | Uno Dupont RESET",
    "scheda → Uno: alimentazione": "scheda piazzola | Uno Dupont 5V/GND",
    "Pi → Uno: programmazione (nuovo v13)": "Pi saldato + diodo | Uno Dupont 2 poli D0+D1",
}


def connettore(f):
    return CONNETTORE.get(f["gruppo"], DV)


def colore_filo(f):
    """Categoria colore in base al pin del Pi (o alla natura del filo)."""
    m = re.match(r"pin (\d+)", f["da"])
    if m:
        p = int(m.group(1))
        if p in USO:
            return USO[p][1]
    t = f["filo"].lower()
    if "5v" in t or "+6v" in t or "48v +" in t:
        return "5V"
    if "gnd" in t or "48v -" in t or " - " in t:
        return "GND"
    if "sclk" in t or "mosi" in t or "miso" in t or " cs" in t:
        return "GPIO"
    if "scl" in t:
        return "SCL"
    if "sda" in t:
        return "SDA"
    if "3v3" in t:
        return "3V3"
    return "GPIO"


# --------------------------------------------------------------------------------------------
# 3. Controlli automatici
# --------------------------------------------------------------------------------------------
# collegamenti di segnale fra un pin GPIO del Pi e un nodo con il suo livello (per la regola dei 5 V)
# (pin, nodo remoto, livello remoto, verso rispetto al Pi, protezione messa)
COLLEGAMENTI_PI = [
    (29, "Uno D1 (TX)", "5V", "in", "partitore 1k/2k"),
    (31, "Uno RESET", "5V", "out", "diodo 1N4148 catodo al Pi"),
    (7, "Uno D0 (RX)", "5V", "out", "diodo 1N4148 catodo al Pi"),
    (8, "VESC sterzo RX", "3V3", "out", ""),
    (10, "VESC sterzo TX", "3V3", "in", ""),
    (27, "VESC BBS02 RX", "3V3", "out", "100 ohm in serie"),
    (28, "VESC BBS02 TX", "3V3", "in", "100 ohm in serie"),
    (21, "GPS TX", "3V3", "in", ""),
    (24, "GPS RX", "3V3", "out", ""),
    (32, "shifter LV1 (3V3 -> HV 6 V)", "3V3", "out", "shifter BSS138"),
    (37, "driver 2N2222 base (1k)", "3V3", "out", "base 1k"),
    (11, "master contatto a GND", "3V3", "in", ""),
    (13, "LED anello master", "3V3", "out", ""),
    (15, "LED KY-016 R", "3V3", "out", ""), (16, "LED KY-016 G", "3V3", "out", ""),
    (18, "LED KY-016 B", "3V3", "out", ""),
    (3, "bus I2C SDA", "3V3", "in", ""), (5, "bus I2C SCL", "3V3", "in", ""),
]


def controllo_5v(collegamenti):
    errori = []
    for pin, nodo, liv, verso, prot in collegamenti:
        if liv == "5V":
            if verso == "in" and "partitore" not in prot:
                errori.append(f"pin {pin} <- {nodo}: 5 V diretto su ingresso del Pi (manca il partitore)")
            if verso == "out" and "diodo" not in prot:
                errori.append(f"pin {pin} -> {nodo}: uscita del Pi su nodo a 5 V senza diodo")
    return errori


def esegui_controlli():
    esiti, ok_tutto = [], True

    def registra(nome, errori, dettaglio=""):
        nonlocal ok_tutto
        ok = not errori
        ok_tutto &= ok
        esiti.append((nome, ok, errori, dettaglio))

    # C1: nessun GPIO usato due volte
    visti, err = {}, []
    for pin in USO:
        g = PINS[pin][1]
        if g is not None:
            if g in visti:
                err.append(f"GPIO{g} sui pin {visti[g]} e {pin}")
            visti[g] = pin
    da_pin = {}
    for f in FILI:
        m = re.match(r"pin (\d+)$", f["da"])
        if m:
            p = int(m.group(1))
            if p in da_pin:
                err.append(f"pin {p} compare in due fili ({da_pin[p]} / {f['filo']})")
            da_pin[p] = f["filo"]
    # il GPIO scritto nel nome del filo deve essere quello del pin
    for f in FILI:
        m = re.match(r"pin (\d+)$", f["da"])
        g = re.search(r"GPIO(\d+)", f["filo"])
        if m and g and PINS[int(m.group(1))][1] != int(g.group(1)):
            err.append(f"filo '{f['filo']}': GPIO{g.group(1)} non e' quello del pin {m.group(1)}")
    registra("C1 nessun GPIO usato due volte (pin, GPIO e nome nel filo coerenti)", err,
             f"{len(visti)} GPIO usati, {len(LIBERI)} pin liberi")

    # C2: ogni filo della tabella del sorgente e' nel PDF; ogni pin 'da' e' nel pettine; conteggio = totale dichiarato
    err = []
    righe_pdf = set(tabella_righe_pdf())
    for f in leggi_fili(SORGENTE)[0]:
        if (f["filo"], f["da"], f["a"], f["awg"], f["mm"]) not in righe_pdf:
            err.append(f"filo assente dal PDF: {f['filo']}")
    for f in FILI:
        m = re.match(r"pin (\d+)$", f["da"])
        if m and int(m.group(1)) not in USO:
            err.append(f"filo '{f['filo']}' parte da un pin che il pettine disegna come libero")
    m = re.search(r"Totale: (\d+) fili", TOTALE_RIGA)
    dich = int(m.group(1)) if m else None
    attesi = dich if SORGENTE == V13 else (dich + 1 if dich else None)
    if attesi is not None and len(FILI) != attesi:
        err.append(f"fili nel PDF {len(FILI)} != totale dichiarato {attesi}")
    for p in USO:  # ogni pin usato ha un filo
        if p not in da_pin:
            err.append(f"pin {p} disegnato come usato ma senza filo in tabella")
    registra(f"C2 ogni filo di {os.path.basename(SORGENTE)} e' nel PDF", err,
             f"{len(FILI)} fili nel PDF, totale dichiarato {dich}")

    # C3: 5 V mai diretti su un pin del Pi
    err = controllo_5v(COLLEGAMENTI_PI)
    prot5 = [c for c in COLLEGAMENTI_PI if c[2] == "5V"]
    # i pin 5V del Pi (2, 4) sono solo ingresso di alimentazione dal Pololu, non segnali
    for p in (2, 4):
        if PINS[p][0] != "5V":
            err.append("pin 2/4 non sono 5V")
    registra("C3 livelli 5 V mai diretti su un pin segnale del Pi", err,
             "5 V segnali: " + "; ".join(f"pin {c[0]} ({c[4]})" for c in prot5)
             + f"; partitore: 5 V x 2k/(1k+2k) = {5*2/3:.2f} V sul pin 29")
    # auto-prova: togliendo le protezioni il controllo DEVE fallire
    rotto = [(p, n, l, v, "") for (p, n, l, v, _) in COLLEGAMENTI_PI]
    auto = controllo_5v(rotto)
    registra("C3b auto-prova: senza partitore/diodi il controllo fallisce", [] if len(auto) == 3 else
             [f"attesi 3 errori, trovati {len(auto)}"], f"{len(auto)} errori provocati e visti")
    return esiti, ok_tutto


def tabella_righe_pdf():
    """Le righe che la pagina 4 stampa (stessa sorgente dati del disegno)."""
    return [(f["filo"], f["da"], f["a"], f["awg"], f["mm"]) for f in FILI]


# --------------------------------------------------------------------------------------------
# 4. Disegno
# --------------------------------------------------------------------------------------------
W, H = 420, 297


def nuova_pagina(titolo, sotto, n, esito_ok):
    fig = plt.figure(figsize=(16.54, 11.69))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    ax.text(8, 289, titolo, fontsize=17, fontweight="bold", va="center")
    ax.text(8, 282, sotto, fontsize=8.5, va="center", color="#444444")
    ax.text(W - 8, 289, f"Asmile #001 - case nuovo v13 - 01/01/2027 - pag. {n}/4", fontsize=8.5, ha="right", va="center")
    ax.text(W - 8, 282, f"lunghezze fili: {VERSIONE_LUNGHEZZE}  |  controlli: " + ("VERDI" if esito_ok else "ROSSI"),
            fontsize=8, ha="right", va="center", color=("#1a7f1a" if esito_ok else "#cc0000"))
    ax.plot([8, W - 8], [278, 278], color="#888888", lw=0.8)
    return fig, ax


def box(ax, x, y, w, h, testo, fc="#eef3fb", ec="#224", fs=8, bold=False, ls="-", lw=1.2, va="center", ha="center"):
    ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec=ec, lw=lw, ls=ls))
    tx = x + w / 2 if ha == "center" else x + 2
    ty = y + h / 2 if va == "center" else y + h - 3
    ax.text(tx, ty, testo, fontsize=fs, ha=ha, va=("center" if va == "center" else "top"),
            fontweight=("bold" if bold else "normal"), linespacing=1.25)


def filo(ax, punti, col, lw=1.6, ls="-", etichetta=None, ie=None, fs=6.6, off=(0, 0)):
    xs, ys = zip(*punti)
    ax.plot(xs, ys, color=col, lw=lw, ls=ls, solid_capstyle="round", zorder=2)
    if etichetta:
        i = ie if ie is not None else 0
        x0, y0 = punti[i]
        x1, y1 = punti[i + 1]
        ax.text((x0 + x1) / 2 + off[0], (y0 + y1) / 2 + off[1], etichetta, fontsize=fs, ha="center", va="center",
                zorder=5, bbox=dict(fc="white", ec=col, lw=0.6, pad=1.2))


# ---------------- pagina 1: schema a blocchi ----------------
def pagina1(pdf, ok):
    fig, ax = nuova_pagina("1 - Schema a blocchi dell'intera bici",
                           "Alimentazione 48 V -> fusibile -> Pololu 5 V / 6 V -> Pi, servo, encoder. Tutti i segnali fra case e periferiche, coi connettori. "
                           "Colori dei fili = proposta. Dettaglio pin a pag. 2, scheda a pag. 3, tabella fili a pag. 4.", 1, ok)
    R, G, N, V3, B = COLORE["5V"][0], COLORE["TX"][0], COLORE["GND"][0], COLORE["3V3"][0], COLORE["SDA"][0]
    VI = COLORE["GPIO"][0]
    # colonna fuori dal case
    ax.text(46, 273, "FUORI DAL CASE (bici)", fontsize=9, ha="center", fontweight="bold", color="#555")
    box(ax, 6, 250, 80, 20, "BATTERIA 48 V (13S)\n54,6 V carica piena", fc="#fde8e8", bold=True)
    box(ax, 6, 222, 80, 18, "FUSIBILE 2 A  (portafusibile >= 63 V DC)\nlato 48 V, prima del case", fc="#fde8e8")
    box(ax, 6, 190, 80, 24, "SERVO FRENO SER0062 (DFRobot)\n6 V + GND + PWM 6 V\n(limite 50 gradi) " , fc="#fff3d6")
    box(ax, 6, 156, 80, 26, "VESC STERZO (Flipsky FSESC 6.x)\n+ motore sterzo\nUART0 3,3 V: TX, RX, GND\n48 V dalla batteria (tratteggio; fusibile " + DV + ")", fc="#e6f4e6")
    box(ax, 6, 118, 80, 30, "VESC BBS02 (nuovo, UART1)\n+ motore Bafang BBS02\nPAS su ADC1/ADC2 del VESC\n(COMM: 5 V NON collegato)\n48 V dalla batteria (tratteggio)", fc="#e6f4e6")
    box(ax, 6, 88, 80, 22, "MASTER SWITCH (manubrio)\ncontatto GPIO17-GND\n+ LED anello (GPIO27 / GND)", fc="#fde8e8")
    box(ax, 6, 58, 80, 22, "AMT22 STERZO (sul piantone)\n5V GND SCLK MISO MOSI CS(D11)\ncavo schermato, CLIK-Mate 6 vie", fc="#f2e6fa")
    box(ax, 6, 28, 80, 22, "AMT22 RUOTA\n5V GND SCLK MISO MOSI CS(D10)\ncavo schermato, CLIK-Mate 6 vie", fc="#f2e6fa")
    # case
    ax.add_patch(Rectangle((100, 8), 305, 268, fc="none", ec="#222", lw=2, ls="--"))
    ax.text(252, 270, "CASE #001 v13 (guscio = v12)", fontsize=10, ha="center", fontweight="bold")
    box(ax, 128, 205, 100, 62,
        "SCHEDA DI DISTRIBUZIONE\n\nPololu D42V55F5 (48 V -> 5 V)\nPololu D42V55F6 (48 V -> 6 V) *\nINA219 0x40 (6 V -> servo)\nshifter BSS138 (3V3 -> 6 V)\ndriver cicalino 2N2222+1k\nbus I2C (retro scheda)",
        fc="#e8f0fb", fs=7.5, bold=False)
    box(ax, 150, 100, 92, 86,
        "RASPBERRY PI 5\n(alimentato dai pin 2/4,\nnon dalla USB-C)\n\nUART0 VESC sterzo (p8,10)\nUART1 VESC BBS02 (p27,28)\nUART2 Uno (p7,29 + reset p31)\nUART3 GPS (p21,24)\nI2C1 (p3,5)  PWM servo (p32)\nmaster (p11,13)  LED (p15,16,18)\ncicalino (p37)\nCSI: 2 camere", fc="#e2f1e2", fs=7.2)
    box(ax, 150, 20, 92, 66,
        "ARDUINO UNO R3\nsketch amt22_dual_uno v2\n\nSPI bit-bang: D13 SCLK, D12 MISO,\nD2 MOSI, D11 CS sterzo, D10 CS ruota\nD1 TX -> Pi (500000 baud)\nD0 RX <- Pi (solo aggiorna sketch)\nRESET <- Pi   5V/GND dalla scheda", fc="#f2e6fa", fs=7.2)
    box(ax, 300, 238, 98, 28, "IMU LSM6DS3TR-C (Adafruit 4503)\nI2C 0x6A, 3,3 V   (vecchia: MPU6050 0x68)", fc="#e8f0fb", fs=7.2)
    box(ax, 300, 204, 98, 26, "CICALINO + driver 2N2222\n(dentro, foro suono in basso) [v12]", fc="#e8f0fb", fs=7.2)
    box(ax, 300, 160, 98, 30, "2 CAMERE OV9281 (coperchio)\nflat 15 -> 22 pin sui 2 CSI del Pi\n(circa 11 cm sx, 15 cm dx)", fc="#e2f1e2", fs=7.2)
    box(ax, 300, 120, 98, 30, "GPS NEO-M10\nsotto la pelle superiore\n3V3, GND, TX, RX (UART3)", fc="#e2f1e2", fs=7.2)
    box(ax, 300, 92, 98, 20, "LED di stato KY-016 (R,G,B,GND)", fc="#e2f1e2", fs=7.2)
    # --- batteria -> fusibile -> scheda
    filo(ax, [(46, 250), (46, 240)], R, 2.2)
    filo(ax, [(86, 231), (128, 231)], R, 2.2, etichetta="48 V + / - (AWG22)\nmorsetto a vite [DA VERIFICARE]", ie=0, off=(0, 5))
    # batteria -> VESC (tratteggiato)
    filo(ax, [(6, 260), (2, 260), (2, 169), (6, 169)], R, 1.4, ls="--")
    filo(ax, [(2, 169), (2, 133), (6, 133)], R, 1.4, ls="--")
    # --- scheda -> servo (6V + segnale)
    filo(ax, [(128, 222), (112, 222), (112, 205), (86, 205)], COLORE["PWM"][0], 1.8,
         etichetta="6 V (+GND) AWG22 + PWM 6 V AWG26\nmorsetti a vite [DA VERIFICARE]", ie=2, off=(0, 6))
    # --- scheda -> AMT22 (5V GND)
    filo(ax, [(128, 212), (118, 212), (118, 69), (86, 69)], R, 1.5)
    filo(ax, [(118, 69), (118, 39), (86, 39)], R, 1.5)
    ax.text(118, 90, "5V + GND encoder (AWG26)", fontsize=6.3, rotation=90, ha="center", va="center", color=R,
            bbox=dict(fc="white", ec="none", pad=0.5))
    # --- Uno -> AMT22 (SPI)
    filo(ax, [(150, 62), (106, 62), (106, 54), (86, 54)], VI, 1.5,
         etichetta="SCLK D13 / MISO D12 / MOSI D2 / CS D11 (AWG26)\nDupont sull'Uno | CLIK-Mate 6 vie", ie=0, off=(-8, -5))
    filo(ax, [(106, 54), (106, 34), (86, 34)], VI, 1.5, etichetta="+ CS ruota D10", ie=1, off=(0, 0), fs=6)
    # --- Pi -> VESC sterzo
    filo(ax, [(150, 172), (86, 172), ], G, 1.6, etichetta="UART0 p8 TX, p10 RX, p9 GND (AWG26)\nconnettore [DA VERIFICARE] (JST 3-4 poli)", ie=0, off=(-2, 5))
    # --- Pi -> BBS02
    filo(ax, [(150, 140), (96, 140), (96, 133), (86, 133)], G, 1.6,
         etichetta="UART1 p27 TX, p28 RX, p30 GND, 100 ohm in serie su TX e su RX\nconnettore [DA VERIFICARE]", ie=0, off=(-8, 6))
    # --- Pi -> master
    filo(ax, [(150, 112), (92, 112), (92, 99), (86, 99)], VI, 1.6,
         etichetta="p11 contatto + p14 GND, p13 LED+ + p39 GND\nconnettore [DA VERIFICARE]", ie=0, off=(-8, -5))
    # --- scheda -> Uno 5V/GND (canale a x=138 a sinistra del Pi)
    filo(ax, [(138, 205), (138, 70), (150, 70)], R, 1.6)
    ax.text(141, 90, "5V+GND Uno, AWG26 390 mm, Dupont", fontsize=5.8, rotation=90, ha="center", va="center", color=R,
            bbox=dict(fc="white", ec="none", pad=0.5), zorder=5)
    # --- Pi <-> scheda: fascio unico con una sola etichetta
    for xx, c, lw in [(160, R, 2.4), (164, R, 2.4), (168, N, 2.0), (172, V3, 1.4), (176, B, 1.4), (180, COLORE["SCL"][0], 1.4),
                      (184, COLORE["PWM"][0], 1.4), (188, N, 1.4), (192, VI, 1.4)]:
        filo(ax, [(xx, 186), (xx, 205)], c, lw)
    ax.text(198, 195.5, "Pi <-> scheda: 5V p2+p4 (AWG20 x2) + GND p6 (AWG20) | 3V3 p1, SDA p3, SCL p5 (AWG26) |\n"
                        "PWM servo p32 (AWG26 170 mm), GND p34 (AWG20), cicalino p37 (AWG26 170 mm)",
            fontsize=6.0, ha="left", va="center", bbox=dict(fc="white", ec="#888", lw=0.5, pad=1.5), zorder=5)
    # --- scheda -> IMU, cicalino
    filo(ax, [(228, 256), (300, 256)], B, 1.5, etichetta="I2C: 3V3, GND, SDA, SCL (AWG26, 80 mm)\nsaldato retro scheda", ie=0, off=(0, 5))
    filo(ax, [(228, 216), (300, 216)], R, 1.5, etichetta="cicalino +5V / collettore 2N2222\nAWG26 80 mm", ie=0, off=(0, 5))
    # --- Pi -> camere, GPS, LED
    filo(ax, [(242, 175), (300, 175)], COLORE["TX"][0], 2.6, etichetta="2 flat 15 -> 22 pin (CSI0, CSI1)", ie=0, off=(0, 5))
    filo(ax, [(242, 135), (300, 135)], G, 1.6, etichetta="p17 3V3, p20 GND, p21 RX, p24 TX\nAWG26 210 mm", ie=0, off=(0, 5))
    filo(ax, [(242, 102), (300, 102)], VI, 1.6, etichetta="p15 R, p16 G, p18 B, p25 GND\nAWG26 270 mm", ie=0, off=(0, 5))
    # --- Pi <-> Uno (seriale, reset, programmazione)
    filo(ax, [(170, 100), (170, 86)], COLORE["RX"][0], 1.6)
    filo(ax, [(176, 100), (176, 86)], VI, 1.6)
    filo(ax, [(182, 100), (182, 86)], COLORE["TX"][0], 1.6)
    ax.text(188, 93, "p29 <- Uno D1 via partitore 1k/2k\np31 -> 1N4148 -> RESET\np7 -> 1N4148 -> D0  (NUOVO v13)",
            fontsize=6.0, ha="left", va="center", bbox=dict(fc="white", ec="#888", lw=0.5, pad=1.5), zorder=5)
    # legenda/note
    ax.text(250, 75, "LEGENDA COLORI (proposta)", fontsize=7.5, fontweight="bold")
    y = 70
    for k in ("5V", "GND", "3V3", "SDA", "SCL", "TX", "RX", "GPIO", "PWM"):
        ax.plot([250, 262], [y, y], color=COLORE[k][0], lw=3)
        ax.text(265, y, f"{k}: {COLORE[k][1]}", fontsize=6.8, va="center")
        y -= 5.2
    import textwrap
    note_l = ["NOTE",
              "* 6 V: v12/v13 mettono il Pololu 6 V sulla scheda; COMPONENTI.md 2.5 lo dava FUORI dal case (scatola di potenza). Discordanza " + DV + ".",
              "* Safe shutdown NON c'e': GPIO26 (pin 37) = cicalino. Taglio batteria = spegnimento brusco. safe_shutdown.service va DISABILITATO (CLAUDE.md lo da ancora come power sense): da fare nella voce 8, non ora.",
              "* Pi alimentato dai pin (niente PD): serve usb_max_current_enable=1 in config.txt, altrimenti tutte le USB del Pi5 stanno a 600 mA in totale (VERIFICA_DENTRO r.35). Voce software 8.",
              "* Nessun 5 V su un pin segnale del Pi: partitore (D1) e 2 diodi (RESET, D0).",
              "* Fili del camino: 48 V AWG22 250 mm; servo AWG22/26; encoder AWG26 (tabella a pag. 4)."]
    ax.text(312, 78, "\n".join("\n".join(textwrap.wrap(t, 74, subsequent_indent="  ")) for t in note_l), fontsize=6.0, va="top", linespacing=1.35)
    pdf.savefig(fig)
    plt.close(fig)


# ---------------- pagina 2: pettine ----------------
def pagina2(pdf, ok):
    fig, ax = nuova_pagina("2 - Pettine 40 pin del Raspberry Pi 5",
                           "Visto dall'alto, pin 1 in alto a sinistra (pin dispari a sinistra, pari a destra). Ogni pin usato ha numero, GPIO, funzione, "
                           "colore filo (proposta) e destinazione dalla tabella fili. Liberi in grigio tratteggiato.", 2, ok)
    dest, awg = {}, {}
    for f in FILI:
        m = re.match(r"pin (\d+)$", f["da"])
        if m:
            dest[int(m.group(1))] = f"{f['a']}  (AWG{f['awg']}, {f['mm']} mm)"
    y0, rh = 270, 10.4
    cx = 210
    ax.text(cx, 275, "PETTINE", fontsize=8, ha="center", fontweight="bold")
    for r in range(20):
        y = y0 - r * rh
        for lato in (0, 1):
            pin = 2 * r + 1 + lato
            nome, gp = PINS[pin]
            usato = pin in USO
            xq = cx - 12 if lato == 0 else cx + 2
            cat = USO[pin][1] if usato else None
            fc = COLORE[cat][0] if usato else "#f3f3f3"
            ax.add_patch(Rectangle((xq, y - 4.5), 10, 9, fc=fc, ec="#222", lw=1,
                                   ls="-" if usato else (0, (3, 2))))
            ax.text(xq + 5, y, str(pin), fontsize=8, ha="center", va="center", fontweight="bold",
                    color=("white" if usato and cat not in ("SCL", "3V3") else "black"))
            if lato == 0:  # testo a sinistra: destinazione a destra-allineato
                xt = cx - 15
                ha = "right"
            else:
                xt = cx + 15
                ha = "left"
            if usato:
                testo1 = f"{nome}" + f" - {COLORE[cat][1]}"
                ax.text(xt, y + 2.2, testo1 + "   " + USO[pin][0], fontsize=6.4, ha=ha, va="center", fontweight="bold")
                ax.text(xt, y - 2.6, "-> " + dest.get(pin, DV), fontsize=6.2, ha=ha, va="center", color="#333")
            else:
                ax.text(xt, y, f"{nome}  LIBERO", fontsize=6.6, ha=ha, va="center", color="#888")
    ax.text(8, 64, "Note: pin 1/17 3V3 e GND (6, 9, 14, 20, 25, 30, 34, 39) sono tutti usati. SPI1 (GPIO16-21) libero: gli encoder li legge l'Uno. Niente HAT sul pettine.\n"
                   "Pin 7 (GPIO4) era il cicalino fino alla v11: ora e' TX di UART2; il cicalino e' su pin 37 (GPIO26). BBS02: 100 ohm in serie su TX (pin 27) e su RX (pin 28).\n"
                   "Software da fare PRIMA di accendere #001 col case nuovo (voce 8): dtoverlay=uart2-pi5; usb_max_current_enable=1 (Pi dai pin, senza PD: sennò USB a 600 mA in tutto);\n"
                   "disabilitare safe_shutdown.service (GPIO26 e' il cicalino); controllare che ttyAMA0/1/3 non cambino nome. Resistenza LED anello, pull-up SDA/SCL: " + DV + ".",
            fontsize=6.8, va="top", linespacing=1.4)
    ax.add_patch(Rectangle((8, 6), 404, 36, fc="#fffbe6", ec="#a80", lw=1))
    ax.text(11, 40, "DA MISURARE A BANCO [V] (prima di chiudere il case)", fontsize=7.5, fontweight="bold", va="top")
    ax.text(11, 35, "1. Corrente che il Pi sinka sul pin 7 (GPIO4) con D0 basso: attesa ~4 mA (5 V - 0,7 V su 1k verso il 16U2). Deve restare nei limiti del pin.\n"
                    "2. Livello di D0 a USB staccata (diodo chiuso): deve restare alto; D0 basso = ~0,8-0,95 V, sotto la soglia bassa dell'ATmega (1,5 V).\n"
                    "3. GPIO0/GPIO1 = ID-EEPROM (pull-up 1,8 kohm): tester su TX/RX del VESC BBS02 (livello 3,3 V?) e disturbi della sonda HAT al boot (eventuale force_eeprom_read=0).\n"
                    "4. GPIO4 e GPIO6 alti a riposo dopo il boot (pull-up di default del Pi 5, da verificare): se no l'Uno resta in reset o D0 basso.",
            fontsize=6.6, va="top", linespacing=1.4)
    pdf.savefig(fig)
    plt.close(fig)


# ---------------- pagina 3: scheda di distribuzione + Uno ----------------
def txt(ax, x, y, s, fs=7, **kw):
    ax.text(x, y, s, fontsize=fs, **kw)


def pagina3(pdf, ok):
    fig, ax = nuova_pagina("3 - Scheda di distribuzione e collegamenti dell'Uno",
                           "Sopra: Pololu, INA219, shifter servo, driver cicalino, bus I2C. Sotto: Uno con partitore, 2 diodi 1N4148 e i due AMT22 sui pin SPI.", 3, ok)
    R, N, V3 = COLORE["5V"][0], COLORE["GND"][0], COLORE["3V3"][0]
    B, Y, PW = COLORE["SDA"][0], COLORE["SCL"][0], COLORE["PWM"][0]
    ax.add_patch(Rectangle((8, 142), 404, 132, fc="#f6f9fe", ec="#224", lw=1.4))
    txt(ax, 12, 270, "SCHEDA DI DISTRIBUZIONE (33,5 x 58 mm: Pololu al primo piano, INA219 e shifter al secondo, driver cicalino e I2C sul retro)", 8, fontweight="bold", va="center")
    # 48 V -> Pololu
    box(ax, 14, 222, 36, 24, "48 V +  (fusibile 2 A)\n48 V -\nAWG22, 250 mm\nda camino", fc="#fde8e8", fs=6.6)
    box(ax, 70, 236, 52, 20, "Pololu D42V55F5\nVIN 5-60 V  ->  5 V", fc="#fff", fs=7)
    box(ax, 70, 205, 52, 20, "Pololu D42V55F6  *\nVIN 6-60 V  ->  6 V", fc="#fff", fs=7)
    filo(ax, [(50, 240), (60, 240), (60, 246), (70, 246)], R, 1.8)
    filo(ax, [(60, 240), (60, 215), (70, 215)], R, 1.8)
    # rail 5 V  (x=140, da y 246 a y 205)
    filo(ax, [(122, 246), (140, 246), (140, 205)], R, 2.4)
    txt(ax, 124, 250, "rail 5 V", 7, color=R)
    for yy, s in [(244, "Pi pin 2 e pin 4: 2 x AWG20, 120 mm"), (235, "Uno 5V: AWG26, 390 mm (Dupont)"),
                  (226, "AMT22 sterzo 5V: AWG26, 250 mm"), (217, "AMT22 ruota 5V: AWG26, 250 mm"),
                  (208, "driver cicalino: cicalino + (5 V)")]:
        filo(ax, [(140, yy), (150, yy)], R, 1.3)
        txt(ax, 152, yy, s, 6.6, va="center")
    # rail 6 V
    filo(ax, [(122, 215), (130, 215), (130, 189), (150, 189)], PW, 2.4)
    txt(ax, 124, 200, "rail 6 V", 7, color=PW, rotation=90, va="center")
    box(ax, 150, 178, 52, 22, "INA219 (0x40, shunt 0,1 ohm)\nVIN+ <- 6 V      VIN- -> servo +\nVCC 3V3, GND, SDA, SCL", fc="#fff", fs=6.3)
    filo(ax, [(202, 189), (230, 189)], PW, 2.2)
    txt(ax, 232, 192, "-> servo +6V (camino, AWG22, 250 mm)", 6.6, va="center")
    txt(ax, 232, 185, "INA219 fondo scala 3,2 A: in stallo satura", 6.0, va="center", color="#555")
    filo(ax, [(130, 189), (130, 168), (230, 168)], PW, 1.3)
    txt(ax, 160, 171, "6 V anche all'HV dello shifter", 6.2, color=PW)
    box(ax, 230, 156, 64, 24, "SHIFTER BSS138 (4 canali)\nLV = 3V3 (pin 1)   HV = 6 V\nLV1 <- GPIO12 (pin 32)\nHV1 -> servo segnale", fc="#fff", fs=6.4)
    filo(ax, [(294, 168), (306, 168)], PW, 1.6)
    txt(ax, 308, 168, "servo segnale PWM 6 V\n(AWG26, 250 mm)", 6.3, va="center")
    # GND comune in basso
    filo(ax, [(14, 148), (404, 148)], N, 1.8)
    txt(ax, 14, 152, "GND comune: Pi pin 6 (AWG20) e pin 34 (AWG20, 170 mm), 48 V -, 6 V -, Uno GND (AWG26, 390 mm), GND degli encoder, shifter, INA219, emettitore 2N2222", 6.3, color=N)
    # I2C
    txt(ax, 300, 265, "BUS I2C (retro scheda)", 7.2, fontweight="bold")
    filo(ax, [(300, 259), (408, 259)], B, 2.0)
    filo(ax, [(300, 254), (408, 254)], Y, 2.0)
    txt(ax, 409, 259, "SDA", 6, color=B, va="center", ha="right", bbox=dict(fc="white", ec="none", pad=0.3))
    txt(ax, 409, 254, "SCL", 6, color="#9a7d00", va="center", ha="right", bbox=dict(fc="white", ec="none", pad=0.3))
    for xs, s in [(306, "Pi pin 3 / pin 5\nAWG26, 120 mm"), (340, "INA219\n(sulla scheda)"), (374, "IMU LSM6DS3TR-C 0x6A\nAWG26, 80 mm")]:
        filo(ax, [(xs + 4, 259), (xs + 4, 244)], B, 1.0)
        filo(ax, [(xs + 8, 254), (xs + 8, 244)], Y, 1.0)
        txt(ax, xs, 240, s, 6.0, va="top")
    filo(ax, [(300, 222), (408, 222)], V3, 1.8)
    txt(ax, 300, 226, "3V3: Pi pin 1 (AWG26, 120 mm) -> INA219 VCC, IMU VCC, LV shifter", 6.3, color="#c25f00")
    txt(ax, 300, 216, "pull-up SDA/SCL esterni: " + DV, 6.3)
    box(ax, 300, 182, 108, 30, "DRIVER CICALINO (retro scheda)\nGPIO26 (pin 37, AWG26 170 mm) -> 1k -> base 2N2222\nemettitore GND, collettore -> cicalino - (80 mm)\ncicalino + -> 5 V;  diodo di ricircolo: " + DV,
        fc="#fff", fs=6.2)
    txt(ax, 14, 144.5, "* 6 V: in MONTAGGIO v12/v13 il Pololu 6 V e' sulla scheda; COMPONENTI.md 2.5 lo metteva fuori dal case (scatola di potenza). Discordanza: " + DV
        + ". Con il 6 V fuori, a monte dell'INA219 cambia solo la sorgente (6 V + GND dal camino).", 5.9)

    # ---------- Uno ----------
    ax.add_patch(Rectangle((8, 6), 404, 132, fc="#faf5fd", ec="#424", lw=1.4))
    txt(ax, 12, 134, "ARDUINO UNO R3  (sketch amt22_dual_uno v2, 500000 baud; pin dal file .ino)", 8, fontweight="bold", va="center")
    box(ax, 150, 24, 86, 100, "UNO R3\n\nD0 RX\nD1 TX\nRESET\n5V\nGND\n\nD13 SCLK\nD12 MISO\nD2 MOSI\nD11 CS sterzo\nD10 CS ruota", fc="#fff", fs=6.8)
    box(ax, 14, 64, 46, 62, "RASPBERRY PI 5\n\npin 7  GPIO4 TX2\npin 29 GPIO5 RX2\npin 31 GPIO6\n\n(logica 3,3 V)", fc="#e2f1e2", fs=6.6)
    # pin 29 <- D1 con partitore
    y = 118
    filo(ax, [(60, y), (150, y)], COLORE["RX"][0], 1.6)
    box(ax, 120, y - 3, 16, 6, "R 1k", fc="#fff", fs=6.4)
    filo(ax, [(84, y), (84, y - 6)], COLORE["RX"][0], 1.2)
    box(ax, 78, y - 14, 12, 8, "R 2k", fc="#fff", fs=6.2)
    filo(ax, [(84, y - 14), (84, y - 18)], N, 1.4)
    txt(ax, 86, y - 19, "GND", 5.8, color=N)
    txt(ax, 62, y + 2.5, "pin 29 (AWG26, 230 mm)  <-  D1 TX", 6.2)
    txt(ax, 96, y - 5.5, f"partitore: 5 V x 2k/3k = {5*2/3:.2f} V", 6.2, color="#c00")
    # reset
    y = 92
    filo(ax, [(60, y), (150, y)], COLORE["GPIO"][0], 1.6)
    box(ax, 120, y - 3, 22, 6, "1N4148", fc="#fff", fs=6.4)
    txt(ax, 62, y + 2.5, "pin 31 (AWG26, 250 mm)  ->  RESET", 6.2)
    txt(ax, 96, y - 5.5, "1N4148: catodo al Pi", 6.2, color="#c00")
    # D0
    y = 78
    filo(ax, [(60, y), (150, y)], COLORE["TX"][0], 1.6)
    box(ax, 120, y - 3, 22, 6, "1N4148", fc="#fff", fs=6.4)
    txt(ax, 62, y + 2.5, "pin 7 (AWG26, 270 mm)  ->  D0 RX", 6.2)
    txt(ax, 96, y - 5.5, "1N4148: catodo al Pi  (NUOVO v13)", 6.2, color="#c00", fontweight="bold")
    # 5V GND
    filo(ax, [(150, 52), (110, 52)], R, 1.6)
    filo(ax, [(150, 46), (110, 46)], N, 1.6)
    txt(ax, 108, 52, "5V dalla scheda (AWG26, 390 mm)", 6.2, ha="right", va="center", color=R)
    txt(ax, 108, 46, "GND dalla scheda (AWG26, 390 mm)", 6.2, ha="right", va="center", color=N)
    note = ("Pi a 0 -> D0 ~0,7 V; Pi a 1 -> diodo chiuso, D0 alto (1k verso il 16U2 dell'Uno).\n"
            "GPIO6 a riposo alto/alta impedenza: basso 100 ms = reset.\n"
            "Spine Dupont sull'Uno: D0+D1 (2 poli), RESET, 5V, GND. Partitore e 2 diodi nella\n"
            "guaina vicino al Pi. Nessun 5 V entra in un pin del Pi.")
    txt(ax, 14, 36, note, 6.0, va="top", linespacing=1.35)
    # AMT22
    pin_names = ["5V", "GND", "SCLK", "MISO", "MOSI", "CS"]
    y_ster = [120, 115, 110, 105, 100, 95]
    y_ruo = [58, 53, 48, 43, 38, 33]
    for nome, ys, y0, h in [("AMT22 STERZO (piantone)", y_ster, 88, 40), ("AMT22 RUOTA", y_ruo, 26, 40)]:
        box(ax, 330, y0, 76, h, "", fc="#fff")
        txt(ax, 368, y0 + h - 2, nome, 6.6, ha="center", va="top", fontweight="bold")
        for pn, yy in zip(pin_names, ys):
            txt(ax, 334, yy, pn, 6.2, va="center")
        txt(ax, 368, ys[-1] - 6, "cavo schermato, CLIK-Mate 6 vie", 5.6, ha="center", color="#444")
    # SPI: Uno -> canali
    uno_y = {"SCLK": 120, "MISO": 112, "MOSI": 104}
    canale = {"SCLK": 276, "MISO": 268, "MOSI": 260}
    colp = {"SCLK": COLORE["GPIO"][0], "MISO": COLORE["TX"][0], "MOSI": PW}
    for k in ("SCLK", "MISO", "MOSI"):
        iy = pin_names.index(k)
        c = colp[k]
        filo(ax, [(236, uno_y[k]), (canale[k], uno_y[k]), (canale[k], y_ruo[iy]), (330, y_ruo[iy])], c, 1.3)
        filo(ax, [(canale[k], y_ster[iy]), (330, y_ster[iy])], c, 1.3)
        ax.add_patch(Circle((canale[k], y_ster[iy]), 0.9, color=c, zorder=4))
        txt(ax, 238, uno_y[k] + 2, {"SCLK": "D13 SCLK", "MISO": "D12 MISO", "MOSI": "D2 MOSI"}[k] + " (condiviso, AWG26 170/200 mm)", 5.9)
    CSC = COLORE["SCL"][0]
    filo(ax, [(236, 95), (330, 95)], CSC, 1.3)
    txt(ax, 238, 97, "D11 CS sterzo (AWG26, 170 mm)", 5.9)
    filo(ax, [(236, 33), (330, 33)], CSC, 1.3)
    txt(ax, 238, 35, "D10 CS ruota (AWG26, 170 mm)", 5.9)
    # 5V / GND encoder dalla scheda
    for ys in (y_ster, y_ruo):
        filo(ax, [(322, ys[0]), (330, ys[0])], R, 1.5)
        filo(ax, [(322, ys[1]), (330, ys[1])], N, 1.5)
        txt(ax, 321, (ys[0] + ys[1]) / 2, "5V, GND dalla scheda\n(AWG26, 250 mm)", 5.6, ha="right", va="center", color=R)
    txt(ax, 150, 10, "Verifica pin: lo sketch dice CS sterzo D11, MOSI D2, CS ruota D10 (la vecchia memoria scambiava CS e MOSI): controllare sul pezzo col .ino davanti [V].", 6.0)
    pdf.savefig(fig)
    plt.close(fig)


# ---------------- pagina 4: tabella fili + componenti ----------------
COMPONENTI_P4 = [
    ("Raspberry Pi 5", "1", "dentro", "alimentato dai pin 2/4; dissipatore (modello " + DV + ")"),
    ("Arduino Uno R3 (sketch amt22_dual_uno v2)", "1", "dentro", "gia' esistente"),
    ("Camera OV9281 Inno-Maker CAM-MIPI9281RAW V2 + flat 15->22 pin", "2 + 2", "dentro (coperchio)", "flat ~11 e ~15 cm: lunghezza " + DV),
    ("Pololu D42V55F5 (5 V)", "1", "scheda", "serigrafia del pezzo montato: " + DV),
    ("Pololu D42V55F6 (6 V servo)", "1", "scheda (v13)", "o fuori dal case (COMPONENTI): " + DV),
    ("INA219 (0x40, shunt 0,1 ohm)", "1", "scheda, secondo piano", "marca " + DV),
    ("Level shifter BSS138, 4 canali", "1", "scheda, secondo piano", "BOM #23"),
    ("Driver cicalino 2N2222 + 1 kohm", "1", "retro scheda", "BOM #22"),
    ("Cicalino", "1", "sul fondo, dietro la scheda", "modello " + DV),
    ("IMU LSM6DS3TR-C (Adafruit 4503), 0x6A", "1", "dietro la scheda", "scelta/spesa a Daniele"),
    ("GPS NEO-M10 (modulo)", "1", "piastrina GPS", "modulo " + DV),
    ("LED KY-016 (RGB)", "1", "a (80;45)", ""),
    ("Partitore: resistenza 1 kohm + 2 kohm", "1 + 1", "guaina vicino al Pi", "potenza/tipo " + DV),
    ("Diodo 1N4148", "2", "guaina vicino al Pi", "reset (pin 31) e D0 (pin 7)"),
    ("Resistenza 100 ohm (UART BBS02)", "2", "guaina", "una su TX (pin 27), una su RX (pin 28): uart_bbs02_001.md"),
    ("Fusibile 2 A + portafusibile >= 63 V DC", "1", "lato 48 V", ""),
    ("Servo freno SER0062 (DFRobot)", "1", "fuori, sul freno", "BOM vecchia: PDI-6221MG, leggere etichetta"),
    ("VESC sterzo (Flipsky FSESC 6.x) + motore sterzo", "1 + 1", "fuori", "modello preciso " + DV),
    ("VESC BBS02 (Flipsky Mini 6.7 Pro) + motore Bafang BBS02", "1 + 1", "fuori", "PAS su ADC1/2"),
    ("AMT22 encoder (sterzo, ruota)", "2", "fuori", "cavo LiYCY 6x2x0,25"),
    ("Master switch + LED anello", "1", "manubrio", "resistenza LED: " + DV),
    ("Batteria 13S 48 V", "1", "bici", ""),
    ("Viti: M2,5 (IMU 2, Pi 4), M3 (Uno 4), M2 (scheda 3, GPS 2) = 15", "15", "dentro", "lunghezze " + DV),
]


def pagina4(pdf, ok):
    fig, ax = nuova_pagina("4 - Tabella di tutti i fili e componenti",
                           f"Fonte: {os.path.basename(SORGENTE)} ({len(FILI)} fili). Taglio = percorso x 1,15 + 40 mm (IMU e cicalino 80 mm per la manovra). "
                           "Colore = proposta. Connettore: dalle fonti, altrimenti " + DV + ".", 4, ok)
    meta = (len(FILI) + 1) // 2
    cols = [(8, 6, "n"), (14, 70, "filo / segnale"), (84, 40, "da -> a"), (124, 9, "AWG"), (133, 9, "mm"),
            (142, 22, "col."), ]
    # due metà affiancate: ogni metà 202 mm
    def tab(x0, lista, start):
        ys = 273
        ax.text(x0 + 1, ys, "n", fontsize=6.4, fontweight="bold")
        ax.text(x0 + 7, ys, "filo / segnale", fontsize=6.4, fontweight="bold")
        ax.text(x0 + 70, ys, "da -> a", fontsize=6.4, fontweight="bold")
        ax.text(x0 + 113, ys, "AWG", fontsize=6.4, fontweight="bold")
        ax.text(x0 + 122, ys, "mm", fontsize=6.4, fontweight="bold")
        ax.text(x0 + 132, ys, "col. (prop.)", fontsize=6.4, fontweight="bold")
        ax.text(x0 + 150, ys, "connettore", fontsize=6.4, fontweight="bold")
        ax.plot([x0, x0 + 202], [ys - 2, ys - 2], color="#444", lw=0.6)
        y = ys - 6
        for i, f in enumerate(lista):
            if i % 2 == 0:
                ax.add_patch(Rectangle((x0, y - 2.3), 202, 4.6, fc="#f4f4f4", ec="none", zorder=0))
            cat = colore_filo(f)
            ax.text(x0 + 1, y, str(start + i), fontsize=5.8, va="center")
            ax.text(x0 + 7, y, f["filo"][:64], fontsize=5.5, va="center")
            ax.text(x0 + 70, y, f"{f['da']} -> {f['a']}"[:45], fontsize=5.5, va="center")
            ax.text(x0 + 113, y, str(f["awg"]), fontsize=5.8, va="center")
            ax.text(x0 + 122, y, str(f["mm"]), fontsize=5.8, va="center")
            ax.add_patch(Rectangle((x0 + 132, y - 1.3), 3.5, 2.6, fc=COLORE[cat][0], ec="#222", lw=0.4))
            ax.text(x0 + 136.5, y, COLORE[cat][1][:9], fontsize=5.2, va="center")
            ax.text(x0 + 150, y, connettore(f)[:56], fontsize=4.9, va="center")
            y -= 4.7
    tab(8, FILI[:meta], 1)
    tab(212, FILI[meta:], meta + 1)
    tot = {20: 0, 22: 0, 26: 0}
    for f in FILI:
        tot[f["awg"]] += f["mm"]
    ax.text(8, 129.5, f"Totale {len(FILI)} fili: 20 AWG {tot[20]/1000:.2f} m, 22 AWG {tot[22]/1000:.2f} m, 26 AWG {tot[26]/1000:.2f} m (somma dei tagli). "
                    f"Dal file: {TOTALE_RIGA.replace('Totale: ', '')}", fontsize=7, va="center", fontweight="bold")
    ax.plot([8, W - 8], [125.5, 125.5], color="#444", lw=0.6)
    ax.text(8, 121, "ELENCO COMPONENTI (sintesi: l'elenco completo con modelli e da comprare e' in ELENCO_COMPONENTI_001_v13.pdf)", fontsize=7.5, fontweight="bold", va="center")
    y = 114
    h = (len(COMPONENTI_P4) + 1) // 2
    for k, (nome, q, dove, nota) in enumerate(COMPONENTI_P4):
        xx = 8 if k < h else 212
        yy = y - (k % h) * 4.7
        ax.text(xx, yy, f"{nome}"[:62], fontsize=5.7, va="center")
        ax.text(xx + 118, yy, f"x{q}", fontsize=5.7, va="center")
        ax.text(xx + 130, yy, f"{dove}"[:30], fontsize=5.3, va="center")
        ax.text(xx + 158, yy, f"{nota}"[:46], fontsize=5.0, va="center", color="#444")
    ax.text(8, 12, "Viti del case: 15 (IMU 2 x M2,5x6, Pi 4 x M2,5, Uno 4 x M3, scheda 3 x M2, GPS 2 x M2x6); inserti: numero " + DV + ".", fontsize=6.4)
    pdf.savefig(fig)
    plt.close(fig)


def main():
    esiti, ok = esegui_controlli()
    with PdfPages(PDF_OUT) as pdf:
        pagina1(pdf, ok)
        pagina2(pdf, ok)
        pagina3(pdf, ok)
        pagina4(pdf, ok)
        d = pdf.infodict()
        d["Title"] = "Schema di cablaggio Asmile #001 case v13"
    print(f"Sorgente fili: {SORGENTE} ({VERSIONE_LUNGHEZZE}); {len(FILI)} fili")
    print("ESITO CONTROLLI")
    for nome, okc, err, det in esiti:
        print(f"  [{'OK' if okc else 'ROSSO'}] {nome}" + (f"  -- {det}" if det else ""))
        for e in err:
            print("       -", e)
    print("TUTTO VERDE" if ok else "CONTROLLO ROSSO")
    print("PDF:", PDF_OUT)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
