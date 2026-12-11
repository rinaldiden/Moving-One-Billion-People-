#!/usr/bin/env python3
"""sterzo_asmile.py — v1.2.2 (10/12 sera). Servizio PERSISTENTE che esegue le correzioni di sterzo di Asmile a bordo di #001.

Daniele 10/12: «come hai azionato lo sterzo lo tieni buono e con quell'azionamento prepari le correzioni di asmile a bordo, niente
di nuovo»; «ogni azione di asmile deve essere registrata»; poi: «per lo sterzo il ritardo e' inaccettabile. deve girare qualche ms
dopo che viene comandato».

COME GIRA
  - All'avvio, UNA volta: calib (limiti() dello script provato + coincidenza con l'ultima epoca di config/epoche_sterzo_001.json),
    UART libera (safety_001.uart_libera), encoder ruota e sterzo freschi, apertura della UART. Poi gli stessi controlli IN CONTINUO.
  - Loop SEMPRE vivo a 400 Hz (come lo script): legge l'encoder, a riposo manda SET_CURRENT 0 a 50 Hz (VESC vivo, motore libero),
    telemetria a 40 Hz. Quando arriva una correzione accettata, la corsa parte NELLO STESSO ciclo (niente attesa, niente rilancio):
    il primo SET_CURRENT della corsa esce entro un ciclo (2,5 ms) dalla ricezione.
  - La corsa e' il loop 'vai' dello script di oggi (sterzo_loop_001.CorsaVai: codice estratto, numeri importati dallo script):
    vel 45 gradi encoder/s (= 20 al manubrio), kp 0.4, kd 0.12, imax 30, rampa a jerk, stacco 60 A di fase, BLOCCATO -> mollo,
    limiti software dai finecorsa. A fine corsa: stop() dello script (corrente 0) e si torna a riposo.
  - Canale Asmile -> sterzo: socket Unix a datagrammi (--ingresso, /run/asmile/sterzo.sock o /dev/shm/asmile_sterzo.sock), un
    messaggio JSON per passo di Asmile con t_ms (orologio di camere/hub) e t_mono di invio. Letto a ogni ciclo, senza attese.
  - UART aperta solo se Asmile comanda (--comanda): senza, il servizio e' solo OMBRA (registra) e la porta resta libera.

QUANDO AZIONA (se manca qualcosa: ombra col perche' nel registro; durante una corsa: corrente a zero subito)
  Asmile comanda (--comanda) + /data/asmile_sterzo_ok + /data/asmile_comanda_ok + niente /data/limiter_ombra; master ON;
  Asmile parla (messaggio piu' giovane di 0,5 s); ruota >= 1,0 m/s per partire (< 0,5 m/s ferma); niente Z0; hub, encoder ruota,
  encoder sterzo freschi; VESC che risponde e temperature sotto i limiti dello script; corsa al massimo 2 s; Asmile vivo.

CORREZIONE (episodio): target = posizione all'inizio della richiesta +- gradi (asmile/sterzo.py, tetto 6): richieste ripetute non
si sommano; al massimo 3 corse per episodio, una per target nuovo (>= 0,5 gradi); se lo script molla (BLOCCATO, stacco, superato,
stop) l'episodio non insiste. All'arrivo il manubrio resta libero (corrente 0), come oggi.

REGISTRO (t_ms = CLOCK_MONOTONIC ms = camere e sensor_hub)
  /data/logging/asmile/sterzo_<ora>.jsonl  sterzo_scelta, sterzo_corsa (inizio, ritardo richiesta->primo comando),
                                           sterzo_attuazione (fine: pos, gradi fatti, corrente max, esito, motivo)
  /data/logging/vesc/sterzo_asmile_<ora>.csv          le stesse righe in CSV
  /data/logging/vesc/sterzo_asmile_loop_<ora>.csv     colonne dello script: ogni ciclo durante le corse, 10 Hz a riposo
  /dev/shm/asmile_actuators.log (actuator_log)        ogni SET_CURRENT delle corse + target/esito -> actuators_<sessione>.csv
  /dev/shm/asmile_vesc.json                           telemetria (padrone UART0) -> colonne vesc_* del sensor_hub

Uso: lo lancia Asmile (pi/autonomous/asmile/__main__.py, avvia_sterzo). A mano, solo prova senza motore:
     /usr/bin/python3 sterzo_asmile.py --padre 0          (senza --comanda: niente UART, solo controlli e registro)
"""
import argparse, glob, json, os, signal, socket, sys, threading, time

QUI = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(QUI, "..", ".."))
for _p in (QUI, os.path.join(ROOT, "pi", "sensors"), os.path.join(ROOT, "pi", "autonomous")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

VERSIONE = "1.2.2-persistente"
STERZO_OK = os.environ.get("ASMILE_STERZO_OK", "/data/asmile_sterzo_ok")
COMANDA_OK = os.environ.get("ASMILE_COMANDA_OK", "/data/asmile_comanda_ok")
LIMITER_OMBRA = os.environ.get("ASMILE_LIMITER_OMBRA", "/data/limiter_ombra")
SWITCH_DIR = os.environ.get("ASMILE_SWITCH_DIR", "/data/logging/switch")
VESC_STATO = os.environ.get("ASMILE_VESC_STATO", "/dev/shm/asmile_vesc.json")
DIR_VESC = os.environ.get("ASMILE_DIR_VESC", "/data/logging/vesc")
DIR_REG = os.environ.get("ASMILE_DIR_REG", "/data/logging/asmile")
EPOCHE = os.path.join(ROOT, "config", "epoche_sterzo_001.json")
CORRIDOIO = os.path.join(ROOT, "config", "corridoio_001.json")

PARAMETRI_PROVATI = dict(vel=45.0, kp=0.4, kd=0.12, imax=30.0, ab=(0.2, 0.02))   # 10/12: vai --vel 45 --kp 0.4 --kd 0.12, 8/8 arrivate
SEGNO_VESC = -1          # default --sign dello script: corrente negativa fa SALIRE l'encoder
HZ = 400                 # come lo script
OGNI_TEL = 10            # telemetria 1 ciclo su 10 = 40 Hz (lo script: max(5, hz/40))
OGNI_ZERO = 8            # a riposo SET_CURRENT 0 a 50 Hz: VESC vivo (timeout UART 1 s), motore libero
MUTO_S = 0.5
V_PARTI, V_STOP = 1.0, 0.5
HUB_VECCHIO_S = 0.5
TIMEOUT_CORSA_S = 2.0    # 6 gradi a 20 gradi/s = 0,3 s + rampa; BLOCCATO (0,8 s) e tetto (1 s) dello script vengono prima
SOGLIA_GRADI = 0.5
MAX_CORSE_EPISODIO = 3
FINE_EPISODIO_S = 0.5
PAUSA_S = 0.5
TOLL_CALIB = 30
RIPROVA_HW_S = 5.0


def now_ms():
    return time.monotonic_ns() // 1_000_000


try:
    from actuator_log import log_cmd
except Exception:
    def log_cmd(*a, **k):
        return None


class Reg:
    """registro jsonl (avoid_collision.registro.Registro, come Asmile) + CSV in /data/logging/vesc. Mai un'eccezione."""
    CAMPI = ["t_ms", "cosa", "attivo", "lato", "metri", "gradi", "regola", "target", "pos", "pos_fine", "ritardo_ms", "i_mot_max",
             "i_cmd_max", "esito", "motivo"]

    def __init__(self, stampa=True):
        self.r = self.c = None; self.persi = 0; self.stampa = stampa
        try:
            from avoid_collision.registro import Registro
            self.r = Registro(DIR_REG, "sterzo")
        except Exception as e:
            print(f"[sterzo] registro non aperto: {e!r}", flush=True)
        try:
            os.makedirs(DIR_VESC, exist_ok=True)
            self.c = open(os.path.join(DIR_VESC, time.strftime("sterzo_asmile_%Y%m%d_%H%M%S.csv")), "a", buffering=1)
            self.c.write(",".join(self.CAMPI) + "\n")
        except OSError as e:
            print(f"[sterzo] csv non aperto: {e!r}", flush=True)

    def scrivi(self, cosa, **d):
        d.setdefault("t_ms", now_ms())
        try:
            if self.r is not None:
                self.r.scrivi(cosa, **d)
            if self.c is not None:
                x = dict(d, cosa=cosa)
                self.c.write(",".join(str(x.get(k, "")).replace(",", ";").replace("\n", " ") for k in self.CAMPI) + "\n")
        except Exception:
            self.persi += 1
        if self.stampa:
            print(f"[sterzo] {cosa} {json.dumps(d, default=str)[:400]}", flush=True)


def stato_master():
    """'ON' | 'OFF' | None (non leggibile = come OFF). Ultimo evento boot/switch_on/switch_off del registro dell'interruttore."""
    try:
        boot = open("/proc/sys/kernel/random/boot_id").read()[:8]
        cand = [os.path.join(SWITCH_DIR, f"asmile_switch_{boot}.csv")]       # 11/12 audit B2: nome vero sul Pi
    except OSError:
        cand = sorted(glob.glob(os.path.join(SWITCH_DIR, "asmile_switch_*.csv")), key=os.path.getmtime)[-1:]
    cand.append("/tmp/asmile_switch.csv")
    for p in cand:
        try:
            with open(p, "rb") as f:
                f.seek(0, 2); n = f.tell(); f.seek(max(0, n - 4096))
                righe = f.read().decode(errors="ignore").splitlines()
            for r in reversed(righe):
                c = r.split(",")
                if len(c) >= 3 and c[1] in ("boot", "switch_on", "switch_off"):      # formato vero: timestamp,event,state
                    return "ON" if c[2].strip() == "ON" else "OFF"
        except OSError:
            continue
    return None


class Monitor(threading.Thread):
    """controlli lenti in continuo (letture, mai comandi): sensor_hub 50 Hz (velocita' ruota), file di Daniele, master,
    encoder ruota (5 Hz), padre. Il loop a 400 Hz legge solo la fotografia (lock)."""
    def __init__(self, a, mpc, M):
        super().__init__(daemon=True)
        self.a, self.mpc, self.M = a, mpc, M
        self.lock = threading.Lock()
        self.v_hub = None; self.t_hub = None; self.ruota = []
        self.master = None; self.file_ok = False; self.ruota_ok = False; self.padre_ok = True; self.t_lento = 0.0

    def run(self):
        while True:
            try:
                self.giro()
            except Exception:
                pass
            time.sleep(0.02)

    def giro(self):
        tm = time.monotonic()
        try:
            d = json.load(open(self.a.hub)); t = float(d["t_ms"]) / 1000.0; cum = float(d["enc_wheel_cum"])
            if not self.ruota or t > self.ruota[-1][0]:
                self.ruota.append((t, cum)); self.ruota = [x for x in self.ruota if t - x[0] <= 0.3]
                t0, c0 = self.ruota[0]
                with self.lock:
                    self.t_hub = tm
                    if t > t0 + 0.05:
                        self.v_hub = abs(cum - c0) * self.mpc / (t - t0)
        except (OSError, ValueError, KeyError, TypeError):
            pass
        if tm - self.t_lento >= 0.2:
            self.t_lento = tm
            mst = stato_master()
            ok = os.path.exists(STERZO_OK) and os.path.exists(COMANDA_OK) and not os.path.exists(LIMITER_OMBRA)
            rok = bool(self.M and self.M.wheel()[1])
            with self.lock:
                self.master, self.file_ok, self.ruota_ok = mst, ok, rok
        if self.a.padre and os.getppid() != self.a.padre:
            with self.lock:
                self.padre_ok = False

    def foto(self):
        with self.lock:
            tm = time.monotonic()
            return dict(v_hub=self.v_hub, eta_hub=None if self.t_hub is None else tm - self.t_hub, master=self.master,
                        file_ok=self.file_ok, ruota_ok=self.ruota_ok, padre_ok=self.padre_ok)


class Sterzo:
    def __init__(self, a, stampa=True):
        self.a = a
        self.reg = Reg(stampa)
        try:
            mpc = json.load(open(CORRIDOIO))["m_per_count_ruota"]
        except Exception:
            mpc = 2.1219e-05
        self.M = self.L = None; self.perche_no_hw = None
        try:
            import sterzo_fluido_001_1a5 as M
            import sterzo_loop_001 as L
            self.M, self.L = M, L
        except Exception as e:
            self.perche_no_hw = f"script provato non importabile: {e!r}"[:300]
        self.mon = Monitor(a, mpc, self.M)
        self.lim = None; self.segno_dx = None; self.ser = None; self.t_hw = -1e9
        self.vesc_ok = False; self.q_fail = 0
        self.msg = None; self.t_rx = None; self.n_msg = 0; self.nuovo = False
        self.ep = None; self.t_fine = 0.0; self.n_corse = 0; self.corsa = None; self.info = None
        self._sc_prec = None; self._sc_t = 0.0
        self.loop_csv = None
        self.ritardi = []                                  # (ms richiesta->primo comando, ms richiesta->primo comando != 0)
        self.sock = self.apri_canale()
        if self.M is not None:
            self.controlla_calib()

    # ------------------------------------------------------------------ canale da Asmile
    def apri_canale(self):
        try:
            try:
                os.unlink(self.a.ingresso)
            except FileNotFoundError:
                pass
            s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
            s.bind(self.a.ingresso); os.chmod(self.a.ingresso, 0o660); s.setblocking(False)
            return s
        except OSError as e:
            self.reg.scrivi("errore", motivo=f"canale {self.a.ingresso} non aperto: {e!r}"[:300])
            return None

    def leggi_canale(self, tc):
        if self.sock is None:
            return
        while True:
            try:
                b = self.sock.recv(65536)
            except (BlockingIOError, InterruptedError):
                return
            except OSError:
                return
            try:
                self.msg = json.loads(b); self.t_rx = tc; self.n_msg += 1; self.nuovo = True
            except ValueError:
                pass

    # ------------------------------------------------------------------ calib e hardware (una volta, poi riprova se manca)
    def controlla_calib(self):
        import contextlib, io
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                c, lo, hi, hlo, hhi = self.M.limiti()
            cal = json.load(open(self.M.CAL))
            ep = json.load(open(EPOCHE))["epoche"][-1]
            for k_cal, k_ep in (("encoder_center_raw", "centro"), ("encoder_sx_max_raw", "sx_max"), ("encoder_dx_max_raw", "dx_max")):
                if ep.get(k_ep) is None or abs(int(cal[k_cal]) - int(ep[k_ep])) > TOLL_CALIB:
                    raise ValueError(f"{self.M.CAL} {k_cal}={cal.get(k_cal)} diverso dall'epoca {ep.get('dal')} {k_ep}={ep.get(k_ep)}")
            if ep.get("sale_verso") not in ("DX", "SX"):
                raise ValueError("epoca senza sale_verso")
            self.segno_dx = 1 if ep["sale_verso"] == "DX" else -1
            self.lim = dict(centro=c, lo=lo, hi=hi, hard_lo=hlo, hard_hi=hhi, epoca=ep.get("dal"))
            self.reg.scrivi("sterzo_calib", ok=True, **self.lim, sale_verso=ep["sale_verso"], script=buf.getvalue().strip()[-300:])
        except SystemExit as e:
            self.lim = None; self.reg.scrivi("sterzo_calib", ok=False, motivo=f"calib rifiutata dallo script: {e.code}"[:300])
        except Exception as e:
            self.lim = None; self.reg.scrivi("sterzo_calib", ok=False, motivo=f"calib: {e!r}"[:300])

    def apri_hw(self):
        """UNA volta (riprova ogni 5 s se fallisce): UART libera, ruota fresca, encoder sterzo fresco e lontano dai finecorsa
        veri (gli stessi controlli d'avvio dello script), poi la UART resta aperta finche' il servizio vive."""
        self.t_hw = time.monotonic()
        if self.M is None or not self.a.comanda or self.ser is not None or not os.path.exists(STERZO_OK):
            return                                  # 11/12 audit B1: senza /data/asmile_sterzo_ok la UART resta CHIUSA
        if self.lim is None:
            self.controlla_calib()
            if self.lim is None:
                return
        M = self.M
        self.pubblica_vesc(dict(i_motor=0.0))           # padrone UART0: un sensor_hub con HUB_VESC=1 molla la porta
        ok, why = M.uart_libera(M.UART)
        if not ok:
            self.reg.scrivi("sterzo_hw", ok=False, motivo=f"UART non libera: {why}"); return
        if not M.wheel()[1]:
            self.reg.scrivi("sterzo_hw", ok=False, motivo="encoder ruota assente/vecchio"); return
        p0, _ = M.rd_enc()
        if p0 is None:
            self.reg.scrivi("sterzo_hw", ok=False, motivo="encoder sterzo vecchio"); return
        try:
            self.ser = M.serial.Serial(M.UART, M.BAUD, timeout=0.01)
        except Exception as e:
            self.reg.scrivi("sterzo_hw", ok=False, motivo=f"UART non aperta: {e!r}"[:300]); return
        M.send_current(self.ser, 0)
        self.reg.scrivi("sterzo_hw", ok=True, uart=M.UART, pos=p0, hz=HZ)
        try:
            os.makedirs(DIR_VESC, exist_ok=True)
            self.loop_csv = open(os.path.join(DIR_VESC, time.strftime("sterzo_asmile_loop_%Y%m%d_%H%M%S.csv")), "w", buffering=1 << 16)
            self.loop_csv.write(self.L.COLONNE + ",corsa,target,stato\n")
        except OSError:
            self.loop_csv = None

    def pubblica_vesc(self, d):
        try:
            tmp = VESC_STATO + ".tmp"
            with open(tmp, "w") as f:
                json.dump(dict(d, t_ms=now_ms(), chi="sterzo_asmile"), f, separators=(",", ":"))
            os.replace(tmp, VESC_STATO)
        except OSError:
            pass

    # ------------------------------------------------------------------ condizioni
    def condizioni(self, s, tc, partenza):
        if not s["padre_ok"]:
            return "Asmile morto"
        if not self.a.comanda:
            return "ombra: Asmile non comanda (serve /data/asmile_comanda_ok e niente /data/limiter_ombra all'avvio)"
        if not s["file_ok"]:
            return f"ombra: manca {STERZO_OK} (o {COMANDA_OK}, o c'e' {LIMITER_OMBRA})"
        if s["master"] != "ON":
            return f"master {s['master'] or 'non leggibile'}"
        if self.t_rx is None or tc - self.t_rx > MUTO_S:
            return "Asmile muto"
        if self.msg and self.msg.get("ferma"):
            return "bici ferma (Z0)"
        if s["eta_hub"] is None or s["eta_hub"] > HUB_VECCHIO_S or s["v_hub"] is None:
            return "sensor_hub vecchio"
        if s["v_hub"] < (V_PARTI if partenza else V_STOP):
            return f"bici ferma o piano ({s['v_hub']:.2f} m/s)"
        if partenza and self.msg and (self.msg.get("v") or 0) < V_PARTI:
            return f"Asmile vede la bici piano ({self.msg.get('v')} m/s)"
        if not s["ruota_ok"]:
            return "encoder ruota vecchio"
        if self.perche_no_hw:
            return self.perche_no_hw
        if self.lim is None:
            return "calib sterzo non valida"
        if self.ser is None:
            return "UART non aperta"
        if not self.vesc_ok:
            return "VESC muto"
        T = self.M.TEL
        if T["t_mot"] > self.M.T_MOT_STOP or T["t_fet"] > self.M.T_FET_STOP:
            return f"CALDO: motore {T['t_mot']:.1f} C, VESC {T['t_fet']:.1f} C"
        return None

    # ------------------------------------------------------------------ decisione (a ogni messaggio nuovo, e ogni 20 ms)
    def decidi(self, tc, s, pos):
        from asmile.sterzo import passi
        m = self.msg
        muto = m is None or self.t_rx is None or tc - self.t_rx > MUTO_S
        lato = None if muto else m.get("lato")
        gradi = 0.0 if muto else min(float(m.get("gradi") or 0.0), float(self.a.tetto))
        if not (lato in ("sx", "dx") and gradi >= SOGLIA_GRADI):
            if self.ep is not None and tc - self.ep["t_voglio"] > FINE_EPISODIO_S:
                self.reg.scrivi("sterzo_episodio_fine", lato=self.ep["lato"], n_corse=self.ep["n"], motivo="Asmile muto" if muto else "niente correzione")
                self.ep = None
            return
        if self.ep is not None and self.ep["lato"] != lato:
            self.reg.scrivi("sterzo_episodio_fine", lato=self.ep["lato"], n_corse=self.ep["n"], motivo=f"cambia lato -> {lato}")
            self.ep = None
        if self.ep is None:
            if tc - self.t_fine < PAUSA_S:
                return
            self.ep = dict(lato=lato, p_rif=pos, t_voglio=tc, n=0, mollato=None, target_fatto=None)
            self.reg.scrivi("sterzo_episodio", lato=lato, p_rif=pos, regola=m.get("regola"))
        self.ep["t_voglio"] = tc
        if self.ep["p_rif"] is None:
            self.ep["p_rif"] = pos
        target = None
        if self.ep["p_rif"] is not None and self.segno_dx is not None and self.lim is not None:
            sg = (1 if lato == "dx" else -1) * self.segno_dx
            target = max(self.lim["lo"], min(self.lim["hi"], self.ep["p_rif"] + sg * passi(gradi)))
        perche_no = self.condizioni(s, tc, partenza=True)
        if perche_no is None and (target is None or pos is None):
            perche_no = "encoder sterzo o calib non disponibili"
        if perche_no is None and self.ep["mollato"]:
            perche_no = f"episodio mollato ({self.ep['mollato']}): non insisto"
        if perche_no is None and self.ep["n"] >= MAX_CORSE_EPISODIO:
            perche_no = f"gia' {MAX_CORSE_EPISODIO} corse in questo episodio"
        if perche_no is None and self.ep["target_fatto"] is not None and abs(target - self.ep["target_fatto"]) < passi(SOGLIA_GRADI):
            perche_no = "target gia' eseguito"
        if perche_no is None:                            # conferma ADESSO file e master (il monitor li legge ogni 0,2 s): < 0,3 ms
            if not (os.path.exists(STERZO_OK) and os.path.exists(COMANDA_OK) and not os.path.exists(LIMITER_OMBRA)):
                perche_no = f"ombra: manca {STERZO_OK} (o {COMANDA_OK}, o c'e' {LIMITER_OMBRA})"
            elif stato_master() != "ON":
                perche_no = "master non ON"
        rifiuto = None
        if perche_no is None:
            rifiuto, _ = self.L.prepara(pos, target, self.lim)
            if rifiuto is not None:
                self.ep["target_fatto"] = target
                perche_no = f"{rifiuto['esito']}: {rifiuto['motivo']}" if rifiuto["motivo"] else rifiuto["esito"]
        info = dict(lato=lato, metri=m.get("metri"), gradi=round(gradi, 2), regola=m.get("regola"))
        chiave = (lato, round(gradi, 1), m.get("regola"), target, perche_no)
        if chiave != self._sc_prec or tc - self._sc_t >= 1.0 or perche_no is None:
            self._sc_prec, self._sc_t = chiave, tc
            self.reg.scrivi("sterzo_scelta", attivo=perche_no is None, perche_no=perche_no, target=target, pos=pos, p_rif=self.ep["p_rif"],
                            seq=m.get("seq"), t_ms_asmile=m.get("t_ms"), v=m.get("v"), v_hub=None if s["v_hub"] is None else round(s["v_hub"], 2),
                            limitato_da=m.get("limitato_da"), motivo=m.get("motivo"), esito="OMBRA" if perche_no else "VAI", **info)
        if perche_no is not None:
            return
        # PARTENZA nello stesso ciclo
        self.ep["n"] += 1; self.ep["target_fatto"] = target; self.n_corse += 1
        _, mt = self.M.rd_enc()
        self.corsa = self.L.CorsaVai(pos, mt, tc, target, self.lim, **PARAMETRI_PROVATI)
        self.info = dict(info, target=target, p0=pos, t_ms=now_ms(), t_rx=self.t_rx, t_inv=m.get("t_mono"), primo=None, primo_nz=None,
                         i_mot_max=0.0, i_cmd_max=0.0, n=self.n_corse)
        log_cmd("steer", "asmile_target", int(target), f"{lato} {info['gradi']} gradi {info['regola']}")

    # ------------------------------------------------------------------ fine corsa
    def chiudi_corsa(self, esito, motivo, p):
        self.L.stop(self.ser)
        c, info = self.corsa, self.info
        self.corsa = None; self.t_fine = time.monotonic()
        if esito not in ("ARRIVATO",) and self.ep is not None:
            self.ep["mollato"] = esito
        log_cmd("steer", "asmile_esito", "" if p is None else p, esito)
        rif = info["t_inv"] if info["t_inv"] is not None else info["t_rx"]
        r1 = None if info["primo"] is None else round((info["primo"] - rif) * 1000, 2)
        r2 = None if info["primo_nz"] is None else round((info["primo_nz"] - rif) * 1000, 2)
        r_rx = None if info["primo"] is None else round((info["primo"] - info["t_rx"]) * 1000, 2)
        self.ritardi.append((r1, r2, r_rx))
        self.reg.scrivi("sterzo_attuazione", t_ms=info["t_ms"], t_ms_fine=now_ms(), attivo=True, lato=info["lato"], metri=info["metri"],
                        gradi=info["gradi"], regola=info["regola"], target=info["target"], pos=info["p0"], pos_fine=p,
                        gradi_fatti=None if (p is None or info["p0"] is None) else round((p - info["p0"]) * self.segno_dx / 102.4, 2),
                        ritardo_ms=r1, ritardo_ms_corrente=r2, ritardo_ms_da_ricezione=r_rx, cicli=c.k,
                        i_mot_max=round(info["i_mot_max"], 2), i_cmd_max=round(info["i_cmd_max"], 2), esito=esito, motivo=motivo[:300],
                        n=info["n"], parametri=dict(PARAMETRI_PROVATI, ab=list(PARAMETRI_PROVATI["ab"])))

    # ------------------------------------------------------------------ ciclo a 400 Hz
    def ciclo(self, k):
        tc = time.monotonic()
        self.leggi_canale(tc)
        s = self.mon.foto()
        M = self.M
        p, mt = M.rd_enc() if M is not None else (None, None)
        if self.corsa is None and (self.nuovo or k % 8 == 0):
            self.nuovo = False
            self.decidi(tc, s, p)
        tel = self.ser is not None and k % OGNI_TEL == 1
        if self.corsa is not None:
            c = self.corsa
            perche = "encoder vecchio" if p is None else self.condizioni(s, tc, partenza=False)
            if perche is None and tc - c.t0 > TIMEOUT_CORSA_S:
                perche = f"corsa oltre {TIMEOUT_CORSA_S} s"
            if perche is not None:
                self.chiudi_corsa("STOP_SERVIZIO", perche, p); return
            i = c.calcola(p, mt, tc)
            M.send_current(self.ser, SEGNO_VESC * i)
            t_cmd = time.monotonic()
            if self.info["primo"] is None:
                self.info["primo"] = t_cmd
            if self.info["primo_nz"] is None and abs(i) >= 0.01:
                self.info["primo_nz"] = t_cmd
            self.info["i_cmd_max"] = max(self.info["i_cmd_max"], abs(i))
            log_cmd("steer", "set_current", f"{SEGNO_VESC * i:.2f}", f"asmile{self.n_corse}")
            im = self.telemetria() if tel else None
            if im is not None:
                self.info["i_mot_max"] = max(self.info["i_mot_max"], abs(im))
            fine = c.controlla(p, im, M.TEL, tel)
            if self.loop_csv is not None:
                self.loop_csv.write(c.riga(p, M.TEL) + f",{self.n_corse},{c.tgt},corsa\n")
            if fine is not None:
                self.chiudi_corsa(fine["esito"], fine["motivo"], p)
        elif self.ser is not None:
            if k % OGNI_ZERO == 0:
                M.send_current(self.ser, 0)
            if tel:
                self.telemetria()
            if self.loop_csv is not None and k % 40 == 0:
                T = M.TEL
                self.loop_csv.write(f"{int(tc * 1000)},,{'' if p is None else p},,,,,0.00,,,,{T['i_batt']:.2f},{T['v_batt']:.1f},"
                                    f"{T['t_fet']:.1f},{T['t_mot']:.1f},,,,,{T['tach']},,,riposo\n")

    def telemetria(self):
        im = self.M.q_imotor(self.ser)
        if im is not None and abs(im) > 150.0:
            im = None
        if im is None:
            self.q_fail += 1
            if self.q_fail >= 3 and self.vesc_ok:
                self.vesc_ok = False; self.reg.scrivi("sterzo_vesc", ok=False, motivo="VESC muto (3 letture)")
        else:
            if not self.vesc_ok:
                self.reg.scrivi("sterzo_vesc", ok=True)
            self.q_fail = 0; self.vesc_ok = True
            T = self.M.TEL
            self.pubblica_vesc(dict(rpm=T.get("erpm"), duty=T.get("duty"), i_motor=im, i_input=T.get("i_batt"), v_in=T.get("v_batt"),
                                    tach=T.get("tach"), fault=None, t_fet=T.get("t_fet"), t_mot=T.get("t_mot")))
        return im

    def gira(self, durata=None):
        self.mon.start()
        self.reg.scrivi("avvio", versione=VERSIONE, comanda=self.a.comanda, tetto_gradi=self.a.tetto, parametri=dict(PARAMETRI_PROVATI, ab=list(PARAMETRI_PROVATI["ab"])),
                        hz=HZ, script=None if self.M is None else self.M.__file__, perche_no_hw=self.perche_no_hw, padre=self.a.padre,
                        ingresso=self.a.ingresso, hub=self.a.hub)
        self.apri_hw()
        periodo = 1.0 / HZ; k = 0; t_prox = time.monotonic(); t_fine = None if durata is None else time.monotonic() + durata
        try:
            while True:
                k += 1
                if not self.mon.foto()["padre_ok"]:
                    self.reg.scrivi("fine", motivo="Asmile morto (padre cambiato)"); break
                if t_fine is not None and time.monotonic() > t_fine:
                    self.reg.scrivi("fine", motivo="durata"); break
                if self.a.comanda and self.ser is None and time.monotonic() - self.t_hw > RIPROVA_HW_S:
                    self.apri_hw()
                try:
                    self.ciclo(k)
                except KeyboardInterrupt:
                    raise
                except Exception as e:
                    if self.corsa is not None:
                        try:
                            self.chiudi_corsa("ERRORE", f"{e!r}", None)
                        except Exception:
                            self.corsa = None
                    self.reg.scrivi("errore", motivo=f"ciclo: {e!r}"[:300]); time.sleep(0.05)
                t_prox += periodo
                r = t_prox - time.monotonic()
                if r > 0:
                    time.sleep(r)
                else:
                    t_prox = time.monotonic()
        except KeyboardInterrupt:
            self.reg.scrivi("fine", motivo="segnale")
        finally:
            if self.ser is not None:
                self.L.stop(self.ser)                     # corrente 0 come lo script, poi porta chiusa
                try:
                    self.ser.close()
                except Exception:
                    pass
            if self.loop_csv is not None:
                try:
                    self.loop_csv.close()
                except Exception:
                    pass
            if self.sock is not None:
                try:
                    self.sock.close(); os.unlink(self.a.ingresso)
                except OSError:
                    pass


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--padre", type=int, default=0, help="pid di Asmile: se cambia, fine (0 = nessun controllo, solo prove a mano)")
    ap.add_argument("--unita", default="asmile-001")
    ap.add_argument("--ingresso", default="/dev/shm/asmile_sterzo.sock", help="socket Unix a datagrammi da cui arrivano le correzioni")
    ap.add_argument("--hub", default="/dev/shm/asmile_hub.json")
    ap.add_argument("--comanda", action="store_true", help="Asmile comanda: apre la UART; serve anche /data/asmile_sterzo_ok per azionare")
    ap.add_argument("--tetto", type=float, default=None, help="gradi di manubrio (default dal manifesto, max 8)")
    a = ap.parse_args(argv)
    from asmile.sterzo import TETTO_GRADI, TETTO_DURO
    if a.tetto is None:
        try:
            a.tetto = json.load(open(os.path.join(ROOT, "config", f"asmile_{a.unita.split('-')[-1]}.json")))["pacchetti"]["sterzo"]["tetto_gradi"]
        except Exception:
            a.tetto = TETTO_GRADI
    a.tetto = min(float(a.tetto), TETTO_DURO)

    def _kill(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, _kill); signal.signal(signal.SIGHUP, _kill)
    Sterzo(a).gira()


if __name__ == "__main__":
    main()
