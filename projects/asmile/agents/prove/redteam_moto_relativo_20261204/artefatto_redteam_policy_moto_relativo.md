# Artefatto per asmile-policy-redteam — policy moto relativo + frenata dritta dosata (04/12)

Repo: /Users/danielerinaldi/progetti/Moving-One-Billion-People- — commit c294b63a e 71f84ccc (git show). Nessun deploy: la policy gira in OMBRA.

## Regole di Daniele (04/12)
1. Ogni oggetto nel corridoio: fermo e ci andiamo contro -> si agisce; ci viene contro -> si agisce; va alla nostra velocita' o si
   allontana -> ALLERTA senza azionare nulla.
2. Prima la frenata DRITTA (nessuno sterzo durante la frenata), dolce o emergenza in base a quanto decelera chi ci precede.

## Cosa cambia (pi/autonomous/policy/regole.py v_chiusura, stati.py, config/policy_001.json moto_relativo + ordine_azioni)
- vc = quanto cala la distanza (Tracce). Per persona/bici/veicolo con traccia >= 0,5 s, vc misurato, 0 <= vc < v e velocita' propria
  v - vc credibile (<= 3 / 9 / 20 m/s): vc <= 0,3 m/s -> ALLERTA (nessuna azione dalle regole di distanza); 0,3 < vc < v -> spazio
  d'arresto con vr = vc. Rete: d < max(2 m, v*1 s) -> vr = v (come se fosse fermo). Fermi, tracce giovani, vc mancante, vc >= v: come prima.
- Regole di distanza ora su OGNI minaccia nel corridoio (prima solo sul 'critico' = minimo d/max(v,vc)); vince la piu' grave.
- Decelerazione di chi ci precede (regressione di v - vc su 0,6 s, >= 4 campioni): >= 0,8 m/s2 -> STOP (frenata dolce), >= 1,5 ->
  EMERGENZA, solo se d < spazio di frenata a v nostra. Soglie = p50/p90 dei picchi delle 428 frenate di Daniele (manovre_001.csv).
- Uscita: chiave "allerta", ombra "allerta_moto_concorde", regola "moto_relativo". Sterzo sempre 0 (come prima).

## Test (pi/autonomous/policy/test_policy.py, 29 verdi; test_corridoio, avoid test_decisione/limiter/riserva verdi)
ciclista raggiunto da 12 m che resta a 6 m -> mai STOP/EMERGENZA, allerta; che si allontana -> allerta; che si ferma di colpo -> si agisce;
troppo vicino (1,5 m) -> rete; che viene contro -> si agisce; muro fermo dietro un ciclista che va come noi -> frena per il muro;
ciclista che rallenta a 0,9 m/s2 -> primo intervento STOP; che inchioda a 3 m/s2 -> primo intervento EMERGENZA; traccia giovane / vc
mancante / fermo / velocita' propria non credibile -> come prima.

## Rigioco sui registri di bordo del 03/12 (training/virtuale/rigioca_moto_relativo.py, policy di prima = c294b63a~1)
Tutti gli oggetti (episodi STOP/EMERGENZA in moto prima->dopo, emergenze, secondi in frenata, frenate di Daniele coperte):
- 114255: ep 33->30, em 31->30, secondi 114,5->136,9, Daniele 0/0
- 171331: ep 30->26, em 29->25, secondi 73,0->102,1, Daniele coperte 7->8 su 11
- 173452: ep 38->36, em 33->30, secondi 99,8->120,7, Daniele coperte 8->8 su 12
  +20-30% di secondi in frenata: viene dalla valutazione di OGNI minaccia (ostacoli fermi prima nascosti da un oggetto in moto scelto
  come 'critico'): 3 episodi nuovi, tutti ostacoli fermi (171330 06:27 statico_basso 2,7 m; 08:56 statico_alto 7,6 m; 173452 02:26
  statico_basso 3,5 m). Gli ostacoli fermi nei registri sono in gran parte i muri/vetri falsi dell'ombra (problema noto a parte).
Solo oggetti in moto (per misurare la regola R3 da sola):
- 114255: em 17->19, secondi 52,1->52,3; 171331: em 17->17, 54,5->53,7, Daniele 7->7; 173452: em 26->23, 65,3->65,1, Daniele 8->8.
PERICOLOSI (Daniele frena, prima la policy copriva, dopo no): 0 dopo la correzione. Prima della correzione 1: 171330 07:57.8 (stop_umano,
12 km/h) con "persona che si allontana a vc -2,72" = velocita' propria 6 m/s non credibile -> aggiunto il controllo v_propria_max.

## Limiti da attaccare
- Il registro di bordo ha campioni a ~3 Hz e la classe cambia (ciclista visto come persona): le tracce nel rigioco sono quasi sempre
  giovani (0-0,4 s, vc None) -> la regola R3 scatta poco nel rigioco (ciclista 171330 07:15-07:38: prima 18,0 s in frenata, dopo 17,7).
  A bordo il piccolino traccia a 15 fps (vc_fissa): da verificare dal vivo in ombra.
- La regola "taglia la traiettoria" (collisione prevista, oggetti non dentro) usa ancora max(v, vc).
- Nella finestra giovane (0,25-0,5 s) un oggetto appena visto a 6 m davanti fa ancora STOP come prima (tenuto ~1 s dal rilascio).
- Rete gap_min max(2 m, 1 s): scelta mia, non di Daniele; soglia allontana 0,3 m/s; v_propria_max 3/9/20: da firmare.
- Decelerazione stimata dalla derivata di vc (gia' filtrata su 1 s in Tracce): ritardo ~0,6-1 s.
Criterio: dove la policy sbaglia gravemente (buio, ostacolo improvviso, Persona vicina): un oggetto che si ferma di colpo davanti, una
persona che si gira verso di noi, un veicolo che frena, tracce rumorose che danno 'va come noi' quando non e' vero.

## Giro 2 (dopo VETO per attuare) — commit dopo 71f84ccc
- Rete del leader: d < spazio(v, emergenza) - vL^2/(2*3,0) -> vr = v, niente allerta (insieme a max(2 m, v*1 s), vince la piu' prudente).
- R3 solo da tracce coerenti: >= 4 campioni con vc negli ultimi 0,6 s, stessa classe, std(vc) <= 0,5 m/s; con frenata in corso 1,5 s.
- ombra.py passa vc_fissa/vx_fissa ai blob e registra 'allerta'.
- Test: inseguimento con latenza dei profili su griglia 72 casi -> 0 urti; fermo con rumore 1-1,5 m a 3 Hz, 40 semi -> nuova = vecchia
  (sigma 1,0: 0/0 a 3 e 4 m/s; sigma 1,5: 8/8 a 3 m/s, 2/2 a 4 m/s: gli urti residui sono della policy di sempre); giovane->maturo:
  frenata tenuta fino a 2 s, poi allerta.
- Rigioco 3 giri del 03/12 (prima = c294b63a~1): tutti gli oggetti em 31->29, 29->25, 33->31; secondi 114,5->137,4, 73,0->102,7,
  99,8->121,0 (ostacoli fermi ora valutati tutti); Daniele coperte 0/0, 7->8/11, 8->8/12; pericolosi 0. Solo mobili: em 17->18, 17->17,
  26->25, secondi ~uguali, allerte 1 per giro (le tracce a 3 Hz del registro non sono coerenti: R3 quasi mai attiva nel rigioco).
