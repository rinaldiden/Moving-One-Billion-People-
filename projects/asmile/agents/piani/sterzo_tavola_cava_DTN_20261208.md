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
