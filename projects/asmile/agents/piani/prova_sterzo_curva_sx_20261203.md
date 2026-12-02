# Prova sterzo 03/12/2026 pomeriggio — curva a sinistra di 90° dopo casa (BOZZA)

Richiesta di Daniele (02/12 sera): in una curva conosciuta, vista dal GPS e riscontrata dalle camere, mentre lui va piano in
bici, **Asmile aziona lo sterzo** per una curva a sinistra di 90° — quella che fa a ogni partenza da casa, ~100 m dopo, prima
di entrare nella piazza. Si fa solo quando depth e frenata funzionano. Il motore si muove solo dopo "vai" esplicito, con
direzione attesa dichiarata (feedback_motor_command_explicit_go), asmile-sicurezza prima.

## Cosa sappiamo già (dai giri registrati)
- Svolte a sinistra di 60-90° nei primi 300 m dalla partenza da casa (46,21725 N, 10,17514 E): **sterzo al piantone 15-21°**
  a **10-13 km/h**, velocità di sterzata tipica (p90) **15-28 °/s**, punte 35-60 °/s, durata 7-9 s
  (training/traiettoria/curva_casa_sx.py, curva_casa_sx.json).
- Sterzo #001: encoder piantone AMT22 14 bit, zeri del 13/11 (centro 4112, finecorsa 2028/6168, ±45°), 0,02197 °/step.
- Controllo approvato il 09/11 (pi/steering/sterzo_fluido_001.py): il Pi comanda CORRENTE (SET_CURRENT) a 400 Hz sull'encoder,
  kp 3, KD 0,6, micro-rampa, 20 °/s di default.
- Coppia bassa del motore #001 (Nm/A al piantone ~0,07 contro ~0,54 di asmile2): per questo il VESC è stato alzato a 100 A
  il 10/11. Daniele propone **60 A di corrente di fase massima** per la prova, poi misurare quanto assorbe davvero
  (fase) e quanto dalla batteria.

## Cosa manca (da chiudere prima del "vai")
1. **Il punto esatto della curva**: dal solo GPS non esce (fix spesso assente nei file del sensor_hub). Da fare: trovarla nei
   video dei giri che partono da casa (svolta a sinistra + ingresso piazza) e prendere il tratto di traccia in cui il GPS ha il fix.
2. **Zeri dello sterzo ancora validi?** Se l'encoder del piantone è stato toccato dopo il 13/11, vanno rifatti PRIMA di
   azionare (regola nel file dei limiti). Controllo: manubrio dritto -> lettura ~4112.
3. **Parametri VESC da confermare con Daniele**: corrente di fase max 60 A (oggi in flash 100 A), limite di corrente
   BATTERIA (da decidere: proposta 15-20 A per la prova), rampa, temperatura di stop.
4. **Come si riprende il manubrio**: interruttore (master_switch) = sterzo libero subito; e il controllo molla se la
   corrente resta al massimo per più di un tempo breve (Daniele che tiene).
5. **Cosa comanda la sterzata**: per la prima prova, il profilo della curva di Daniele stesso (angolo nel tempo, scalato con
   la velocità della ruota), che parte quando GPS + camere dicono "inizio curva"; limiti: max 21°+margine, max 30 °/s.
6. **Registro**: corrente di fase e batteria, angolo voluto vs angolo vero, velocità, tutto nel registro unico.

## Proposta di protocollo (da firmare da Daniele)
1. A bici ferma sul cavalletto: sterzata 0 -> 15° sx -> 0 a 20 °/s con 60 A di fase massima; misura correnti.
2. A mano, bici spinta a passo d'uomo nel punto della curva: solo il profilo, Daniele con le mani pronte.
3. In sella a 5-8 km/h: la curva vera, una volta; poi confronto col suo profilo.
