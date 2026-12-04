# Deploy in OMBRA su #001 — corridoio 1,30 + policy moto relativo (04/12)

Ok di Daniele 04/12 ("ok per il deploy"). asmile-sicurezza: **ALLOW in ombra** alle condizioni C1-C4. Redteam policy: PASSA ombra
(attuazione aperta, rete del leader 3 m/s2 non firmata). Si fa alla prossima accensione di #001 (solo Pi, interruttore OFF).

## Condizioni
- C1 niente sessione in registrazione durante la copia (nessun *_right.h264 che cresce); altrimenti fermare il servizio ombra_giro, copiare, riavviarlo.
- C2 controlli prima (sola lettura): asmile-autoupdate non enabled; /data/camere_dirette assente; nessun --comanda in ombra_giro.sh;
  /data/asmile_comanda_ok assente; /data/limiter_ombra presente; master_switch enabled; servofreno disabled; /data >= 2 GB liberi.
- C3 md5 dei file sul Pi contro HEAD prima di copiare; drift su file fuori lista -> fermarsi e dirlo.
- C4 Pi acceso e Daniele che conferma. Mai reboot, mai safe_shutdown.

## File (base /home/asmile/wip/Moving-One-Billion-People-/projects/asmile/, vista viva + /media/root-ro con remount rw->ro in trap, .bak_20261204, md5 uguali)
1. config: config/soglie_attuazione_001.json, config/avoid_collision_001.json, config/policy_001.json
2. codice: pi/autonomous/corridoio.py, pi/autonomous/policy/{mondo,regole,stati,ombra}.py,
   pi/autonomous/avoid_collision/decisione.py (solo se md5 diverso da HEAD), avoid_collision/servizio.py (solo commento, facoltativo)
3. facoltativi: pi/autonomous/object_depth.py, pi/autonomous/avoid_collision/muro_veloce.py
Copia: cartella di appoggio sul Pi, poi cp+mv file per file nell'ordine (config, codice), md5 di tutti prima di qualsiasi riavvio.
Non copiare: parametri.py, soglie.py, freno, master_switch, speed_limiter, hw*.py.

## Servizi
Registrazione ferma: nessun riavvio (ombra_giro lancia avoid+policy col codice nuovo alla sessione dopo). Se fermato: systemctl restart ombra_giro.
Mai toccare speed_limiter, master_switch, servofreno.

## Controlli dopo
1. da pi/autonomous: python3 -c "from soglie import Soglie; print(Soglie('asmile-001').p['larghezza_corridoio_m'])" -> 1.3
2. prima sessione: /data/logging/avoid_collision/ riga cosa="corridoio" larghezza_m=1.3 (1.5 o 1.1 = file misti: fermare ombra_giro, avvisare)
3. riga policy_avvio, nessuna policy_spenta; righe policy con comanda=false e campo allerta; policy_errore ~0
4. calcolo_s per campione << 66 ms
5. master_switch enabled, servofreno disabled; /data/limiter_ombra intatto; nessun /tmp/emergency_brake
6. bash deploy/registra_deploy.sh 001 "ombra 04/12: corridoio 1,30 + policy moto relativo"
Rollback: ripristinare i .bak_20261204 e riavviare solo ombra_giro.
