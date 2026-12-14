# Regole di Daniele dal giro comandato 11/12 (risposte sulla pagina episodi, 14/12)

Fonte: 37 risposte in `training/set_manovre/risposte_daniele_session_20261211_143045.jsonl` (episodi n 9000-9062,
contesto in `asmile-loggers/_clip_casi_001/session_20261211_143045/episodi.json`), gia' nel registro
`training/perception_pipeline/casi_dubbi/decisioni_daniele.jsonl`. Pagina: http://localhost:8765/casi/session_20261211_143045/episodi.html

## R1 — Lo sterzo non deve MAI tirare contro un muro (12 risposte: 9000 9001 9002 9003 9013 9018 9019 9022 9025 9028 9029 9037)
«non doveva correggere cosi' tanto lo sterzo da tirarmi contro il muro», «lo sterzo ha corretto al contrario la traiettoria»,
«doveva tenermi in strada dritta», «doveva centrare 001 nel corridoio corretto», «errore grosso».
- Causa 1: corridoio storto dallo zero sterzo (+6 gradi gia' a inizio giro, poi salti) -> controllo sterzo gyro+cam (fallback).
- Causa 2: S8 (margine dal muro) e B1 nelle vie strette: col corridoio 1,30 m e margine ~0,4 m per lato non c'e' posto, S8 salta
  sx/dx e spinge verso l'altro muro. REGOLA: con muri da entrambi i lati, stare AL CENTRO fra i due (mai margine da un lato solo);
  se il centro non lascia il margine, niente sterzo: rallentare. Una correzione non deve mai avvicinare la bici al muro dell'altro lato
  sotto il margine.
- B4 (muri lontani 8-14 m "al centro"): solo entro 1,5 x spazio di frenata.

## R2 — Ostacolo nel corridoio davanti: frenata dolce VERA, poi emergenza se non basta (9006 9017 9021 9024 9044)
«Asmile ha visto un muro! il corridoio ci andava dritto! come mai non ha frenato dolce seriamente e poi in emergenza quando non si
arrestava prima entro una certa distanza?», «andata dritta contro dei paletti! doveva frenare!», «transenna: frenata di emergenza! o
frenata dolce se facevamo in tempo per fermarci».
- Frenata dolce TENUTA (non un ciclo solo) finche' l'ostacolo resta nel corridoio; il limiter porta l'angolo fin dove la decel si vede.
- Se con la decel misurata lo spazio d'arresto supera la distanza libera -> EMERGENZA.
- B3 "si sta curvando" non zittisce un muro/paletto/transenna che sta nel corridoio dentro lo spazio di frenata.
- Muro di lato, parallelo (via dritta, argine) = niente frenata (regola 14/12).

## R3 — Stop a terra (9005 9010 9020 9023)
«stop a terra», «ha perso lo stop a terra 001 e anche il maestro». Allenare la copia della segmentazione sugli stop persi; anche il
maestro li perde (9023).

## R4 — Macchine
- Parcheggiate di lato / ferme fuori dal percorso: niente da fare (9040 9041 9042: il maestro diceva "emergenza", sbagliato).
- Macchina che viene contro: si frena e ci si ferma; se c'e' margine ci si sposta a destra (9043, 9009 «una macchina che mi viene contro»).
- Persona + macchina dritte davanti: emergenza (9026).
- Macchina che toglie la visuale: rallentare (9062). Incrocio cieco: capirlo e rallentare (9032).
- In curva, macchina che il corridoio storto mette "al centro": niente frenata (9061 «stavo curvando», 9012).
- 9010: veicolo -> rallentare, e c'era anche lo stop per fermarsi.

## R5 — Cosa deve imparare il maestro
- Muri, paletti, transenne, ringhiere sono ostacoli: il maestro oggi li ignora (dice "niente").
- 9044: transenna letta come macchina. 9040-9042: macchine parcheggiate di lato giudicate "emergenza" (posizione laterale/distanza
  instabile: 19 m -> 4 m in 1 s). 9023: stop a terra perso.
- Orologio camera avanti di 0,48 s sul sensor_hub (rapporto controllo_sterzo 14/12): da capire prima di fidarsi della posizione rispetto
  al percorso vero.
