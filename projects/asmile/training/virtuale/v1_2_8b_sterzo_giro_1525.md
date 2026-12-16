# v1.2.8b — sterzo dopo il giro del 16/12 15:25 (v1.2.8 su #001)

## Per Daniele, in breve
**Cosa era sbagliato**
- **Buzzer muto.** Il file che serve a non far suonare insieme freno e sterzo (`/run/asmile_buzzer.lock`) l'aveva creato il freno. Lo aveva creato come root, in sola lettura per gli altri.
  - Lo sterzo gira come utente `asmile`. Non riusciva ad aprire quel file e rinunciava in silenzio: 0 bip e nessun errore scritto.
- **Direzione sbagliata in 4-5 corse su 38** (n 15, 22, 28, 30, 32). Tutte vengono dalla "tenuta laterale" della v1.2.8.
  - Una volta partita, la correzione restava aperta fino a 3 s, anche quando il muro non si vedeva più ("margine non misurato").
  - Con la regola "niente cambio di lato" toglieva la correzione giusta e spingeva dalla parte vecchia.
  - Corsa 22: muro a sinistra a 0,13 m, S8 chiedeva destra, la tenuta l'ha girata a **sinistra, verso il muro**. Tu sei andato a destra e lo sterzo si è fermato per "verso sbagliato".
- **Troppo a lungo.** La tenuta aspettava il margine "comodo" (minimo + 0,15 m) per 0,4 s, fino a 3 s. Le tue correzioni durano circa 0,5 s intere (0,34 s a metà del picco, p90 0,48 s; 35 correzioni nei giri del 16/12).

**Cosa cambia**
- **Buzzer:**
  - Il file del lock si apre anche in sola lettura e chi lo crea lo crea aperto a tutti.
  - Se proprio non si apre, lo sterzo suona lo stesso e scrive l'errore.
  - Suono scelto da te: **bip 1600 Hz, duty 3%, 90 ms acceso / 30 ms spento**, per tutta la corsa, dal primo comando al VESC.
  - Ogni accensione e spegnimento è nel registro dello sterzo, con t_ms e numero di bip.
- **Correzione breve:**
  - Parte sotto il minimo (0,20 + 0,03 × v) e molla appena il margine torna a minimo + 0,05 m.
  - Oltre 1 s solo se il muro è ancora misurato sotto il minimo; tetto 3 s.
  - Senza misura per 0,3 s molla.
  - B1/B2 non aprono più la tenuta.
- **Mai verso il muro:**
  - Se il lato verso cui sterza ha un muro misurato sotto il minimo, la tenuta molla e vince la correzione dall'altra parte.
  - CC non sterza verso un muro misurato.

**Deriva del giroscopio: NON è la causa del lato sbagliato.** Da fermo il giroscopio legge +1,92 gradi/s (mediana di 2730 letture a ruota ferma nel giro 15:25).
- A bordo la deriva è già tolta da `corridoio.py` e da `controllo_sterzo.py`. Partono da 1,75 (config) e la stimano a bici ferma, con tau 5 s.
- L'errore che resta è al massimo 0,17 gradi/s. A 2,5 m/s sposta l'arco di circa 1 cm a 4,5 m.
- Solo la tabella di verità del confronto toglieva 0,2 gradi/s: per questo le sue corse "dubbie" vanno lette con quel margine.

## Prove (solo Mac, Pi non toccato)
| cancello | esito |
|---|---|
| pyflakes su tutto il pacchetto | 0 nomi non definiti (corretto anche `scrittura/test_anello.py`) |
| test regole (`test_regole_v127.py`) | **49/49**. Nuove: tenuta breve, max 1 s, non misurato 0,3 s, niente tenuta B1/B2, corsa 22, CC mai verso il muro, v128 invariata |
| test sterzo v1.2.8 + buzzer | **14/14**. Nuove: buzzer in ogni corsa e registrato, lock di root 0644, lock non apribile, suono dalla config, ritmo 90/30 |
| test sterzo v1.2.7, controllo sterzo, velocità, anello | OK |
| rigioco: freni ed emergenze | identici v128 → v128b nei 3 giri; 0 errori |

**Rigioco veloce** (solo tratti in moto, regole a ciclo aperto). Le durate sono quelle delle richieste; a bordo si aggiungono circa 0,3 s di rilascio.

| giro | corse verso un muro misurato | durata p50 | p90 | oltre 1 s |
|---|---|---|---|---|
| 16/12 15:25 v1.2.8 → v1.2.8b | 6 → **0** | 0,57 → **0,37 s** | 2,30 → 1,57 | 11 → 5 |
| 16/12 10:29 | 4 → **0** | 0,57 → **0,30 s** | 2,23 → 0,83 | 28 → 9 |
| 14/12 18:13 | 2 → **0** | 0,70 → **0,30 s** | 2,43 → 1,50 | 25 → 13 |

Le corse rimaste sopra 1 s sono S8 con il muro sempre sotto il minimo, o B4 e SG.
- Nel rigioco la bici non si sposta, perché il percorso è il tuo.
- Sul vero la correzione sposta la bici e il margine torna prima.

## Cosa NON è provato
- **Buzzer sul Pi:** il lock e il buzzer sono provati con lgpio finto. Al primo ON va guardato il registro: righe `buzzer_on` / `buzzer_off` per ogni corsa.
- **Effetto a bici in moto:** la durata vera sul Pi dipende da quanto la correzione sposta davvero la bici, e qui non si vede.
- **Margine minimo:** è rimasto 0,20 + 0,03 v, che è sopra la tua mediana (0,22 m). Lungo un muro che tieni a 0,12-0,15 m, S8 chiede ancora. Se lo senti troppo spesso, il prossimo passo è abbassarlo.

## File
- **Codice** (privato, solo in `pi/autonomous/proposte/asmile_v1_2_8/`):
  - `pi/steering/buzzer_sterzo.py`, `pi/steering/sterzo_asmile.py` (evento_buzzer), `pi/steering/test_sterzo_asmile_v128.py`
  - `pi/autonomous/freno_arbitro/buzzer.py` (lock 0666), `deploy/giro_001/ombra_giro.sh` (lock 0666 all'avvio)
  - `config/asmile_001.json` (buzzer_sterzo_*), `training/virtuale/regole_asmile.py` (V128B, `_tenuta_breve`, `obiettivo_margine`, CC), `training/virtuale/test_regole_v127.py`
  - `ASMILE_REGOLE=v128` rifà la v1.2.8 del giro.
- **Misure e rigioco:**
  - `training/virtuale/durata_correzioni_daniele.py`, `training/virtuale/corse_rigioco_v128b.py`
  - `training/virtuale/rigioca_giro_1612a.py` (GIRO=1525), `training/virtuale/rigioca_v1_2_8.py` (g1612b)
- **Pagina del giro:** http://localhost:8765/casi/session_20261216_152540/rivedi.html. Tabella di verità delle 38 corse: `asmile-loggers/_maestro_giro_1612b/corse_verita.csv`.
