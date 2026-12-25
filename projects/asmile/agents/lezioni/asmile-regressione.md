# Lezioni di asmile-regressione

Scritte da palla.py (VETO dei critici + bilanci giusto/sbagliato). Leggile prima di ogni lavoro.

- 2026-12-02 GIUSTO (`/Users/danielerinaldi/.asmile_seg_models/pi/runs/ddrnet23slim_512x288_distanza_B3/risultati.json`): rifatto pericolosi con script mio (51/2226), controllo leakage per nome e per contenuto (sessioni 30/10 stesse ore, scene diverse), confronto classi INT8 per macro e solo in corridoio
- 2026-12-02 SBAGLIATO (`/Users/danielerinaldi/.asmile_seg_models/pi/runs/ddrnet23slim_512x288_distanza_B3/risultati.json`): non ho misurato la seg INT8 contro GT ne confrontato con avoid sugli stessi fotogrammi: da chiedere come gate nuovo
- 2026-12-09 GIUSTO (`training/virtuale/asmile_v1_2.json`): Rigioco indipendente con tag mio, riprodotti 32/75/6 e v11c 31/76/8; misura px strisce per distanza con wrapper senza toccare il codice
- 2026-12-09 SBAGLIATO (`training/virtuale/asmile_v1_2.json`): Avrei dovuto chiedere subito se Daniele aveva deciso le 3 perse; non ho rigiocato la v1.1 vera (confronto con file salvato 33/89/9)
- 2026-12-09 GIUSTO (`agents/prove/asmile-regressione_5a562721`): rigioco deterministico con tag nuovo, confronto serie con mio precedente; guardato i fotogrammi dei casi dichiarati dubbi
- 2026-12-09 SBAGLIATO (`agents/prove/asmile-regressione_5a562721`): non ho rigiocato 07/12 e non ho misurato i 4 X1 uno per uno sul video; avrei dovuto chiedere le prese per motivo giusto
- 2026-12-10 GIUSTO (`agents/prove/asmile-regressione_9372843c`): rigioco mio con tag nuovo + riconta, 07/12 incluso, v1.1 riprodotta identica; verificato che v11c (regr3a) NON e' la v1.1 in uso (78/8 vs 91/9)
- 2026-12-10 SBAGLIATO (`agents/prove/asmile-regressione_9372843c`): non ho guardato i fotogrammi 105/106; avrei dovuto chiedere quale baseline v1.1 e' in uso prima di confrontare
- 2026-12-22 GIUSTO (`training/virtuale/v1_2_12_guida/test_guida_v1212.py`): test ControV1211: la guida nuova non tiene ne' cambia lato piu' della versione prima sullo stesso giro vero; fallisce sulla v1.2.12 del giro
- 2026-12-22 SBAGLIATO (`training/virtuale/v1_2_12_guida/test_guida_v1212.py`): per la v1.2.12 nessun confronto con la v1.2.11 sui giri della v1.2.11 stessa: la regressione delle tenute (v1.2.8b) non e' stata vista
- 2026-12-25 GIUSTO (`pi/autonomous/proposte/regole_veloci_d084`): Rifare l'identita' io con --seriale --ripeti 3 e poi attaccare con ingressi alterati (dtype, NaN, mescolati) e con ripiego forzato: ha trovato l'unica differenza (stato prec dopo eccezione).
- 2026-12-25 SBAGLIATO (`pi/autonomous/proposte/regole_veloci_d084`): Il primo attacco col float32 dava falsi allarmi: dovevo separare input non validi (testo traceback) dal confronto; sed -i di macOS non ha applicato il seme, 3 semi uguali per errore, corretto. Non ho misurato Guida.passo con video.
- 2026-12-25 GIUSTO (`agents/prove/asmile-regressione_d084/VERDETTO_D087.md`): Rifatte le catture dei giri (21/12 inclusi), fallimenti iniettati su PRIMA e DOPO con orologio simulato: senza l'orologio la freschezza 0,5 s falsava il confronto (DOPO piu' veloce)
- 2026-12-25 SBAGLIATO (`agents/prove/asmile-regressione_d084/VERDETTO_D087.md`): Il banco passa solo i fotogrammi a 5 Hz delle regole: dovevo coprire anche i 15 Hz intermedi; non misurato il Pi
