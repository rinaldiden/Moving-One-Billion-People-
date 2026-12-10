"""Hardware VERO (lgpio, smbus2, file di /tmp). L'UNICO file che importa lgpio/smbus2 (dentro le funzioni, mai a livello di modulo).
NON VERIFICATO: mai girato sul Pi (vietato da Daniele per questa fase). Avvio: soglie validate -> flock su GPIO12 -> servo -> loop."""
import json
import os
import signal
import struct
import sys
import time

from .controllo import FILE_COMANDA_OK, FILE_LIMITE_OMBRA, Controllo, carica_soglie
from .fonti import Campione, sanifica_velocita
from .freno import SERVO_HZ, angle_to_duty
from .lock_gpio12 import LOCK_GPIO12, LockError, acquisisci_lock, acquisisci_lock_attendi   # noqa: F401
from .servizio import STATO_DEFAULT, chiudi_servo, esegui, scrivi_stato
from .validazione import SogliaError

ENC_CUM_FILE = "/tmp/encoder_wheel_cum"        # "<count srotolati> <t_monotonic>" ~880 Hz dal bridge
BLE_FILE = "/tmp/bike_speed"
EMERGENCY_FLAG = "/tmp/emergency_brake"
AVOID_FILE = "/run/asmile/avoid_collision.json"   # richieste di avoid_collision (30/11): precedenza sul limiter
GPS_JSON = "/tmp/gps_state.json"
GPIO_CHIP, SERVO_PIN = 0, 12
IMU_ADDR, INA_ADDR = 0x68, 0x40
VMAX_VALIDA = 15.0


def parse_gps(testo_json, vmax=VMAX_VALIDA):
    """-> (v, fix) oppure None. Mai eccezioni: dato sporco = nessun dato."""
    try:
        j = json.loads(testo_json)
        v = sanifica_velocita(j.get("speed_ms"), vmax)
        if v is None:
            return None
        return (v, bool(j.get("fix")))
    except (ValueError, AttributeError, TypeError):
        return None


def parse_ble(testo, vmax=VMAX_VALIDA):
    try:
        return sanifica_velocita(testo.split()[0], vmax)
    except (IndexError, AttributeError):
        return None


def pin_in_ingresso():
    """Su Pi 5 gpio_free lascia GPIO12 in OUTPUT LOW (visto 13/11 e 24/11: 'op dl'): il SER0062 col LOW continuo non si
    apre. Pin davvero in ingresso senza pull (hi-Z), come il metodo di asmile2."""
    import subprocess
    try:
        subprocess.run(["pinctrl", "set", str(SERVO_PIN), "ip", "pn"], timeout=1, check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


class ServoLgpio:
    """Backend servo: impulso 50 Hz poi pin libero (hi-Z). Mai 330 Hz, mai LOW continuo."""

    def __init__(self):
        import lgpio
        self.lg = lgpio
        self.h = lgpio.gpiochip_open(GPIO_CHIP)
        self.claimed = False
        self.ultimo = leggi_angolo(0.0)

    def pwm(self, angolo):
        self.ultimo = float(angolo)
        lg = self.lg
        if not self.claimed:
            try:
                lg.gpio_free(self.h, SERVO_PIN)
            except Exception:
                pass
            lg.gpio_claim_output(self.h, SERVO_PIN)
            self.claimed = True
        lg.tx_pwm(self.h, SERVO_PIN, SERVO_HZ, angle_to_duty(angolo))

    def libera(self):
        lg = self.lg
        if self.claimed:
            lg.tx_pwm(self.h, SERVO_PIN, SERVO_HZ, 0.0)
            lg.gpio_free(self.h, SERVO_PIN)
            self.claimed = False
            pin_in_ingresso()
            scrivi_angolo(self.ultimo)


    def chiudi(self):
        try:
            self.lg.gpiochip_close(self.h)
        except Exception:
            pass


# ultimo angolo comandato al servo (master e limiter): da qui parte la rampa dopo. In /data: resta dopo il riavvio.
ANGOLO_FILE = "/data/freno_angolo" if os.path.isdir("/data") else "/run/freno_angolo"


def leggi_angolo(default=None):
    try:
        with open(ANGOLO_FILE) as f:
            return max(0.0, min(50.0, float(f.read().split()[0])))
    except (OSError, ValueError, IndexError):
        return default


def scrivi_angolo(angolo):
    try:
        with open(ANGOLO_FILE, "w") as f:
            f.write("%.2f\n" % angolo)
    except OSError:
        pass


class ServoPwmHw:
    """25/11 Daniele (officina, "cosi' si muove bene"): PWM HARDWARE dell'RP1 su GPIO12 (overlay pwm caricato a runtime),
    impulsi esatti al us (il SER0062 ha zona morta 1 us: col PWM software di lgpio il servo ballava). Stessa interfaccia di
    ServoLgpio: pwm(angolo) aggiorna l'impulso (il nuovo valore parte al periodo dopo), libera() = nessun impulso per un
    periodo e poi pin in ingresso (mai LOW tenuto), chiudi() = toglie l'overlay cosi' il master torna a usare lgpio."""
    CH, PERIODO_NS = 0, 20_000_000
    # 01/12: il PWM del GPIO12 e' l'RP1 pwm@98000. Mai cercarlo per nome: con la ventola montata pwmchip0 e' il pwm@9c000
    # della ventola (GPIO45) e gli impulsi del freno finivano li' (servo fermo, GPIO12 mai pilotato)
    DEV_GPIO12 = "1f00098000.pwm"

    @classmethod
    def _trova_chip(cls):
        import glob
        for c in glob.glob("/sys/class/pwm/pwmchip*"):
            if cls.DEV_GPIO12 in os.path.realpath(c):
                return c
        return None

    def __init__(self):
        import subprocess
        self.sp = subprocess
        self.CHIP = self._trova_chip()
        if self.CHIP is None:
            subprocess.run(["dtoverlay", "pwm", "pin=%d" % SERVO_PIN, "func=4"], check=True, timeout=5)
            for _ in range(20):
                self.CHIP = self._trova_chip()
                if self.CHIP:
                    break
                time.sleep(0.05)
            if self.CHIP is None:
                raise RuntimeError("PWM del GPIO12 (%s) non comparso dopo dtoverlay" % self.DEV_GPIO12)
        pin_in_ingresso()                            # l'overlay mette il pin in PWM a LOW: subito libero
        self.p = "%s/pwm%d" % (self.CHIP, self.CH)
        if not os.path.exists(self.p):
            self._w("%s/export" % self.CHIP, self.CH)
            time.sleep(0.2)
        self._w(self.p + "/enable", 0)
        self._w(self.p + "/period", self.PERIODO_NS)
        self.claimed = False
        self.ultimo = leggi_angolo(0.0)

    @staticmethod
    def _w(f, v):
        with open(f, "w") as h:
            h.write(str(v))

    @staticmethod
    def _ns(angolo):
        return int(round((500.0 + (180.0 - angolo) / 180.0 * 2000.0) * 1000))   # montato invertito: raw 180 = rilasciato

    def pwm(self, angolo):
        self.ultimo = float(angolo)
        self._w(self.p + "/duty_cycle", self._ns(angolo))
        if not self.claimed:
            self._w(self.p + "/enable", 1)
            self.sp.run(["pinctrl", "set", str(SERVO_PIN), "a0"], timeout=1, check=False)
            self.claimed = True

    def libera(self):
        if self.claimed:
            self._w(self.p + "/duty_cycle", 0)
            time.sleep(0.025)                        # l'ultimo impulso finisce intero
            pin_in_ingresso()
            self._w(self.p + "/enable", 0)
            self.claimed = False
            scrivi_angolo(self.ultimo)

    def chiudi(self):
        """L'overlay resta caricato: anche il master pilota col PWM hardware (25/11 Daniele: 'lo piloterai sempre cosi'')."""
        try:
            self.libera()
        finally:
            pin_in_ingresso()


class ServoConLog:
    """10/12: ogni impulso e ogni rilascio del freno di Asmile nel log uscite /dev/shm/asmile_actuators.log (actuator_log.log_cmd,
    t_ms = CLOCK_MONOTONIC ms): il sensor_hub lo mette nelle colonne brake_out_* e in actuators_<sessione>.csv, allo stesso ms delle
    camere. Prima lo scriveva solo il master: le frenate del limiter non comparivano nel sensor_hub. Il log non ferma mai il freno."""

    def __init__(self, servo, nota=lambda: ""):
        self._s, self._nota = servo, nota
        try:
            sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "sensors"))
            from actuator_log import log_cmd
            self._log = log_cmd
        except Exception:                            # pragma: no cover
            self._log = lambda *a, **k: None

    def _scrivi(self, cmd, angolo):
        try:
            self._log("brake", cmd, "%.1f" % angolo, "freno_asmile: " + str(self._nota())[:200].replace(",", ";"))
        except Exception:
            pass

    def pwm(self, angolo):
        self._s.pwm(angolo)
        self._scrivi("pwm", angolo)

    def libera(self):
        self._s.libera()
        self._scrivi("free", getattr(self._s, "ultimo", 0.0) or 0.0)

    def chiudi(self):
        self._s.chiudi()

    def __getattr__(self, k):                        # ultimo, claimed, ... del servo vero
        return getattr(self._s, k)


def crea_servo():
    """PWM hardware se l'overlay si carica, altrimenti lgpio (come prima)."""
    try:
        return ServoPwmHw()
    except Exception as e:
        print("[LIMITER] PWM hardware non disponibile (%r): uso lgpio" % (e,), flush=True)
        return ServoLgpio()


class ServoOmbra:
    """SHADOW MODE (Daniele 23/11): stesso controllo, sensori veri, ma il servo NON viene mai toccato. Ricorda solo l'angolo
    che avrebbe comandato: GPIO12 resta libero (nessun lock, nessun claim)."""

    def __init__(self):
        self.angolo = 0.0

    def pwm(self, angolo):
        self.angolo = float(angolo)

    def libera(self):
        pass

    def chiudi(self):
        pass


class RegistroOmbra:
    """Una riga per ciclo con quello che il limiter avrebbe fatto, per confrontarlo con le frenate di Daniele (persistente in /data)."""
    CAMPI = ["t_ms_reg", "t_wall", "t", "fonte", "v", "a", "dec", "v_enc", "a_enc", "enc_fresco", "v_fus", "dec_imu", "d03", "imu_ok",
             "frena", "livello", "a_des", "target", "angolo", "tetto", "rilascia_ora", "bloccato", "motivi", "emergenza", "ina_ma",
             "av_vivo", "av_comanda", "av_livello", "av_d", "av_req", "av_fase", "av_target", "av_applicato",
             # 10/12 freno di Asmile: chi ha vinto, cosa chiedeva il limite, interruttori, e la richiesta di Asmile per allinearla
             # al suo registro (seq, t_ms = orologio camere/sensor_hub) -- colonne IN CODA: i lettori vecchi leggono per posizione
             "fase", "lim_target", "lim_ombra", "vince", "av_comanda_ok", "av_seq", "av_t_ms", "av_t_mono", "av_v_obiettivo",
             "av_a_voluta", "av_regola"]

    def __init__(self, cartella="/data/logging/limiter_v3"):
        import csv
        os.makedirs(cartella, exist_ok=True)
        self.f = open(os.path.join(cartella, time.strftime(("ombra" if "--ombra" in sys.argv else "attivo") + "_%Y%m%d_%H%M%S.csv")),
                      "w", newline="")
        self.w = csv.writer(self.f)
        self.w.writerow(self.CAMPI)
        self.n = 0

    def scrivi(self, r):
        # 03/12: t_ms_reg = CLOCK_BOOTTIME ms (stesso orologio di sensor_hub e camere), colonna in testa; flush a riga.
        # Disco pieno/errore di scrittura: il registro salta la riga, mai un'eccezione nel ciclo del freno.
        try:
            self.w.writerow([int(time.clock_gettime(getattr(time, "CLOCK_BOOTTIME", time.CLOCK_MONOTONIC)) * 1000), round(time.time(), 3)]
                            + [r.get(k) if not isinstance(r.get(k), float) else round(r.get(k), 4) for k in self.CAMPI[2:]])
            self.f.flush()
        except OSError:
            pass
        self.n += 1


class LettoreSensori:
    """Tutte le letture in try: un sensore che sbaglia = None, mai un'eccezione nel loop. Percorsi e bus iniettabili (test)."""

    def __init__(self, bus=None, enc_file=ENC_CUM_FILE, ble_file=BLE_FILE, gps_json=GPS_JSON, emerg=EMERGENCY_FLAG,
                 avoid_file=AVOID_FILE):
        if bus is None:
            import smbus2
            bus = smbus2.SMBus(1)
            bus.write_byte_data(IMU_ADDR, 0x6B, 0x00)
        self.bus = bus
        self.enc_file, self.ble_file, self.gps_json, self.emerg = enc_file, ble_file, gps_json, emerg
        self.avoid_file, self._avoid_m, self._avoid = avoid_file, None, None
        self._ult_enc_t = None
        self._ult_gps_t = None
        self._ult_ble_m = None
        self._raw_prec = None
        self._raw_uguali = 0

    def imu(self):
        try:
            b = bytes(self.bus.read_i2c_block_data(IMU_ADDR, 0x3B, 14))
        except Exception:
            return None
        if len(b) != 14:
            return None
        self._raw_uguali = self._raw_uguali + 1 if b == self._raw_prec else 0
        self._raw_prec = b
        if self._raw_uguali + 1 >= 5:                     # 14 byte identici da 5 cicli: sensore congelato/sleep -> nessun dato
            return None
        ax, ay, az, _, gx, gy, gz = struct.unpack(">hhhhhhh", b)
        return (ax / 16384.0, ay / 16384.0, az / 16384.0, gx / 131.0, gy / 131.0, gz / 131.0)

    def ina_ma(self):
        """Corrente servo da tensione di shunt (reg 0x01, 10 uV/LSB, shunt 0.1 ohm): non serve calibrazione. None se non risponde."""
        try:
            r = self.bus.read_i2c_block_data(INA_ADDR, 0x01, 2)
            return struct.unpack(">h", bytes(r))[0] * 0.01 / 0.1
        except Exception:
            return None

    def enc(self):
        try:
            with open(self.enc_file) as f:
                c, tb = f.readline().split()[:2]
            c, tb = int(c), float(tb)
        except (OSError, ValueError):
            return None
        if tb == self._ult_enc_t:
            return None
        self._ult_enc_t = tb
        return (tb, c)

    def gps(self):
        try:
            with open(self.gps_json) as f:
                txt = f.read()
            j = json.loads(txt)
            ts = j.get("ts")
        except (OSError, ValueError, AttributeError):
            return None
        if ts == self._ult_gps_t:
            return None
        self._ult_gps_t = ts
        return parse_gps(txt)

    def ble(self):
        try:
            st = os.stat(self.ble_file)
            if st.st_mtime == self._ult_ble_m or time.time() - st.st_mtime > 3.0:
                return None
            self._ult_ble_m = st.st_mtime
            with open(self.ble_file) as f:
                return parse_ble(f.readline())
        except OSError:
            return None

    def avoid(self):
        """ultimo messaggio di avoid_collision (riletto solo se il file cambia). Freschezza: la decide Controllo col t_mono."""
        try:
            m = os.stat(self.avoid_file).st_mtime_ns
            if m != self._avoid_m:
                self._avoid_m = m
                with open(self.avoid_file) as f:
                    d = json.load(f)
                self._avoid = d if isinstance(d, dict) else None
        except (OSError, ValueError):
            self._avoid = None
        return self._avoid

    def campione(self, t):
        return Campione(t=t, enc=self.enc(), imu=self.imu(), gps=self.gps(), ble=self.ble(), ina_ma=self.ina_ma(),
                        emergenza=os.path.exists(self.emerg), avoid=self.avoid())


def main():
    ombra = "--ombra" in sys.argv
    try:
        cfg = carica_soglie()                       # validazione completa: se sbaglia si esce SENZA toccare il pin
    except SogliaError as e:
        print("[LIMITER] soglie non valide, non parto: %s" % e, flush=True)
        scrivi_stato(STATO_DEFAULT, {"t": time.time(), "stato": "NON_PARTITO", "errore": str(e)})
        return 2
    lock = None
    if ombra:
        servo = ServoOmbra()                        # ombra: il freno NON si tocca, niente lock su GPIO12
        print("[LIMITER] SHADOW MODE: calcolo e registro, il freno non viene comandato", flush=True)
    else:
        try:
            lock = acquisisci_lock()
        except LockError as e:
            print("[LIMITER] non parto: %s" % e, flush=True)
            scrivi_stato(STATO_DEFAULT, {"t": time.time(), "stato": "NON_PARTITO", "errore": str(e)})
            return 3
        servo = crea_servo()
    ctl_ref = []                                     # la nota del log uscite la scrive Controllo (chi vince, richiesta, fase)
    if not ombra:
        servo = ServoConLog(servo, lambda: getattr(ctl_ref[0], "nota_servo", "") if ctl_ref else "")
    registro = None
    if cfg.get("avoid_collision", {}).get("attiva"):
        try:                                             # registro unico con avoid_collision e master (30/11)
            from avoid_collision.registro import Registro
            registro = Registro("/data/logging/avoid_collision", "speed_limiter")
            registro.scrivi("avvio", ombra=ombra)
        except Exception as e:                           # il registro non deve mai fermare il freno
            print(f"[LIMITER] registro avoid_collision non disponibile: {e!r}", flush=True)
    ev = None                                        # 03/12: registro EVENTI persistente con t_ms_reg (avvio, fonte, avvisi, errori, stop)
    try:
        from avoid_collision.registro import Registro as _Reg
        ev = _Reg("/data/logging/limiter_v3", "speed_limiter_v3")
    except Exception as e:                           # il registro non deve mai fermare il freno
        print(f"[LIMITER] registro eventi non disponibile: {e!r}", flush=True)

    def reg_ev(cosa, **dati):
        try:
            if ev is not None:
                ev.scrivi(cosa, **dati)
        except Exception:
            pass

    def log_ciclo(msg):
        print(msg)
        reg_ev("errore" if "ERRORE" in msg or "troppi errori" in msg else "avviso", msg=msg[:600])
    import hashlib
    reg_ev("avvio", ombra=ombra, pid=os.getpid(), soglie_md5=hashlib.md5(json.dumps(cfg, sort_keys=True, default=str).encode()).hexdigest())
    ctl = Controllo(cfg, servo, log_eventi=lambda t, da, a, m: (print(f"[FONTE] {da} -> {a}: {m}", flush=True),
                                                                reg_ev("fonte", da=da, a_fonte=a, motivo=m)),
                    registro=registro, file_comanda_ok=FILE_COMANDA_OK, file_limite_ombra=FILE_LIMITE_OMBRA)
    print("[LIMITER] freno di Asmile %s, limite di velocita' %.1f km/h %s" % (
        "ATTIVO" if os.path.exists(FILE_COMANDA_OK) else "SPENTO (manca %s)" % FILE_COMANDA_OK, cfg["velocita"]["v_max_kmh"],
        "IN OMBRA" if os.path.exists(FILE_LIMITE_OMBRA) else "ATTIVO"), flush=True)
    reg_ev("interruttori", asmile_comanda_ok=os.path.exists(FILE_COMANDA_OK), limite_ombra=os.path.exists(FILE_LIMITE_OMBRA),
           v_max_kmh=cfg["velocita"]["v_max_kmh"], tutto_in_ombra=ombra)
    ctl_ref.append(ctl)
    reg = RegistroOmbra()                           # registro di ogni ciclo, in ombra e da attivo (confronto con Daniele)
    battito = [time.monotonic()]
    passo0 = ctl.passo

    def passo_registrato(c):
        r = passo0(c)
        battito[0] = time.monotonic()
        reg.scrivi(r)
        return r
    ctl.passo = passo_registrato
    if not ombra:
        import threading

        def cane_da_guardia():
            """redteam 23/11: se il loop si blocca col freno tirato, il pulse-and-free lascia il freno dov'e'. Battito fermo
            da 0,5 s -> freno a 0 tenuto 0,6 s, pin libero, uscita (il master/systemd vede il processo morto)."""
            while True:
                time.sleep(0.1)
                if time.monotonic() - battito[0] > 0.5:
                    print("[LIMITER] CANE DA GUARDIA: loop fermo da >0,5 s -> freno a 0 ed esco", flush=True)
                    try:
                        chiudi_servo(servo, 0.6)        # a 0 a rampa (mai a scatto), tenuto 0,6 s, pin libero
                    finally:
                        os._exit(4)
        threading.Thread(target=cane_da_guardia, daemon=True).start()
    sens = LettoreSensori()
    run = [True]
    fermato = [False]

    def _ferma(*_):
        fermato[0] = True
        run[0] = False
    signal.signal(signal.SIGTERM, _ferma)
    signal.signal(signal.SIGINT, lambda *_: run.__setitem__(0, False))
    codice = 1
    try:
        codice = esegui(ctl, sens, servo, run, log=log_ciclo)
    finally:
        reg_ev("stop", codice=codice, fermato_dal_master=fermato[0])
        if fermato[0] and not ombra:
            # 25/11 Daniele: fermato dal master (interruttore su 0): il freno resta dov'e' e si libera il pin; lo
            # stazionamento lo fa il master a rampa partendo da qui (/run/freno_angolo). Niente passaggio da 0.
            try:
                servo.libera()
            finally:
                try:
                    servo.chiudi()
                except Exception:
                    pass
        else:
            chiudi_servo(servo, cfg["freno"]["uscita_tieni_s"])  # caduta: a 0 a rampa, tenuto, poi pin libero
        ctl.rampa.azzera()
        scrivi_stato(STATO_DEFAULT, {"t": time.time(), "stato": "FERMATO", "codice": codice})
        if lock is not None:
            lock.close()
        reg.f.close()
    return codice


if __name__ == "__main__":
    sys.exit(main())
