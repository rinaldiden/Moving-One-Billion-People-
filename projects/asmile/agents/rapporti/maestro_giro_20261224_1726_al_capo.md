# Giro 24/12 17:26 (v1.2.18) — cosa ha deciso Daniele col maestro, da preparare (capo)

Sessione `session_20261224_172619`. Decisioni scritte in `.collegio/DECISION_LOG.md` D082.1-D082.11 (24/12 sera), parole di Daniele in
`agents/richieste.py` R026-R035, lezioni in `agents/lezioni/daniele.md`. Analisi: `maestro_giro_20261224_1726_fotogrammi.md`.
Video con gli occhi di Asmile (segmentazione del Pi, oggetti tenuti/scartati, regola, freno e sterzo chiesti/eseguiti):
`training/virtuale/video_asmile_2412.py <10000-10004>` -> `asmile-loggers/_clip_casi_001/session_20261224_172619/asmile_<n>.mp4`
(attenzione: corridoio disegnato dritto, gli oggetti Asmile li misura sul corridoio curvo).

Il maestro non tocca il Pi. Ogni punto: test che FALLISCE sulla 1.2.18 coi fotogrammi indicati, poi rigioco dei giri 16/12, 11:34 e
24/12 (nessuna frenata/emergenza/sterzata nuova dove Daniele passava), mock, sicurezza, firma di Daniele.

| # | cosa cambia | dove oggi (asmile_v1_2_16) | test che deve fallire sulla 1.2.18 |
|---|---|---|---|
| D082.1 + D082.6 | OGNI frenata sullo spazio di frenata alla v (latenza + decel necessaria), nessuna soglia in metri fissi | B3_SUBITO_D 3,2 `regole_asmile.py:290,784`; O1_MURO_RALLENTA_D `:291`; DAV_D_* / ALB_D / D065_*_D `guida_v1212.py:81-110` | 411,3-414,9 s: B3 frena (morde) dal primo fotogramma |
| D082.8 | decel necessaria > frenata dolce (A_PICCO 1,6) = EMERGENZA subito, ogni regola e segmento, anche in curva (restano N_EMERG, salto stereo, uscita di lato) | SG cap `:508` e «niente emergenza» `:425`; E3 dopo 1,1 s `:230`; B3 «mai emergenza» `:739` | 560,1 s = emergenza |
| D082.2 | porta/portone/cancello = struttura (non vetro): F2 non la butta; esempi di portoni di notte alla copia della segmentazione | `classi_pi.json` porta macro vetro; F2 `regole_asmile.py:584-585` | porta tenuta 412,3-414,6 s e 525,6-529,3 s |
| D082.3 + D082.7 | distanza e posizione di lato di un muro si controllano coi punti attorno e col piede sul piano strada; F10 non butta misure coerenti coi pezzi vicini; margine «a pochi cm» con strada segmentata di lato > 0,5 m non fa sterzare | F10 in `asmile_nuovo.py`/`regole_asmile.py`; margini `asmile_nuovo.py:990-1015` | 413,7-415,6 s muro davanti <= 5 m tenuto; 526,7 s margine sx >= 0,8 m, niente DX |
| D082.11 | oggetto fermo che non si avvicina quanto dice la ruota = misura sbagliata (stima da ruota + punti attorno); strada che FINISCE nel corridoio (cordolo/prato/aiuola/gradino) dentro lo spazio di frenata = ostacolo, fermi a ~1 m; F1 solo di lato/piccolo | F1 `regole_asmile.py:582-583`; F10 | 461-465,5 s frena e si ferma prima del cordolo |
| D082.10 | cartello STOP plausibile + strada che finisce/incrocio a T = stop anche senza linea vista (di notte); + OSM | L1 `regole_asmile.py:427` (cartello solo con incrocio/linea) | 457-460 s = stop_linea |
| D082.4 | solo la correzione PER DISTANZIARSI da un muro: quanto manca al margine, gradi che calano con la v, molla appena il margine MISURATO torna (non a muso 6°). «Centro fra i muri» invariato | `gradi_margine` `regole_asmile.py:397-401`, GRADI 4-12 `:304`; D074_PSI_MAX `guida_v1212.py:118-125` | 372,7 / 395,0 / 414,5 / 596,8 s piu' piccole o corte; 381,7 / 393,0 / 412,3 / 551,2 s quasi uguali |
| D082.5 | D020 da curvatura 0,05 (non 0,12) e un «libero» di un fotogramma non azzera il conto; S8 e B4 mai verso un lato con ostacolo davanti entro lo spazio di frenata. (Punto «prima il freno» TOLTO: non si aggiunge) | K_CURVA `:110`, D020 `:1686-1704,1745-1764`; S8 `:1500-1527`, `guida_v1212.py:438-451`; B4 `:1284-1304` | 414,9-415,6 s frena; 527,0 s niente DX |
| D082.9 | veicolo o altro ostacolo da evitare fermo al centro: fermarsi dritti; di lato solo con la strada VISTA fino oltre, senza marciapiede; muri lontani (la via che gira) invariato | B4 `:1284-1304`, `scanso()` `:662-735` | 481,2 s frena dritto, niente DX; 10 corse B4 sui muri uguali |
| (maestro) | curvatura «non valida» tutto il giro: `asmile_v1_ombra.py:212` confronta t del fotogramma con l'ultima riga del hub (t - t_k_ok negativo) | `asmile_v1_ombra.py:212` | test col ritardo del fotogramma 0,17-0,60 s: k valida |

Non deciso / da guardare: soglia «mano contro» dello sterzo (15 A / 2°/s, del maestro, non tarata con Daniele); suono delle emergenze
non verificato nel giro; momenti 533,7 · 537,5 · 619,9 s (frena Daniele) non guardati.

## Aggiunta 24/12 sera: perché la distanza è sfalsata su alcuni segmenti (misurato dal maestro)
| # | causa | prova | correzione proposta | test che deve fallire sulla 1.2.18 |
|---|---|---|---|---|
| P1 | la maschera della segmentazione è più vecchia della disparità a cui si applica: `eta_classi_s` in moto p50 0,50 s, p90 0,73 s (= 1,2-1,9 m a 9-11 km/h); `__main__.py:230-251` | 461,9 s cordolo: maschera stesso fotogramma 6,2 m (ruota 6,0 m all'arresto), maschera di 0,47 s prima 14,7 m; Asmile 13,2 m | tenere le ultime disparità (72x128) e misurare gli oggetti su quella DEL fotogramma della maschera, poi portarli all'adesso coi metri di ruota (fermi) o con la traccia (mobili) | 461,9-462,1 s distanza <= 6,5 m |
| P2 | muro scuro vicino di notte: la stereo veloce dà ~19,5 m a 2,6 m (disparità max 42 px, la rete arriva a 192) | 463,5 s | seconda misura dal piede sul piano strada (h 0,828 m + pitch); vince la più vicina; coppie notturne con la verità della ruota per riallenare la stereo | 463,5-464,5 s ostacolo <= 3 m |
Script: scratchpad del maestro `sfasamento.py` (stessa rete seg e stereo dell'albero 1.2.18).
Giro intero (2.201 fotogrammi in moto con un ostacolo entro 12 m nel corridoio): la maschera vecchia di 0,47 s sposta la distanza del
primo ostacolo di oltre 0,5 m nel 24% dei fotogrammi, oltre 1 m nel 15%, oltre 2 m nell'8%, oltre 4 m nel 4%; nel 5% lo da' piu'
lontano di oltre 2 m (il caso pericoloso).
