# Regole da Daniele — come guida e frena Daniele, coi SUOI numeri (2026-12-14 19:59)

Regole per Asmile ricavate dalle guide di Daniele (maestro_video: perche' + distanze stereo; sensori: profilo). Prodotto da training/freno/regole_da_daniele.py, aggiornato da maestro_auto.py a ogni giro nuovo. PROPOSTA: pi/ e config/ non toccati.

Frenate usate: **286** (scartate: {'prova': 6, 'anomale': 1, 'tenute': 31, 'senza_sensori': 0}). Sessioni: session_20261030_180026_73a4968b, session_20261125_091414, session_20261125_092522, session_20261125_093152, session_20261125_095037, session_20261125_100852, session_20261125_101706, session_20261125_102332, session_20261125_103316, session_20261125_103622, session_20261125_104101, session_20261125_105430, session_20261125_105939, session_20261125_120812, session_20261130_155957_39cced83, session_20261201_151327, session_20261202_113802, session_20261202_115849, session_20261202_144304, session_20261202_154213, session_20261202_154400, session_20261207_145707, session_20261207_165941, session_20261207_171444, session_20261214_142603, session_20261214_181315.
Tenute da parte (rigioco, mai nei numeri): session_20261203_114254, session_20261203_171330, session_20261203_173452.

## Per causa

| causa | n (a fermo) | v0 km/h p50 | inizio: d (m) p50 [p10-p90] | inizio: TTC s p50 | a_nec inizio m/s² p50 | decel media p50 [p10-p90] | picco p50 / p90 | distanza residua m p50 (n) |
|---|---|---|---|---|---|---|---|---|
| stop | 45 (20) | 11.0 | 11.76 [3.08-14.65] (n 7) | 3.23 | 0.66 | 0.49 [0.26-0.88] | 1.16 / 1.6 | 2.67 (7) |
| veicolo | 30 (11) | 11.0 | 2.48 [1.53-10.89] (n 11) | 1.07 | 2.26 | 0.56 [0.29-0.92] | 1.2 / 1.77 | 0.95 (6) |
| persona_bici | 15 (5) | 10.5 | 8.71 [1.9-12.01] (n 9) | 2.27 | 1.38 | 0.36 [0.24-0.95] | 1.03 / 1.82 | 2.33 (5) |
| stretto | 35 (18) | 9.4 | None [None-None] (n None) | None | None | 0.46 [0.31-0.89] | 0.99 / 1.87 | None (None) |
| curva | 17 (5) | 9.8 | None [None-None] (n None) | None | None | 0.5 [0.35-0.87] | 1.01 / 1.96 | None (None) |
| nessuna | 144 (32) | 11.05 | None [None-None] (n None) | None | None | 0.49 [0.31-0.73] | 1.1 / 1.65 | None (None) |

Decel per terzi della frenata (p50, m/s²) e dove sta il picco (frazione della durata):

- stop: terzi [0.24, 0.68, 0.55], picco a 0.58 della frenata
- veicolo: terzi [0.2, 0.6, 0.8], picco a 0.76 della frenata
- persona_bici: terzi [0.17, 0.56, 0.36], picco a 0.63 della frenata
- stretto: terzi [0.21, 0.51, 0.63], picco a 0.72 della frenata
- curva: terzi [0.21, 0.73, 0.56], picco a 0.63 della frenata
- nessuna: terzi [0.22, 0.62, 0.63], picco a 0.72 della frenata

Per fascia di velocita':

- stop 0-8 km/h: n 6, dec_media_p50 0.51, dec_picco_p50 0.83, d_inizio_p50 5.05, d_inizio_n 3, ttc_inizio_p50 2.98, ttc_inizio_n 3, d_residua_p50 2.67, d_residua_n 3, a_necessaria_inizio_p50 0.66, a_necessaria_inizio_n 3
- stop 8-12 km/h: n 22, dec_media_p50 0.47, dec_picco_p50 1.08, d_inizio_p50 14.66, d_inizio_n 2, ttc_inizio_p50 5.15, ttc_inizio_n 2, d_residua_p50 2.95, d_residua_n 2, a_necessaria_inizio_p50 0.39, a_necessaria_inizio_n 2
- stop 12-16 km/h: n 12, dec_media_p50 0.6, dec_picco_p50 1.36, d_inizio_p50 12.43, d_inizio_n 2, ttc_inizio_p50 3.29, ttc_inizio_n 2, d_residua_p50 4.83, d_residua_n 2, a_necessaria_inizio_p50 0.99, a_necessaria_inizio_n 2
- stop 16-40 km/h: n 5, dec_media_p50 0.35, dec_picco_p50 1.22
- veicolo 0-8 km/h: n 3, dec_media_p50 0.92, dec_picco_p50 1.75, d_inizio_p50 1.84, d_inizio_n 3, ttc_inizio_p50 1.3, ttc_inizio_n 3, d_residua_p50 0.56, d_residua_n 2, a_necessaria_inizio_p50 1.17, a_necessaria_inizio_n 2
- veicolo 8-12 km/h: n 18, dec_media_p50 0.53, dec_picco_p50 1.03, d_inizio_p50 2.48, d_inizio_n 5, ttc_inizio_p50 1.07, ttc_inizio_n 5, d_residua_p50 0.95, d_residua_n 2, a_necessaria_inizio_p50 2.77, a_necessaria_inizio_n 2
- veicolo 12-16 km/h: n 7, dec_media_p50 0.64, dec_picco_p50 1.29, d_inizio_p50 10.89, d_inizio_n 1, ttc_inizio_p50 3.36, ttc_inizio_n 1
- veicolo 16-40 km/h: n 2, dec_media_p50 0.54, dec_picco_p50 1.16, d_inizio_p50 3.05, d_inizio_n 2, ttc_inizio_p50 0.73, ttc_inizio_n 2, d_residua_p50 1.28, d_residua_n 2, a_necessaria_inizio_p50 17.57, a_necessaria_inizio_n 2
- persona_bici 0-8 km/h: n 2, dec_media_p50 0.44, dec_picco_p50 0.97, d_inizio_p50 1.78, d_inizio_n 2, ttc_inizio_p50 1.15, ttc_inizio_n 2, d_residua_p50 2.33, d_residua_n 1
- persona_bici 8-12 km/h: n 10, dec_media_p50 0.35, dec_picco_p50 0.9, d_inizio_p50 10.2, d_inizio_n 6, ttc_inizio_p50 3.05, ttc_inizio_n 6, d_residua_p50 2.52, d_residua_n 4, a_necessaria_inizio_p50 1.38, a_necessaria_inizio_n 4
- persona_bici 12-16 km/h: n 1, dec_media_p50 0.99, dec_picco_p50 1.83
- persona_bici 16-40 km/h: n 2, dec_media_p50 0.33, dec_picco_p50 0.93, d_inizio_p50 8.71, d_inizio_n 1, ttc_inizio_p50 1.54, ttc_inizio_n 1
- stretto 0-8 km/h: n 10, dec_media_p50 0.41, dec_picco_p50 0.87
- stretto 8-12 km/h: n 18, dec_media_p50 0.53, dec_picco_p50 1.24
- stretto 12-16 km/h: n 6, dec_media_p50 0.45, dec_picco_p50 1.02
- stretto 16-40 km/h: n 1, dec_media_p50 0.46, dec_picco_p50 0.77
- curva 0-8 km/h: n 6, dec_media_p50 0.49, dec_picco_p50 0.95
- curva 8-12 km/h: n 7, dec_media_p50 0.48, dec_picco_p50 0.99
- curva 12-16 km/h: n 4, dec_media_p50 0.59, dec_picco_p50 1.34
- nessuna 0-8 km/h: n 13, dec_media_p50 0.63, dec_picco_p50 1.42
- nessuna 8-12 km/h: n 87, dec_media_p50 0.49, dec_picco_p50 1.1
- nessuna 12-16 km/h: n 41, dec_media_p50 0.48, dec_picco_p50 1.08
- nessuna 16-40 km/h: n 3, dec_media_p50 0.49, dec_picco_p50 1.18

## Formule

- **STOP**: inizia a frenare quando a_nec = v^2 / (2*(d_linea - D_residua - v*t_latenza)) >= A_inizio; poi a_voluta = a_nec (limitata fra A_inizio e A_picco_max); fermo davanti alla linea a D_residua; t_latenza = attuatore di Asmile (non di Daniele). D_residua = 2.45 m (p10-p90 [-0.49, 3.33], n 4); A_inizio = 0.68 m/s² (p10-p90 [0.33, 0.9], n 20 stop fino a fermo; con la linea vista 0.66, n 7); A_picco_max = 1.6; d_inizio ≈ (1.297, -2.951) (m per km/h, costante); dec media ≈ (0.016, 0.356) (per km/h, costante).
- **veicolo**: inizia a frenare quando TTC = d / v_chiusura <= TTC_inizio (o a_nec per fermarsi a D_residua >= A_inizio); a_voluta = a_nec, picco <= dec_picco_p90. TTC_inizio 1.07 s (p10-p90 [0.46, 3.36]), d_inizio 2.48 m, A_inizio 2.26, D_residua 0.69 m (n 6), n 11 (1 con chi precede in moto).
- **persona_bici** (POCHI CASI): inizia a frenare quando TTC = d / v_chiusura <= TTC_inizio (o a_nec per fermarsi a D_residua >= A_inizio); a_voluta = a_nec, picco <= dec_picco_p90. TTC_inizio 2.27 s (p10-p90 [0.86, 4.87]), d_inizio 8.71 m, A_inizio 1.38, D_residua 2.33 m (n 5), n 9 (0 con chi precede in moto).
- **stretto**: v_max(larghezza) = mediana della velocita' di Daniele con quel varco (traiettoria_001_*.csv, varco = sx + dx col piede a terra):
  - 0.0-1.1 m: v p25/p50/p75 = 1.62/2.6/2.73 m/s (n 41)
  - 1.1-1.3 m: v p25/p50/p75 = 2.49/2.57/2.93 m/s (n 13)
  - 1.3-1.6 m: v p25/p50/p75 = 2.73/3.01/3.48 m/s (n 65)
  - 1.6-2.0 m: v p25/p50/p75 = 2.64/2.85/3.48 m/s (n 80)
  - 2.0-3.0 m: v p25/p50/p75 = 2.73/3.27/3.74 m/s (n 294)
  - 3.0-9.0 m: v p25/p50/p75 = 2.69/3.08/3.69 m/s (n 512)
  - due misure del varco: traiettoria_vera (usata) e oggetti stereo del maestro attorno al percorso vero 0,5-3 m (tabella_stereo_maestro, NON monotona = rumorosa, non usata). Varchi < 1,10 m con Daniele a 2,7 m/s = misura sbagliata (la bici non ci passa): i numeri dei varchi stretti sono NON VERIFICATI a occhio
- **curva**: v_max(k) = sqrt(A_lat / k), A_lat = p90 dell'accelerazione laterale di Daniele in curva (k >= 0,06 1/m, raggio <= 17 m): A_lat p50 0.65, p90 1.28, p99 1.92 m/s² (n 4407 fotogrammi) -> v_max {'raggio 3 m': 1.96, 'raggio 5 m': 2.53, 'raggio 8 m': 3.2, 'raggio 12 m': 3.92, 'raggio 20 m': 5.06}
  - k [0.03, 0.06] (raggio [16.7, 33.3] m): v p50/p90 2.69/3.52 m/s, a_lat p50/p90 0.3/0.53 (n 3926)
  - k [0.06, 0.1] (raggio [10.0, 16.7] m): v p50/p90 2.54/3.25 m/s, a_lat p50/p90 0.48/0.82 (n 1927)
  - k [0.1, 0.15] (raggio [6.7, 10.0] m): v p50/p90 2.38/3.11 m/s, a_lat p50/p90 0.67/1.12 (n 1053)
  - k [0.15, 0.25] (raggio [4.0, 6.7] m): v p50/p90 2.17/2.75 m/s, a_lat p50/p90 0.89/1.45 (n 941)
  - k [0.25, 0.4] (raggio [2.5, 4.0] m): v p50/p90 1.94/2.44 m/s, a_lat p50/p90 1.13/1.77 (n 440)
  - k [0.4, 0.8] (raggio [1.2, 2.5] m): v p50/p90 1.67/1.94 m/s, a_lat p50/p90 1.31/1.65 (n 46)
- **nessuna causa**: nessuna regola deve frenare per queste (rallentamenti senza causa visibile): servono solo per il COME (decel) (n 144).

## Policy di oggi -> valore di Daniele

| parametro | oggi | Daniele | fonte | n | giudizio |
|---|---|---|---|---|---|
| segnaletica.stop_davanti_m (dove ci si ferma dalla linea) | 0.3 | 2.45 | frenate 'stop' fino a fermo, linea SAM 3 + odometro | 4 | POCHI CASI e in disaccordo: sui giri tenuti da parte (linea vista da Asmile a 5 Hz, n 4) Daniele si ferma 1-2 m OLTRE la linea (p50 -1,7 m): NON VERIFICATO, decide Daniele |
| regola stop: frena se d_linea <= spazio profilo 'frenata' (variante --linea) | v*1.2 + v^2/(2*1.1) + 1.0 | v*1.2 + v^2/(2*0.68) + 2.45 | frenate 'stop' fino a fermo | 20 |  |
| decel per fermarsi allo stop (a_voluta) | max(1.1, nec) <= 1.6 | nec, fra 0.68 e 1.6 | frenate 'stop' | 7 |  |
| moto_relativo.distanza_ferma_mobili_m + margine (veicolo) | 3.3 | 0.69 | frenate 'veicolo', distanza stereo a fine frenata | 6 | RESTA 3 m: firmato da Daniele 04/12 ('teniamo min 3 metri'); lui nelle guide si ferma piu' vicino (pochi casi) |
| inizio frenata veicolo: TTC (rischio.ttc_pieno_s) | 1.5 | 1.07 | frenate 'veicolo' | 11 | Daniele piu' basso |
| decel tipica veicolo (profilo frenata decel_ms2) | 1.1 | 0.56 | frenate 'veicolo' | 11 | Daniele piu' basso |
| moto_relativo.distanza_ferma_mobili_m + margine (persona_bici) | 3.3 | 2.33 | frenate 'persona_bici', distanza stereo a fine frenata | 5 | RESTA 3 m: firmato da Daniele 04/12 ('teniamo min 3 metri'); lui nelle guide si ferma piu' vicino (pochi casi) |
| inizio frenata persona_bici: TTC (rischio.ttc_pieno_s) | 1.5 | 2.27 | frenate 'persona_bici' | 9 | Daniele piu' alto |
| decel tipica persona_bici (profilo frenata decel_ms2) | 1.1 | 0.36 | frenate 'persona_bici' | 9 | Daniele piu' basso |
| moto_relativo.dec_dolce_ms2 / dec_emergenza_ms2 (decel di chi precede) | [0.8, 1.5] | non misurabile qui (decel del leader non nelle guide) | - | 0 | resta |
| corridoio.varco_v_max_ms (varco 1,10-1,30) | 2.2 | 2.57 | fotogrammi in moto | 13 | Daniele piu' alto |
| corridoio.v_max_per_larghezza | [[1.2, 0.8], [1.4, 1.4], [1.6, 2.0], [2.0, 2.8], [3.0, 4.2]] | [[0.55, 2.6], [1.2, 2.57], [1.45, 3.01], [1.8, 2.85], [2.5, 3.27], [6.0, 3.08]] | fotogrammi in moto | 1005 |  |
| curva: a_lat massima (oggi nessuna regola) | None | 1.28 | fotogrammi in moto con k >= 0,06 | 4407 | nuova |

## Rigioco (sessioni tenute da parte)

| variante | Daniele prese | stop presi | in piu' | al minuto | in piu' per la linea | emergenze |
|---|---|---|---|---|---|---|
| oggi | 23/31 | 9/12 | 73 | 5.45 | 0 | 84 |
| linea_oggi | 25/31 | 10/12 | 77 | 5.75 | 5 | 83 |
| daniele | 24/31 | 9/12 | 73 | 5.45 | 2 | 82 |

Stop di Daniele: {'n': 12, 'linea_vista_da_asmile': 6, 'dec_media': {'n': 12, 'p10': 0.3, 'p50': 0.49, 'p90': 0.86}, 'd_inizio': {'n': 6, 'p10': 4.46, 'p50': 6.12, 'p90': 10.75}, 'd_residua': {'n': 4, 'p10': -4.04, 'p50': -1.74, 'p90': -1.19}}

- oggi: {'stop_presi_per_linea': 0, 'stop_presi_qualsiasi': 11, 'anticipo_comando_s': {'n': 0}, 'decel_arriva_rispetto_a_daniele_s': {'n': 0}, 'a_voluta': {'n': 0}}
- linea_oggi: {'stop_presi_per_linea': 5, 'stop_presi_qualsiasi': 12, 'anticipo_comando_s': {'n': 5, 'p10': -0.96, 'p50': 0.67, 'p90': 5.11}, 'decel_arriva_rispetto_a_daniele_s': {'n': 5, 'p10': -2.16, 'p50': -0.53, 'p90': 3.91}, 'a_voluta': {'n': 5, 'p10': 1.1, 'p50': 1.1, 'p90': 1.6}}
- daniele: {'stop_presi_per_linea': 5, 'stop_presi_qualsiasi': 11, 'anticipo_comando_s': {'n': 5, 'p10': -2.38, 'p50': -0.1, 'p90': 5.43}, 'decel_arriva_rispetto_a_daniele_s': {'n': 5, 'p10': -3.58, 'p50': -1.3, 'p90': 4.23}, 'a_voluta': {'n': 5, 'p10': 0.95, 'p50': 1.6, 'p90': 1.6}}

## Perche' questo passaggio mancava

Il maestro produceva tutto il necessario ma nessuno lo trasformava in regole: (1) manovre_001.csv dava COME frena (v0, decel, spazio) senza il PERCHE' e senza distanze; (2) maestro_video.py dava il perche' di ogni frenata e le distanze stereo a 5 Hz, ma i suoi jsonl li leggevano solo i rigiochi e i video (per contare frenate prese/in piu'), mai per ricavare soglie; (3) maestro_video non era nemmeno nella catena automatica (maestro_auto.py): girava solo a mano; (4) i numeri della policy (profili_frenata, dec_dolce, varco_v_max, stop_davanti) sono stati presi una volta a mano da sottoinsiemi diversi (giro 30/11, manovre senza causa, traiettoria p25) e mai riaggiornati; (5) la regola dello stop non esisteva (solo 'ombra') e la proposta del 05/12 aveva numeri inventati. Ora regole_da_daniele.py fa il passaggio maestro -> regole a ogni giro nuovo (maestro_auto, dopo maestro_video), scrive solo file sul Mac, e il rigioco misura la differenza sui giri tenuti da parte.

Stato: PROPOSTA da firmare da Daniele. pi/ e config/ NON toccati.
