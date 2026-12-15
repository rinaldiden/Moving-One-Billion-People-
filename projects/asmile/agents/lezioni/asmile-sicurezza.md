# Lezioni di asmile-sicurezza

Scritte da palla.py (VETO dei critici + bilanci giusto/sbagliato). Leggile prima di ogni lavoro.

- 2026-11-23 GIUSTO (`projects/asmile/agents/rapporti/speed_limiter_v3_sicurezza.md`): Letto ogni percorso verso b.pwm, provato in Python che NaN non alza il tetto, trovato che la ricalibrazione IMU dipende dall'encoder (anti cieca con encoder bloccato)
- 2026-11-23 SBAGLIATO (`projects/asmile/agents/rapporti/speed_limiter_v3_sicurezza.md`): Niente di sbagliato; non ho eseguito i test ne' simulato i guasti, solo lettura statica
- 2026-11-23 GIUSTO (`projects/asmile/agents/rapporti/speed_limiter_v3_sicurezza.md`): Stavolta ho eseguito: pytest 91 verdi e 2 scenari miei (encoder bloccato con IMU che vibra; ruota sollevata girata a mano: servo a 31 gradi per 1.5 s poi 0). Ho trovato fuori dal diff che gps_state.json lo scrive solo v2 e che il master lancia v2 con Popen, non da servizio
- 2026-11-23 SBAGLIATO (`projects/asmile/agents/rapporti/speed_limiter_v3_sicurezza.md`): Nel primo giro avevo chiesto il filtro |a| istantaneo 0.7-1.3 g: avrebbe cancellato le impuntate vere (0.50-1.41 g); il produttore aveva ragione a cambiarlo. Prima di proporre un filtro devo confrontarlo coi dati veri
- 2026-11-24 GIUSTO (`agents/rapporti/regolatore_fascia_contatto_20261124.md`): provato il glitch con salti sintetici, letto controllo.py per l'ordine anti-impuntata
- 2026-11-24 SBAGLIATO (`agents/rapporti/regolatore_fascia_contatto_20261124.md`): niente di sbagliato; non ho girato la sim 36 celle del ramo, mi fido dei numeri del report
- 2026-12-14 GIUSTO (`agents/rapporti/sicurezza_arbitro_freno_20261214.md`): attaccato l'arbitro con 7 scenari propri sull'harness: trovati 3 buchi veri (S2,S3,S4) oltre a quelli letti nel codice; baseline dei 36 test rossi confrontata con HEAD
- 2026-12-14 SBAGLIATO (`agents/rapporti/sicurezza_arbitro_freno_20261214.md`): niente di sbagliato; NON verificato sul Pi: tempi di riavvio arbitro, latenza pinctrl, jitter RT, I2C a due lettori
- 2026-12-14 GIUSTO (`projects/asmile/agents/rapporti/sicurezza_v1_2_3_20261214.md`): Letto il codice vero invece di fidarmi dei rapporti: ho trovato che activate() del master blocca 6,5 s e l'arbitro si disarma a 5,04 s a ogni ON, provato con un attacco sull'harness; verificato che il pacchetto A ha il limiter vecchio e B non e' in nessun deploy; C1-C6 riletti nel codice, 176 test B + test A rilanciati, rossi A confrontati con la v1.2.2
- 2026-12-14 SBAGLIATO (`projects/asmile/agents/rapporti/sicurezza_v1_2_3_20261214.md`): Avevo pensato a un bug del buzzer (gpiochip 0 contro 4) e l'ho declassato dopo aver visto che nel repo coesistono entrambi: resta NON VERIFICATO sul Pi. Non ho misurato RT/I2C/rilascio reale (Pi spento)
