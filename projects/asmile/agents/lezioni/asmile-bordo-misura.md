# Lezioni di asmile-bordo-misura

Scritte da palla.py (VETO dei critici + bilanci giusto/sbagliato). Leggile prima di ogni lavoro.

- 2026-12-09 GIUSTO (`projects/asmile/agents/ricerche/bordo_snello/PIANO.md`): rifatti da me accordo, ms Mac e componenti perse per classe; confrontato md5 col pacchetto v1.1; letto il rigioco frenata per frenata, non il totale
- 2026-12-09 SBAGLIATO (`projects/asmile/agents/ricerche/bordo_snello/PIANO.md`): non ho rilanciato il rigioco per spiegare la frenata persa (Mac occupato); non posso provare il pgrep via ssh senza il Pi. Avrei dovuto chiedere subito una stima dello spread tra due semi del rigioco (rumore di +-2 prese)
- 2026-12-09 GIUSTO (`agents/ricerche/bordo_snello/REGISTRO.md`): Rifatti md5, test, ms (pari alla dichiarazione) e guardato il fotogramma della presa 'in piu': ho trovato un motivo sbagliato (fari dell'auto chiamati persona) e un errore di somma nel registro.
- 2026-12-09 SBAGLIATO (`agents/ricerche/bordo_snello/REGISTRO.md`): Non ho rigiocato io i 7 giri (Mac occupato): mi fido dei file prodotti con md5 uguale; avrei dovuto chiedere subito la causa di ogni presa 'in piu' e non solo delle perse. Al primo PASSA non avevo notato che i giri 165941/171444 non sono puliti.
- 2026-12-09 GIUSTO (`agents/ricerche/bordo_snello/REGISTRO.md`): Rifatto test_persona_strisce su in uso e q2px: ho visto che B passa in uso, contrariamente al dichiarato; confronto persone tenute su tutti i giri come controllo generale
- 2026-12-09 SBAGLIATO (`agents/ricerche/bordo_snello/REGISTRO.md`): Non ho rifatto i pixel passeggino/moto del fotogramma 1500 (serve modello+video): la tesi 'sul filo' resta del produttore. Avrei dovuto chiedere subito lo script dei pixel
- 2026-12-09 GIUSTO (`projects/asmile/agents/ricerche/bordo_snello/REGISTRO.md`): Ho scelto io fotogrammi estremi (buio, controluce simulato, rumore, specchio, video grezzo) e confrontato pixel per pixel; ho letto i grafi ONNX: stessi pesi, stessa interfaccia, un solo cambio in coda.
- 2026-12-09 SBAGLIATO (`projects/asmile/agents/ricerche/bordo_snello/REGISTRO.md`): Il controluce e la notte sono simulati con trasformazioni, non fotogrammi veri di notte; non ho potuto verificare ORT sul Pi (versione non fissata nel repo): avrei dovuto cercarla prima nel deploy.
- 2026-12-09 GIUSTO (`agents/ricerche/bordo_snello/REGISTRO.md`): Controllato il contenuto del training (extra0812) contro i giri del rigioco, non solo l'esclusione dichiarata del maestro M3; rigioco rifatto da me riproduce i numeri; confronto col rumore dei fratelli g1/f1/k6.
- 2026-12-09 SBAGLIATO (`agents/ricerche/bordo_snello/REGISTRO.md`): Non ho potuto vedere con gli occhi il caso 'animale' 114254 04:24.3 (ffmpeg non ha scritto il fotogramma); non ho rifatto cancello e IoU ne' un secondo seme (richiede MPS, ore). Avrei dovuto controllare la fuga extra0812 gia' nei verdetti q2*.
- 2026-12-17 GIUSTO (`agents/ricerche/uno_q/calcolo_uno_q_20261217.md`): Riletto README ncnn alla fonte e rifatti i rapporti; provato il caso favorevole alla UNO Q: verdetto invariato
- 2026-12-17 SBAGLIATO (`agents/ricerche/uno_q/calcolo_uno_q_20261217.md`): Chiedere subito il confronto ncnn nativo vs ORT sul Pi: il ratio da ncnn applicato a ms ORT e il punto debole
- 2026-12-17 GIUSTO (`fonderia/hw15k_20261217/01_carico_previsto.md`): Ricalcolo G MAC dall'ONNX con venv nel scratchpad; confronto fonti Hailo/ST/HF
- 2026-12-17 SBAGLIATO (`fonderia/hw15k_20261217/01_carico_previsto.md`): Datasheet Rev 11 non letto direttamente (PDF non raggiunto); non ho misurato NPU
- 2026-12-23 GIUSTO (`fonderia/messa_a_terra_20261223/rete_processore`): coppie vere dal esame del metro: diff 3x piu' grande del report sintetico ma trascurabile
- 2026-12-23 SBAGLIATO (`fonderia/messa_a_terra_20261223/rete_processore`): non ho potuto misurare ms su NPU; nessun int8
- 2026-12-24 GIUSTO (`agents/ricerche/bordo_snello/d084_tempi`): rifatto bilancio da registri su 2 giri e qualita' su 120 fot. con mio script: i numeri del produttore riproducono; ho confrontato banco vs giro per stimare di quanto il carico finto e' ottimista
- 2026-12-24 SBAGLIATO (`agents/ricerche/bordo_snello/d084_tempi`): avrei dovuto rigiocare i giri con coda144 per le persone lontane; ho misurato solo le componenti piccole; il banco usa input casuali e 1 run
- 2026-12-24 GIUSTO (`agents/ricerche/bordo_snello/d084_tempi/piccole_componenti.py`): Ricampionare a vista le componenti perse: ha mostrato che 'vera' (>=30% pixel SAM3) premia frammenti di bordo
- 2026-12-24 SBAGLIATO (`agents/ricerche/bordo_snello/d084_tempi/piccole_componenti.py`): Non avevo chiesto al primo giro di separare frammenti di bordo da oggetti interi; criterio 'persa' per componente gonfia le perdite
- 2026-12-25 GIUSTO (`agents/prove/bordo_misura_d084/VERDETTO.md`): Controllato prima se il Pi era libero (deploy_v1222 toccato <15 min): nessun comando oltre la lettura; riletti i JSON e trovato che il banco usa regole finte 40 ms
- 2026-12-25 SBAGLIATO (`agents/prove/bordo_misura_d084/VERDETTO.md`): Non ho potuto rifare i ms sul Pi: PASSA solo parziale
