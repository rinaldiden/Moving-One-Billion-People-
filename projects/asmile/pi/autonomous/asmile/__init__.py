"""Asmile — la guida autonoma che democratizza la liberta' di movimento. Il software di bordo (Daniele 03/12: "e' cosi' che
costruiamo il vero sw di Asmile").

UN processo che vede e decide: apre le due camere (niente h264 da rileggere), registra i video per il maestro, misura la
distanza con le DUE camere (Asmile stereo), riconosce le cose (segmentazione), mette gli oggetti nel corridoio di 1,30 m e
decide con le regole del maestro. Ogni compito e' un PACCHETTO con la sua versione; quale modello e quale versione usa ogni
unita' lo dice il manifesto config/asmile_<unita>.json. Si migliora la depth -> si aggiorna solo il pacchetto depth (e il suo
modello): e' anche l'unita' degli aggiornamenti OTA.

Pacchetti: camere, ingresso, depth, segmentazione, guida, ritmo. Avvio: python -m asmile (vedi __main__.py).
"""
VERSIONE = "0.1.0"
