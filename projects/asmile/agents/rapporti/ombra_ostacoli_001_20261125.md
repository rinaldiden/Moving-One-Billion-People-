# Ombra ostacoli #001 — giro 25/11 09:50:37 (Mac, nessun Pi) — v2 CORRETTA

Autore: asmile-depth. Domanda di Daniele: "comanderesti il freno come faccio io davanti a ostacoli/stop?"

**Risposta v2 (calib validata, corridoio curvo da sterzo+giroscopio, portata 20 m): no.** Regola pre-registrata (TTC<3 s oppure Z<1+v²/4): su 30 frenate di Daniele la regola ne prende **2**, ne manca 28, 3 falsi allarmi su 5 episodi; anticipo medio sulle 2 prese **+0.15 s** (-0.6 e +0.9). Per caso se ne prenderebbero 3.8 (p5-p95 1.4-5.7): fa anche peggio del caso. La v1 (sotto) dava 8/30 con anticipo medio +2.9 s ma con calib sbagliata e corridoio dritto, ed era gia' al livello del caso (8.0).

## Cosa cambia fra v1 e v2 (correzioni di Daniele)

1. Calibrazione: `logger/depth/calib_asmile-001.json` (md5 38c7c158..., **VALIDATA** da Daniele 25/11, distanze verificate fino a 20 m). La v1 usava per errore la CANDIDATO_v2_B30 (md5 5b5832c2...). La T (baseline 0.19656) e' identica nelle due.
2. Portata e corridoio fino a 20 m (v1: rivelatore gia' a 20 m, ma corridoio dritto +-0.6 m). Tolto 'distanze oltre 10 m non verificate'.
3. Corridoio: `pi/autonomous/corridoio.py` (modulo del progetto, non modificato), larghezza 1.10 m (sagoma bici, non 1.2), curvatura k da sterzo + imbardata fusi come nel modulo (peso IMU crescente con la velocita'), proiezione a curvatura decrescente (L=2.5 m), orizzonte forzato a 20 m. Ricostruito causalmente a 50 Hz dai CSV sensor_hub.
   - Sorgente sensori: letti in SOLA LETTURA dal Pi (ssh asmile@asmile-001: `ls`, `awk`, `cat`; nessuna modifica, nessun riavvio). Il tratto 09:50:19-09:55:48 (t_ms 3290-3618 s) sta nel file **`sensors_20261030_180028.csv`** (nome con data sbagliata: dentro i timestamp sono del 25/11; il file va da t_ms 18146 a 3618136); da 3618 s in poi `sensors_20261125_095548.csv` (gia' locale). Contano gli orari in UTC come nei fotogrammi (t_ms = boottime). Copia locale in `asmile-loggers/asmile-001/_sensors/da_pi_20261125/`.
   - Sterzo: **presente** per tutto il video (16407 righe 50 Hz, nessun buco >28 ms; 0 campioni 'stale'). Calib sterzo `/data/steering_limits_asmile-001.json` (13/11: centro 4112, dx 6168, sx 2028; mediana osservata nel giro 4144 = coerente col centro).
   - Imbardata gz usata (gz_segno -1, bias iniziale 1.75 dps stimato in linea a bici ferma). Mediana |k| nel giro 0.027 1/m.
4. Qualita' video: resta 500 kbps (nota, non motivo; se ne parla dopo).

Resta invariato: regola, persistenza (>=3/4 campioni, Z riportato col moto), filtri spaziali del rivelatore (stesse soglie della v1 'filtri rilassati': compattezza 0.20, estensione >=20 cm, area >=0.02 m², Z coerente), SGBM a mezza risoluzione, 5 Hz, piano strada per fotogramma. Tutte le soglie fissate prima di rigirare; **nessun ritocco dopo aver visto i numeri v2**.

## Confronto prima/dopo

| versione | calib | corridoio | prese | mancate | falsi | episodi | anticipo medio prese |
|---|---|---|---|---|---|---|---|
| v1 | B30 (sbagliata) | dritto +-0.6 m | 8/30 | 22 | 5 | 14 | +2.9 s |
| intermedia (solo attribuzione) | validata | dritto, larghezza 1.10 m | 6/30 | 24 | 4 | 11 | +2.6 s |
| **v2** | **validata** | **curvo, 1.10 m, 20 m** | **2/30** | **28** | **3** | 5 | **+0.15 s** |

Sensibilita' TTC (post-hoc, solo informativa): 2 s -> 1 prese/1 falsi; 3 s (dichiarata) -> 2/3; 4 s -> 2/3.
Baseline di caso v2 (30 tempi spostati in modo circolare, 48 spostamenti): 3.8 prese in media (p5-p95 1.4-5.6).
Copertura: ostacolo persistente nel corridoio nel 1.5% dei campioni (v1 3%), piano strada assente ('cieco') 19%, bici in moto 83%.

Lettura: il passaggio v1->v2 sposta il numero di prese da 8 a 2 per due motivi misurati: la calibrazione corretta + sagoma 1.10 m (dritto: 8 -> 6, perche' molte 'prese' erano oggetti a bordo corridoio), e il corridoio curvo (6 -> 2): in curva gli oggetti che prima cadevano nel dritto ora sono fuori dalla traiettoria. Il numero v1 era in gran parte casuale.

## Tabella delle 30 frenate (v2, TTC 3 s)

Ora = s dall'inizio video. Z vicino = ostacolo persistente piu' vicino in [t_D-1, t_D+0.5]. Oggetto = mia lettura del fotogramma a t_D-0.5 s (da verificare da asmile-occhio).

| # | ora s | v km/h | Daniele | Z vicino m | ombra | anticipo s | oggetto (visto) |
|---|---|---|---|---|---|---|---|
| 1 | 1.8 | 9->4 | rallenta | - | tace (cieco) | - | cieco (nessun piano strada); vicolo, persona lontana |
| 2 | 8.4 | 9->6 | rallenta | - | tace | - | vicolo stretto, angolo di muro |
| 3 | 26.9 | 11->9 | rallenta | - | tace | - | vicolo stretto in curva |
| 4 | 41.1 | 14->6 | rallenta | - | tace | - | persona con ombrello ~8 m, muro sx |
| 5 | 46.5 | 10->8 | rallenta | - | tace | - | portone/facciata a ~6 m, curva (box 5.9 m) |
| 6 | 55.0 | 13->11 | rallenta | - | tace | - | persona ferma a sx ~8 m |
| 7 | 62.0 | 14->8 | rallenta | - | tace | - | curva tra due muri |
| 8 | 71.2 | 11->10 | rallenta | - | tace | - | parcheggio, auto a 15-20 m |
| 9 | 72.1 | 10->3 | stop | - | tace | - | parcheggio, auto a 15-20 m (stop) |
| 10 | 83.3 | 12->8 | rallenta | - | tace (cieco) | - | auto parcheggiate a sx |
| 11 | 87.9 | 9->3 | stop | - | tace | - | incrocio a T, muro traversale, stop |
| 12 | 115.2 | 15->9 | rallenta | - | tace | - | auto lontana ~20 m |
| 13 | 123.1 | 12->4 | rallenta | - | tace | - | auto lontana ~20 m |
| 14 | 128.3 | 6->5 | rallenta | - | tace | - | cancello/pannello + palo a sx |
| 15 | 138.6 | 6->3 | stop | - | tace | - | auto parcheggiata a sx vicinissima (stop) |
| 16 | 172.3 | 16->13 | rallenta | - | tace | - | arco/vicolo, curva |
| 17 | 176.5 | 13->8 | rallenta | - | tace (cieco) | - | vicolo stretto, curva |
| 18 | 184.4 | 13->12 | rallenta | - | FRENA | -0.6 | paletto dx + cartello sx, angolo |
| 19 | 193.5 | 15->11 | rallenta | - | tace | - | palo/bollard sul corridoio ~6-8 m |
| 20 | 198.2 | 10->6 | rallenta | - | tace | - | auto a ~12 m all'incrocio |
| 21 | 219.8 | 12->3 | stop | - | tace | - | incrocio, muro/palo |
| 22 | 231.5 | 6->3 | stop | - | tace (cieco) | - | angolo negozio, incrocio (stop 6 km/h) |
| 23 | 264.3 | 12->6 | rallenta | - | tace | - | SUV a ~8-10 m (bordo dx) |
| 24 | 272.6 | 10->3 | stop | - | tace | - | incrocio: furgone + auto + persona ~10 m |
| 25 | 282.5 | 9->6 | rallenta | - | tace | - | auto ferma ~10 m bordo dx |
| 26 | 302.9 | 10->3 | stop | 5.9 | FRENA | +0.9 | bollard ~6 m + incrocio (stop) |
| 27 | 317.9 | 12->10 | rallenta | - | tace | - | curva, foglie |
| 28 | 331.8 | 9->3 | stop | - | tace | - | muro frontale ~6 m (curva, stop) |
| 29 | 348.3 | 16->14 | rallenta | - | tace (cieco) | - | bici parcheggiata a sx, vicolo |
| 30 | 349.0 | 14->3 | stop | - | tace (cieco) | - | bici a sx, vicolo (stop 14 km/h) |

## Episodi della regola v2 che non cadono in una frenata di Daniele

| ora s | fotogramma | v m/s | Z m | TTC s | x m | note |
|---|---|---|---|---|---|---|
| 73.4 | 1101 | 1.5 | 3.8 | 2.4 | -0.17 | auto a 3.7 m al centro (visto): Daniele l'aveva gia' fermata 1.3 s prima (#9). E' un RITARDO della regola, contato come falso solo per la finestra pre-registrata |
| 130.6 | 1959 | 2.1 | 4.5 | 2.1 | -0.52 | 2.3 s dopo #14 (cancello/palo a sx). NON guardato nel dettaglio |
| 320.4 | 4806 | 3.1 | 6.6 | 2.2 | 0.54 | panca/muretto a bordo corridoio (x=+0.54), visto |

Le altre 2 episodi (f2775 a 185.0 s e f4530 a 302.0 s) sono le 2 prese: #18 (cartello/paletto a bordo corridoio, 3.4 m, 0.6 s DOPO Daniele) e #26 (stop: bollard nel corridoio a ~6 m, 0.9 s prima).

## Immagini

- `img/ombra_ostacoli_001_casi_v2.jpg`: 2 coincidenze (#26, #18), 2 mancate (#12 auto ~20 m, #25 auto ~10 m a bordo dx), 2 falsi per regola (f1101 ritardo su auto vera, f4806 panca a bordo). Verde = sagoma 1.10 m sul percorso curvo, linee a 3/5/10/20 m; rosso = primo ostacolo istantaneo del fotogramma.
- `img/ombra_ostacoli_001_frenate_1-15_v2.jpg`, `..._16-30_v2.jpg`: tutte le 30 frenate a t_D-0.5 s con corridoio curvo. Dove il corridoio non e' disegnato manca il piano strada (cieco), p.es. #29, #30, #1.
- Le immagini v1 restano in `img/ombra_ostacoli_001_casi.jpg`, `_frenate_1-15.jpg`, `_16-30.jpg`.

## Cosa dicono i numeri (v2)

1. Le frenate di Daniele sono per cose a 8-20 m (auto, persone, incroci) e per curve. A 3 m/s TTC 3 s = 9 m: la regola non vede quasi nulla nel corridoio curvo entro 9 m (2% dei campioni).
2. Le 2 prese sono entrambe oggetti a ~3-6 m a bordo/dentro corridoio; la regola frena sullo stesso tipo di cosa che Daniele evita, ma una volta tardi e una volta in anticipo.
3. Per comandare il freno 'come Daniele' servono classi (persona/auto in avvicinamento, incrocio/stop) e un orizzonte di intenzione 10-20 m; la sola soglia TTC su ostacoli geometrici nel corridoio non basta, neppure con calib validata e curve.

## Limiti onesti (v2)

- **Barra sfocata sulla camera sinistra fisica** (x~680-930 rettificato, in tutti i fotogrammi, vicino al centro bici): oscura mezzo corridoio; ostacoli dietro la barra possono mancare. Natura NON VERIFICATA (cavo, supporto o goccia sull'obiettivo).
- Piano strada assente nel 19% dei campioni (cieco): niente misura li'.
- Video 500 kbps: SGBM a mezza risoluzione e blocco 9 (a piena 13-18% pixel validi); pali sottili <10 px difficili. Nota, non motivo (decisione di Daniele: se ne parla dopo).
- Nessuna classe: persone/auto in moto non hanno TTC proprio (l'SUV #23 si avvicina). Nessuna verita' per-oggetto misurata col metro in moto sul giro (la validazione a 20 m e' di Daniele sulla calib, non su questi oggetti).
- Corridoio: modulo non ritarato da me; con orizzonte forzato a 20 m la curvatura decresce (L=2.5 m) quindi oltre ~8 m il corridoio e' praticamente dritto; incertezza laterale del modulo (sigma per Z) NON applicata. Passo di campionamento 5 Hz.
- x_camera: il modulo ha x_cam=0 (NON VERIFICATO nel config); io uso X dalla cam sx fisica - 0.098 m (centro bici fra le cam). Scarto di 10 cm = poco rispetto a 1.10 m ma sposta i casi di bordo (#18, f4806).
- Buio/controluce non coperti (giro diurno nuvoloso). Etichette 'oggetto' mie.
- Soglie della regola non ottimizzate (di proposito).

## File

- training/depth/ombra_ostacoli_001.py (v2: calib validata + corridoio.py), ombra_confronto_001.py (regola, invariata), ombra_render_001.py.
- agents/rapporti/ombra_ostacoli_001_20261125_campioni.csv (aggiornato v2). Sensori dal Pi: asmile-loggers/asmile-001/_sensors/da_pi_20261125/ (locale, non su git).

---

# v1 (precedente, calib CANDIDATO_v2_B30 + corridoio dritto +-0.6 m) — conservata con i suoi numeri

Errori della v1 corretti in v2: calibrazione non quella validata; 'calibrazione provvisoria' e 'Z oltre 10 m non verificata' nei limiti; corridoio dritto (sterzo ritenuto non disponibile: in realta' stava sul Pi).


Autore: asmile-depth. Domanda di Daniele: "comanderesti il freno come faccio io davanti a ostacoli/stop?" Risposta misurata: **no, non con questo sensore e questa regola**. Su 30 frenate: ombra concorda su 8 (~chance: 8.0 per spostamento casuale dei tempi), 22 mancate, 5 falsi allarmi su 14 episodi. Le frenate di Daniele sono quasi tutte per cose lontane (auto 10-20 m, incroci, persone a 8+ m) e curve, non per ostacoli a TTC<3 s nel corridoio dritto.

### Metodo

- Allineamento: t_wall = t_ms/1000 + wall_minus_boottime_s (1795593329.968, metadata.json). Video 1795596646.0-1795597010 (5472 fotogrammi), registro ombra 636.5-1007.9: le 30 frenate cadono tutte dentro (la prima a +1.8 s). Verificato: `t` del registro = boottime, stesso offset.
- Stereo: calib B30 provvisoria, baseline vera 0.19656 m (non 0.2), cam sx fisica = file `_right`. SGBM a **mezza risoluzione** (blocco 9, uniqueness 5): a piena risoluzione era valido solo 13-18% dei pixel perche' il video e' a 500 kbps (molto liscio). 5 Hz (1 fotogramma su 3, 1821 campioni).
- Piano strada per fotogramma (RANSAC su d = a(v-vh), altezza camera accettata 0.70-0.95 m); se il fit fallisce uso l'ultimo buono entro 3 s, altrimenti **cieco** (19% dei campioni).
- Ostacolo = componente con altezza dal piano >=0.25 m, 1.5<=Z<=20 m, nel corridoio |X-0.098|<=0.6 m (cam sx, centro bici fra le cam), compatta, Z coerente, estensione verticale >=20 cm; Z = mediana. Persistente: >=3 campioni su 4, con Z riportato col moto dell'encoder (+-20%).
- **Regola (dichiarata prima del confronto, decisione registrata)**: v>1 m/s e (TTC=Z/v<3.0 s oppure Z<1.0+v^2/(2*2.0)) -> FRENA. Episodio = run di FRENA (buchi <=2 campioni uniti). Presa = episodio sovrapposto a [t_D-8, t_D+1]; anticipo = t_D - inizio episodio (>0 = ombra prima). Falso allarme = episodio con v>1.5 senza frenata di Daniele in [onset-1, onset+8].
- Corridoio dritto: lo sterzo non e' nel registro ombra e il file sensori comincia solo alle 09:55:48 (ultimo minuto), quindi niente corridoio in curva.

### Modifica post-hoc del rivelatore (dichiarata)

v1 (filtri spaziali stretti, ostacolo nel 6% dei campioni, persistente nell'1%): TTC 3 s -> prese 4/30, mancate 26, falsi 3 su 8 episodi. Dopo averlo visto ho rilassato i filtri spaziali (compattezza, estensione, area, coerenza Z) -> v2 (decisione registrata). **Regola, corridoio e persistenza non toccati.** I numeri sotto sono v2; non ho piu' ritoccato nulla dopo.

### Conteggi (v2)

| TTC soglia | episodi | prese | mancate | falsi |
|---|---|---|---|---|
| 2 s (sensibilita post-hoc) | 11 | 6/30 | 24 | 4 |
| 3 s (dichiarata) | 14 | 8/30 | 22 | 5 |
| 4 s (sensibilita post-hoc) | 14 | 8/30 | 22 | 5 |

Baseline di caso: spostando in modo circolare i 30 tempi di Daniele (48 spostamenti), le 'prese' sono in media 8.0 (p5-p95 5-11). Le 8 prese sono quindi **indistinguibili dal caso** (gli episodi durano 0-0.4 s, la finestra e' 9 s).
Copertura: ostacolo persistente in corridoio nel 2.9% dei campioni, piano strada assente (cieco) nel 19%, bici in moto (v>1 m/s) 83%.

### Tabella delle 30 frenate (v2, TTC 3 s)

Ora = secondi dall'inizio video. Z vicino = ostacolo persistente piu' vicino in [t_D-1, t_D+0.5]. Oggetto = lettura mia del fotogramma a t_D-0.5 s (contact sheet sotto), non etichetta verificata.

| # | ora s | v km/h | Daniele | Z vicino m | ombra | anticipo s | oggetto (visto) |
|---|---|---|---|---|---|---|---|
| 1 | 1.8 | 9->4 | rallenta | - | tace (cieco) | - | cieco (nessun piano strada); vicolo, persona lontana |
| 2 | 8.4 | 9->6 | rallenta | - | tace | - | vicolo stretto, angolo di muro |
| 3 | 26.9 | 11->9 | rallenta | - | tace | - | vicolo stretto in curva |
| 4 | 41.1 | 14->6 | rallenta | - | tace | - | persona con ombrello ~8 m, muro sx |
| 5 | 46.5 | 10->8 | rallenta | - | tace | - | portone/facciata a ~6 m, curva (box 5.9 m) |
| 6 | 55.0 | 13->11 | rallenta | - | tace | - | persona ferma a sx ~8 m |
| 7 | 62.0 | 14->8 | rallenta | - | FRENA | 3.2 | curva tra due muri |
| 8 | 71.2 | 11->10 | rallenta | - | tace | - | parcheggio, auto a 15-20 m |
| 9 | 72.1 | 10->3 | stop | - | tace | - | parcheggio, auto a 15-20 m (stop) |
| 10 | 83.3 | 12->8 | rallenta | - | tace (cieco) | - | auto parcheggiate a sx |
| 11 | 87.9 | 9->3 | stop | - | tace | - | incrocio a T, muro traversale, stop |
| 12 | 115.2 | 15->9 | rallenta | - | tace | - | auto lontana ~20 m |
| 13 | 123.1 | 12->4 | rallenta | - | tace | - | auto lontana ~20 m |
| 14 | 128.3 | 6->5 | rallenta | - | tace | - | cancello/pannello + palo a sx |
| 15 | 138.6 | 6->3 | stop | - | tace | - | auto parcheggiata a sx vicinissima (stop) |
| 16 | 172.3 | 16->13 | rallenta | - | tace | - | arco/vicolo, curva |
| 17 | 176.5 | 13->8 | rallenta | - | tace (cieco) | - | vicolo stretto, curva |
| 18 | 184.4 | 13->12 | rallenta | - | FRENA | 5.4 | paletto dx + cartello sx, angolo |
| 19 | 193.5 | 15->11 | rallenta | 6.4 | FRENA | -0.1 | palo/bollard sul corridoio ~6-8 m |
| 20 | 198.2 | 10->6 | rallenta | - | FRENA | 4.6 | auto a ~12 m all'incrocio |
| 21 | 219.8 | 12->3 | stop | - | tace | - | incrocio, muro/palo |
| 22 | 231.5 | 6->3 | stop | - | tace (cieco) | - | angolo negozio, incrocio (stop 6 km/h) |
| 23 | 264.3 | 12->6 | rallenta | - | tace | - | SUV a ~8-10 m (bordo dx) |
| 24 | 272.6 | 10->3 | stop | - | FRENA | 6.6 | incrocio: furgone + auto + persona ~10 m |
| 25 | 282.5 | 9->6 | rallenta | - | FRENA | 1.1 | auto ferma ~10 m bordo dx |
| 26 | 302.9 | 10->3 | stop | 5.9 | FRENA | 0.7 | bollard ~6 m + incrocio (stop) |
| 27 | 317.9 | 12->10 | rallenta | - | tace | - | curva, foglie |
| 28 | 331.8 | 9->3 | stop | - | FRENA | 2.0 | muro frontale ~6 m (curva, stop) |
| 29 | 348.3 | 16->14 | rallenta | - | tace (cieco) | - | bici parcheggiata a sx, vicolo |
| 30 | 349.0 | 14->3 | stop | - | tace (cieco) | - | bici a sx, vicolo (stop 14 km/h) |

### Falsi allarmi (episodi senza frenata di Daniele)

| ora s | fotogramma | v m/s | Z m | TTC s | x m | largh m |
|---|---|---|---|---|---|---|
| 12.6 | 189 | 2.5 | 3.8 | 1.5 | -0.10 | 1.2 |
| 73.4 | 1101 | 1.5 | 3.8 | 2.4 | -0.18 | 0.6 |
| 250.4 | 3756 | 1.7 | 2.5 | 1.5 | 0.52 | 0.5 |
| 251.0 | 3765 | 2.4 | 2.3 | 1.0 | 0.57 | 0.1 |
| 252.0 | 3780 | 2.5 | 3.9 | 1.5 | 0.57 | 0.2 |

Visti: f189 muro di pietra a sx (reale ma a bordo corridoio), f3765 bollard a bordo corridoio (x=+0.57, reale, Daniele passa accanto senza frenare). Sono 'falsi' per la regola dichiarata, non errori di distanza: il corridoio dritto +-0.6 m non sa se la bici lo schiva.

### Immagini

- `img/ombra_ostacoli_001_casi.jpg`: 2 coincidenze (#19 palo 6.4 m, #27 bollard 5.9 m), 2 mancate (#12 auto ~20 m, #25 auto ~10 m), 2 falsi (f189, f3765). Verde = corridoio e linee a 3/5/10 m sul piano, rosso = primo ostacolo (Z istantanea del fotogramma, puo' differire dal valore persistente in tabella).
- `img/ombra_ostacoli_001_frenate_1-15.jpg` e `_16-30.jpg`: fotogramma a t_D-0.5 s per tutte le 30 frenate, con eventuale ostacolo rilevato.

### Cosa dicono i numeri

1. Le frenate di Daniele sono anticipatorie: auto/persone/incroci a 8-20 m e curve. Con v=3 m/s, TTC 3 s = 9 m: oltre la portata utile della mia stereo su questo video; sotto i 9 m quasi mai c'e' un ostacolo nel corridoio dritto.
2. Dove l'ombra frena e coincide (palo e bollard 6 m) e' una frenata sensata; ma e' 2 su 30.
3. Per comandare il freno 'come Daniele' servirebbe prevedere traiettoria (curve, sterzo), classi (persona/auto in avvicinamento, incrocio/stop) e portata 15-20 m: non e' un problema di soglia TTC.

### Limiti onesti

- **Barra sfocata sulla camera sinistra fisica** (x~680-930 rettificato, ben visibile in tutti i fotogrammi, a ridosso del centro bici): tappa meta' corridoio a sx-centro; lo stereo la vede come disparita' spuria o niente. Ostacoli dietro la barra possono mancare. Da guardare/pulire/rimontare prima di ogni test serio (NON VERIFICATO cos'e': cavo, supporto o goccia sull'obiettivo).
- Video a 500 kbps: lisci, SGBM ha bisogno di mezza risoluzione e blocco 9; i pali sottili (<10 px) restano difficili.
- Calibrazione B30 provvisoria (borsa 0.88/0.90, muro 5.11/5.10): nessuna verita' col metro in moto sul giro; Z oltre 10 m NON VERIFICATA. Rapporto Z/Z_piano = 0.6 costante (spiegato: la maschera parte da h>=0.25 m); distanza validata solo con quei due punti.
- Piano strada: fallito nel 19% dei campioni; vh/altezza cambiano con beccheggio in frenata.
- Persone/auto: nessuna classe (solo geometria), quindi niente TTC su oggetti in moto (l'auto #23 si avvicina).
- Buio/controluce non coperti (giro diurno nuvoloso). 5 Hz: un ostacolo a 3 m/s si muove di 0.6 m per campione.
- Etichette 'oggetto' dalla mia lettura dei fotogrammi: andrebbe controllata da asmile-occhio.
- La regola e' un'ipotesi semplice; soglie non ottimizzate (di proposito). Sensibilita' TTC 2/4 s nella tabella conteggi.

### File

- training/depth/ombra_ostacoli_001.py (rivelatore, SGBM+piano+ostacolo, 30 s per tutto il giro), ombra_confronto_001.py (regola+confronto), ombra_render_001.py (immagini).
- agents/rapporti/ombra_ostacoli_001_20261125_campioni.csv (1821 campioni a 5 Hz: t_wall, fotogramma, v, Z persistente, TTC, FRENA).
