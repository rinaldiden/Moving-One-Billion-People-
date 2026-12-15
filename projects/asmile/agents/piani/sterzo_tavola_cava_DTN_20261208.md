# Sterzo: tavola rotante cava (DTN) — possibilità da ricordare (2026-12-08)

Idea di Daniele: il cannotto della forcella passa DENTRO il foro di un riduttore cavo, il motore sterzo sta di lato/sotto.
Un solo pezzo al posto di conica 1:5 + cinghia 12:45, cuscinetto a rulli incrociati che regge i carichi.
Fornitore: "echo reducer" (WhatsApp, @lid 172447953338402), cataloghi in
`doppio/telegram-brain/wa-bridge/data/media/*Hollow_Rotary_Table_Catalog.pdf` (DTN p. 23) e `*Precision_Planetary_Gearbox_Catalog.pdf`.

## Cosa chiede lo sterzo (dalle prove, Kt 6354 ≈ 0,06 Nm/A, coppia al piantone ≈ 0,27 Nm/A con 1:5 e rendimento 0,9)
- in marcia / ruota libera: 7-15 A con 1:5 → 2-4 Nm
- da fermo con Daniele seduto (12/11, 03/12): stallo a 30 A (~8 Nm); va a 45-60 A → **12-16 Nm**; picchi 35-42 A
- Daniele che trattiene il manubrio: stacchi a 78-80 A → **~22 Nm** di picco
- con 1:18,75 (07/12): attrito per verso 0,6/2,0 A al motore → 0,7-2,2 Nm al piantone

## Con 1:10 / 1:15 (motore attuale)
- 1:10 → 16 Nm a ~30 A, 22 Nm a ~41 A: basta (VESC a 80 A). Ma meno giri motore → coi soli hall torna la scarsa fluidità a bassa velocità:
  serve l'encoder sul motore (AS5048A ordinato, arrivo 14/12).
- 1:15 → 16 Nm a ~20 A, 22 Nm a ~27 A: più margine e più giri motore.

## Catalogo DTN (coppia ammessa in uscita)
| modello | 1:5 | 1:10 | 1:18 | foro | peso |
|---|---|---|---|---|---|
| DTN085 | 20 Nm | 15 Nm | 5 Nm | 33 mm (cannotto 1-1/8" 28,6 ci passa) | 1,3 kg |
| DTN130 / DST130 | su richiesta | **40 Nm** | 28 Nm | 62 mm | 2,5 kg |
Coppia d'urto (inerzia) ammessa: DTN085 10 Nm, DTN130 50 Nm. Non c'è 1:15 a catalogo.
Verdetto provvisorio: DTN085-10 è sotto ai nostri picchi (22 Nm) e agli urti della ruota; **DTN130-10 ci sta** con margine.

## Aperto (chiesto al fornitore l'08/12)
Tipo di ingranaggi e rendimento (la serie orizzontale è a vite senza fine = NON retro-azionabile: da escludere),
coppia per girarlo a mano da spento (retro-azionabilità = sterzo manuale della Persona), 1:15 su DTN085/130, coppia d'urto,
flangia per il 6354 (63 mm, albero 8 mm), prezzo e tempi per 1-2 pezzi.

## Aggiornamento 08/12 mattina (chat con il fornitore, marchio TIKMOMAN)
- Il fornitore conferma: la piattaforma cava "has no self-locking mechanism" → si gira a mano; chiede ai suoi ingegneri la coppia di retro-azionamento più bassa.
- Piantone blu Ø 48 mm (dal modello 3D, DA MISURARE sulla bici): esclude DTN085 (foro 33), va bene DTN130 (foro 62).
- Disegni ricevuti in `hw/sterzo/fornitore_echo_reducer/`: DTN130-10R-14-50-70-M5 (40 Nm, foro 62, 130×157,5, alto 42+, 2,5 kg,
  ingresso albero 14 / centraggio 50 / PCD 70 M5, flangia 60) e DTN200-10R (90 Nm, foro 100, 7,7 kg: troppo pesante).
- Scelta di lavoro: DTN130-10. Prossimo passo: STEP nel modello Fusion di #001.

## Aggiornamento 09/12: DTN085-10 nella posizione di Daniele + quale motore (Kt calibrato 0,0516 Nm/A, η 0,9)
- Posizione (Daniele, Fusion): foro sull'asse sterzo (x 0, y 5,5), scatola z 37-112 mm sopra la traversa. Al posto della conica (Body117).
  Sfiora i tubi telaio (0,2 cm³ per lato: servono 1-2 mm). Ingresso motore in alto, asse a 41,5 mm dal foro.
- Spazio motore: raggio libero 41,5 − 14,3 = 27,2 mm verso il cannotto vero 28,6 (nel CAD c'è il piantone 48: non è la bici).
- Fabbisogno al motore con 1:10: marcia 0,44 Nm, partenza da seduto 1,78 Nm, trattenuto 2,44 Nm; tetto scatola 15 Nm → 1,67 Nm.
  Velocità: 30°/s al manubrio = 50 rpm motore, 90°/s = 150 rpm (bassissima).
| motore | ingombro vs 27,2 | coppia | verdetto |
|---|---|---|---|
| Flipsky 6354 (attuale) | Ø63 → 31,5: NO | 32 A al tetto 15 Nm, 47 A a 22 Nm | solo con ingresso a 90° |
| Flipsky 5065 140 KV (Kt ~0,059 da KV, da verificare) | Ø50 → 25: sì, 2 mm | 28 A al tetto, 41 A a 22 Nm | tiene VESC e codice; serve encoder (AS5048A 14/12) e adattatore albero 8 → 14 |
| NEMA23 (56,4) | 28,2: NO per 1 mm | 1,9-3 Nm tenuta | no; e serve un altro driver, si perde il controllo di coppia del VESC |
| NEMA17 | 21: sì | 0,5-0,65 Nm | troppo debole (~5 Nm al manubrio) |
| servo 60 (200/400 W, la flangia nativa 14/50/70) | 30: NO | 400 W: 1,27/3,8 Nm | forte ma non ci sta |
- Scelta: 1) ingresso a 90° e si tiene il 6354; 2) Flipsky 5065. Il limite vero è la scatola (15 Nm < 22 di picco): VESC a ~30 A con la DTN085.
- Chiesto al fornitore il 09/12 (WhatsApp): ingresso a 90° o interasse maggiore, coppia di retro-azionamento a mano, adattatore per Ø50 albero 8, coppia di picco breve.

## Aggiornamento 14/12: scelta di Daniele
- Il fornitore ha mandato DTNTR085-10R (tavola 1:5 + rinvio 90° 1:2/1:3, 20 Nm, 2,2 kg; motore orizzontale a 62 mm dall'asse: il 6354 non tocca il cannotto).
  File in `hw/sterzo/fornitore_echo_reducer/DTNTR085-10R-14-50-70-M5-A.*`.
- Daniele: NO al 90° (più grosso e pesante) e NO al Flipsky 5065 (pesa il doppio). Preferisce la DTN085-10 diritta 1:10, compatta e leggera, se il rendimento in uscita è molto alto.
  Motore da scegliere DOPO le uscite di questi giorni con la correzione di sterzo (forza reale misurata).
- Chiesti al fornitore: rendimento DTN085-10, coppia di retro-azionamento a mano, coppia di picco, preventivo 2 campioni (spedizione Italia, tempi) e volumi 100/500/1000.

## Preventivo 15/12 (Dongguan Gengyi Information Technology, marchio TIKMOMAN) — `hw/sterzo/fornitore_echo_reducer/preventivo_DTN085-10_20261215.pdf`
- DTN085-10R-14-50-70-M5: 210 $/pz; 2 campioni 420 $ + 85 $ aereo DDP Tirano (dazi inclusi) = **505 $**. Pronto 3-7 gg lavorativi + 10-15 gg viaggio. Pagamento 100% T/T anticipato. Validità 30 gg. Garanzia 12 mesi.
- Volumi EXW Dongguan: 100 pz 195 $, 500 pz 185 $, 1000 pz 170 $ (motore escluso).
- Dati: rendimento 90% (il 14/12 in chat aveva detto ~95%), retro-azionamento a motore spento 1,5 Nm, 15 Nm ammessi, 10 Nm inerzia.
  Peso: foglio 1,3 kg, messaggio ~2,0 kg (chiesto). Coppia di picco breve: non data (chiesta). Fotocellula di zero NPN/PNP da scegliere.
- 1,5 Nm al piantone ≈ 5 N alla manopola (braccio ~0,3 m): nell'ordine dell'attrito di oggi (0,7-2,2 Nm). Ordine: decide Daniele dopo le uscite.
- 15/12 10:45 il fornitore scrive "peso reale 2,2 kg": è il peso del DTNTR (90°), non della diritta (disegno 08/12: 1,3 kg). Chiesto di confermare il peso della diritta. Coppia di retro-azionamento e picco: li fanno misurare.
