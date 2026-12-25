# Bordo snello — REGISTRO delle prove (asmile-bordo-snello)

Ogni prova, riuscita o no, con i numeri. Mac = M4 Pro CPU onnxruntime 1.31.1, con un altro allenamento MPS in corso (numeri
assoluti rumorosi; rapporti a blocchi alterni). Pi = NON VERIFICATO finché `banco_pi.sh` non gira (#001 offline il 09/12).
File grandi (ONNX, JSON di misura) in `~/.asmile_seg_models/pi/bordo_snello/`.

## 09/12 — P1. ms delle reti candidate a 512x288 (pesi casuali) — `misura_ms_candidati.py` → `risultati_ms_mac.json`, `gmac_candidati.json`
Ingresso grigio 1x1x288x512, 61 classi, coda come in uso (bilineare a 512x288 + argmax), int8 QDQ per canale U8S8 MinMax.
| rete | GMAC | par M | fp32 2t | int8 2t | int8 4t |
|---|---|---|---|---|---|
| ddrnet23slim_r4 (= c1) | 2,70 | 5,7 | 20,7 | 25,1 | 18,0 |
| c1 vero esclusi int8 | | | | 23,0 | 14,7 |
| round2 int8 (Pi: 90,5 ms 2t) | | | | 22,0 | 13,8 |
| ddrnet r4 p24 | 1,57 | 3,2 | 18,9 | 20,9 | 14,4 |
| ddrnet r4 p40 | 4,15 | 8,9 | 25,6 | 29,8 | 21,6 |
| pidnet_s | 3,34 | 7,6 | 22,6 | 28,5 | 21,3 |
| lraspp_mnv3l | 1,13 | 3,2 | 25,4 | 27,9 | 18,4 |
| segformer_b0 | 3,92 | 3,7 | 51,1 | 64,1 | 47,9 |
| fpn_mobilenetv4_conv_small | 0,91 | 1,45 | 17,2 | 19,8 | 13,0 |
| fpn_mobileone_s0 (riparam.) | (3,5 non fuso) | 1,3 | 18,4 | 21,2 | 13,8 |
| fpn_efficientvit_b0 | 0,57 | 0,8 | 19,7 | 22,2 | 15,3 |
| fpn_efficientvit_b1 | 1,80 | 4,8 | 32,7 | 36,8 | 27,0 |
| fpn_regnetx_004 | 1,54 | 3,1 | 23,1 | 27,2 | 18,6 |
| fpn_repvit_m0_9 | 2,82 | 3,1 | 27,5 | 37,9 | 26,6 |
| fpn_fastvit_t8 | 1,97 | 3,3 | 33,6 | 52,7 | 36,6 |
| fpn_resnet18 | 5,81 | 8,2 | 26,0 | 58,7 | 52,9 |
| c1 ritaglio 512x224 / 512x192 int8 | | | | 20,0 / 17,4 | 13,9 / 12,5 |
Lettura: (a) sul Mac l'int8 è più LENTO del fp32 per tutte: il Mac non rappresenta il Pi per l'int8 (letteratura Pi 5: int8
1,8-2,4x più veloce). (b) Le reti diverse non si stimano dal Mac. (c) Il costo fisso della coda (61 logit a 512x288) pesa su
tutte: vedi P2. Candidate per il Pi: mobilenetv4_small, p24, efficientvit_b0, mobileone_s0.

## 09/12 — P2. Coda dell'uscita, stessa rete c1 — `varianti_uscita.py` → `risultati_varianti_uscita_mac.json`
Ricostruita da migliore.pt + quantizzazione 'esclusi' (calibrata su 31 fotogrammi di prova). Accordo con l'esclusi int8 di round4.
| variante | accordo | ms 2t int8 | ms 4t int8 | BF3 tutte |
|---|---|---|---|---|
| A come oggi | 0,949 | 22,6 | 14,0 | 0,453 |
| B argmax 1/4 + nearest | 0,930 | 11,7 | 7,5 | 0,439 |
| C bilineare 1/2 + argmax + nearest x2 | 0,943 | 14,1 | 9,0 | 0,452 |
| C calibrato come l'esclusi in uso (quantizza.py) | 0,982 | | | 0,454 |
Lettura: il ricampionamento dei 61 logit a piena risoluzione è ~1/3 del tempo; farlo a metà non cambia i bordi.
Errore mio scoperto qui: Asmile v1.1 a bordo usa `c1_guaina_int8.onnx` (quantizzato da esporta.py), NON l'esclusi
(controllo del rigioco: A esclusi 0,956 con la catena). Ri-quantizzare con quantizza.py 'base' dà solo 0,92 di accordo →
la strada giusta è operare sull'ONNX in uso (P3).

## 09/12 — P3. Chirurgia della coda sull'ONNX IN USO (bit per bit) — `chirurgia_uscita.py` → `risultati_chirurgia_ms_mac.json`
| | in uso | q2 | q4 |
|---|---|---|---|
| accordo pixel (200 fotogrammi) | 1 | 0,982 | 0,961 |
| accordo con la catena di bordo nel rigioco (4 giri) | 1,000 (controllo) | 0,975-0,981 | 0,948-0,960 |
| ms 1 thread p50/p95/p99 | 40,2/43,4/43,8 | 25,4/27,4/28,2 | 20,7/22,6/23,2 |
| ms 2 thread p50/p95/p99 | 23,1/25,1/25,6 | 15,2/16,7/17,0 | 12,8/14,0/14,7 |
| catena (stereo fine4_v3d 2t + seg 1t, banco_pi.py sul Mac) p50/p99 | 48,4/57,4 | 32,2/34,4 | |
| BF3 tutte / persona / veicolo / palo (532 fotogrammi) | 0,456/0,307/0,401/0,281 | 0,452/0,309/0,400/0,278 | 0,437/0,294/0,378/0,269 |
| IoU persona / veicolo / palo / marciapiede | 0,543/0,779/0,380/0,205 | 0,542/0,779/0,379/0,204 | 0,537/0,775/0,371/0,200 |
Rigioco con le regole come sono (`asmile_nuovo.py`, ASMILE_RICCA, giri 114254, 171330, 173452, 151327; 41 frenate di Daniele),
DOPO = prese / in più / emergenze:
| giro | in uso (snIU) | q2 (snq2) | q4 (snq4) |
|---|---|---|---|
| 114254 | 4 / 11 / 1 | 4 / 12 / 1 | 4 / 12 / 1 |
| 171330 | 5 / 23 / 0 | 5 / 23 / 0 | 6 / 20 / 0 |
| 173452 | 6 / 12 / 2 | 5 / 12 / 2 | 6 / 12 / 3 |
| 151327 | 6 / 26 / 1 | 6 / 23 / 1 | 7 / 24 / 2 |
| totale | 21 / 72 / 4 | 20 / 70 / 4 | 23 / 68 / 6 |
(155957 non rigiocato: il video v11 della colonna non si apre, `ffprobe` senza stream.)
Lettura: q2 = stessa vista, -37% ms Mac a 1 thread. q4 = bordi -0,02 ma +2 frenate prese e +2 emergenze: misto, tenuto da parte.
Risultati: `training/virtuale/risultati_asmile_nuovo_bordo_snello_{snIU,snq2,snq4}.json`.

## 09/12 — P4. Visione fusa: quanto pesa la stereo
Stereo `fine4` (train_stereo.AsmileStereoFine) MAC di conv per blocco (M): f4 74, f8 120, agg 167, rit 147, p4 11, r4 66, p2 19,
r2 92 → 0,70 GMAC; estrattore sulle due immagini (f4+f8) 0,195 GMAC. Mac 2 thread: stereo 8,9 ms, seg in uso 22,7, q2 15,0.
Condividere il tronco: al massimo ~0,1 GMAC risparmiati (~3% della catena). Conclusione in PIANO.md §5.

## 09/12 pomeriggio — P5. PASSA parziale di asmile-bordo-misura su q2: la frenata persa, spiegata e corretta nella visione
**Cosa succedeva (in parole semplici).** Giro 173452, 01:23.4, Daniele frena a 11,8 km/h. Con Asmile in uso, in quel fotogramma
c'è una macchia a 8,4 m, larga 0,23 m (circa 9 pixel), chiamata 'persona' e tenuta: scatta X1 "persona sulle strisce,
precedenza". Con q2 la STESSA macchia (stessa distanza, stessa posizione) esce 'veicolo', non è tenuta e X1 non scatta. Non
erano le strisce: era la persona piccola. Scegliendo la classe a 256x144 una cosa di 9 px finisce mangiata dalla classe
grande vicina (l'auto). Un secondo caso uguale a 171444 01:35.5: un veicolo lontano (19 m) che viene contro; con q2 la sua
macchia si spezzava in due, la velocità ripartiva da zero e V3 non scattava.
**Correzione (solo visione, `chirurgia_uscita.py`).** Le classi piccole e di sicurezza si decidono a piena risoluzione: i loro
logit salgono a 512x288 e competono col massimo delle altre classi (preso a 256x144). Varianti:
- q2p: persone, bici, moto, animali, cartello stop, cono, paletto, palo, catena, sbarra, palo_cartello, linea di stop, strisce (18).
- q2pl: come q2p ma solo il miglior logit di quelle classi a piena risoluzione (2 canali invece di 18): più veloce, meno preciso.
- q2pv: q2p + veicoli (24 classi).
| | in uso | q2 | q2p | q2pl | q2pv |
|---|---|---|---|---|---|
| ms Mac 1 thread p50 | 39,2 | 25,3 | 32,1 | 27,9 | 33,3 |
| ms Mac 2 thread p50 | 23,5 | 15,7 | 19,7 | 17,5 | 20,9 |
| richiamo classi di sicurezza / precisione | 1 / 1 | 0,976 / 0,977 | 0,996 / 0,978 | 0,987 / 0,968 | 0,996 / 0,979 |
| richiamo persona | 1 | 0,984 | 0,997 | 0,991 | 0,998 |
| BF3 tutte | 0,456 | 0,452 | 0,451 | - | 0,451 |
| test persona sulle strisce (X1 a 01:23.4) | passa | NO | passa | passa | passa |
Rigioco con le regole COSI' COME SONO (`rigioco_code.sh`), 7 giri, 74 frenate di Daniele:
| | in uso | q2 | q2p | q2pl | q2pv |
|---|---|---|---|---|---|
| prese (CONTEGGIO SBAGLIATO, vedi P8: ufficiali 40 / 38 / - / - / 42) | 42 | 40 | 42 | 42 | **44** |
| perse rispetto all'in uso | - | 173452 01:23.4, 171444 01:35.5 | 171444 01:35.5 | 171444 01:35.5 | **nessuna** |
| prese in più | - | - | 171330 09:20.6 | 171330 09:20.6 | 171330 09:20.6, 173452 05:01.7 |
| falsi allarmi / emergenze | 105 / 9 | 102 / 9 | 101 / 9 | 101 / 9 | 101 / 9 |
Per giro (prese / falsi / emergenze), in uso → q2pv: 114254 4/11/1 → 4/12/1; 171330 5/23/0 → 6/22/0; 173452 6/12/2 → 7/12/2;
151327 6/26/1 → 6/24/1; 155957 10/6/4 → 10/6/4; 165941 4/13/1 → 4/11/1; 171444 5/14/0 → 5/14/0.
**Giri non usati per tarare.** I 4 giri del banco sono quelli su cui sono tarate le regole. In più ho rigiocato 155957 (30/11,
ingresso dalla colonna del video v4) e 165941, 171444 (07/12, dalla colonna del video v11, con confronto_v11.py; la base è
l'in uso sullo STESSO ingresso compresso). Limite onesto: 165941 e 171444 sono i giri delle correzioni di Daniele dell'08/12 e
l'altro agente ci sta tarando la linea di stop: non sono del tutto "mai visti". Gli altri giri (02/12, 07/12 145707 e 172042)
hanno i video solo su TeraBox (scarico lento, già occupato): da aggiungere quando arrivano.
**Regole non toccate.** `training/virtuale/asmile_nuovo.py` e `regole_asmile.py` hanno modifiche NON committate di un altro agente
(linea di stop). Non le ho toccate. Durante i miei rigiochi `regole_asmile.py` è cambiato una volta (md5 24b6b5f5… → 0c8a0656…):
ho buttato i risultati di quel passaggio e rifatto TUTTE le varianti con la stessa versione (md5 0c8a0656…, uguale a inizio e
fine di ogni variante, scritto in `~/.asmile_seg_models/pi/bordo_snello/rigioco/<tag>.txt`).
**Verdetto mio:** q2 SCARTATO. q2pv candidato mattone dei ms (vede uguale, rigioco meglio o uguale, -15% Mac). Pi: NON VERIFICATO.
Test: `test_persona_strisce.py snIU snq2pv` (exit 0 = passa).

## 09/12 — P6. Studente snello, prova corta (partita da sola a Mac libero, `attendi_e_allena.sh`)
MobileNetV4-conv-small (pesi ImageNet) + testa FPN + rifinitura 1/4, ricetta f1 (perdita a 1152, kd da c1, extra di Daniele),
3 000 passi, 12,4 min MPS. **PEGGIO** al cancello: media macro 0,370 (c1 0,468), persona 0,110 (0,247), veicolo 0,746 (0,880),
linea di stop 0,178 (0,316); test vero persona giorno/sera 0,45/0,27 (0,67/0,51); linea a occhio 8/8 e 3/3; BF3 tutte 0,363
(0,457). Perdita a 3 000 passi 2,26 contro 1,36 della copia partita da c1: lo studente nuovo parte da zero sulle nostre classi.
In parole semplici: in 12 minuti una rete nuova non recupera le ore di allenamento che ha c1. In coda, parte da sola: 12 000
passi (~50 min). Se resta sotto macro 0,44 o persona 0,22, smetto di allenarla così e la uso come studente della strada 3.

## 09/12 — P7. Visione fusa, ms misurati (`fusa_ms.py`, pesi casuali, fp32, Mac)
| | 1 thread p50 / p99 | 2 thread p50 / p99 |
|---|---|---|
| segmentazione (c1) | 27,6 / 33,4 | 17,8 / 24,5 |
| stereo fine4 | 26,0 / 30,9 | 16,0 / 17,7 |
| separate, una dopo l'altra | 53,6 / 61,1 | 34,0 / 40,2 |
| **fusa** (tronco seg sulle feature 1/4 della stereo + disparità) | 51,7 / 62,3 | 32,9 / 45,5 |
In parole semplici: fondere le due reti fa risparmiare circa il 3,5% (come calcolato coi MAC). Non è una strada per i ms; la
prova di allenamento serve a vedere se la segmentazione, guardando anche la distanza, vede meglio gli ostacoli, e se la distanza
ha bordi più netti. In coda dopo lo studente.

## banco_pi v2 (dopo asmile-bordo-misura)
ssh BatchMode; controllo prima di partire in un file a parte sul Pi (`controllo_pi.sh`: se il testo stesse sulla riga di comando
di bash, `pgrep -f` troverebbe bash stesso: errore visto nella prova a secco sul Mac); rifiuto se registra, se sono attivi
ombra_giro / avoid_collision / asmile-main o processi della visione, carico > 2,5, > 70 °C, throttled != 0x0; guardia a ogni
blocco (registra / > 75 °C / throttled → si ferma e salva); stereo e segmentazione riportate separate. Provato a secco sul Mac.

## 09/12 sera — P8. Secondo PASSA parziale (su q2pv): conteggio corretto, fari presi per persona
**Conteggio.** In P5 avevo contato a mano le frenate "SI" della lista per frenata: dà 2 in più di quello che misura il rigioco
(V5.misura). I numeri UFFICIALI (righe DOPO / v1.1, ora sommate da `conta_rigioco.py`) sono: in uso 40 prese su 74, q2 38,
q2pv 42. Delle 2 in più di q2pv solo una è vera (171330 09:20.6). L'altra (173452 05:01.7) era presa per il motivo sbagliato.
**I fari presi per "persona" (173452 05:01.7, fotogramma 1500, notte).** Una macchia bassa (27 cm) a 9,9 m sui fari di un'auto.
Guardando i pixel: anche Asmile IN USO dipinge lì 1 041 pixel di 'passeggino' (classe del gruppo persona) e 1 278 di 'moto'; la
macchia diventa l'oggetto della classe con più pixel. q2pv: 1 074 passeggino e 1 311 moto, e l'oggetto passava a 'persona'. In
parole semplici: l'errore (fari = passeggino) c'è già nella rete in uso, ed è sul filo; la coda a piena risoluzione lo spostava
di poche decine di pixel. Ho cercato perché le varianti aggiungono pixel di sicurezza: nella parte "classi grandi" la coda q2
poteva comunque uscire con una classe di sicurezza scelta a 256x144 (fuori dalla gara a piena risoluzione). Varianti nuove:
| | in uso | q2pv | q2px (q2pv + le classi grandi escono solo fra le grandi) | q2pw (q2px + massimo delle grandi da 1/4) | u8 (tutto come in uso ma su uint8) |
|---|---|---|---|---|---|
| ms Mac 1 thread p50 / p99 | 39,8-40,3 / 44-47 | 34,1 / 40,2 | 35,4 / 41,7 (-12%) | 34,8 / 41,6 | 34,8 / 37,8 |
| richiamo / precisione classi di sicurezza | 1 / 1 | 0,996 / 0,979 | 0,993 / 0,996 | 0,985 / 1,000 | 0,993 / 0,963 |
| pixel 'persona' in più (sul totale dell'in uso) | 0 | 1,1% | 0,23% | 0 | 4,1% |
| fari 173452 f1500: passeggino / moto | 1041 / 1278 | 1074 / 1311 | 1041 / 1266 | 1023 / 1233 | - |
| rigioco ufficiale 7 giri: prese / falsi / emergenze | 40 / 105 / 9 | 42 / 101 / 9 | **40 / 101 / 9** | 38 / 98 / 9 | - |
| frenate perse / nuove rispetto all'in uso | - | 0 / 2 | **0 / 0** | 2 / 0 | - |
| test A persona sulle strisce / test B fari non persona | sì / sì | sì / NO | sì / NO | NO / sì | - |
(09/12 sera, correzione: "sul filo già nell'in uso" era sbagliato, vedi P11: l'in uso passa B, q2px no.)
Lettura: q2pw toglie ogni pixel di sicurezza in più (precisione 1,000) ma perde la persona vera di 9 px: no. u8 sembra
perfetto (accordo 0,988) ma sui pareggi dell'uint8 l'argmax prende la prima classe, cioè 'persona' (+4%): scartato. q2px fa le
STESSE frenate dell'in uso (0 perse, 0 nuove, 4 falsi allarmi in meno), stessi pixel di passeggino sui fari, -12% ms; il test B
non passa perché la macchia dei fari è sul filo già nell'in uso (12 pixel di moto in meno bastano a farla passare a 'persona').
Correggere davvero i fari = correggere la RETE (nei dati: fari di notte non sono passeggini), non la coda: va nel prossimo
allenamento (studente / strada 3), come caso negativo. La coda NON crea persone sui fari: le prende dalla rete in uso.
**banco_pi v3.** throttled: solo i bit correnti (& 0xF) fermano; i bit storici (16-19) diventano un avviso. Servizi: non più
nomi presi dal repo; `controllo_pi.sh` elenca i servizi attivi sul Pi e si rifiuta se uno somiglia a visione/guida/registrazione.
**Giri mai visti.** I giri non usati per tarare (02/12 113802, 115849, 144304, 154213, 154400; 07/12 145707, 172042) si rigiocano
appena i loro .h264 tornano da TeraBox (oggi solo lì); in coda.

## 09/12 sera — P9. Visione fusa: dati per la prova minima
Coppie stereo del dataset (dataset_distanza_v2): 9 899 fotogrammi in 24 sessioni. Fotogrammi con etichetta SAM 3 a 1152:
4 830. Con la coppia stereo ESATTA: train 223, test vero 8, test fisso 0 (entro 2 fotogrammi: 1 104 / 39 / 3). In parole
semplici: per allenare e misurare la rete fusa servono le seconde immagini (camera sinistra) dei fotogrammi etichettati;
`aggiungi_coppia.py` le prende dal video sinistro, che per molti giri è su TeraBox. Prova minima, in ordine: (1) seconde immagini
per i 220+312 fotogrammi di test e per il train dai giri con video sul Mac; (2) fase A con la stereo fine4 congelata (esame del
metro identico per costruzione), tronco seg sulle feature 1/4 della stereo + disparità, kd da c1 sulle 9 899 coppie + SAM 3 dove
c'è; (3) cancello seg + rigioco; (4) fase B solo se A non peggiora.

## 09/12 sera — P10. Studente snello, prova lunga (12 000 passi, 47 min MPS, partita da sola alle 11:31)
| | c1 in uso | s1 3 000 passi | **s2 12 000 passi** |
|---|---|---|---|
| media 12 macro (test fisso) | 0,468 | 0,370 | **0,447** |
| persona / veicolo / ostacolo | 0,247 / 0,880 / 0,927 | 0,110 / 0,746 / 0,901 | 0,203 / 0,852 / 0,920 |
| linea di stop / marciapiede-cordolo / strisce | 0,316 / 0,438 / 0,098 | 0,178 / 0,304 / 0,032 | **0,355** / 0,415 / 0,018 |
| test vero persona giorno / sera | 0,672 / 0,509 | 0,453 / 0,269 | 0,493 / 0,355 |
| linea a occhio giorno / sera | 7/8, 3/3 | 8/8, 3/3 | 8/8, 3/3 |
| BF3 tutte / persona | 0,457 / 0,308 | 0,363 / 0,145 | 0,423 / 0,197 |
| perdita a fine allenamento | (1,36 a 3 000 della copia da c1) | 2,26 | 1,53 (scende ancora) |
| GMAC | 2,70 | 0,91 | 0,91 |
Cancello: PEGGIO (macro 0,468 -> 0,447, persona 0,247 -> 0,203). In parole semplici: con un terzo dei calcoli, in 47 minuti, lo
studente arriva al 95% di c1 in media e la supera sulla linea di stop, ma vede ancora peggio le persone (soprattutto di sera) e
le strisce. Il criterio scritto prima (macro >= 0,44 E persona >= 0,22) non è passato per la persona: non lo allungo da solo.
Diventa lo studente della strada 3 (pseudo-etichette del maestro su tutto il video: più persone, più sera), che è dove la
letteratura mette il guadagno per le reti piccole. ms sul Pi della rete snella: NON VERIFICATO (banco_pi la misura).

## 09/12 sera — P11. Terzo PASSA parziale (su q2px): correzione onesta, poi la coda ESATTA (nhwc_rs)
**Correzione (asmile-bordo-misura).** Avevo scritto che q2px sui fari era "sul filo come l'in uso". Non è vero: il test B con
l'in uso PASSA (la macchia a 9,9 m resta 'bici'); con q2px FALLISCE (oggetti 'persona' a 9,9, 12,5 e 8,2 m). q2px peggiora lì;
nel rigioco non cambia niente solo perché B1 viene prima di P1. ms rimisurati da lui col Mac poco carico: -8,7% (p50 36,1 ->
33,0, p99 39,4 -> 36,0), non -12%. Rigioco di q2px dai video GREZZI (tornati da TeraBox) su 165941/171444: in uso 4/11/0 e
4/13/0, q2px 4/12/0 e 4/13/0 (prese / falsi / emergenze).
**Perché la famiglia q2 non può essere esatta.** Per decidere una classe di sicurezza come l'in uso serve il massimo VERO delle
altre classi a piena risoluzione, cioè ingrandire tutte e 61: proprio il costo che si voleva togliere. Ogni stima del massimo
(a 1/2, a 1/4) sposta qualche pixel ai bordi e, sulle macchie che sono sul filo, cambia l'oggetto.
**Il profilo dice dove sta il tempo.** ORT, Mac, 1 thread, grafo in uso: QLinearConv 41%, Resize 25%, ArgMax 23%. L'argmax sui
61 canali in formato NCHW salta in memoria di 147 456 posti a ogni classe.
**nhwc_rs (chirurgia_uscita.py).** Stessi logit, stesso bilineare, stesso argmax, ma i logit a 1/4 (72x128, piccoli) si girano in
NHWC prima di ingrandirli: ingrandimento e argmax lavorano sulle classi vicine in memoria. Risultato:
| | in uso | nhwc_rs |
|---|---|---|
| pixel diversi dall'in uso: 200 fotogrammi di prova / 6 789 fotogrammi di 6 giri (4 del banco + 165941, 171444 dai grezzi) | 0 | **0 / 0** |
| ms Mac 1 thread p50 / p95 / p99 | 36,1 / 36,9 / 37,3 | **22,8 / 23,7 / 24,1 (-37% / -35% al p99)** |
| ms Mac 2 thread p50 / p99 | 20,7 / 21,8 | 13,5 / 14,5 |
| test A persona sulle strisce / test B fari non persona | sì / sì | **sì / sì** |
In parole semplici: è la stessa identica segmentazione, pixel per pixel, fatta in un ordine che la memoria preferisce. Le
frenate sono le stesse per costruzione (stesse classi, stessa stereo, stesse regole). Altre prove scartate: TopK al posto di
ArgMax (uguale a 1 thread, peggio a 2), argmax dopo la trasposizione (uguale), massimo + Equal (+30%), coda fp16 (uguale: ORT
sul CPU non ha i kernel fp16 e torna a float), u8 (vedi P8). Pi: NON VERIFICATO (banco_pi.sh misura nhwc_rs come 10_).
**Visione fusa, dati dai grezzi.** I giri 165941 e 171444 NON danno coppie: la calib dell'epoca "dal 02/12" non è allineata su
quei giri (dy 2,99 px su 171444; nessuna misura su 165941; il limite di etichetta_stereo_piena è 2 px). Non invento calib: va ad
asmile-calib. Coppie fatte invece per i 215 fotogrammi del TEST VERO con l'etichetta SAM 3 (03/12 114254, 171330, 173452):
`coppie_test_vero.py` ritrova il ritaglio della segmentazione (x0 segue il corridoio) confrontando con l'hr di SAM 3: scarto 0,16
livelli di grigio (= stesso ingresso, solo JPEG), poi seconda immagine e distanza a risoluzione piena con lo stesso ritaglio.
Fase A in corso (`fusa_A.py`, parte da sola a Mac libero): stereo v3d congelata, tronco seg di c1 sulle feature stereo +
disparità, 4 000 passi con c1 come maestra; prova sul test vero contro c1 sugli stessi 215 fotogrammi (c1: media macro 0,364).
**Giri mai visti.** 172042 non ha video su TeraBox (solo sensori/mosaico). 145707: sinistro in p00+p01, destro in p01+p02 del
07/12 (6,6 GB da scaricare). 02/12 (113802, 115849, 144304, 154213, 154400 sinistro): pacco 20261202_p00 (3,36 GB) IN
SCARICO adesso (scarica_parallelo.py, 8 connessioni, niente cancellato su TeraBox); poi p01 (0,38 GB, destro di 154400).

## 09/12 sera — P12. Visione fusa, fase A (A1): risultato
Stereo v3d congelata (distanza identica, esame del metro identico per costruzione), tronco seg di c1 (342/348 tensori) che parte
dalle feature 1/4 della stereo + disparità invece che dall'immagine; 4 000 passi, batch 8, c1 come maestra, 6,3 min MPS.
Prova sui 215 fotogrammi del test vero (etichette SAM 3, mai visti), IoU per macro:
| | c1 (in uso) | fusa A1 |
|---|---|---|
| media 12 macro | 0,364 | 0,352 |
| persona | **0,476** | 0,379 |
| veicolo / ostacolo / strada | 0,741 / 0,809 / 0,603 | 0,760 / 0,806 / 0,602 |
| linea di stop / bici / strisce | 0,369 / 0,044 / 0,150 | 0,398 / 0,070 / 0,130 |
| marciapiede-cordolo / vetro | 0,134 / 0,369 | 0,091 / 0,336 |
In parole semplici: la segmentazione che parte da quello che ha già calcolato la stereo vede quasi come c1 (veicoli e linea di
stop un po' meglio) ma perde molto sulle PERSONE (-0,10): le 24 feature della stereo, fatte per confrontare le due camere, non
portano i dettagli che servono per una persona. Con la maestra c1 la copia può al massimo arrivare a c1: per vedere se la
distanza AIUTA la segmentazione servono etichette SAM 3 sui fotogrammi che hanno anche la coppia. ms: -3,5% (P7).
Verdetto: A1 SCARTATA (persona). Prossima prova (A2), quando il pacco 02/12 è scaricato: c1 intera (col suo conv1 sull'immagine)
+ la disparità aggiunta con una conv 1x1 che parte da zero (all'inizio identica a c1), allenata con le etichette SAM 3 dei
fotogrammi 02/12 che avranno la coppia. È una prova di QUALITÀ (ms uguali): si tiene solo se la seg migliora sul test vero.

## 09/12 sera — P13. nhwc_rs: preparazione del Pi (4o PASSA parziale)
asmile-bordo-misura: 0 pixel diversi anche su 301 fotogrammi suoi (con buio/controluce simulati), ms Mac p50 34,4 -> 21,7, p99
36,1 -> 22,2. Manca solo il Pi. Fatto: `banco_pi.py` confronta SUL Pi le uscite dell'in uso con ogni variante 10_* sugli stessi
200 fotogrammi (nhwc_rs deve dare 0 pixel diversi, lo stampa) e l'in uso del Pi con quello del Mac (mac_in_uso.npy); stampa la
versione di onnxruntime del Pi e quella richiesta dal repo. Versione FISSA `onnxruntime==1.31.1` in
`pi/autonomous/requisiti_venv_seg.txt` (wheel cp313 aarch64 c'è su PyPI), usata da `prova_pi.sh` dove si crea il venv. Il venv di
oggi su #001 (creato il 01/12 senza versione) NON si tocca: banco_pi dice se è diverso, poi decide Daniele. Prova a secco sul Mac:
in uso Pi/Mac 0 pixel, nhwc_rs 0 pixel, q2px 419 895.

## 09/12 sera — P14. Strada 3, maestro grande: prova minima (M1)
DINOv2 ViT-B/14 (Apache-2.0) CONGELATO + testa leggera (2 M parametri: 4 strati del ViT, rifinitura a 1/4 coi dettagli
dell'immagine), ingresso 1148x644, 1 000 fotogrammi SAM 3 a 1152, 2 000 passi, 36 min MPS (`maestro_grande.py`).
IoU per macro contro le etichette SAM 3 (le stesse per tutti e due):
| | test fisso c1 | test fisso maestro | test vero c1 | test vero maestro |
|---|---|---|---|---|
| media 12 macro | 0,422 | **0,524 (+0,10)** | 0,369 | **0,517 (+0,15)** |
| persona | 0,148 | 0,204 | 0,586 | **0,782** |
| veicolo / ostacolo | 0,891 / 0,915 | 0,935 / 0,927 | 0,756 / 0,832 | 0,911 / 0,886 |
| linea di stop / strisce | 0,391 / 0,083 | 0,695 / 0,003 | 0,211 / 0,162 | 0,203 / 0,197 |
| bici / animale | 0,564 / 0,098 | 0,548 / 0,286 | 0,060 / 0,004 | 0,291 / 0,130 |
| marciapiede-cordolo | 0,264 | 0,633 | 0,115 | 0,607 |
Criterio scritto prima (batte c1 di almeno +0,05 sul test fisso): PASSATO. In parole semplici: un maestro grande allenato 36
minuti su 1 000 fotogrammi vede già molto meglio di Asmile, soprattutto le persone del test vero (0,78 contro 0,59).
Attenzione onesta: qui le etichette sono quelle di SAM 3 GREZZE, mentre c1 è allenata con le correzioni di Daniele (pavimento
percorribile = strada, guaina...): su marciapiede/strada/strisce il confronto premia il maestro per la convenzione, non per la
vista. Persona, veicolo, bici e animale non hanno quelle correzioni: lì il guadagno è vero. Il maestro NON va sul Pi (88 M di
parametri): serve a fare le etichette per lo studente piccolo.
Prossimo (uno alla volta): maestro su tutti i 5 012 fotogrammi con le etichette allineate alle correzioni di Daniele (come
bordi_train: classi dal 512, bordi dal 1152) e test B dei fari; poi logit morbidi su tutti i fotogrammi dei giri; poi lo studente
MobileNetV4 / c1 allenato su quelli.

## 10/12 notte — P15. Maestro grande, passo 1 (M2): tutto il train, etichette CORRETTE
Etichette: SAM 3 a 1152x648 allineate alle correzioni di Daniele (`etichette_allineate.py`, stessa regola di bordi_train:
classi dal 512 corretto, bordi dal 1152): cambia il 9,9% dei pixel del train, quasi tutto marciapiede -> strada (pavimento
percorribile) e guaina -> ignora. Le stesse etichette corrette per train, test fisso e test vero (c1 e maestro misurati uguali).
M2: DINOv2-B congelato + testa (1,46 M parametri), 5 012 fotogrammi (4 298 #001 + 714 logger02), 6 000 passi x 4, 122 min MPS.
| IoU per macro (etichette corrette) | fisso c1 | fisso M2 | vero c1 | vero M2 |
|---|---|---|---|---|
| media 12 macro | 0,462 | 0,506 (+0,044) | 0,372 | **0,517 (+0,145)** |
| persona | 0,228 | **0,356** | 0,586 | **0,814** |
| veicolo / ostacolo | 0,895 / 0,919 | 0,944 / 0,933 | 0,756 / 0,832 | 0,921 / 0,899 |
| bici / animale | 0,490 / 0,098 | 0,630 / 0,359 | 0,061 / 0,004 | 0,386 / 0,119 |
| linea di stop | **0,396** | 0,113 | 0,214 | 0,233 |
| strada / marciapiede-cordolo | 0,794 / 0,425 | 0,795 / 0,415 | 0,592 / 0,118 | 0,613 / 0,160 |
| strisce / linee / vetro / sfondo | 0,083 / 0,188 / 0,485 / 0,538 | 0,052 / 0,334 / 0,547 / 0,600 | 0,164 / 0,531 / 0,404 / 0,199 | 0,238 / 0,620 / 0,592 / 0,612 |
Criterio scritto prima: (1) media >= c1 + 0,05 sul test fisso: **NON passato** (+0,044, mancano 0,006; pesa la linea di stop del
fisso, che e' UNA sola linea in 5 immagini: 0,396 -> 0,113); (2) persona non peggiore: passato (+0,13 fisso, +0,23 vero);
(3) test B fari non persona: **passato**. Test A persona sulle strisce: **non passato**, e ho guardato il perché sul fotogramma
(173452 f405, `scratchpad/testA_405.png`): il maestro VEDE la persona (1 447 pixel 'persona' contro 1 103 dell'in uso) ma
dipinge come 'veicolo' le auto parcheggiate subito dietro di lei; nella cella della stereo (8x8 px, stessa distanza) la maggioranza
diventa veicolo e l'oggetto a 8,4 m esce 'veicolo'. Non e' una persona persa dalla vista, e' la fusione persona+auto vicine del
costruttore di oggetti (regole: non le tocco). Va detto: con il maestro come etichettatore lo studente imparerebbe la stessa cosa.
In parole semplici: il maestro grande vede molto meglio persone, veicoli, bici e animali (sul test vero +0,15 di media), ma sul test
fisso perde la linea di stop (poche immagini) e manca il criterio di poco; nel caso A le auto dietro la persona "si mangiano"
l'oggetto. Verdetto: NON passato per il criterio scritto prima.
Prossima prova (M3, una alla volta): stesso maestro con il sovracampionamento delle classi rare (gli stessi pesi di C1_SOVRA di
c1: linea di stop 6, persona 3, strisce 3...), che c1 ha e M2 no: e' la differenza piu' probabile sulla linea di stop.
A2 (visione fusa) aspetta: il pacco TeraBox 02/12 e' a 923 MB su 3 359 (TeraBox in timeout, lo script riprova da solo).

## 10/12 notte — P16. Maestro M3 (classi rare pesate come c1): criterio
Come M2 ma i fotogrammi con classi rare escono piu' spesso (pesi di C1_SOVRA: linea di stop 6, persona 3, strisce 3...; peso medio
4,31), 6 000 passi, ~2 h MPS. Etichette corrette (allineate a Daniele) per tutti.
| IoU per macro | fisso c1 | fisso M3 | vero c1 | vero M3 |
|---|---|---|---|---|
| media 12 macro | 0,462 | **0,539 (+0,077)** | 0,372 | **0,516 (+0,144)** |
| persona | 0,228 | **0,324** | 0,586 | **0,794** |
| linea di stop | 0,396 | **0,503** | 0,214 | 0,229 |
| veicolo / ostacolo | 0,895 / 0,919 | 0,947 / 0,933 | 0,756 / 0,832 | 0,927 / 0,898 |
| bici / animale | 0,490 / 0,098 | 0,636 / 0,344 | 0,061 / 0,004 | 0,395 / 0,134 |
| strisce / linee | 0,083 / 0,188 | 0,072 / 0,318 | 0,164 / 0,531 | 0,238 / 0,641 |
Criterio scritto prima: media fisso >= c1 + 0,05 PASSATO (+0,077); persona non peggiore PASSATO; test B fari non persona
PASSATO; test A persona sulle strisce **NON passato**, stesso motivo di M2: la persona c'e' (pixel), ma le auto subito dietro
sono dipinte 'veicolo' e il costruttore di oggetti (regole, non le tocco) fa un oggetto 'veicolo' a 8,4 m: X1 non scatta e nel
rigioco di 173452 la frenata di Daniele delle 01:23.4 non e' presa (6 prese come l'in uso: guadagna 05:01.7 'veicolo a 11 m al
centro', perde 01:23.4). In parole semplici: il maestro vede molto meglio quasi tutto (anche la linea di stop adesso), ma in
quel punto della sera "attacca" la persona alle auto dietro di lei e la regola dei pedoni non parte.
Verdetto: M3 NON passa (manca il test A). Passo successivo, gia' partito da solo perche' e' quello che si allena davvero per
Asmile e ha il suo cancello completo: `studente_da_maestro.sh` = c1 rifinita (stessa rete, stessi ms, poi nhwc_rs + int8) con
le etichette SAM 3 di sempre + le correzioni di Daniele + 3 687 fotogrammi senza SAM 3 etichettati da M3 (niente prova/val/test
vero/giri del rigioco). Entra in v1.2 SOLO se: cancello e test fisso/vero meglio di c1, persona e linea di stop non peggiori,
test A e B, 0 frenate perse nel rigioco. Attenzione: 2 362 dei fotogrammi nuovi sono dei giri 02/12 (113802, 115849, 144304,
154213) di cui il 05/12 Daniele aveva fatto togliere le etichette SAM 3 di round5 (peggiorava la linea di stop): qui tornano i
FOTOGRAMMI con le etichette del maestro, non quelle di round5; il cancello dira' se e' meglio o peggio.

## 10/12 notte — P17. Studente s3 = c1 rifinita coi fotogrammi del maestro M3 (candidato v1.2)
Correzione importante su P15/P16 (lavoro di asmile-regressione, commit 5c15e9b3): il vecchio test A guardava una "persona 8,4 m" che
con c1 e' un PEZZO dell'auto parcheggiata a sinistra; le persone vere (adulto + bambino) camminano a 13-15 m oltre le strisce.
Test A riscritto da loro (persona/bici a 12-16 m nel corridoio, >= 2 misure): c1, M2 e M3 lo PASSANO. Quindi M3 passa tutto il
criterio scritto prima (fisso +0,077, persona meglio, test A nuovo si', test B si'). Le regole sono cambiate anche loro
(X1 senza soglia in pixel): md5 regole_asmile.py bbd44b57, asmile_nuovo.py c19686a0; TUTTO il rigioco qui sotto e' rifatto con
questa versione, in uso compreso (giri 07/12 dai video grezzi).
Studente (`studente_da_maestro.sh M3 s3_c1_da_M3`): stessa rete di Asmile (ddrnet23slim r4 512x288, da c1, stessi ms), etichette
SAM 3 di sempre + correzioni di Daniele (x6) + 3 687 fotogrammi senza SAM 3 etichettati da M3 (pixel incerti 11% -> ignora),
ricetta f1, 10 000 passi, 69 min MPS. Export int8 (esporta.py, accordo int8/fp32 0,957 contro 0,939 di c1) + coda nhwc_rs (0
pixel diversi dal suo int8).
Cancello (confronta.py, test fisso, contro c1): **MEGLIO**. Media macro 0,468 -> 0,485; persona 0,247 -> 0,254; linea di stop
0,316 -> 0,366; veicolo 0,880 -> 0,894; bici 0,567 -> 0,609; animale 0,121 -> 0,157; strisce 0,098 -> 0,119; vetro 0,497 -> 0,480
(unica in giu'); pericolo nel corridoio 0,713 -> 0,732; falsi allarmi nel corridoio 0,181 -> 0,107; stop di Daniele visti 0,59
-> 0,564 (1 su 39 in meno). Test vero persona giorno 0,672 -> 0,701, sera 0,509 -> 0,555; linea a occhio 7/8 e 3/3 (come c1).
Bordi BF3 tutte 0,457 -> 0,483. Test A (nuovo) e test B: PASSANO.
Rigioco 7 giri (74 frenate), stesse regole, ufficiale: in uso 40 prese / 100 falsi / 6 emergenze; studente 40 / 104 / 6.
Per giro in uso -> studente: 114254 4/9/0 -> 5/10/0; 171330 5/22/0 -> 6/20/0; 173452 7/12/1 -> 4/12/1; 151327 6/27/1 -> 6/31/1;
155957 10/6/4 -> 10/5/3; 165941 4/11/0 -> 5/12/1; 171444 4/13/0 -> 4/14/0.
Frenata per frenata: 3 PERSE, 3 NUOVE (criterio "0 perse": NON passato). Guardate una per una:
- persa 173452 01:23.4 (Daniele: persone che attraversano a 13-15 m): l'in uso la prendeva con X1 "persona 8,4 m sulle strisce",
  che e' il pezzo d'auto parcheggiata (vedi sopra): presa per il motivo SBAGLIATO. Lo studente vede le persone vere (test A).
- persa 173452 05:01.7 (Daniele: veicolo): l'in uso la prendeva con P2 "bici 12,5 m mista con veicolo", la macchia dei FARI
  (test B): motivo sbagliato.
- persa 173452 01:55.9 (Daniele: persona/bici davanti, lontana): l'in uso la prendeva con C6 "veicolo 3,6 m (bordo non
  affidabile)" = l'auto parcheggiata a destra che c1 dipinge piu' larga; lo studente la vede a lato (A2 allerta). Persona in
  fondo vista da tutte e due (immagine `bordi/runs/s3_c1_da_M3/rigioco_173452_0155_9.png`). Motivo diverso da quello di Daniele.
- nuova 165941 01:15.6 STOP: L1 "STOP a 8,8 m" = la linea di stop a terra che c1 NON vedeva (limite scritto nella riga 3 di
  V1_2_CANDIDATI): motivo GIUSTO.
- nuova 171330 09:20.6 persona: P6 "persona 6,9 m viene contro": motivo GIUSTO.
- nuova 114254 04:24.3 stretto: P5 "animale 6,2 m a lato": motivo dubbio (da guardare).
In parole semplici: lo studente vede meglio di Asmile in uso (persone, linea di stop, bici, animali; meno falsi allarmi nel
corridoio) con gli stessi ms; nel rigioco frena lo stesso numero di volte ma in 3 punti diversi: perde 3 frenate che l'in uso
faceva per il motivo sbagliato e ne guadagna 2 per il motivo giusto (tra cui la linea di stop di 165941) e 1 dubbia.
Verdetto mio: candidato v1.2 MANCA PASSO: la regola "0 frenate perse" non e' rispettata alla lettera; serve il giudizio di
asmile-bordo-misura e di Daniele sulle 3 perse (tutte per motivo sbagliato dell'in uso) e sulla nuova dubbia. ONNX (solo prova):
`~/.asmile_seg_models/pi/bordo_snello/chirurgia/asmile_seg_ddrnet23slim_r4_512x288_61cl_s3_c1_da_M3_int8_nhwc_rs.onnx`.

## 10/12 notte — P18. PASSA parziale di asmile-bordo-misura su s3: fuga di dati e "animale"
**Fuga di dati (sua scoperta, giusta).** `extra0812` (82 fotogrammi delle correzioni di Daniele) ha 43 fotogrammi di 165941 (1086-1161)
e 39 di 171444 (339-860): giri del RIGIOCO, messi x6 nel train di s3. La presa nuova 165941 01:15.6 (linea di stop) non vale come
prova. Controllato il resto: il train SAM 3 di base non ha nessun fotogramma dei 7 giri del rigioco; i 3 687 del maestro li escludono
gia' tutti. Rifaccio s3 SENZA extra0812 (`CON_DANIELE=0 studente_da_maestro.sh ... seme`), semi 0 e 1, poi `verifica_studente.sh`
(export, nhwc_rs, 7 giri, rigioco con le regole di oggi contro snIUr, test A/B). In corso.
**L'"animale 6,2 m" di 114254 04:24.3** (presa nuova di s3, Daniele frena perche' la via e' stretta): guardato il fotogramma
(`~/Desktop/asmile_casi_bordo_snello/114254_0424_animale_6m.png`, anche in bordi/runs/s3_c1_da_M3/): s3 dipinge 'animale' su una
macchia scura alla base del muro di sinistra (piante/sporco), c1 quasi niente. E' un ANIMALE FALSO: presa per il motivo sbagliato.
Le prese "col motivo giusto" di s3 restano quindi solo 171330 09:20.6 (persona che viene contro); 165941 non vale (fuga).

## 10/12 notte — P19. s3 SENZA fuga di dati, due semi (risposta al PASSA parziale)
Stesso studente di P17 ma senza extra0812 (nessun fotogramma dei 7 giri del rigioco in nessun file), semi 0 e 1, 10 000 passi
(~42 min ciascuno), poi export int8 + nhwc_rs, rigioco 7 giri con le regole di oggi (md5 bbd44b57 / c19686a0, stabili) contro
l'in uso rigiocato con le stesse regole (snIUr), test A/B.
| | c1 in uso | s3 (con la fuga) | **s3b seme 0** | **s3b seme 1** |
|---|---|---|---|---|
| media 12 macro (test fisso) | 0,468 | 0,485 | 0,491 (+0,023) | 0,478 (+0,010) |
| persona | 0,247 | 0,254 | 0,275 (+0,028) | 0,264 (+0,017) |
| linea di stop | 0,316 | 0,366 | 0,389 (+0,072) | 0,310 (-0,007) |
| veicolo | 0,880 | 0,894 | 0,900 | 0,898 |
| falsi allarmi nel corridoio | 0,181 | 0,107 | 0,175 | 0,154 |
| pericolo nel corridoio | 0,713 | 0,732 | 0,759 | 0,741 |
| stop di Daniele visti (39) | 0,590 | 0,564 | 0,564 | 0,564 |
| test vero persona giorno / sera | 0,672 / 0,509 | 0,701 / 0,555 | 0,694 / 0,554 | 0,698 / 0,554 |
| BF3 tutte | 0,457 | 0,483 | 0,481 | 0,484 |
| test A / B | si' / si' | si' / si' | si' / si' | si' / si' |
| rigioco: prese / falsi / emergenze (in uso 40 / 100 / 6) | 40 / 104 / 6 | — | 41 / 103 / 8 | 38 / 99 / 7 |
| frenate perse rispetto all'in uso | 3 | — | 3 (173452 01:23.4, 01:55.9, 05:01.7) | 4 (le stesse 3 + 155957 09:55.1) |
| frenate nuove | 3 | — | 4 (171330 09:20.6, 151327 05:29.3, 08:35.0, 155957 26:34.4) | 2 (114254 04:24.3 "animale" falso, 171330 09:20.6) |
Lettura onesta (rumore fra riallenamenti ~ +-0,01):
- ROBUSTO, oltre il rumore in tutti e due i semi: persona (+0,017/+0,028), veicolo (+0,018/+0,020), persona del test vero di sera
  (+0,045), bordi (+0,025), pericolo nel corridoio (+0,03/+0,05).
- NON robusto: media (+0,023 / +0,010: il seme 1 e' al bordo del rumore), linea di stop (+0,072 / -0,007), falsi allarmi nel
  corridoio (0,175 / 0,154: lo 0,107 di s3 veniva dalla fuga di dati, cioe' dai fotogrammi dei giri di prova).
- Rigioco: non migliora. Le 3 frenate di 173452 (che l'in uso prendeva per il motivo sbagliato) restano perse in tutti e due i semi;
  il seme 1 ne perde una quarta (155957 09:55.1); emergenze 6 -> 8 / 7. Le nuove cambiano da seme a seme.
In parole semplici: imparare dai fotogrammi del maestro fa vedere un po' meglio persone e veicoli, sempre; ma il resto del
guadagno di ieri sera era in parte la fuga di dati, e nel rigioco la guida non migliora (stesse frenate perse, qualche emergenza in
piu'). Verdetto: NON passa per la v1.2 di domani. Riga 6 di V1_2_CANDIDATI -> IN PROVA. La v1.2 di domani ha la visione c1 (con
nhwc_rs da accendere solo dopo banco_pi sul Pi). La vista migliore arriva dopo: piu' fotogrammi del maestro (i giri 02/12 da TeraBox,
i logger) e la rete piccola.

## 10/12 notte — P20. TeraBox 02/12 + visione fusa A2 (con il suo controllo)
Pacco asmile-001_20261202_p00 (3 359 301 571 byte) completo dopo una ripresa (7 pezzi falliti per timeout di TeraBox, ripresi);
`gzip -t` OK. Lo sha256 del pacco NON coincide con quello del manifest, ma ho controllato file per file: i 36 file estratti dei giri
113802, 115849, 144304, 154213 hanno tutti lo sha256 del manifest -> contenuto identico. Video messi in asmile-001/ (senza
sovrascrivere niente), archivio tenuto, niente cancellato su TeraBox. Disco: 18 GB liberi.
Coppie (`coppie_pseudo.py`, per orario di scatto, ritaglio ritrovato sull'hr): 144304 1 149/1 149 e 154213 41/41 (scarto 0,15);
113802 e 115849 NO (scarto 6,9-8,7: il ritaglio del dataset non si ritrova con la calib di oggi, da guardare) -> 1 198 coppie.
A2 (`fusa_A2.py`): c1 INTERA + disparita' della stereo di bordo congelata (conv che parte da zero: all'inizio identica a c1, 0,0
di differenza), 4 000 passi su 1 198 coppie con le etichette di M3 + kd da c1. CONTROLLO: stessa ricetta con la disparita' a zero.
Test vero (215 fotogrammi con la coppia, etichette SAM 3 corrette), IoU per macro:
| | c1 | A2 (con distanza) | controllo (senza distanza) |
|---|---|---|---|
| media 12 macro | 0,370 | 0,376 | 0,373 |
| persona | 0,476 | 0,566 | 0,550 |
| veicolo | 0,741 | 0,803 | 0,804 |
| linea di stop | 0,380 | 0,401 | 0,388 |
| bici | 0,044 | 0,179 | 0,179 |
| strisce / linee / vetro / marciapiede | 0,153 / 0,540 / 0,369 / 0,142 | 0,060 / 0,487 / 0,287 / 0,104 | 0,062 / 0,486 / 0,280 / 0,103 |
In parole semplici: dare alla segmentazione anche la distanza aggiunge quasi niente (media +0,003, persona +0,016 con UN seme, dentro
il rumore); quello che sale (persone, veicoli, bici) sale uguale anche SENZA distanza: e' l'effetto delle etichette del maestro,
come in P19. Scendono strisce, linee e vetro. Verdetto: A2 SCARTATA (la distanza non migliora la segmentazione in modo misurabile;
ms quasi uguali ma nessun guadagno). La visione fusa si chiude qui per ora (A1: persona peggio; A2: niente in piu').

## 10/12 mattina — P21. Trasferimento VERO dal maestro M3 allo studente (Daniele: "riporta tutto al maestro, tieni i ms del Pi")
Punto fermo: M3 (fisso 0,539 contro 0,462 di c1; test vero persona 0,79 contro 0,59; linea di stop 0,50 contro 0,40). s3/s3b
(c1 rifinita sulle etichette DURE di M3, 3 687 fotogrammi) ha portato solo persona e veicolo. Ora:
- STESSA RETE di Asmile in uso (ddrnet23slim r4 512x288, da c1), export esporta.py int8 + coda nhwc_rs: stesso grafo, stessi ms.
- PIU' FOTOGRAMMI del maestro (`estrai_fotogrammi.py`): per ogni fotogramma del dataset di una sessione ammessa, quelli a 1/3 e
  2/3 dell'intervallo (stesso ritaglio del manifest). AUTOVERIFICA della calib (rifaccio 3 fotogrammi gia' nel dataset con ogni
  calib candidata): 25/11 e 113802/115849 = calib_asmile-001.CANDIDATO_v2_B30 (diff 0,16-0,55 su 255), 144304/154213 =
  calib_asmile-001.json (0,33-0,40), logger02 = CANDIDATO_v8 (0,15-0,59). Spiega perche' in P20 113802/115849 "non si
  ritrovavano": il dataset li aveva fatti con B30, non con la calib di oggi. 145249 (01/12, sensori persi, niente manifest): non
  usato in questo giro.
- ETICHETTE MORBIDE di M3 (`morbide_maestro.py`): 4 classi piu' probabili + logit fp16 a 256x144 su TUTTI i fotogrammi di
  allenamento (5 012 train con SAM 3, 3 687 extra di M3, ~12 000 nuovi). Studente (`studente_morbido.py`, copia di bordi_train):
  ricetta f1 di s3 (SAM 3 + loss a 1152 + C1_SOVRA + pesi di c1) + KL(M3_T || studente_T)*T^2 su tutti i pixel validi
  (T = 2, peso 1), al posto della kd da c1; etichette dure di M3 sui fotogrammi senza SAM 3 come s3. Correzioni di Daniele
  (extra0812) NON usate: hanno fotogrammi di 165941/171444 (giri del rigioco).
- FUGA DI DATI (`fuga.py`, bloccante dentro lo studente): per nome (le 7 ore del rigioco anche con suffissi, prova/val/escluse,
  test vero) e per indice (nessun fotogramma a meno di 30 = 2 s da un fotogramma del test fisso/vero). Provato che funziona:
  su extra0812 si ferma ("165941, 171444"); su train + extra M3: PULITO, 8 699 fotogrammi, 63 sessioni.
CANCELLO SCRITTO PRIMA (contro c1, due semi, rumore +-0,01):
  1) test fisso: media 12 macro, persona, linea di stop: guadagno > +0,01 in TUTTI e due i semi;
  2) test vero: media e persona > +0,01 in tutti e due i semi (linea di stop del vero solo riportata: 1 linea, troppo poca);
  3) falsi allarmi nel corridoio non peggio di c1 (<= 0,181) in tutti e due i semi;
  4) test A (persona/bici 12-16 m) e test B (fari non persona): si';
  5) int8 finale: il guadagno di 1) resta (cancello rifatto sull'int8 nhwc_rs, non solo sul fp32);
  6) rigioco 7 giri con le regole di oggi: prese >= 40, emergenze <= 6, frenate perse solo se c1 le prendeva per motivo
     sbagliato (elencate una per una);
  7) ms: stesso grafo/operatori di c1 nhwc_rs (controllo dei nodi ONNX); sul Pi NON VERIFICATO finche' banco_pi.sh non gira.
Se passa: riga di V1_2_CANDIDATI come candidato v1.2.1 (dopo la prima strada della v1.2 di oggi, che resta c1 nhwc_rs).
Aggiunte del 10/12 06:15 (dal capo, prima di allenare):
- TIENI IL BUONO (Daniele): il seme S parte da s3b_sS (non da c1). Se un pezzo migliora in modo robusto e la sicurezza non peggiora
  (prese >= 40, emergenze <= 6, nessuna frenata vera persa senza motivo, stessi ms) il modello e' TENUTO come candidato v1.2.1 anche
  se media o linea di stop non salgono in tutti e due i semi; si sceglie il seme migliore sul rigioco.
- casi di Daniele 101 e 105 (171330, giro del rigioco: solo prova) in `test_casi_daniele.py`:
  C (101, 07:57.9, stop a terra con scritta): pixel 'linea di stop' e prima L1 rispetto alla frenata di Daniele (prima = meglio);
  D (105, 07:21.4, notte, riflessi presi per strisce): pixel 'strisce' medi e decisioni X1 in 4 s (meno = meglio, mai peggio di c1).
  Base gia' misurata: c1 linea max 1 516 px, L1 1,5 s DOPO Daniele (a 5,5 m), strisce 293 px, X1 8 volte;
  s3b0 4 553 px, L1 1,7 s dopo, strisce 33, X1 0; s3b1 3 980 px, nessuna L1, strisce 6, X1 0.
Aggiunte del 10/12 07:25 (Daniele di nuovo: «deve riconoscere gli stop a terra» = REQUISITO DURO della v1.2.1):
- train: `--peso-stop 20` (peso in piu' ai fotogrammi con >= 50 px di linea di stop, SAM 3 o M3). Sono POCHI: 141 su 5 012 del
  train SAM 3 (7 sessioni, 92 da 090751), 50 su 3 687 extra M3, ~120 sui ~15 000 nuovi (02/12 soprattutto 144304): ~310 su 23 700
  (1,3%). Quota campionata scritta nel log dell'allenamento. Scritta STOP a terra: nessuna classe propria (sta in 'linea di stop'
  quando SAM 3/M3 la includono).
- misura dedicata (`stop_eventi.py`, solo visione, giri del rigioco mai allenati): per ogni frenata 'stop' di Daniele (21 eventi),
  linea vista >= 300 px con distanza stereo <= 10 m nella finestra 8 s prima -> richiamo; eventi con linea = unione delle varianti +
  i 2 certi (101 171330 07:57.9; 165941 01:15.6). Base: c1 4/7, s3b0 6/7, s3b1 6/7 (165941 01:15.6 nessuno la vede).
  Il caso 173452 01:23.4 (104) e' 'persona_bici' nel registro, non 'stop': si guarda nel test A.
- regola di bordo L1 ESISTE e usa la classe 'linea di stop' (regole_asmile.py: linea_stop_terra, trasversale, nel corridoio, <= 15 m,
  3 su 5 fotogrammi); regole invariate da d000b1b6 (git diff vuoto). A 101 con c1 L1 scatta 1,5 s DOPO Daniele (a 5,5 m).
- CANCELLO stop (duro): IoU linea di stop fisso e vero non peggio di c1 (meglio > +0,01 in almeno un seme scelto); richiamo stop
  entro 10 m >= 6/7 (come s3b) e mai sotto c1; 101 vista; logger02 09/12 (officina): controllato, NESSUN fotogramma nel train.

## 10/12 mattina — P21 RISULTATI. s4m (KD morbida da M3, 23 691 fotogrammi, stop x60, da s3b): VEDE MEGLIO, GUIDA PEGGIO -> NON passa
Dati: 23 691 fotogrammi (5 012 SAM 3 + 3 687 extra M3 + 14 992 nuovi a 1/3-2/3 fra quelli del dataset), etichette morbide M3 su
tutti (73 KB l'uno, 23 min + 69 min MPS), fuga PULITA per nome e per indice (logger02 09/12 officina: nessun fotogramma). 16 000
passi, 55 min a seme. Seme 1 fatto prima del messaggio di Daniele "niente secondo seme": riportato, non e' il candidato.
| | c1 in uso | s4m_s0 | s4m_s1 |
|---|---|---|---|
| test fisso media / persona / linea di stop (fp32, confronta.py) | 0,468 / 0,247 / 0,316 | 0,493 / 0,300 / **0,406** | 0,483 / 0,311 / 0,296 |
| test fisso int8 nhwc_rs (etichette allineate): media / persona / stop | 0,461 / 0,198 / 0,433 | 0,483 / 0,272 / **0,529** | 0,459 / 0,276 / 0,214 |
| test vero int8: media / persona / stop | 0,374 / 0,586 / 0,211 | 0,395 / 0,590 / 0,200 | 0,401 / 0,592 / 0,205 |
| test vero persona giorno / sera (fp32) | 0,672 / 0,509 | 0,727 / 0,556 | 0,715 / 0,557 |
| veicolo / bici (fisso) | 0,880 / 0,567 | 0,913 / 0,693 | 0,914 / 0,651 |
| **strisce** fisso / vero int8 | 0,083 / 0,170 | **0,013 / 0,104** | 0,014 / 0,102 |
| marciapiede (fisso) | 0,438 | 0,406 | 0,412 |
| falsi allarmi corridoio / richiamo pericolo | 0,181 / 0,713 | 0,137 / **0,667** | 0,084 / 0,685 |
| cancello confronta.py | — | PEGGIO (marciapiede, pericolo) | MEGLIO |
| stop per evento (entro 10 m, 8 con linea) | 4/8 | 6/8 | 7/8 |
| caso 101 (171330 07:57.9): linea vista / L1 | 0,1 s prima / L1 1,5 s DOPO | 0,7 s prima / L1 1,5 s dopo | 0,7 s prima / 1,5 s dopo |
| caso 105 (notte, riflessi): strisce px / X1 | 293 / 7 | **14 / 0** | 183 / 1 |
| test A / B | si' / si' | si' / si' | si' / si' |
| rigioco 7 giri (vecchio metro 74): prese / in piu' / emergenze | 39 / 101 / 6 | 36 / 107 / 8 | 36 / 103 / 8 |
| rigioco metro nuovo (riconta_serie, 5 giri, 58 frenate) | 31 / 77 / 6 | **28 / 84 / 7** | 28 / 81 / 7 |
| grafo ONNX int8 nhwc_rs | — | STESSO (559 nodi, stessi operatori e pesi) | STESSO |
| accordo int8/fp32 | 0,939 | 0,967 | 0,969 |
Frenate perse da s4m_s0 rispetto a c1 (vecchio metro): 171330 09:36.5 (Daniele 'stop', c1 la prendeva con O1 "veicolo 8,1 m al
centro": DA GUARDARE), 173452 01:55.9 e 05:01.7 (c1 per motivo sbagliato, P17). Emergenze nuove: 114254 3339,1 "muri 2,3 m" e
165941 7798,5 "muri 3,8 m" (guardato il fotogramma: e' un muretto lungo e scuro a sinistra; c1 lo chiamava 'camion', s4m 'muri' =
giusto, ma la regola dei muri ne fa un'emergenza).
In parole semplici: imparando dalle probabilita' del maestro lo studente vede meglio persone, veicoli, bici, la linea di stop sul test
fisso e non scambia piu' i riflessi notturni per strisce; ma "spegne" le strisce vere (0,08 -> 0,01) e un po' il marciapiede, e
nel rigioco frena per 3 frenate vere in meno (28 contro 31) con 1 emergenza in piu'. Sulla linea di stop dei giri del rigioco la
vede in piu' eventi (6/8 contro 4/8) ma la regola L1 scatta come prima (a 101 sempre 1,5 s dopo Daniele): la visione da sola non
basta, serve anche la regola (da segnalare al capo). Verdetto: s4m NON passa (cancello: prese >= 31 ed emergenze <= 6 non
rispettati, strisce crollate). TENUTO come base (vede meglio gli stop), NON come candidato.
Correzione in corso (`s4n.sh`): da s4m_s0, 6 000 passi, KD del maestro solo dove M3 e SAM 3 concordano sui fotogrammi SAM 3
(--kd-accordo: le strisce e il marciapiede di SAM 3 non vengono piu' cancellati dalla convenzione del maestro), un seme, poi
export + rigioco + casi. Esito in ~/.asmile_seg_models/pi/bordo_snello/maestro/s4n.txt.

## Fonti primarie lette (09/12)
KD per segmentazione: SKD 1903.04197; CWD 2011.13256; DIST 2205.10536 (Apache-2.0); CIRKD 2204.06986; Af-DCD 2312.04168
(Apache-2.0); BPKD 2306.08075 (BSD-2 solo accademico: si reimplementa l'idea); logit standardization 2403.01427; Ali/Brox 2026
2604.25530 (KD semplice + lungo batte le varianti). Da modelli grandi: Depth Anything V2 2406.09414; Naive-Student 2005.10266;
NAVER task-specific KD 2402.11305; B2D/ATGC 2509.00509 (maestro a sole maschere); AM-RADIO 2312.06709 (C-RADIO commerciale ok).
Bordi: STDC 2104.13188 (MIT), PIDNet 2206.02066 (MIT), label relaxation 1812.01593, PointRend 1912.08193, DySample 2308.15085.
Reti: SCTNet 2312.17071 (MIT), RDRNet 2406.12496, PP-LiteSeg 2204.02681 (Apache), PP-MobileSeg 2304.05152, SeaFormer
2301.13156 (nessuna licenza), TopFormer (Apache), EfficientViT-Seg (Apache, non più mantenuto), SegFormer (NVIDIA non commerciale).
Runtime Pi: ORT quantizzazione (QDQ S8S8 default, nessun problema di saturazione U8S8 su ARM), ORT XNNPACK EP (prebuilt solo
Android/iOS; wheel aarch64 1.32 senza simboli xnn_*), int8 su Pi 5 (zenn.dev/ux_xu/articles/ort-int8-ptq-cnn; arXiv 2609.16085),
ncnn su Pi 5 (openbenchmarking 2404281-NE-TESTNCNNC38).

## Script pronti
- `banco_pi.sh` / `banco_pi.py` — ms sul Pi in sola lettura (vedi PIANO).
- `allena_snella.py` — studente snello con bordi_train.py (punto di partenza ImageNet come --da); si rifiuta se il Mac è occupato.
- `attendi_e_allena.sh` — attende in background il Mac libero (2 controlli di fila a 60 s) e poi allena + misura + cancello.
- `chirurgia_uscita.py`, `misura_code.py`, `rigioco_code.sh`, `conta_rigioco.py`, `test_persona_strisce.py` (casi A strisce, B fari)
  — varianti di coda, misure, rigioco, conteggio ufficiale, test.
- `fusa_ms.py` — ms della visione fusa contro le due reti separate.
- `coppie_fusa.py`, `coppie_test_vero.py`, `fusa_A.py` — coppie stereo dai grezzi (solo nella mia cartella), fase A della fusa.
- `maestro_grande.py` — maestro DINOv2 ViT-B congelato + testa, prova contro c1 su test fisso e vero (--sovra: classi rare).
- `etichette_allineate.py` — etichette SAM 3 1152 allineate alle correzioni di Daniele; `rigioca_maestro.py` — maestro nel rigioco.
- `etichetta_maestro.py`, `studente_da_maestro.sh`, `verifica_studente.sh` — il maestro etichetta; c1 rifinita; export+rigioco.
- `coppie_pseudo.py`, `fusa_A2.py` — coppie dei giri 02/12 e prova A2 della visione fusa (col controllo senza distanza).

## 14/12 — P22. Stop mirato sul giro comandato 11/12 (Daniele: «riallenare la segmentazione solo per questi stop mancati»)
506 fotogrammi in 7 tratti (uno per avvicinamento), etichette SAM 3 sul ritaglio + correzioni a mano (zone zebrate prese per
stop in C/D; scritta STOP presa per freccia/segnaletica in E/F/G, anche 14:48:28; linee consumate rimesse). Copie da s4m_s0, 2 000
passi, stessa ricetta s4m + fotogrammi del giro a quota fissa; split per tratto in due pieghe. STESSO GRAFO (ms Mac 22,31 vs 22,33).
| | in uso | sm0 controllo | sm1 q0,15 | sm2 q0,05 | sm3 q0,05 ps0 | sm4 q0,05 ps0 senza consumate |
|---|---|---|---|---|---|---|
| stop veri presi sul giro FUORI allenamento (10) | 3 | — | 6 | — | — | (non misurato fuori) |
| fisso int8 linea di stop IoU / falsi px | 0,376 / 9 458 | 0,341 / 7 908 | 0,211 / 44 157 | 0,282 / 29 469 | 0,288 / 28 752 | 0,346 / 19 334 |
| fisso fp32 linea di stop / media 12 | 0,406 / 0,493 | | 0,200 / 0,470 | | | 0,350 / 0,488 |
Verdetto: NON candidata (linea di stop del fisso peggiora sempre). Vede più stop del giro (3 -> 6 su 10 fuori allenamento) ma impara
"vernice bianca = stop" (cordoli, tombini, frecce). 14:44:58 non è uno stop (zona zebrata). Prossimo: correggere le regole di
pittura del maestro (scritta STOP, zebrature) e rietichettare tutto, con negativi. Rapporto: `stop_mirato_20261214.md`.

## 15/12 campo visivo 180-210°: carico sul Pi (agents/ricerche/campo_visivo/carico_pi.md)
- Mac 1 thread, rapporto Pi/Mac seg 4,25 (stesso giro): ddrnet23slim_r4 int8 512x288 1,00 / 384x224 0,59 / 320x200 0,43 /
  256x160 0,34 / 1024x288 1,96 / 1536x288 2,87. Batch 2 int8 QDQ PEGGIO della serie (3,7x a 512, 3,0x a 256): mai batch.
- MJPEG 640x400 grigio 0,17 ms Mac, 1280x800 0,57; remap 640x400 0,48; panorama 3 camere 0,59; movimento 320x200 0,22; MOG2 1,06.
- Esito: obiettivi larghi = -3x pixel e -3x precisione depth (no); panorama a risoluzione piena +90..+175 ms (no); laterali USB
  mono con solo movimento ~2-4% di un core (si', per tenere d'occhio); seg ai lati solo con Hailo-8L, che libera il core 1
  (depth 3 thread misurata 53,7 vs 69,3). Depth su Hailo no: 7 GridSample. Pi spento: PCIe NON VERIFICATO.

## 15/12 — P23. Distanza stereo veloce per la v1.2.7 (D023: «limare i tempi da visione ad azionamento»)
Stessa rete fine4_v3d e stessi pesi, ri-esportata con le correlazioni come MatMul (1/8: MatMul+Gather; ritocco 1/4: 8 prodotti da
MatMul + interpolazione lineare al posto di 7 GridSample) + onnxruntime senza ConvAddActivationFusion (Conv con somma residua NHWC
4-6x piu' lenti). Mac 2 thread 8,01 -> 4,27 ms (1 thread 12,38 -> 5,62); ingresso 0,4 ms (niente da prendere). Uscite: 6,5e-4 px max.
Rigioco Asmile vero (--replay --comanda, albero CONGELATO: gli altri agenti cambiavano le regole durante le prime corse) 07/12 171444
+ 165941: 5 656 decisioni, 0 decisioni v1.2 diverse, 0 richieste al limiter diverse, celle <15 m max 1,5e-5 relativo; 3 oggetti di lato
del vecchio avoid a 1-2 cm. Esame del metro 1,665% = 1,665% (0,00 mm). Scartate: batch 2 camere (9,5 ms), Gather al posto di MatMul.
Stima Pi in strada depth 104 -> ~52-56 ms p50. NON misurato sul Pi (spento): banco pronto prove/distanza_veloce/prova_pi_distanza.sh.
Rapporto: training/virtuale/v1_2_7_distanza_veloce.md.


## 17/12 — Asmile sulla Arduino UNO Q 4 GB (solo stima, nessun A53 raggiungibile)
Ancora: benchmark ncnn pubblico misurato sulla UNO Q vera e sul Pi 5 (33 reti): UNO Q piu' lenta fp32 1t 7,5x (4,7-9,8), int8 1t 6,3x
(4,4-8,7; sul Pi ncnn non usa SDOT, per ORT int8 uso 7x, 5,5-10). Sui ms MISURATI del Pi: seg p50 ~990 / p99 ~1 350 ms (Pi 195/266),
distanza ~560 / ~890 (Pi 80/126), regole Python ~235 / ~625 (Pi 47/125); fotogramma->decisione ~850 / ~1 600 ms (Pi 182/291);
1,2 decisioni/s (Pi 4,3); CPU richiesta ~6 core A53 su 4. Modello diverso (distanza 256x144 int8 + seg su GPU Adreno + micro + regole
in C): p50 ~170-200, p99 ~250-300 e Asmile vede peggio (errore distanza x2). Verdetto: no, resta il Pi 5. Misura vera: banco_catena.py
sulla UNO Q quando c'e'. Rapporto: agents/ricerche/uno_q/calcolo_uno_q_20261217.md.

## 17/12 — Carico previsto per l'Asmile delle 15.000 (Fonderia; rapporto fuori da git in fonderia/hw15k_20261217/01_carico_previsto.md)
- CALCOLATO dai grafi ONNX (shape inference, picco dei tensori vivi): seg corpo ~2,4 M elementi di picco, la coda (61 logit a 512x288)
  9,0 M = 30% del traffico e quasi tutto il picco -> sull'NPU argmax a 1/4. Distanza: picco ~1,9 M (correlazione 72x128x128).
- Previsione: min (reti di oggi a 15 fps) ~50 G MAC/s, picco 66 in <=50 ms; cons (seg 640x360 p40 6,5 + teste 1,0 + distanza 3,0 + fisheye
  2x256x160 a 10 Hz) ~170 G MAC/s, picco ~240. Requisiti: NPU >=70 / >=250-500 G MAC/s effettivi sulle nostre reti (~1-2 / >=6 TOPS
  nominali), 4 core A76-classe + MCU tempo reale, 2 / 4 GB, banda di picco >=8,5 / >=12,8 GB/s, 3 CSI-2 2 lane con FSIN, encoder
  H.264 >= 46 Mpixel/s. STM32N6 (DS14791 Rev 11: 288 MAC/ciclo a 1 GHz, 4,2 MB SRAM, 1 CSI-2 2 lane, H.264 1080p15): al massimo il
  min, da misurare; no per il cons. NON misurato su nessun NPU: prossimo passo ST Edge AI Developer Cloud + compilazione Hailo.

## 19/12 sera — notte v1.2.11 (punti 5 e 16): misura PRIMA di allenare (notte_stop.py)
Seg in uso s4m_s0 sull'ingresso di bordo, 3,75 Hz: prima vista STOP notte 148,5 s (14,0 m piano) e 305,1 s (12,6 m piano, ~15 m alla linea),
giorno 13-15 m piano. Prima azione L1 sempre a decel 0,68-0,77 (5,6 m a 2,4 m/s): il ritardo e' la soglia della regola, non la visione.
Furgone 133-138 s 'auto' in ogni fotogramma; cordolo 289-296 s visto a 3-10 m. NESSUNA copia allenata (guadagno nullo, rischio falsi del 14/12).
Esito: ~/asmile_sicurezza_privata/albero_v1_2_11_modifiche/notte/ESITO.md; numeri training/virtuale/prove_v1_2_11/notte/esame_in_uso.json.

## 21/12 — testa cordoli D056 (training/segmentation/testa_cordoli/)
Set: 5 843 fotogrammi #001 (17 sessioni), 3 086 con cordolo confermato dal gradino stereo (6-40 cm, pezzi >= 1 m). Fuori = 16/12 17:00 + 19/12 notte; banco = parchetto 21/12 430-660 s.
- testa 1x1 (ricetta stop): NON va (fuori IoU max 0,27 contro 0,40 in uso). Scartata.
- conv con contesto, etichetta ridotta a 1/4: p massima 0,53, peggio dell'in uso. Scartata.
- conv + perdita sul 288x512, 2 200 fotogrammi: p>0,5 pezzi fuori 0,27, fantasmi 11 (troppo prudente).
- conv + perdita piena, 3 565 fotogrammi, p>0,6: pezzi fuori 0,31->0,37, parco 0,49->0,50; fantasmi 31->26, 34->29; IoU 0,40->0,39, 0,49->0,45. IN PROVA (un seme).
- in uso OPPURE testa: piu' pezzi ma fantasmi 31->52. Scartata.
- ms Mac 1 thread: 22,76/23,39 -> 23,67/24,49 (p50/p99).
Lezione: per una linea sottile serve contesto (3x3) e perdita a piena risoluzione; le coppie stereo vanno abbinate coi pts (12 fotogrammi persi a k=6287 il 21/12).

## 21/12 sera — testa cordoli, 2o giro (fascia intera, controllo separato)
Set 9 740 fotogrammi (+ giro 10:03 a 2 Hz, + giro 11:34), 5 028 con cordolo; etichetta = maestro E stereo (fascia intera). Soglia sul controllo 16/12 10:29 + 14/12 18:13.
- in uso: parchetto pezzi 0,50 inventati 15 IoU maestro 0,54; fuori 0,30 / 29.
- v2 0,6: 0,57 / 21 / 0,50; fuori 0,37 / 36. v3L s0: 0,53 / 16 / 0,48; 0,37 / 36. v3L s1: 0,55 / 19 / 0,51; 0,39 / 40. NESSUNA passa.
- TETTO (allenata sul parchetto stesso): IoU maestro 0,60 (v2 e v3L), maestro 0,89: le feature congelate non bastano; il ramo immagine a 1/2 non sposta il tetto.
- v3 con ReLU moriva (p max 0,498): LeakyReLU.
- ms Mac 1 thread: in uso 22,46/23,01, +v2 23,47/23,90, +v3 24,50/24,99.
Prossimo passo che vale: studente intero riallenato sulla fascia (classe 46 = maestro E stereo) + KD sulle altre classi, poi cancello completo.

## 21/12 notte — RETE INTERA (ricetta s4m dai pesi in uso + set nuovo a quota 0,35, 8 000 passi, 2 semi): NON candidata
Prima notte fermata da FUGA DI DATI (4 giri del rigioco nel set): tolti, controllo prima di allenare, notte.sh non dice piu' FINITO se fallisce.
Parchetto: mIoU macro 0,332 -> 0,342/0,346; cordolo IoU maestro 0,54 -> 0,56/0,56 (serviva 0,75); ostacoli inventati 35 -> 57/52; persona 0,66 -> 0,60/0,61.
16/12 e 19/12: mIoU uguale entro il rumore; cordolo 16/12 0,30 -> 0,27 (peggio oltre il rumore). Stop: giro 2 -> 1/3; ms uguali.
Lettura: 35% di campioni nuovi contro 24 000 fotogrammi con la vecchia convenzione + KD M3: il cordolo quasi non si muove, gli oggetti peggiorano.

## 22/12 notte — ri21b, P0, P1, P2: tutte NON candidate (cordolo parchetto 0,47-0,56 contro >= 0,75)
ri21b (quota 0,65 + KD in uso fuori fascia): persone protette, cordolo fermo. P0 geometria sola 0,005, fusa 0,185 (metro solo maestro). P1 (sblocco layer5/spp/teste, lr 1e-4, POD, STDC) 0,52; P2 (RCIL ri-fuse, differenza 4,8e-6, accordo int8 0,969, ms uguali) 0,51. Lettura: a ms invariati la fascia sottile/lontana non si sposta; restano P3 (+16% ms) o etichette oltre 8 m.

## 22/12 mattina — Fonderia, passi 1 e 2 del piano aiengineer (solo misure, nessun allenamento)
Rapporto: `training/segmentation/visione_passi12_20261222/RAPPORTO.md`.
- 1a etichetta cordolo: stereo di bordo 72x128 contro FoundationStereo a 0,833 della piena risoluzione (117 fotogrammi d'esame), IoU 0,71 (parchetto 0,79, 16/12 0,43, 19/12 0,67) < 0,80, quindi "0,75 irraggiungibile per definizione". Fascia spostata di 2 px: 0,79. SGBM a piena risoluzione scartata: copre solo il 6-50% della strada OV9281.
- 1b metro nuovo (celle 0,5 m fra 1,5 e 6 m, recall per tratto, 59 tratti): nessuna rete della notte arriva a +0,10. ri21b s1, P1 e P2 sono peggiori oltre il rumore (−0,03). L'errore mediano (1-3 cm) non distingue le reti. L'etichetta favorisce in uso (candidati dalla sua classe): senza, la recall di in uso è 0,18 (fuori dal parchetto 0,12).
- 2 SAM 3 ridotto 512x288 contro pieno: linee di stop oltre 8 m perse 3,9% (come il maestro, imgsz 644) e 4,9% (1008); semafori 2,8-5,3%. Sotto il 30%: P3 non si propone. Il maestro gira SAM 3 a 644, non a piena risoluzione; a 1008 prende meno linee (122 contro 129).
- Non so chiariti: segmentazione sul Pi p50 186 / p99 264 ms (registri 19-21/12, 10 882 campioni, thread a parte); 11/12 fuori per tratto, non per giro; 0,314 → 0,332 = la classe "linea di stop" uscita dalla media dopo il set rifatto (stesso modello).

## 22/12 mattina — D071 fronte STOP: Fase 0 (giudice) e Fase 1.3 (filtro senza rete)
Codice: `training/segmentation/piano_visione_20261222/{giudica_d071.py (giudica_stop), misura_stop.py, filtro_stop.py, test_giudica_stop.py}`.
Locale: `~/.asmile_seg_models/pi/bordo_snello/d071_stop/valuta.json` (tabella intera, 58 combinazioni).
| proposta | banco 11/12 (10) | zebratura | falsi fisso (658) | falsi giorni tenuti fuori (505) | eventi tenuti fuori (13) |
|---|---|---|---|---|---|
| Asmile in uso | 2 | no | 3 | 27 | 7 |
| testa per giro 0,90 | 3 | SI | 8 | 228 | 10 |
| testa per giro 0,99 | 3 | no | 3 | 50 | 8 |
| testa per giro 0,995 | 2 | no | 3 | 38 | 6 |
| filtro mappa 0,99/0,80 + persistenza | 4 | SI | 3 | 138 | 11 |
| persistenza sola 0,99 | 2 | no | 3 | 47 | 7 |
- Il 6/10 della notte era per tratto: per giro la testa prende 3/10. Il limite non e' la soglia.
- Mappa: inutile su questo banco (stop OSM lontani, incroci ovunque). Persistenza: toglie poco (i falsi durano piu' di 2 fotogrammi).
- Pettine (strisce pedonali) sull'immagine 512x288: v1 righe (37/181 veri tolti), v2 barre piene (3/181 veri ma 0/12 pedonali), v3 barre
  parallele (97/178 positivi tolti contro 111/335 negativi). Vista dall'alto del maestro per fotogramma: 8/179 veri contro 4/56 falsi.
  Nessuna separa: scartato. Le strisce si riconoscono col TEMPO (evento), non da un fotogramma.
- Vale la pena: misura per giro, soglia scelta fuori dal banco. Non vale: filtro mappa con questa mappa; pettine per fotogramma.

## 22/12 — D071 fronte STOP: Fase 1.2 (giri nuovi) e 2.2 (testa riallenata) — NON passa
- 1.2: 13 giri #001 col maestro §7; 15 positivi automatici guardati a occhio: 7 veri, 4 falsi, 2 dubbi, 2 doppioni (cartella
  2e060235 = stesso avvio del 19/12 14:46). Precisione del maestro automatico sui giri nuovi ~54%: la verifica a occhio serve.
- 2.2 (testa 1x1, per giro, soglia su 5 giorni tenuti fuori): banco 3/10 a ogni soglia; giorni fuori: falsi 54-291 contro 41 di in uso.
  Piu' dati (26 -> 33 eventi) non spostano il banco: il limite resta la testa 1x1 su feature congelate (gia' detto il 14/12 e il 21/12).
- 3 A (testa col contesto 3x3, x1,037/x1,038 ms Mac): banco 3/10 alla soglia scelta fuori (4/10 solo prendendo la zebratura),
  falsi giorni fuori 37 contro 41 di in uso ma eventi 11/20 contro 13/20. NON passa. Il contesto toglie falsi, non porta stop.
- Vale la pena: misurare per giro; scegliere la soglia fuori dal banco; guardare a occhio ogni positivo del maestro (46% falsi).
  Non vale: altre teste su rete congelata (1x1 o 3x3), filtro mappa con OSM (stop veri non mappati), pettine per fotogramma.

## 22/12 — D071 fronte CORDOLO: Fase 0 giudice, Fase 1.1 etichette con la stereo fine (asmile-bordo-snello)
Codice: `training/segmentation/piano_visione_20261222/{giudica_d071.py (giudica_cordolo), metro_d071.py, test_giudica_cordolo.py,
etichetta_d071.py, accordo_736.py, prova_muri.py, prepara_d071.py, studente_d071.py, catena_d071.sh}`.
| prova | numeri | esito |
|---|---|---|
| giudice K0-K5 su Asmile in uso contro se' stesso (rif 72x128, 535 fotogrammi) | 94 tratti, diff recall +0,000, ms x1,00 | NON passa (K1): giudice ok |
| FS 576x960 come passo 1a | 30 GB di impronta con l'arena -> pressione 2 dopo 2 fotogrammi (Fusion aperto) | fermata da me |
| FS 320x736 sulla striscia bassa | 6,3 GB, 12 s/fot; IoU etichetta con la 960: 0,83 (criterio 0,85) | scartata |
| FS 576x960 ad arena spenta | 13,9 GB, 27 s/fot (~40 s con la decodifica) | usata |
| filtro_muri v1 (muro entro 0,4 m in pianta) | toglie anche un cordolo vero (02/12 14:43 t165) | scartato |
| filtro_muri v2 (parete subito sopra il pezzo) | 7 casi a occhio: 0 cordoli veri tolti; 21/12 10:03: 23 fotogrammi, 13 543 -> 4 146 px, tutti basi di muri/ringhiere | tenuto |
| etichette di allenamento, 12 giri, 520 fot. | 7 giri scartati a occhio; 5 tenuti: 164 fot. con cordolo (124 oltre 8 m) | cancello 300 NON raggiunto |
| esame: controllo a occhio dei gruppi | 16/12 17:00 5/5 sbagliati, 19/12 5/8, 16/12 10:29 4/4; parchetto: video spariti | nessun esame valido |
Lezione: la ricetta geometrica (gradino 6-40 cm) anche con la stereo fine regge solo su strade aperte di giorno; nei vicoli e di sera
la base dei muri, i paracarri e le canalette sembrano gradini. Il cordolo nei vicoli non si insegna con questa etichetta.

## 23/12 — Rete x processore (Fonderia, fonderia/messa_a_terra_20261223/rete_processore/STUDIO.md)
- Prova 0 (Mac CPU, 0 €): correlazione 1/8 della distanza (MatMul+Gather+GatherElements+ReduceL2) riscritta con soli
  Conv/Mul/Sqrt/Max/Div/Concat: uguale 3,0e-7; A+M1_conv+B in una rete NPU (0,585 G MAC) + T su CPU: disparita' uguale alla
  rete di bordo intera 4,4e-5 px (5 coppie sintetiche). Su CPU M1_conv e' piu' lenta (1,66 contro 0,18 ms): serve solo per le NPU.
- Zoo: DDRNet-23-slim e' nello zoo Hailo (8L 24,2 fps a 1024x2048, int8 -0,4 mIoU); StereoNet solo Hailo-8, 10,8 fps, EPE int8 +25%;
  CREStereo 144-810 ms su NPU Qualcomm; Light ESS 13 ms su Orin Nano Super. Regola: a bordo solo stereo 2D a Conv.
- Finaliste: CM5+Hailo-8L e AM67A con le reti di oggi (nessun riallenamento). Prova per decidere: TI Model Analyzer remoto + profiler
  Hailo su x86, criterio C1-C4 scritto prima.

## 24/12 sera — D084 tempi: dove vanno i ms dal fotogramma al freno, e cosa fa il Pi 5 a CPU (agents/ricerche/bordo_snello/d084_tempi/)
Solo lettura: registri di bordo + limiter (copiati da /data/logging/limiter_v3) + banco in /tmp su #001 acceso, fermo, master OFF
(/tmp e' tmpfs, verificato con mount). Banco: si ferma con Asmile/camere/rpicam o /run/asmile_master_on (provato con un file finto:
uscita 3, ffmpeg uccisi). Nessun servizio toccato.
**1. Bilancio per pezzo** (`bilancio_giri.py`, 5 giri letti ma in moto solo 3: 23/12 19:06 e 19:11, 24/12 17:26; 16:26 e 17:08 da fermi; 1 599 decisioni in moto;
p50 / p99 ms): camera->arrivo 19 / 40; attesa che il ciclo prenda il fotogramma 28 / 64; ingresso+controllo sterzo 4 / 15;
**depth 135 / 232**; **regole v1 (comparti 3-7) 58 / 147**; scrittura 0 / 4; limiter (lettura a 50 Hz) 12 / 24.
Fotogramma->comando 271 / 465, ->limiter 285 / 479 (17:26: 314 / 481 e 326 / 496, come il maestro).
Seg (thread a parte, 1 thread sul core 1 delle camere, nice 10, 3 Hz) 257 / 442; maschera piu' vecchia della disparita' 470 / 801.
Calcolo = depth + regole (~75%); code/attese = 28-64 (fotogramma) + 12-24 (limiter). Stessi modelli: 17:26 2x piu' lento dei giri
23/12 (depth 163 contro 85) con load medio 8,3 contro 4,0 (`carico_giri.py`): contesa di CPU, non temperatura (max 70 °C, 2,4 GHz).
**2. Banco sul Pi** (`banco_d084.py`, 15 Hz, stesso fotogramma; `misure/banco_*.json`). Carico finto = 2 ffmpeg libx264
ultrafast/zerolatency 1280x800 15 fps (= encoder di picamera2) sui core 0-1 + regole finte sul core 3: rifa' i ms del giro
(come oggi: depth 104/173, seg 172/227 contro giro 135/232 e 257/442; col superfast 129/210 e 230/333).
Sotto carico (p50/p99, depth + seg sullo stesso fotogramma):
- oggi (seg a parte): depth 104/173, seg 172/227, maschera vecchia;
- serie core 1-3, 3 thread: 168/246 (depth 69/131 + seg 98/155);
- serie 3 thread + coda144: **155/240** (depth 66/117 + seg 85/138);
- serie 3 thread + coda72: 148/221; parallelo (depth core 2-3, seg core 0-1): 193/298 (memoria condivisa: peggio della serie);
- 4 thread: 183/265 (peggio di 3: il core 0 e' delle camere). Pi vuoto (senza camere) serie 3 thread 110/150.
- video a 640x400 al posto di 1280x800: serie 3 thread 148/254 (-15% p50): il video software e' la meta' del carico.
**Coda della seg** (`coda_seg.py`, stessi pesi, classi riportate a 288x512 NEAREST; `valuta_coda.py` su 658 fotogrammi di prova):
coda144: 61 classi 0,2398 -> 0,2393, persona 0,302 -> 0,301, linea di stop 0,376 -> 0,375, cartello stop uguale, muri -0,001,
pali -0,003, bordi macro 0,1398 -> 0,1387, accordo pixel 98,4% -> TIENI (candidata). coda72: linea di stop 0,376 -> 0,354,
pali -0,010 -> SCARTATA (stop a terra peggio).
**Depth int8** (`depth_int8.py`, QDQ per canale, solo Conv, 20 coppie vere per tarare, 20 per misurare): distanza p90 +6,8%,
p99 +41%; Mac 7,3 -> 10,7 ms (piu' lenta) -> SCARTATA senza provarla sul Pi.
XNNPACK: l'onnxruntime 1.32.0 di bordo non lo ha (solo CPU): servirebbe una build nostra, NON provato.
**Verdetto 1/3 (seg <= ~100, depth <= ~55, p50 a pieno carico)**: con serie 3 thread + coda144 seg 85 (si', p99 138) e depth 66
(no, mancano 11 ms p50; p99 117). **< 150 ms p99 dal fotogramma all'attuatore: il Pi 5 a CPU NON ci arriva**: la sola visione
sullo stesso fotogramma e' 240 ms p99 a carico; con camera 40, regole 147, limiter 24 si resta sopra 400 p99. Per i 150: visione
<= ~40 p99 (6x meno del migliore misurato) -> NPU (Hailo-8L sul Pi 5, criterio STUDIO 23/12 seg+distanza <= 25 ms p99, STIMA
8-19, NON misurato) + regole <= ~40 p99 (comparti 3-7) + limiter svegliato dalla richiesta (24 -> ~1) + decisione all'arrivo
del fotogramma (28/64 -> 0).
**VETO di asmile-bordo-misura (24/12 22:59) e correzione.** Giusto: la serie seg+depth ALLUNGA fotogramma->decisione; carico finto
ottimista (banco/giro depth 0,75, seg 0,5-0,67); 1 corsa sola; 1 599 da 3 giri; coda144 da guardare sulle cose piccole.
Direzione del maestro: seg FUORI dal percorso critico (decisione a ogni fotogramma con la depth, maschera applicata alla disparita'
del SUO fotogramma: asmile-depth, distanze_d084/). Rifatto:
- `banco_d084b.py`: struttura di bordo (camere 15 Hz, ultimo fotogramma; ciclo core 2-3: depth 2 thread + regole Python 40 ms che
  tengono il GIL; seg in un thread suo), coppie VERE, 2 ffmpeg ultrafast sui core 0-1, 30 s, 3 ripetizioni a ordine ruotato,
  stop su master_on. Fotogramma->decisione p99 (3 corse): oggi S0 208/243/234; coda144 a 3 Hz S4 200/226/237 (uguale, rumore);
  seg senza tetto S2 234-251 (p50 +15..+25: cresce -> NO); seg SCHED_IDLE 3 thread core 1-3 S5 217-242 (p50 +6..+10 -> NO: la
  contesa e' di memoria, non di turni). Eta' maschera p99: S0 561-607, S2 432-457, S5 496-697. Fattore banco->giro dichiarato
  (S0 contro i 3 giri): depth p50 1,8 / p99 1,7, decisione p50 1,7 / p99 1,8 (le regole vere sono 58/147, qui 40 fisse).
  Sul Pi a CPU l'eta' della maschera scende solo pagando ms sul percorso critico: con la maschera sul suo fotogramma (asmile-depth)
  si tiene il ritmo di oggi (3 Hz, 1 thread, core 1).
- `piccole_componenti.py` (7 giri #001 del set round4, 1 400 fotogrammi, componenti in uso -> coda144, contro SAM 3):
  >= 80 px: persona 0/668 perse, palo 2/4 087, paracarro 0/676, cordolo 0/1 477. < 80 px: persona 178/728 perse (16 vere per SAM 3,
  162 false), nuove 45 (6 vere) -> -10 'persone piccole vere' per SAM 3; palo -213 vere nette, paracarro -13, cordolo -95. Sono quasi tutte
  PERDITE di macchie piccolissime (fusioni 1-3%), per lo piu' false. CORRETTO (asmile-bordo-misura, PASSA 24/12): le 'perdite vere'
  sotto 80 px sono frammenti di 2-11 px ai bordi o ai piedi di Persone grandi, che la coda144 vede ancora (1 caso su 6 forse lontana).
  -> coda144 SCARTATA: nessun guadagno in ms sulla decisione (solo -7..-9% sulla seg, 151-182 contro 163-199 ms), e perde
  frammenti di bordo. Tolta da V1_2_CANDIDATI (riga 7).
- Attese (tutte fuori dai comparti 1-2, per il capo): attesa del fotogramma 28/64 (il ciclo e' piu' lento del fotogramma: scende
  solo con un ciclo < 66 ms o camere a 30 fps, che raddoppiano il video); limiter che legge a 50 Hz 12/24 (svegliato dalla
  richiesta ~1); tetto seg 3 Hz = fino a 333 ms di eta' della maschera (non sul percorso critico); camera->arrivo 19/40 (fisso).

## 25/12 mattina — D084.2/D084.3: rete stereo piccola distillata (S3 -> S3n) + catena a due stadi (d084_tempi/depth/)
Ripresa dopo il disco pieno della notte (budget 8 GB: cache `_reti.pkl` dell'esame ruota, ~10 GB, cancellate; esame rifatto senza cache
con `NO_RETI_CACHE=1`). Nell'esame copiato in `esame_ruota_studente.py` corretta una riga troncata del CSV del hub (IndexError).
| prova | numeri | esito |
|---|---|---|
| S3 distillata (30 ep, 39 min Mac) — etichette di prova | 01/12 2,95% -> 2,78%, 0,5-2 m 1,95% -> 5,1% | giro 1 |
| S3 — metro | 1,7% -> 1,5% | ok |
| S3 — esame ruota appaiato (7 giri, stessa verita', solo arresti) | giorno 0-10 m uguale o meglio; **notte 3-6 m >1 m 13,8% -> 23,7%, notte 6-10 m troppo lontano 8,9% -> 14,3%** | NON basta (notte) |
| S3n = S3 + 12 ep con NOTTE FINTA solo sullo studente (6 min) | metro 1,5%; ruota appaiato 6 giri: mediana e %>1 m meglio in tutte le fasce 0-10 m giorno e notte (giorno 6-10: 1,11 -> 0,71 m); troppo lontano >2 m uguale entro 1-3 fotogrammi; frenate a vuoto 14,8 -> 13,0/min | **TENUTA (candidata)** |
| S3n sul Pi contro Mac | uscita uguale entro 7e-6 relativo | ok |
| banco_v1222 sul Pi (master OFF, /tmp, 2 ffmpeg + seg + servizi finti, sonde hub/limiter/sterzo, hub vero; 3-4 corse) | depth 93-111/158-212 -> S3 serie 36-44/76-98 -> **catena nice 0 30-40/61-83**; decisione 167-192/238-295 -> 115-122/167-191 -> **73-86/112-142**; attesa 24-35/70-80 -> **0-5/14-34**; catena a nice 5: 95-102/165-195 (peggio di nice 0); sonde e hub vero uguali (hub vero p99 21, max 24-25, 0 giri > 30 ms) | **TENUTA** |
| esame sui giri 22/12 16:00, 23/12 11:32 e 19:06 (+19/12 per S3n) | video caricati su TeraBox e tolti dal Mac DURANTE il lavoro | NON rifatti |
Lezione: la piccola rete perde di notte perche' nel train non c'e' notte (7% sotto luma 70, 0% sotto 45; notti dell'esame p50 32-67):
la notte finta sul solo studente col maestro sul pulito la recupera in 6 minuti. Il verdetto di notte si regge su 56-88 fotogrammi per fascia.
Proposte: `pi/autonomous/proposte/depth_piccola_d084/` + `pi/autonomous/proposte/ciclo_d084/` (LEGGIMI_UNIONE.md, mappa core/nice, test).
Banco fermo dalle 09:28 (firma della v1.2.22 aperta dal capo); vigile esteso a deploy_v1222*/deploy_v122.
