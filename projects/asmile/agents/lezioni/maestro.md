# Lezioni di maestro

Scritte da palla.py (VETO dei critici + bilanci giusto/sbagliato). Leggile prima di ogni lavoro.

- 2026-12-23 GIUSTO: frenate del giro 23/12 sera: catena registri asmile_v1 -> limiter attivo -> servo brake_out_deg per ogni richiesta (17 chieste, 6 mordono): cause verificate riga per riga
- 2026-12-23 SBAGLIATO: stereo SGBM con numDisparities 192: al tetto inventa un muro fisso a ~1,4 m (87+96 campioni a d=1,1-1,2); corretto con 256 e scarto delle ultime 12 + ostacolo che non si avvicina mentre la bici avanza = scartato; anche dopo, di notte molti falsi: ogni momento va riguardato a occhio prima di contarlo
- 2026-12-24 GIUSTO: giro 24/12 17:26: metodo del 23/12 riusato importando frenate_giro_2312s (niente copia); battiti/sterzo/I2C misurati dai registri in pochi minuti; segno e zero dello sterzo provati con 3 testimoni (encoder, tach, giroscopio) prima di giudicare la curva a sx: era la regola S8, non un segno; 5 dubbi soli, il resto deciso (59 righe)
- 2026-12-24 SBAGLIATO: il primo filtro dei tratti dritti (|imbardata|<1,5 per 1 s) non trovava niente nelle vie del centro: serve sempre anche la retta angolo/curvatura; script di anteprima con sys.argv sovrascritto prima di leggere gli argomenti (rifatto); il conteggio dei momenti nel rapporto scritto a memoria e corretto dopo (7 e 3, non 6 e 4): contare dal file, non a mano
- 2026-12-24 GIUSTO: fotogramma per fotogramma dai registri (asmile_v1 + comando freno/sterzo + hub) con la regola e la riga di codice del Pi verificata per sha256: le cause sono uscite dal codice, non indovinate (banda di curvatura 0,05-0,12, porta=vetro in F2, B3_SUBITO_D 3,2 m, S8 che non guarda davanti)
- 2026-12-24 SBAGLIATO: il rapporto di prima chiamava 'contro la mano' anche momenti dove la corrente del hub e' senza segno: il segno della corrente non c'e', la mano si deduce solo dal manubrio fermo; la curvatura di Asmile non e' nel registro: va scritta a ogni decisione (oggi solo stime dal manubrio)
- 2026-12-24 GIUSTO: video con gli occhi di Asmile (segmentazione del Pi + oggetti tenuti/scartati + regola) ha fatto vedere a Daniele la porta e la distanza del muro sbagliata
- 2026-12-24 SBAGLIATO: ho proposto di cambiare S8 in curva senza prima misurare dove S8 funzionava (8 corse su 13 bene); proposto 'prima il freno' come regola nuova senza guardare che il caso era gia' coperto
- 2026-12-24 GIUSTO (`.collegio/DECISION_LOG.md#D082.6`): misurate le 13 corse S8 prima di cambiare
- 2026-12-24 SBAGLIATO (`.collegio/DECISION_LOG.md#D082.6`): niente di sbagliato in questo passaggio
- 2026-12-24 GIUSTO (`.collegio/DECISION_LOG.md#D082.7`): video ha mostrato a Daniele lo spazio vero
- 2026-12-24 SBAGLIATO (`.collegio/DECISION_LOG.md#D082.7`): ho preso per buono il margine di Asmile (3 cm) e l'ho spiegato come spigolo vicino, senza confrontarlo con la strada segmentata di lato
- 2026-12-24 GIUSTO (`.collegio/DECISION_LOG.md#D082.8`): il video ha fatto vedere 'tengo 5,6 m' con 4,2 m disponibili
- 2026-12-24 SBAGLIATO (`.collegio/DECISION_LOG.md#D082.8`): nel rapporto avevo spiegato il 'niente emergenza' come regola scritta senza dire che contraddiceva la D082.6
- 2026-12-24 GIUSTO (`.collegio/DECISION_LOG.md#D082.9`): proposta accettata da Daniele cosi' com'era
- 2026-12-24 SBAGLIATO (`.collegio/DECISION_LOG.md#D082.9`): niente di sbagliato
- 2026-12-24 GIUSTO (`agents/rapporti/maestro_giro_20261224_1726_al_capo.md`): video con gli occhi di Asmile: Daniele ha visto porta buttata, distanze e margini sbagliati, stop mancato; 11 decisioni in una sera
- 2026-12-24 SBAGLIATO (`agents/rapporti/maestro_giro_20261224_1726_al_capo.md`): due volte ho preso per buone le misure di Asmile (margine 3 cm, distanze) e le ho spiegate invece di confrontarle col video e con la ruota; da ora ogni distanza/margine si confronta coi metri della ruota prima di spiegarla
- 2026-12-24 GIUSTO: rifare la segmentazione del Pi sul Mac e montare il video con regola/oggetti/freno/sterzo di Asmile: Daniele capisce e decide in fretta
- 2026-12-24 SBAGLIATO: misure di Asmile spiegate senza controllo con ruota e video (3 cm a sx, muro a 6-13 m): ora prima confronto coi metri della ruota
- 2026-12-24 GIUSTO (`agents/rapporti/maestro_giro_20261224_1726_al_capo.md`): misurato su 461,9 s con le reti del Pi: fresca 6,2 m vs vecchia 14,7 m, ruota 6,0 m
- 2026-12-24 SBAGLIATO (`agents/rapporti/maestro_giro_20261224_1726_al_capo.md`): nel giro avevo letto il 13 m come errore della stereo, era il ritardo della maschera
- 2026-12-24 GIUSTO: banco dei tempi sul Pi solo in /tmp, senza servizi, si ferma se partono Asmile o le camere
- 2026-12-24 SBAGLIATO: nel brief all'agente non ho chiesto lo stop su /run/asmile_master_on: l'ha notato il capo. Ogni prova sul Pi acceso deve fermarsi anche al master ON, non solo ai processi
- 2026-12-25 GIUSTO: disco: tolti solo file verificati su TeraBox stesso percorso+byte, con elenco
- 2026-12-25 SBAGLIATO: notte 24-25/12: agenti senza budget disco hanno riempito il Mac (cache ruota 10 GB nel mio scratchpad); ora ogni brief pesante ha budget GB + stop sotto 10 GB liberi
