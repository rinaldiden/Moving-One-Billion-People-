#!/usr/bin/env python3
"""Elenco di tutti i componenti di Asmile #001 col case nuovo v13 -> ELENCO_COMPONENTI_001_v13.pdf + .md
Fonti: MONTAGGIO_v13.md, COMPONENTI.md, VERIFICA_DENTRO.md, PROSSIMO_INTERVENTO_HW_001.md, acquisti/20261230_cavi_inserti/SCELTA.md.
Non nelle fonti = [DA VERIFICARE]. Uso: ~/.asmile_depth_venv/bin/python elenco_componenti.py
Le quantita' dei fili vengono da schema_cablaggio.py (stessa tabella del MONTAGGIO)."""
import os
import sys
import textwrap

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle
import schema_cablaggio as sc

DV = sc.DV
AQUI = sc.AQUI
G, C, S, ST, V = "GIA' C'E'", "DA COMPRARE", "DA STAMPARE", "DA COSTRUIRE", "DA VERIFICARE"

tot = {20: 0, 22: 0, 26: 0}
n_fili = {20: 0, 22: 0, 26: 0}
for f in sc.FILI:
    tot[f["awg"]] += f["mm"]
    n_fili[f["awg"]] += 1
m = {k: tot[k] / 1000 for k in tot}

# (sezione, componente, modello esatto, qta, dove, stato, note/fonte)
R = [
 ("DENTRO IL CASE", "Computer", "Raspberry Pi 5", "1", "dentro, PCB a X -73..12", G, "alimentato dai pin 2/4, non dalla USB-C"),
 ("DENTRO IL CASE", "Dissipatore del Pi", DV, "1", "sul Pi", V, "il disegno parte dal Pi col dissipatore montato (COMPONENTI 2.1)"),
 ("DENTRO IL CASE", "Scheda encoder", "Arduino Uno R3, sketch amt22_dual_uno v2 (2026-11-07 t_us)", "1", "dentro, 4 viti M3", G, "nessun firmware nuovo; oggi su ttyACM0, col case nuovo su ttyAMA2"),
 ("DENTRO IL CASE", "Camera", "Inno-Maker CAM-MIPI9281RAW V2 (OV9281 mono)", "2", "coperchio", G, "baseline 200 mm; montaggio e calibrazione da rifare nel case"),
 ("DENTRO IL CASE", "Flat camera", "15 -> 22 pin, 0,5 mm (circa 11 cm sinistra, 15 cm destra)", "2", "Pi <-> camere", V, "lunghezza da misurare; se quelli che hai sono diversi serve comprarli (MONTAGGIO da misurare a mano)"),
 ("DENTRO IL CASE", "Convertitore 5 V", "Pololu D42V55F5 (#5571), 25,4 x 25,4 x 9 mm, Vin 5-60 V", "1", "scheda di distribuzione, primo piano", V, "serigrafia del pezzo montato su #001 da leggere: se D24V va sostituito (Vin max 38 V < 54,6 V)"),
 ("DENTRO IL CASE", "Convertitore 6 V servo", "Pololu D42V55F6 (#5573), Vin 6-60 V, 5,5 A", "1", "scheda (v12/v13) o scatola di potenza (COMPONENTI 2.5)", V, "discordanza fra le fonti su dove sta"),
 ("DENTRO IL CASE", "Sensore corrente servo", "INA219 breakout 0x40, shunt 0,1 ohm (marca non nota)", "1", "scheda, secondo piano", G, "fondo scala 3,2 A; marca " + DV),
 ("DENTRO IL CASE", "Level shifter servo", "modulo 4 canali BSS138 (BOM #23)", "1", "scheda, secondo piano", G, "LV 3V3, HV 6 V, canale 1 = GPIO12; modello " + DV),
 ("DENTRO IL CASE", "Driver cicalino", "transistor 2N2222 + resistenza 1 kohm (BOM #22)", "1 + 1", "retro della scheda", G, "GPIO26; diodo di ricircolo: " + DV),
 ("DENTRO IL CASE", "Cicalino", "modello " + DV, "1", "sul fondo dietro la scheda, suono in basso", G, "oggi pilotato da GPIO4, dal case v12 da GPIO26"),
 ("DENTRO IL CASE", "IMU", "Adafruit LSM6DS3TR-C #4503 (0x6A), 25,3 x 17,8 x 4,6 mm", "1", "parete di fondo dietro la scheda, 2 viti M2,5", C, "proposta: modulo e spesa decisi da Daniele (14,57 EUR Robot-Italy / 9,95 USD Adafruit, da PROPOSTA guardiano_c6). Vecchia: MPU6050 GY-521 0x68"),
 ("DENTRO IL CASE", "GPS", "u-blox NEO-M10 (modulo/breakout " + DV + ")", "1", "piastrina GPS, 2 fascette", G, "UART3 ttyAMA3 38400"),
 ("DENTRO IL CASE", "LED di stato", "KY-016 RGB", "1", "a (80; 45)", V, "presente su #001? " + DV),
 ("DENTRO IL CASE", "Scheda di distribuzione", "millefori/PCB 33,5 x 58 mm, due piani + retro, piazzole per i fili", "1", "a sinistra del Pi, 3 viti M2", ST, "da costruire (F-41); stato " + DV),
 ("DENTRO IL CASE", "Partitore seriale", "resistenza 1 kohm + resistenza 2 kohm", "1 + 1", "guaina vicino al Pi", V, "potenza/tipo " + DV + "; 5 V x 2/3 = 3,33 V"),
 ("DENTRO IL CASE", "Diodo", "1N4148 (catodo verso il Pi)", "2", "guaina vicino al Pi", V, "uno sul RESET (pin 31), uno su D0 (pin 7, novita' v13)"),
 ("DENTRO IL CASE", "Resistenza UART BBS02", "100 ohm", "2", "guaina, verso il VESC BBS02", V, "una su TX (pin 27), una su RX (pin 28), da uart_bbs02_001.md; tipo/potenza " + DV),
 ("DENTRO IL CASE", "Fusibile", "2 A, lato 48 V", "1", "prima della scheda", C, "non esiste oggi (COMPONENTI 2.3)"),
 ("DENTRO IL CASE", "Portafusibile", "per >= 63 V DC", "1", "lato 48 V", C, "modello " + DV),
 ("DENTRO IL CASE", "TVS sui 48 V (opzionale)", "tensione di lavoro >= 58 V", "0 o 1", "ingresso 48 V", V, "serve solo se il picco misurato supera 55 V"),
 ("DENTRO IL CASE", "Spine Dupont", "sull'Uno: D0+D1 (2 poli), RESET, 5V, GND; D13, D12, D11, D10, D2", DV, "Uno", V, "numero e tipo di spine " + DV),
 ("DENTRO IL CASE", "Morsetti/piazzole", "piazzole sulla scheda; morsetti a vite per 48 V e servo", DV, "scheda / camino", V, "modello " + DV),
 ("DENTRO IL CASE", "Viti M2,5 x 6", "IMU 2 + Pi 4", "6", "dentro", V, "lunghezza delle 4 del Pi " + DV),
 ("DENTRO IL CASE", "Viti M3", "Uno", "4", "dentro", V, "lunghezza " + DV),
 ("DENTRO IL CASE", "Viti M2", "scheda di distribuzione 3 + piastrina GPS 2 (M2 x 6)", "5", "dentro", V, "lunghezza delle 3 della scheda " + DV),
 ("DENTRO IL CASE", "Viti di chiusura coperchio", "M3 con inserti in ottone (COMPONENTI)", DV, "coperchio", V, "numero " + DV),
 ("DENTRO IL CASE", "Inserti in ottone", "M2 / M2,5 / M3", DV, "colonnine, IMU, coperchio", C, "SCELTA.md 30/12: kit 300 pz viti 9,99 EUR Amazon, oppure 400 pz inserti 3,63 EUR AliExpress; NON comprato"),
 ("DENTRO IL CASE", "Colonnine e distanziali", "colonnine Pi a X -69,5/-11,5; distanziali sopra i Pololu", DV, "Pi, scheda", V, "parte delle stampe o acquistati: " + DV),
 ("DENTRO IL CASE", "Guscio: retro, fronte, piastrina GPS v2", "stampa_v13 (STL/STEP, guscio = v12)", "3 pezzi", "case", S, "stampati? " + DV),
 ("DENTRO IL CASE", "Cavo 20 AWG", "silicone, per 5 V e GND del Pi", f"{n_fili[20]} fili, {m[20]:.2f} m", "pin 2, 4, 6, 34", V, "somma dei tagli; scorta " + DV),
 ("DENTRO IL CASE", "Cavo 22 AWG", "silicone, 48 V e servo", f"{n_fili[22]} fili, {m[22]:.2f} m", "camino -> scheda", C, "SCELTA.md: HuaSheng 22 AWG 6 colori x 10 m, 15,99 EUR Amazon B0F892PSQK; NON comprato"),
 ("DENTRO IL CASE", "Cavo 26 AWG", "segnali, Dupont, IMU, I2C, UART", f"{n_fili[26]} fili, {m[26]:.2f} m", "ovunque", V, "somma dei tagli; AWG26 in casa " + DV),
 ("FUORI DAL CASE", "Batteria", "13S, 48 V nominali (54,6 V carica)", "1", "bici", G, ""),
 ("FUORI DAL CASE", "Servo freno", "DFRobot SER0062 (la BOM vecchia dice PDI-6221MG: leggere l'etichetta)", "1", "sul freno", G, "PWM 50 Hz, limite 50 gradi"),
 ("FUORI DAL CASE", "VESC sterzo", "Flipsky FSESC famiglia 6.x (modello preciso " + DV + ")", "1", "scatola vicino al motore sterzo", G, "UART0 3,3 V"),
 ("FUORI DAL CASE", "Motore sterzo", "modello " + DV, "1", "sterzo", G, "limiti 60/35/80 A"),
 ("FUORI DAL CASE", "VESC BBS02", "Flipsky Mini 6.7 Pro (PROSSIMO_INTERVENTO voce 4)", "1", "bici", V, "UART1 al Pi; PAS su ADC1/ADC2; in bici oggi o da comprare? " + DV),
 ("FUORI DAL CASE", "Motore", "Bafang BBS02", "1", "bici", G, ""),
 ("FUORI DAL CASE", "Sensore PAS", "quello del Bafang, alimentato a 3,3 V", "1", "bici", G, "pin ADC1/ADC2 del VESC"),
 ("FUORI DAL CASE", "Encoder sterzo", "CUI/Same Sky AMT22 (12 bit SPI)", "1", "piantone", G, ""),
 ("FUORI DAL CASE", "Encoder ruota", "AMT22", "1", "ruota", G, "0,3374 m/giro"),
 ("FUORI DAL CASE", "Cavo encoder", "LAPP UNITRONIC LiYCY 6x2x0,25 schermato", DV, "encoder -> case", V, "metri " + DV),
 ("FUORI DAL CASE", "Connettori encoder", "Molex CLIK-Mate 502578-0600 + terminali 502579-0000", "2 + 12", "lato encoder", V, "quantita' dalla memoria encoder ruota; " + DV),
 ("FUORI DAL CASE", "Master switch", "interruttore a contatto + LED anello", "1", "manubrio", G, "GPIO17 (contatto), GPIO27 (LED); resistenza LED " + DV),
 ("FUORI DAL CASE", "Connettori VESC/master verso il case", "JST-GH/PH 3-4 poli (COMPONENTI 4)", DV, "case", V, "scelta e quantita' " + DV),
 ("FUORI DAL CASE", "Passacavi / pressacavi", "sul fondo del case (camino a X 16..33)", DV, "guscio", V, "a misura del guscio: " + DV),
]

def md():
    out = ["# Elenco componenti Asmile #001 col case nuovo v13 (01/01/2027)", "",
           "Fonti: `MONTAGGIO_v13.md`, `COMPONENTI.md`, `VERIFICA_DENTRO.md`, `PROSSIMO_INTERVENTO_HW_001.md`, `acquisti/20261230_cavi_inserti/SCELTA.md`.",
           "Quello che non e' nelle fonti e' [DA VERIFICARE]. Stato: GIA' C'E' = dalle fonti e' gia' su #001 o in casa; DA COMPRARE = non comprato; DA STAMPARE/COSTRUIRE = da fare.", "",
           "| # | zona | componente | modello esatto | q.ta | dove | stato | note / fonte |", "|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(R, 1):
        out.append(f"| {i} | {r[0].lower()} | {r[1]} | {r[2]} | {r[3]} | {r[4]} | **{r[5]}** | {r[6]} |")
    out += ["", f"Fili: {len(sc.FILI)} fili da MONTAGGIO_v13 (20 AWG {m[20]:.2f} m, 22 AWG {m[22]:.2f} m, 26 AWG {m[26]:.2f} m: somma dei tagli, senza scorta).",
            "Fili dei VESC di potenza (48 V ai VESC), cavi fasi, cavo servo e cavo batteria non sono nelle tabelle del MONTAGGIO: " + DV + ".", ""]
    return "\n".join(out)


def pdf():
    W, H = 11.69, 8.27
    wcol = [6, 30, 62, 12, 36, 24, 90]  # mm... in unita' di 0..297
    head = ["#", "componente", "modello esatto", "q.ta", "dove", "stato", "note / fonte"]
    xs = [8]
    for w in wcol[:-1]:
        xs.append(xs[-1] + w)
    wrapw = [4, 24, 50, 10, 30, 18, 80]
    pages, cur, h = [], [], 0
    HMAX = 186
    for i, r in enumerate(R, 1):
        cells = [str(i), r[1], r[2], r[3], r[4], r[5], r[6]]
        lines = [textwrap.wrap(c, wrapw[k]) or [""] for k, c in enumerate(cells)]
        nl = max(len(l) for l in lines)
        hh = nl * 3.0 + 1.6
        if h + hh > HMAX:
            pages.append(cur)
            cur, h = [], 0
        cur.append((r[0], lines, hh, r[5]))
        h += hh
    pages.append(cur)
    colstato = {G: "#d8f0d8", C: "#ffd9d9", S: "#fff0c2", ST: "#fff0c2", V: "#e8e8e8"}
    with PdfPages(os.path.join(AQUI, "ELENCO_COMPONENTI_001_v13.pdf")) as pp:
        for pn, pg in enumerate(pages, 1):
            fig = plt.figure(figsize=(W, H))
            ax = fig.add_axes([0, 0, 1, 1])
            ax.set_xlim(0, 297)
            ax.set_ylim(0, 210)
            ax.axis("off")
            ax.text(8, 203, "Asmile #001 - elenco componenti, case nuovo v13", fontsize=13, fontweight="bold", va="center")
            ax.text(289, 203, f"01/01/2027 - pag. {pn}/{len(pages)}", fontsize=7, ha="right", va="center")
            ax.text(8, 197.5, "Stato: GIA' C'E' (dalle fonti) | DA COMPRARE | DA STAMPARE/COSTRUIRE | DA VERIFICARE (non nelle fonti, mai inventato). Fonti: MONTAGGIO_v13, COMPONENTI, VERIFICA_DENTRO, SCELTA cavi/inserti.",
                    fontsize=6, va="center", color="#444")
            y = 192
            for k, t in enumerate(head):
                ax.text(xs[k] + 0.5, y, t, fontsize=6.5, fontweight="bold", va="center")
            ax.plot([8, 289], [y - 2, y - 2], color="#333", lw=0.7)
            y -= 3
            zona_prec = None
            for zona, lines, hh, stato in pg:
                if zona != zona_prec:
                    ax.text(8, y - 2, zona, fontsize=6.5, fontweight="bold", color="#224", va="center")
                    y -= 4
                    zona_prec = zona
                ax.add_patch(Rectangle((8, y - hh + 0.4), 281, hh - 0.4, fc=colstato[stato] if False else "white", ec="#ccc", lw=0.3))
                ax.add_patch(Rectangle((xs[5] - 0.3, y - hh + 0.4), wcol[5], hh - 0.4, fc=colstato[stato], ec="none"))
                for k, l in enumerate(lines):
                    for j, ln in enumerate(l):
                        ax.text(xs[k] + 0.5, y - 2.3 - j * 3.0, ln, fontsize=5.6, va="center",
                                fontweight=("bold" if k == 5 else "normal"))
                y -= hh
            if pn == len(pages):
                ax.text(8, y - 5, f"Fili (MONTAGGIO_v13): {len(sc.FILI)} fili = 20 AWG {m[20]:.2f} m, 22 AWG {m[22]:.2f} m, 26 AWG {m[26]:.2f} m (somma dei tagli, senza scorta). "
                        "48 V ai VESC, fasi motori, cavo servo e cavo batteria: non nelle tabelle, [DA VERIFICARE].", fontsize=6, va="center")
            pp.savefig(fig)
            plt.close(fig)


if __name__ == "__main__":
    open(os.path.join(AQUI, "ELENCO_COMPONENTI_001_v13.md"), "w", encoding="utf-8").write(md())
    pdf()
    print("righe:", len(R), "| DA VERIFICARE:", sum(1 for r in R if r[5] == V), "| DA COMPRARE:", sum(1 for r in R if r[5] == C))
    print("scritti ELENCO_COMPONENTI_001_v13.pdf e .md in", AQUI)
