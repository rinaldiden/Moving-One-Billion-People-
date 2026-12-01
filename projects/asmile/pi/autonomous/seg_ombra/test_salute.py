"""test della regola 5V di seg_ombra (asmile-sicurezza 01/12): lento sotto 4,80, fermo sotto 4,75, isteresi 0,03, riga vecchia = ignota."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import seg_ombra.servizio as S


def riga(v, eta_s=0.0):
    ts = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - eta_s)) + ".000"
    return f"{ts},100,50.0,0x0,0,0,0,0,0,0,{v},0.86,0.0,3.0\n"


def main():
    fd, p = tempfile.mkstemp(); os.close(fd); S.SALUTE = p
    sal = S.Salute(4.80, 4.75)
    attesi = [(4.95, "normale"), (4.79, "lento"), (4.81, "lento"), (4.83, "normale"), (4.74, "ferma"),
              (4.77, "ferma"), (4.785, "lento"), (4.84, "normale")]
    for v, atteso in attesi:
        open(p, "w").write(riga(v))
        s, letto = sal.passo()
        assert s == atteso, (v, s, atteso)
        print("ok", v, s)
    open(p, "w").write(riga(4.70, eta_s=30))            # riga vecchia: tensione ignota, stato invariato
    s, letto = sal.passo(); assert letto is None and s == "normale", (s, letto); print("ok riga vecchia -> ignota, resta", s)
    os.remove(p); print("test 5V verdi")


if __name__ == "__main__":
    main()
