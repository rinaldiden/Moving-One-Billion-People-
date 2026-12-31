# Misure dell'avantreno dal 3D di Asmile (30/12/2026)

Fonte: documento Fusion «Asmile» **v96**, cartella «A=)smile» del progetto My First Project.
Le misure sono state lette da script (ZioBridge) in sola lettura: il documento non è stato modificato né salvato.
Le misure sono MISURATE, salvo dove è scritto STIMA o MANCA.

## Sistema di riferimento

Sistema richiesto: x avanti, y sinistra, z su, mm; origine a terra sotto il centro dell'asse anteriore.

Conversione dal frame di Fusion (X laterale con +X = destra, Y avanti, Z su, origine al centro dell'asse ruote):

    x = Y_f      y = −X_f      z = Z_f + 266,1

Il terreno è a Z_f = −266,1: è il fondo del pneumatico, che ha raggio 266,0 con il centro a Z_f = −0,12.

## 1. Fusi e ruote (modello a tacca 0, perno verticale)

| | destra | sinistra |
|---|---|---|
| asse perno di sterzo, punto alto | (0,0, −395,0, 311,0) | (0,0, +395,0, 311,0) |
| asse perno di sterzo, punto basso | (0,0, −395,0, 231,0) | (0,0, +395,0, 251,0) |
| direzione asse | verticale (0,0,1): incidenza 0°, KPI 0° | uguale |
| l'asse buca terra in | (0, −395,0, 0) | (0, +395,0, 0) |
| centro ruota nel modello | (0,0, −463,1, 266,0) | specchio: (0, +463,1, 266,0) ⚠ |
| impronta | (0, −463,1, 0) | (0, +463,1, 0) |
| raggio ruota | 266,0 (pneumatico 20″), cerchio 200,0 | uguale |
| larghezza ruota | 60,0 | uguale |

- **Braccio a terra: 68,1 mm.** Il perno è a ±395,0, non a ±400 come nel README del 24/12, che usava 63 mm.
- **Carreggiata alle impronte: 926,2 mm.**
- Fonti:
  - perno: cilindri verticali r 8,5 (Body146, root) e r 15,4 / r 21,8 (Component534 Body1/Body8 dentro «snodo dentato scala 0.44 v1 (1)») a X_f = ±395,0, Y_f = 0;
  - piastre del fuso: Body146 (dx) e Body9 (sx) da Z_f −35 a +45;
  - ruota: «stelvio 4all_ruota 20″ v1(Specchio):1», cilindri r 266 e r 200 con asse X_f, facce a X_f 433,0 e 493,1.
- ⚠ La ruota sinistra «stelvio 4all_ruota 20″ v1:2» è nascosta e fuori posto: piano medio −457,1, Y_f +5,26, Z_f −1,5. Va presa come specchio della destra.

### Fori del perno ruota sul fuso (la retrocorsa)

La piastra verticale del fuso (Body146 dx, Body9 sx, X_f 418–426) ha **due fori Ø15 per il perno ruota**, con asse laterale a quota mozzo:

- **davanti all'asse di sterzo: +58,4 mm** (Y_f +58,43);
- **dietro all'asse di sterzo: −61,6 mm** (Y_f −61,57). È il foro usato su #001, «ruota spostata 60 mm verso il pilota».

I due fori non sono simmetrici: c'è uno sfasamento di −1,57 mm rispetto all'asse di sterzo. Anche i fori Ø6 della piastra alta sono a +65,4 / −68,6. Forse è un errore di disegno, va controllato sul pezzo vero.

Nel modello la ruota è montata a 0, coassiale all'asse di sterzo. Non è montata su nessuno dei due fori.

## 2. Tacche (giunto dentato che inclina l'asse)

- Giunto a denti frontali tipo Hirth fra il pezzo del telaio (Body2 di «snodo dentato scala 0.44 v1 (1)», attaccato ai due traversi Ø35) e il disco che porta il perno (Component534 Body1 dx / Body8 sx).
- **Asse di rotazione: laterale (asse y) per il punto (x 0, z 266,0)**. È la quota del mozzo, nel punto in cui l'asse di sterzo incontra la linea dei mozzi. Girando una tacca, perno e fuso ruotano attorno a questa linea.
- **30 denti: 60 fianchi a 6° l'uno dall'altro, passo 12°. Quindi una tacca = 12°.** Il disco ha r 35, i denti hanno raggio medio 26,5.
- Il 24/12 la tacca era stimata a 6–7°: la geometria dice 12°. Se su #001 Daniele sente un passo più fine, va misurato sul mezzo, per esempio con una livella sul perno.
- Posizioni possibili: 0, ±12°, ±24°, …
  - Nel modello è montata la 0, perno verticale.
  - Su #001 è montata la −1, cioè −12°: sopra in avanti, «negativa».

### Cosa vuol dire su #001

Il calcolo usa la convenzione di geom.py (τ + = sopra indietro). Il perno ruota è perpendicolare all'asse, con e = offset; il telaio scende finché il centro ruota torna a quota 266.

| tacca | foro | centro ruota x | avancorsa (impronta dietro all'asse a terra) |
|---|---|---|---|
| −1 (−12°) | dietro −61,6 | −60,2 | **+6,4 mm** ← #001 se la tacca è 12° |
| −1 (−12°) | davanti +58,4 | +57,2 | −116 (instabile) |
| (se fosse −6°) | dietro −61,6 | −61,2 | +34,0 |
| +1 (+12°) | davanti +58,4 | +60,2 circa | −6,4 circa (specchio di #001: avancorsa negativa) |

Quindi, con la tacca a 12°, #001 oggi ha **un'avancorsa quasi nulla (~6 mm)**, e l'impronta sta circa 60 mm dietro all'asse.

Lo specchio puro (+1 tacca e foro davanti) dà la stessa avancorsa con il segno cambiato, cioè negativa. Per avere avancorsa positiva con la ruota davanti servono più tacche positive rispetto allo specchio: tocca al modello parametrico.

## 3. Ackermann, passo, pilota

- **Passo: 1150 mm.** Asse posteriore a Y_f −1150,0, Z_f +1,0: «piedini», sede Ø195 coassiale al mozzo; anche la cassetta CS-XG è centrata a −1150,0. In questo frame il posteriore è a (−1150, 0, 267).
- **Piantone sterzo**: Body107, asse verticale a (x +55, y 0), da z 306 a 811. Centro tubo Ø48: X_f 0, Y_f 31–79.
- **Motore sterzo** visibile nel modello: DTN085-10R davanti al piantone, Y_f 142–256.
- **Bracci e barra dell'Ackermann: MANCANO nel modello attuale.**
  - Le parti del leveraggio («snodo sterzo», «servosterzo», «ruota asta sterzo», «snodo centrale anteriore») sono tutte spente e vengono da versioni vecchie.
  - Nessuna testina sferica visibile collega i fusi.
  - Le piastre del fuso (Body146/Body9) arrivano in avanti fino a Y_f +164,7, ma non hanno fori per la testina della barra.
  - I numeri di flusso_coppie_sterzo_001.py (snodo sul fuso X_f 400, Y_f 155, Z_f 2; pitman X_f 51, Y_f 121, Z_f 80,5) vengono da quelle parti vecchie e spente: **non usarli come misura di #001**.
  - Servono le misure dal mezzo vero: lunghezza del braccio di sterzo, posizione della testina rispetto al perno, punti della barra.
- **Pilota e baricentro: MANCANO nel modello**, non c'è un manichino. Restano le stime di flusso_coppie_sterzo_001.py: veicolo 35 kg a 0,55 m dietro l'asse anteriore, persona 80 kg a 0,75 m, ipotesi. Le stime del README, h 730 e b 300, sono anche loro stime.

## Da far misurare a Daniele su #001

1. L'angolo vero della tacca −1: livella o inclinometro sul perno, confrontato con il telaio in piano.
2. Il foro del perno ruota usato, e la distanza vera fra centro mozzo e asse di sterzo.
3. Il leveraggio: dove sta la testina sul fuso rispetto al perno, in avanti, di lato e in alto; la lunghezza della barra o delle barre; i punti sul piantone.
4. Il peso sulle ruote davanti e dietro con Daniele seduto, per trovare il baricentro.
