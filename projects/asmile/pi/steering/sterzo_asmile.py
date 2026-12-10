#!/usr/bin/env python3
"""sterzo_asmile.py — v1.2.2 (10/12 sera). Il servizio che ESEGUE le correzioni di sterzo di Asmile a bordo di #001.

Daniele 10/12: «come hai azionato lo sterzo lo tieni buono e con quell'azionamento prepari le correzioni di asmile a bordo, niente
di nuovo»; «ogni azione di asmile deve essere registrata nel log di cos'ha scelto di fare, cos'ha attuato, timestampata con tutti
i sensori».

AZIONAMENTO = lo script provato il 10/12, sterzo_fluido_001_1a5.py (copia IDENTICA, sha256 2966e7f1...), chiamato come allora:
    vai --target RAW --vel 45 --kp 0.4 --kd 0.12      (400 Hz SET_CURRENT, 45 gradi encoder/s = 20 al manubrio, imax 30 di default,
                                                       stacco 60 A di fase, BLOCCATO -> mollo, limiti software dai finecorsa)
Guadagni, soglie e controlli dello script NON sono toccati: lo script si importa e si chiama la sua main(). Il servizio aggiunge
solo, da fuori, le condizioni per partire e per FERMARE prima (corrente a zero passando per il suo finally):
  - Asmile tace da > 0,5 s (battito: il messaggio /dev/shm/asmile_sterzo.json non si rinnova)
  - /data/asmile_sterzo_ok tolto (lo crea Daniele, OLTRE a /data/asmile_comanda_ok del freno; e niente /data/limiter_ombra)
  - master switch su OFF (o stato non leggibile) - registro dell'interruttore /data/logging/switch/switch_reg_<boot>.csv
  - bici ferma o quasi (ruota dal sensor_hub < 0,5 m/s; per partire >= 1,0 m/s) o Asmile dice bici ferma (Z0); hub vecchio
  - Asmile morto (padre cambiato) - la correzione dura piu' di 2 s
Se manca una condizione il servizio e' in OMBRA: registra cosa avrebbe fatto (target compreso), non apre la UART.

CORREZIONE (episodio): Asmile chiede lato + gradi di manubrio (asmile/sterzo.py, tetto 6). All'inizio di una richiesta si fissa
la posizione di partenza p_rif; il target e' p_rif +- gradi (mai p_attuale +- gradi: richieste ripetute NON si sommano). In un
episodio: al massimo 3 'vai', uno per target nuovo (>= 0,5 gradi diverso); se lo script molla (BLOCCATO, stacco, superato, stop)
l'episodio NON insiste piu'. Dopo l'arrivo lo script lascia il manubrio libero (corrente zero), come nelle prove.

REGISTRO (t_ms = CLOCK_MONOTONIC ms = camere e sensor_hub; il Registro aggiunge t_ms_reg):
  /data/logging/asmile/sterzo_<ora>.jsonl   sterzo_scelta (lato, metri, gradi, regola, motivo, target, pos, attivo, perche_no),
                                            sterzo_attuazione (target, pos inizio/fine, corrente max misurata/comandata, esito
                                            ARRIVATO/BLOCCATO/STOP/SUPERATO/RIFIUTATO/OMBRA, motivo, durata, csv dello script)
  /data/logging/vesc/sterzo_asmile_<ora>.csv  le stesse righe in CSV
  /data/logging/vesc/sterzo_fluido_vai_<ora>_asmile<N>.csv  i 400 Hz dello script (pos, corrente, temperature...) come oggi
  /dev/shm/asmile_actuators.log (actuator_log): ogni SET_CURRENT + target/esito -> actuators_<sessione>.csv del sensor_hub
  /dev/shm/asmile_vesc.json: telemetria VESC (padrone UART0) -> colonne vesc_* del CSV del sensor_hub

Uso: lo lancia Asmile (pi/autonomous/asmile/__main__.py, avvia_sterzo). A mano solo per prova:
     python3 sterzo_asmile.py --padre 0 --dry-run      (controlla calib e file; senza --comanda nessuna correzione parte)
"""
import argparse, contextlib, glob, io, json, os, signal, sys, threading, time

QUI = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(QUI, "..", ".."))
for _p in (QUI, os.path.join(ROOT, "pi", "sensors"), os.path.join(ROOT, "pi", "autonomous")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

VERSIONE = "1.2.2"
STERZO_OK = os.environ.get("ASMILE_STERZO_OK", "/data/asmile_sterzo_ok")
COMANDA_OK = os.environ.get("ASMILE_COMANDA_OK", "/data/asmile_comanda_ok")
LIMITER_OMBRA = os.environ.get("ASMILE_LIMITER_OMBRA", "/data/limiter_ombra")
SWITCH_DIR = os.environ.get("ASMILE_SWITCH_DIR", "/data/logging/switch")
VESC_STATO = os.environ.get("ASMILE_VESC_STATO", "/dev/shm/asmile_vesc.json")
DIR_VESC = os.environ.get("ASMILE_DIR_VESC", "/data/logging/vesc")
DIR_REG = os.environ.get("ASMILE_DIR_REG", "/data/logging/asmile")
EPOCHE = os.path.join(ROOT, "config", "epoche_sterzo_001.json")
CORRIDOIO = os.path.join(ROOT, "config", "corridoio_001.json")

ARGS_PROVATI = ["--vel", "45", "--kp", "0.4", "--kd", "0.12"]     # 10/12: 8/8 arrivate, <= 10 A (commit d6a941a5)
MUTO_S = 0.5            # battito di Asmile
V_PARTI = 1.0           # m/s ruota per far partire una correzione (3,6 km/h)
V_STOP = 0.5            # m/s: sotto, una correzione in corso si ferma
HUB_VECCHIO_S = 0.5
TIMEOUT_VAI_S = 2.0     # dal primo comando: 6 gradi a 20 gradi/s = 0,3 s + rampa; BLOCCATO (0,8 s) e tetto (1 s) dello script vengono prima
SOGLIA_GRADI = 0.5      # target nuovo solo se diverso di almeno mezzo grado di manubrio
MAX_VAI_EPISODIO = 3
FINE_EPISODIO_S = 0.5   # niente richiesta per 0,5 s = episodio finito
PAUSA_S = 0.5           # fra la fine di una correzione e l'inizio di un episodio nuovo
TOLL_CALIB = 30         # passi: la calib di /data deve coincidere con l'ultima epoca di config/epoche_sterzo_001.json


def now_ms():
    return time.monotonic_ns() // 1_000_000


try:
    from actuator_log import log_cmd
except Exception:
    def log_cmd(*a, **k):
        return None


class Reg:
    """registro jsonl (avoid_collision.registro.Registro, come Asmile) + CSV in /data/logging/vesc. Mai un'eccezione."""
    CAMPI = ["t_ms", "cosa", "attivo", "lato", "metri", "gradi", "regola", "target", "pos", "pos_fine", "i_mot_max", "i_cmd_max",
             "esito", "motivo"]

    def __init__(self):
        self.r = self.c = None
        self.persi = 0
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
        print(f"[sterzo] {cosa} {json.dumps(d, default=str)[:400]}", flush=True)


def stato_master():
    """'ON' | 'OFF' | None (non leggibile = come OFF). Ultimo evento boot/switch_on/switch_off del registro dell'interruttore."""
    try:
        boot = open("/proc/sys/kernel/random/boot_id").read()[:8]
        cand = [os.path.join(SWITCH_DIR, f"switch_reg_{boot}.csv")]
    except OSError:
        cand = sorted(glob.glob(os.path.join(SWITCH_DIR, "switch_reg_*.csv")), key=os.path.getmtime)[-1:]
    cand.append("/tmp/asmile_switch.csv")
    for p in cand:
        try:
            with open(p, "rb") as f:
                f.seek(0, 2); n = f.tell(); f.seek(max(0, n - 4096))
                righe = f.read().decode(errors="ignore").splitlines()
            for r in reversed(righe):
                c = r.split(",")
                if len(c) >= 4 and c[2] in ("boot", "switch_on", "switch_off"):
                    return "ON" if c[3].strip() == "ON" else "OFF"
        except OSError:
            continue
    return None


class Monitor(threading.Thread):
    """50 Hz: messaggio di Asmile, sensor_hub (velocita' ruota), file di Daniele, master (5 Hz), padre. Solo letture."""
    def __init__(self, a, mpc):
        super().__init__(daemon=True)
        self.a, self.mpc = a, mpc
        self.lock = threading.Lock()
        self.msg = None; self.t_msg = None; self.m_msg = None
        self.v_hub = None; self.t_hub = None; self.ruota = []
        self.master = None; self.t_master = 0.0
        self.file_ok = False; self.padre_ok = True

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
            m = os.stat(self.a.ingresso).st_mtime_ns
            if m != self.m_msg:
                d = json.load(open(self.a.ingresso))
                with self.lock:
                    self.m_msg, self.msg, self.t_msg = m, d, tm
        except (OSError, ValueError):
            pass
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
        if tm - self.t_master >= 0.2:
            self.t_master = tm; mst = stato_master()
            ok = os.path.exists(STERZO_OK) and os.path.exists(COMANDA_OK) and not os.path.exists(LIMITER_OMBRA)
            with self.lock:
                self.master, self.file_ok = mst, ok
        if self.a.padre and os.getppid() != self.a.padre:
            with self.lock:
                self.padre_ok = False

    def foto(self):
        with self.lock:
            tm = time.monotonic()
            return dict(msg=self.msg, eta_msg=None if self.t_msg is None else tm - self.t_msg, v_hub=self.v_hub,
                        eta_hub=None if self.t_hub is None else tm - self.t_hub, master=self.master, file_ok=self.file_ok,
                        padre_ok=self.padre_ok)


class Sterzo:
    def __init__(self, a):
        self.a = a
        self.reg = Reg()
        try:
            mpc = json.load(open(CORRIDOIO))["m_per_count_ruota"]
        except Exception:
            mpc = 2.1219e-05
        self.mon = Monitor(a, mpc)
        self.M = None; self.lim = None; self.segno_dx = None; self.perche_no_hw = None
        self.ep = None; self.t_fine_vai = 0.0; self.n_vai = 0
        self.in_vai = False; self.t_vai = 0.0; self.t_mov = None; self.abort = None; self.i_mot_max = 0.0; self.i_cmd_max = 0.0
        self._sc_prec = None; self._sc_t = 0.0
        self.carica_hw()

    # ------------------------------------------------------------------ script provato + calib
    def carica_hw(self):
        try:
            import sterzo_fluido_001_1a5 as M
        except Exception as e:
            self.perche_no_hw = f"script provato non importabile: {e!r}"[:300]; return
        self.M = M
        orig_sc, orig_q = M.send_current, M.q_imotor

        def send_current(ser, amps):                      # stesso comando dello script; da fuori solo lo STOP anticipato
            if amps != 0:
                if self.t_mov is None:
                    self.t_mov = time.monotonic()         # il tempo massimo conta dal primo comando vero (dopo i controlli dello script)
                r = self.motivo_abort()
                if r:
                    self.abort = self.abort or r
                    raise KeyboardInterrupt               # -> lo script: 'Ctrl-C/segnale' -> finally stop() = corrente 0
            orig_sc(ser, amps)
            if self.in_vai:
                self.i_cmd_max = max(self.i_cmd_max, abs(amps))
                log_cmd("steer", "set_current", f"{amps:.2f}", f"asmile{self.n_vai}")

        def q_imotor(ser):
            im = orig_q(ser)
            if im is not None:
                self.i_mot_max = max(self.i_mot_max, abs(im))
                T = M.TEL
                self.pubblica_vesc(dict(rpm=T.get("erpm"), duty=T.get("duty"), i_motor=im, i_input=T.get("i_batt"),
                                        v_in=T.get("v_batt"), tach=T.get("tach"), fault=None, t_fet=T.get("t_fet"), t_mot=T.get("t_mot")))
            return im
        M.send_current, M.q_imotor = send_current, q_imotor
        self.controlla_calib()

    def controlla_calib(self):
        """limiti dello script (stessa funzione, stessi rifiuti) + coincidenza con l'ultima epoca di config/epoche_sterzo_001.json."""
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
            self.perche_no_hw = None
            self.reg.scrivi("sterzo_calib", ok=True, **self.lim, sale_verso=ep["sale_verso"], script=buf.getvalue().strip()[-300:])
        except SystemExit as e:
            self.lim = None; self.perche_no_hw = f"calib rifiutata dallo script: {e.code}"[:300]
            self.reg.scrivi("sterzo_calib", ok=False, motivo=self.perche_no_hw)
        except Exception as e:
            self.lim = None; self.perche_no_hw = f"calib: {e!r}"[:300]
            self.reg.scrivi("sterzo_calib", ok=False, motivo=self.perche_no_hw)

    def pubblica_vesc(self, d):
        try:
            tmp = VESC_STATO + ".tmp"
            with open(tmp, "w") as f:
                json.dump(dict(d, t_ms=now_ms(), chi="sterzo_asmile"), f, separators=(",", ":"))
            os.replace(tmp, VESC_STATO)
        except OSError:
            pass

    # ------------------------------------------------------------------ condizioni
    def condizioni(self, s, partenza):
        """None = si puo' azionare; altrimenti il perche' no (anche per l'ombra)."""
        if not s["padre_ok"]:
            return "Asmile morto"
        if not self.a.comanda:
            return "ombra: Asmile non comanda (serve /data/asmile_comanda_ok e niente /data/limiter_ombra all'avvio)"
        file_ok, mst = s["file_ok"], s["master"]
        if partenza:                                     # prima di partire: letti ADESSO (la cache del monitor ha 0,2 s)
            file_ok = os.path.exists(STERZO_OK) and os.path.exists(COMANDA_OK) and not os.path.exists(LIMITER_OMBRA)
            mst = stato_master()
        if not file_ok:
            return f"ombra: manca {STERZO_OK} (o {COMANDA_OK}, o c'e' {LIMITER_OMBRA})"
        if mst != "ON":
            return f"master {mst or 'non leggibile'}"
        if s["eta_msg"] is None or s["eta_msg"] > MUTO_S:
            return "Asmile muto"
        if s["msg"] and s["msg"].get("ferma"):
            return "bici ferma (Z0)"
        if s["eta_hub"] is None or s["eta_hub"] > HUB_VECCHIO_S or s["v_hub"] is None:
            return "sensor_hub vecchio"
        if s["v_hub"] < (V_PARTI if partenza else V_STOP):
            return f"bici ferma o piano ({s['v_hub']:.2f} m/s)"
        if partenza and s["msg"] and (s["msg"].get("v") or 0) < V_PARTI:
            return f"Asmile vede la bici piano ({s['msg'].get('v')} m/s)"
        if self.perche_no_hw:
            return self.perche_no_hw
        return None

    def motivo_abort(self):
        if self.t_mov is not None and time.monotonic() - self.t_mov > TIMEOUT_VAI_S:
            return f"correzione oltre {TIMEOUT_VAI_S} s"
        s = self.mon.foto()
        return self.condizioni(s, partenza=False)

    # ------------------------------------------------------------------ esecuzione con lo script provato
    def vai(self, target, info):
        M = self.M
        self.n_vai += 1
        argv = ["vai", "--target", str(int(target))] + ARGS_PROVATI + ["--tag", f"_asmile{self.n_vai}"] + (["--dry-run"] if self.a.dry_run else [])
        p0 = M.rd_enc()[0]
        self.abort = None; self.i_mot_max = 0.0; self.i_cmd_max = 0.0
        t0 = now_ms(); self.t_vai = time.monotonic(); self.t_mov = None; self.in_vai = True
        log_cmd("steer", "asmile_target", int(target), f"{info['lato']} {info['gradi']} gradi {info['regola']}")
        self.pubblica_vesc(dict(i_motor=0.0))            # padrone UART0: il sensor_hub (HUB_VESC=1) molla la porta
        buf = io.StringIO(); rifiuto = None; errore = None
        try:
            with contextlib.redirect_stdout(buf):
                M.main(argv)
        except SystemExit as e:
            rifiuto = str(e.code)
        except KeyboardInterrupt:
            self.abort = self.abort or "segnale"
        except Exception as e:
            errore = f"{e!r}"[:300]
        finally:
            self.in_vai = False; self.t_fine_vai = time.monotonic()
        out = buf.getvalue()
        if rifiuto is not None:
            esito, motivo = "RIFIUTATO", rifiuto
        elif errore:
            esito, motivo = "ERRORE", errore
        elif "ARRIVATO" in out:
            esito, motivo = "ARRIVATO", ""
        elif "BLOCCATO" in out:
            esito, motivo = "BLOCCATO", "Daniele (o un ostacolo) tiene il manubrio: mollato"
        elif "superato" in out:
            esito, motivo = "SUPERATO", "oltre il punto: mollato"
        elif "dry-run" in out:
            esito, motivo = "DRY_RUN", "nessun comando"
        elif "gia' al target" in out:
            esito, motivo = "GIA_AL_TARGET", ""
        elif self.abort:
            esito, motivo = "STOP_SERVIZIO", self.abort
        elif "[STOP]" in out:
            r = out.split("[STOP]", 1)[1].splitlines()[0].strip()
            esito, motivo = ("STACCO" if "stacco" in r.lower() else "STOP"), r
        else:
            esito, motivo = "FINE", ""
        csv = sorted(glob.glob(os.path.join(DIR_VESC, f"sterzo_fluido_vai_*_asmile{self.n_vai}.csv")), key=os.path.getmtime)
        pf = M.rd_enc()[0]
        log_cmd("steer", "asmile_esito", "" if pf is None else pf, esito)
        self.reg.scrivi("sterzo_attuazione", t_ms=t0, t_ms_fine=now_ms(), attivo=True, lato=info["lato"], metri=info["metri"],
                        gradi=info["gradi"], regola=info["regola"], target=int(target), pos=p0, pos_fine=pf,
                        gradi_fatti=None if (pf is None or p0 is None) else round((pf - p0) * self.segno_dx / 102.4, 2),
                        i_mot_max=round(self.i_mot_max, 2), i_cmd_max=round(self.i_cmd_max, 2), esito=esito, motivo=motivo[:300],
                        csv=os.path.basename(csv[-1]) if csv else None, n=self.n_vai, argv=argv, script=out.strip()[-400:])
        return esito

    # ------------------------------------------------------------------ ciclo
    def passo(self):
        from asmile.sterzo import passi
        s = self.mon.foto(); m = s["msg"]; tm = time.monotonic()
        muto = m is None or s["eta_msg"] is None or s["eta_msg"] > MUTO_S
        lato = None if muto else m.get("lato")
        gradi = 0.0 if muto else min(float(m.get("gradi") or 0.0), float(self.a.tetto))
        voglio = lato in ("sx", "dx") and gradi >= SOGLIA_GRADI
        if not voglio:
            if self.ep is not None and tm - self.ep["t_voglio"] > FINE_EPISODIO_S:
                self.reg.scrivi("sterzo_episodio_fine", lato=self.ep["lato"], n_vai=self.ep["n"], motivo="Asmile muto" if muto else "niente correzione")
                self.ep = None
            return
        if self.ep is not None and self.ep["lato"] != lato:
            self.reg.scrivi("sterzo_episodio_fine", lato=self.ep["lato"], n_vai=self.ep["n"], motivo=f"cambia lato -> {lato}")
            self.ep = None
        pos = self.M.rd_enc()[0] if self.M is not None else None
        if self.ep is None:
            if tm - self.t_fine_vai < PAUSA_S:
                return
            self.ep = dict(lato=lato, p_rif=pos, t_voglio=tm, n=0, mollato=None, target_fatto=None)
            self.reg.scrivi("sterzo_episodio", lato=lato, p_rif=pos, regola=m.get("regola"))
        self.ep["t_voglio"] = tm
        if self.ep["p_rif"] is None:
            self.ep["p_rif"] = pos
        target = None
        if self.ep["p_rif"] is not None and self.segno_dx is not None and self.lim is not None:
            sg = (1 if lato == "dx" else -1) * self.segno_dx
            target = max(self.lim["lo"], min(self.lim["hi"], self.ep["p_rif"] + sg * passi(gradi)))
        perche_no = self.condizioni(s, partenza=True)
        if perche_no is None and target is None:
            perche_no = "encoder sterzo o calib non disponibili"
        if perche_no is None and self.ep["mollato"]:
            perche_no = f"episodio mollato ({self.ep['mollato']}): non insisto"
        if perche_no is None and self.ep["n"] >= MAX_VAI_EPISODIO:
            perche_no = f"gia' {MAX_VAI_EPISODIO} correzioni in questo episodio"
        nuovo = target is not None and (self.ep["target_fatto"] is None or abs(target - self.ep["target_fatto"]) >= passi(SOGLIA_GRADI))
        if perche_no is None and not nuovo:
            perche_no = "target gia' eseguito"
        if perche_no is None and abs(target - pos) < passi(SOGLIA_GRADI):
            self.ep["target_fatto"] = target; perche_no = "gia' li'"
        info = dict(lato=lato, metri=m.get("metri"), gradi=round(gradi, 2), regola=m.get("regola"))
        chiave = (lato, round(gradi, 1), m.get("regola"), target, perche_no)
        if chiave != self._sc_prec or tm - self._sc_t >= 1.0:
            self._sc_prec, self._sc_t = chiave, tm
            self.reg.scrivi("sterzo_scelta", attivo=perche_no is None, perche_no=perche_no, target=target, pos=pos, p_rif=self.ep["p_rif"],
                            seq=m.get("seq"), t_ms_asmile=m.get("t_ms"), v=m.get("v"), v_hub=None if s["v_hub"] is None else round(s["v_hub"], 2),
                            limitato_da=m.get("limitato_da"), motivo=m.get("motivo"), esito="OMBRA" if perche_no else "VAI", **info)
        if perche_no is not None:
            return
        self.ep["n"] += 1; self.ep["target_fatto"] = target
        esito = self.vai(target, info)
        if esito not in ("ARRIVATO", "GIA_AL_TARGET", "DRY_RUN"):
            self.ep["mollato"] = esito

    def gira(self):
        self.mon.start()
        self.reg.scrivi("avvio", versione=VERSIONE, comanda=self.a.comanda, dry_run=self.a.dry_run, tetto_gradi=self.a.tetto,
                        args_provati=ARGS_PROVATI, script=None if self.M is None else self.M.__file__, perche_no_hw=self.perche_no_hw,
                        padre=self.a.padre, ingresso=self.a.ingresso, hub=self.a.hub)
        t_calib = time.monotonic()
        try:
            while True:
                if not self.mon.foto()["padre_ok"]:
                    self.reg.scrivi("fine", motivo="Asmile morto (padre cambiato)"); break
                if self.M is not None and self.lim is None and time.monotonic() - t_calib > 10:
                    t_calib = time.monotonic(); self.controlla_calib()
                try:
                    self.passo()
                except KeyboardInterrupt:
                    raise
                except Exception as e:
                    self.reg.scrivi("errore", motivo=f"passo: {e!r}"[:300]); time.sleep(0.5)
                time.sleep(0.02)
        except KeyboardInterrupt:
            self.reg.scrivi("fine", motivo="segnale")
        finally:
            if self.M is not None and self.in_vai:
                pass                                       # il finally dello script ha gia' messo la corrente a zero


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--padre", type=int, default=0, help="pid di Asmile: se cambia, fine (0 = nessun controllo, solo prove a mano)")
    ap.add_argument("--unita", default="asmile-001")
    ap.add_argument("--ingresso", default="/dev/shm/asmile_sterzo.json")
    ap.add_argument("--hub", default="/dev/shm/asmile_hub.json")
    ap.add_argument("--comanda", action="store_true", help="Asmile comanda (il freno): necessario ma non basta, serve anche STERZO_OK")
    ap.add_argument("--tetto", type=float, default=None, help="gradi di manubrio (default dal manifesto, max 8)")
    ap.add_argument("--dry-run", action="store_true")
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
