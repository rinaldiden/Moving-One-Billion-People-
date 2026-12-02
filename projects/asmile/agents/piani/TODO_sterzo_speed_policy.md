# TODO — regole rimandate (Daniele 02/12: "tienile in todo per sterzo e speed policy, poi ci andiamo di fino
# una volta che proviamo il modello sul Pi")

Il codice c'è già quasi tutto in `pi/autonomous/policy` (versione a 7 stati, commit 35ceca2d, prima della riduzione del 02/12):
si riprende da lì, una regola alla volta, misurata sul rigioco dei giri veri.

## Sterzo (L3)
- centraggio nel corridoio con guadagno variabile
- scansare l'ostacolo di lato se c'è spazio dall'altra parte (stato AVOIDING), invece di sola frenata
- seguire il muro leggero nei passaggi stretti
- rientro nel corridoio con rampa di sterzo limitata (stato RECOVERY)
- lato preferito (es. destra se a sinistra ostacoli intermittenti)
- margine laterale sotto 0,25-0,35 m → bias di sterzo proporzionale
- limiti di variazione dello sterzo (rate limit) per stato

## Speed policy (bici a pedali: solo soglie oltre cui si frena dolce)
- velocità massima da larghezza del corridoio libero
- velocità massima dal rischio massimo nel campo visivo
- decelerazione preventiva su corridoio che si stringe / ostacolo lontano
- "comfort" vs "emergenza" come profili (oggi: profili_frenata)

## Altre regole
- YIELDING: veicolo in movimento che taglia la traiettoria → cedere/fermarsi (oggi coperto dal TTC con previsione)
- BLOCKED + regola del progresso minimo (serve con la propulsione autonoma, non a pedali)
- previsione del corridoio che si stringe: oggi in OMBRA (registrata, non frena) per i fantasmi sui muri
- ostacolo duro/morbido: lista di classi attraversabili (erba alta, rami) per non frenare per un cespuglio
- linea di stop / strisce: regole dedicate quando il piccolino le vede bene (oggi IoU linea di stop 0,14)
