# Riferimento per gli sviluppi successivi: latenza della catena Tesla (Daniele 24/12/2026 notte)

Testo passato da Daniele «per gli sviluppi successivi» (fonte: analisi tecniche e release notes citate nel testo; NON verificato
su fonti primarie):
- dal fotone sul sensore all'ingresso nel chip della rete: latenza molto bassa, tutto in hardware, overhead software minimo, quasi niente
  ISP tradizionale (da anni usano i conteggi grezzi dei fotoni per risparmiare decine di ms);
- catena intera acquisizione -> visione -> decisione -> comando: ~20-40 ms, coerente con camere HW4 fino a ~36 Hz a piena risoluzione;
- obiettivo spesso citato per il solo passo di inferenza a bordo: < 10 ms;
- latenza deterministica e bassa perché la catena è end-to-end (pixel -> sterzo/freno) e il silicio è progettato insieme al software.

## Cosa ne prendiamo per Asmile (lettura del maestro)
- Oggi (giro 24/12, v1.2.18): fotogramma -> comando freno p50 271-314 / p99 465-510 ms. Obiettivo D084: < 150 ms p99. Riferimento Tesla:
  20-40 ms. Il nostro obiettivo è un primo passo, non il traguardo.
- Grezzo, niente ISP: le OV9281 sono mono global shutter; si può leggere il fotogramma grezzo (Y8/RAW) senza passaggi d'immagine e
  senza aspettare la codifica. Camera -> arrivo oggi 19/40 ms: da misurare cosa costa la pila libcamera/rpicam.
- La registrazione video (codifica H.264 in software sul Pi 5, ~metà della CPU) va fuori dal percorso del freno e non deve rubare
  tempo alla visione.
- Latenza DETERMINISTICA: misurare e firmare il p99, non la media (D035, D084). Ritmi e code eliminati (D084.2).
- Silicio progettato col software = D045 (scheda nostra). Per ora Pi 5 a CPU (D084.3).
- End-to-end pixel -> comandi: è la direzione del decisore v2 (D043), dopo, con dati sufficienti (D084.5); il pavimento resta sopra.
