# Avantreno di Asmile: possiamo ribaltare le ruote in avancorsa? (R194, R195, rifatto il 30/12/2026 con MISURE_3D v96)

Per Daniele. Modello 3D rigido in questa cartella: `cinematica.py` (251 casi di test), `modello.html` con i cursori, `confronto.py [--cerca]`.
Questa versione sostituisce la prima, che usava tacca 6,5 gradi (sbagliata: la tacca e' 12) e braccio a terra 63.

## Numeri di partenza
- MISURATI dal 3D (Fusion «Asmile» v96): perno a ±395, braccio a terra 68,1 mm, carreggiata 926,2, raggio 266, passo 1150; tacca = 12 gradi (giunto a 30 denti), asse della tacca laterale a quota mozzo; fori del fuso +58,4 (davanti) e −61,6 (dietro). #001 = tacca −1 (−12 gradi), foro dietro. Il modello ritrova l'avancorsa +6,4 mm del Doppio (test).
- Passo: 1150 e' il passo asse-asse del 3D; nel modello il passo e' 1090 perche' l'impronta anteriore sta 60 mm DIETRO l'asse del perno (foro dietro).
- **Prima di decidere qualunque cosa: misurare la tacca vera su #001 con una livella sul perno** (12 gradi per tacca viene solo dai 30 denti del disegno; se fosse 6-7 come stimato il 24/12 cambia tutto: vedi la riga −6).
- STIME (non sono nel 3D): baricentro (290 mm dietro l'impronta anteriore, xc 800, altezza 730), massa 115 kg, gomma a sezione tonda 30 mm, velocita' 4 m/s. L'Ackermann e il leveraggio NON sono nel 3D: «Ackermann ideale» e' un parametro, non una misura. Da misurare su #001: angolo vero della tacca (livella), foro usato, leveraggio, peso davanti/dietro con te seduto.

## #001 di oggi (−12 gradi, foro dietro) e confronto con −6
| | avancorsa | rollio a 30° | ritorno al centro a 4 m/s | ritorno solo sopra | impuntata |
|---|---|---|---|---|---|
| #001 oggi (−12) | **6 mm** | **0,85 gradi** (dentro) | **17 N m/rad** (16-19 con massa/gomma diverse) | 8 km/h | 0,40 g |
| confronto −6 | 34 mm | 0,41 gradi | 58 | 2,6 km/h | 0,40 g |
| −12 ma foro davanti | −116 mm | (0,99) | −126: INSTABILE | mai | 0,56 g |

Oggi sei al limite: avancorsa piccola, la gravita' destabilizza (−8,5) e il ritorno viene solo dalla forza laterale, che cresce con la velocita' al quadrato. Sotto circa 8 km/h il modello dice che senza mani lo sterzo non torna al centro. Con −6 gradi e' molto piu' stabile (3,4 volte) ma il rollio dimezza. Il «−12 con ruota davanti = inguidabile» esce come instabile (usato solo per il segno; non c'e' una misura di quanto fosse inguidabile).

## Risposte alle 3 domande

**1. Ribaltare le ruote in avancorsa (foro davanti +58,4) con lo stesso rollio e la stessa guidabilita'? Per la guidabilita' SI', per il rollio verso dentro NO.**
Con le sole parti che hai (tacche da 12 gradi, foro davanti, KPI 0):
| config | avancorsa | rollio a 30° | ritorno | impuntata |
|---|---|---|---|---|
| #001 oggi | 6 | +0,85 dentro | 17 | 0,40 g |
| tacca +1, foro davanti (specchio puro) | −3 | −0,89 fuori | 20 | 0,56 g |
| **tacca +2 (+24), foro davanti** | **+55** | **−1,64 FUORI** | **66** | **0,55 g** |
| tacca +3 (+36), foro davanti | +121 | −2,24 fuori | 95 | 0,54 g |

Cioe': ribaltando avanti con tacca +2 la bici diventa 4 volte piu' stabile di oggi e l'impuntata sale del 38% (da 0,40 a 0,55 g), ma il telaio si inclina verso FUORI curva (1,6 gradi), non verso dentro. La regola: rollio = incidenza × braccio a terra; col braccio a terra positivo (68 mm) l'incidenza positiva lo da' verso fuori. Per invertirlo serve braccio a terra NEGATIVO (asse che buca terra fuori dalla gomma): cioe' KPI alta e fuso vicino alla ruota, una parte nuova. Con KPI 15 sul +24 il rollio resta fuori (−0,77).

Ricerca a griglia (incidenza 2 gradi, KPI 3, offset 10 mm, fuso 10 mm, poi affinata a 1 gradi/1/5/5) con questi limiti: KPI ≤ 15 (regola pratica dei trike, 14-15 gradi; oltre lo sterzo diventa pesante, doppio/conoscenza `2cv-avantreno.md` §6) e fuso ≥ 40 mm dal piano ruota (gomma da 60: metà 30 + 10 di gioco; con meno l'asse passa dentro la gomma). Sono scelte mie, non norme.
- Obiettivo «piu' simile a oggi»: incidenza +19, KPI 15, ruota +95, fuso 40: rollio 0,61 (72% di oggi), ritorno 12 (70%), avancorsa −9 (stabile solo grazie alla avancorsa della gomma: marginale), campanatura ruote 13/−6 gradi.
- Obiettivo «rollio massimo con solo ritorno > 0 e avancorsa ≥ 15 mm» (senza pretendere di eguagliare oggi): incidenza +23, KPI 15, ruota +90, fuso 40: **0,36 gradi** (42% di oggi), ritorno 31, avancorsa 15, braccio a terra −21 (il critico trova 0,33).
- Senza limiti (KPI 24, fuso a 20 mm = asse dentro la gomma, braccio a terra −70): rollio 1,6-1,85 e ritorno 17-32, cioe' meglio di oggi, ma non costruibile.
Conclusione: con parti costruibili il rollio dentro, a ruote davanti, arriva a meta' di oggi al massimo. E oggi e' gia' piccolo: 0,85 gradi alzano la soglia di ribaltamento di circa 2% (0,015 g su 0,63 g). Se tu senti molto di piu', il modello rigido non lo spiega: NON VERIFICATO (gomme, telaio cedevole, tacca vera diversa da 12).

**2. Le ruote si inclinano con angoli diversi tra loro? SI'.** Oggi, a 30 gradi di sterzo medio, le ruote puntano a 35,3 (interna) e 23,7 gradi (esterna): Ackermann. Campanatura sul telaio: interna −7,0, esterna +4,9; sul terreno col rollio −6,2 e +4,0. Entrambe col sopra verso FUORI curva (con incidenza positiva sarebbe verso il centro, come una bici o la 2CV), l'interna il 40% in piu'. A 10 gradi −2,2/+1,9; a 20 −4,6/+3,5. Il piano ruota non si inclina avanti/indietro (beccheggio telaio ~0): cambia dove cade l'impronta (avancorsa a 30 gradi: 18 interna, 10 esterna). Con −6: −3,5/+2,4.

**3. Modellino.** `modello.html` (un file, nessuna libreria): cursori per incidenza (una tacca = 12), KPI, foro/offset, distanza perno-ruota, Ackermann, convergenza, velocita', posizione avantreno, sterzo; viste da dietro e di lato; grafici di campanatura sx/dx, rollio, ritorno al centro, angolo reale ruote; bottoni #001 di oggi, −6, −12 foro davanti, specchio, +24 davanti, +24 con KPI, +22 con KPI e fuso vicino, avantreno +95.

## Limite fisico dei numeri dinamici
A 30 gradi e 4 m/s la curva stazionaria vale 0,86 g laterali, sopra il ribaltamento del telaio rigido (T/2h = 0,63 g): non e' una curva possibile. Perche' i valori dinamici (ritorno al centro) siano fisici li valuto solo fino all'angolo in cui l'accelerazione resta sotto il 90% del ribaltamento: a 4 m/s sono 20,5 gradi (nei grafici la zona oltre e' grigia, il modello avvisa). Rollio e campanature sono cinematica pura e valgono a qualunque sterzo lento (anche i 30 gradi). La rigidezza al centro (±1 grado) non cambia.

## Impuntata in frenata: sensibilita' al baricentro (stime)
Limite = (passo − xc)/h; xc = distanza baricentro-impronta posteriore, h altezza. Tabella limite oggi / con avantreno +95 mm (g):
| h \ xc | 461* | 700 | 800 | 850 | 900 |
|---|---|---|---|---|---|
| 600 | 1,05 / 1,21 | 0,65 / 0,81 | 0,48 / 0,64 | 0,40 / 0,56 | 0,32 / 0,47 |
| 730 | 0,86 / 0,99 | 0,53 / 0,66 | 0,40 / 0,53 | 0,33 / 0,46 | 0,26 / 0,39 |
| 850 | 0,74 / 0,85 | 0,46 / 0,57 | 0,34 / 0,45 | 0,28 / 0,39 | 0,22 / 0,33 |
(*461 = stima del vecchio flusso_coppie, 35 kg a 0,55 m + 80 kg a 0,75 m dietro l'asse.) Il valore assoluto cambia da 0,22 a 1,05 g secondo dove sta il baricentro, quindi se Asmile si impunta davvero oppure no dipende da un dato che non abbiamo: **pesare** le ruote davanti/dietro con te seduto. Invece il guadagno di +95 mm e' robusto: in ogni cella sale di 0,11-0,16 g, qualunque sia il baricentro. Spostare TUTTO l'avantreno 95 mm avanti (o te indietro) tiene avancorsa, rollio e campanature identici (il ritorno scende da 17 a 15 per il passo piu' lungo): e' la prima cosa che consiglio, prima di cambiare gli angoli. Spostare solo le ruote al foro davanti da' +0,16 g ma obbliga a tacca +2 e al rollio verso fuori.

## Limiti
Telaio rigido senza sospensioni, gomma semplificata (contatto toroidale), forza laterale metà per ruota, curva stazionaria, Ackermann ipotizzato; baricentro, massa e tacca-vera da misurare. Il ritorno «senza mani» vero dipende anche da attriti e gioco dello sterzo, non modellati. Incrocio col vecchio `avantreno_sim/geom.py` a 1e-6 e JS = Python verificati.

## File
`cinematica.py`, `cinematica.js`, `test_cinematica.py`, `test_js_py.sh`, `confronto.py [--cerca]`, `build.py`, `modello.src.html` → `modello.html`, `MISURE_3D.md` (del Doppio).
