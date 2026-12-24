# Decisore di Asmile (v2) — schema

**Decisione:** D043 (Daniele 17/12). Le scelte successive a questo schema stanno in locale, fuori da git (Daniele 24/12). **Stato:** schema; si allena quando ci sono più giri di #001; entra dalla **v2, in OMBRA** (non comanda).

## Cosa fa
Una rete piccola accanto alle regole. Legge quello che Asmile ha già calcolato e propone **freno e sterzo**.
Serve a smussare dove le regole sono troppo rigide:
- **Guida più morbida:** impara quando cominciare a frenare piano e quanto sterzare, come fa Daniele, invece di soglie a scalino.
- **Più cose insieme:** tiene conto di curva, velocità, larghezza della via e di chi si muove ai lati, senza una regola per ogni caso.
- **Migliora coi giri:** più giri di #001 vuol dire decisioni migliori, senza riscrivere codice.
- **Meno frenate inutili**, che sono il fastidio maggiore delle regole: muro parallelo, auto parcheggiata di lato, scalini di soglia.
- **In più:** pre-carica del freno che si adatta da sola (TODO di D036), sterzate tenute finché il margine non è recuperato
  invece di correzioni da 0,3 s (D037/D038), e angolo di sterzo dalla strada vista (D040).

È quello che il maestro sta già imparando. Il decisore è il modo di portarlo **a bordo**.

## Chi insegna
- **Il maestro guida il decisore.** Le etichette sono quello che il maestro avrebbe fatto, col senno di poi (vede meglio:
  SAM 3, stereo denso, il futuro del giro), corretto dalle risposte di Daniele. È la stessa linea dello studente della
  segmentazione: il maestro vede, Asmile copia (apprendimento lineare, 10/12).
- **Si impara solo da #001** (D042). I logger danno le situazioni e i dubbi da mostrare, mai le etichette di guida.
- Dove maestro e Daniele non concordano, il caso è un DUBBIO: si guarda con Daniele (max ~5 per volta) e non entra
  nell'allenamento finché non è deciso.

## Ingressi (già calcolati a bordo, nessuna camera in più)
| gruppo | cosa |
|---|---|
| oggetti (primi N nel corridoio e ai lati) | classe, distanza stereo, lato, velocità relativa, tempo al contatto, fermo/in movimento, da quanto è tracciato |
| corridoio | larghezza libera a 3-6-10-15 m, margine sx/dx, bordi della via, curva della strada vista (D040) |
| bici | velocità (fonte del limiter), decelerazione, giroscopio z, angolo sterzo (AMT22 + AS5048A), angolo freno attuale |
| contesto | stop a terra, incrocio cieco/visuale coperta, via stretta, situazione riconosciuta |
| storia | ultimo ~1 s degli stessi valori (finestra o GRU piccola) |

## Uscite
- Un **punteggio per azione**: niente / pre-carica / rallenta / frena / sterza sx / sterza dx.
- I **valori**: decelerazione richiesta (continua), pre-carica, angolo di sterzo e quanto tenerlo.
- La **situazione** riconosciuta e quanto è sicuro (confidenza; bassa = situazione nuova).

## Registro delle scelte a bordo (richiesta di Daniele: «perché X e perché Y»)
A ogni decisione si scrive una riga con `t_ms`, ispezionabile come oggi (`regola`, `motivo`), più:
- **scelto:** azione e valori ("rallenta 1,2 m/s², pre-carica 24°");
- **perché X:** le 3 cause che pesano di più, con i numeri
  ("persona a 6,2 m dx, si avvicina a 1,1 m/s, contatto fra 3,4 s; via larga 2,1 m; 14 km/h");
- **perché non Y:** l'alternativa scartata più vicina e cosa l'ha scartata
  ("sterzo dx scartato: margine dx 0,25 m, sotto 0,40"; "frena forte scartato: spazio d'arresto 4 m su 9");
- **chi ha vinto:** regola o decisore, e quale regola faceva da pavimento;
- **situazione + confidenza** ed **episodio più simile** dell'allenamento (giro e secondo: si apre il video nella pagina episodi).

Come si ottiene senza rallentare: i punteggi per azione danno già "perché non Y". Le cause si ottengono rifacendo il calcolo
della rete senza un ingresso alla volta (pochi passaggi di una rete minuscola, microsecondi). L'episodio simile si cerca in una
tabellina di qualche migliaio di esempi. La scrittura del registro sta **fuori dai processi di guida** (D030).

## Sicurezza: le regole restano sopra
- Le regole si dividono in due.
  - **Pavimento duro**, che il decisore non può abbassare: collisione dentro lo spazio d'arresto ("frena sempre", da 0,1 km/h),
    paletto/ostacolo davanti, stop, mai sterzo contro un muro (R1), corridoio 1,30 m, limiti di freno (≤50°) e sterzo (35 A),
    bici ferma = niente azionamenti, master switch.
  - **Regole di prudenza e comfort** (soglie a scalino, frenate su muri paralleli, durata delle correzioni, pre-carica): qui il
    decisore può smussare, e ogni volta che lo fa è scritto nel registro.
- Con due richieste vince la frenata più forte fra pavimento e decisore.
- Confidenza bassa o situazione mai vista: decidono solo le regole, e il registro scrive "situazione nuova".
- Cancello E di D035: niente cambia la legge del freno senza prova sul freno vero.

## Costo sul Pi
Rete da qualche migliaio di pesi, sotto **1 ms** (misurato al p99 sul Pi vero, con tutto il resto acceso). Il tempo resta a
segmentazione e stereo.

## Fasi
1. **Subito (v1.2.x):** le regole scrivono già il registro nel formato nuovo (perché X / perché non Y / pavimento). Così il registro è
   pronto e si vede dove le regole sono rigide.
2. **Raccolta:** a ogni giro di #001 il maestro produce le righe di allenamento (ingressi + cosa avrebbe fatto + risposta di Daniele).
3. **Allenamento** quando ci sono abbastanza giri: ogni situazione principale (curva, via stretta, persona, auto, muro, stop) con
   abbastanza episodi #001 in cui maestro e Daniele concordano. La soglia la propone il maestro e la vede Daniele.
4. **v2 in ombra:** il decisore gira sul Pi, scrive il registro e non comanda. Confronto decisore / regole / Daniele per episodio
   nella pagina episodi.
5. **Decisione dopo le v2 in ombra (Daniele 17/12):** si guarda se vale la pena promuoverlo o tenerlo solo come allenamento del
   piccolo Asmile.
   - **Promuoverlo:** accensione a pezzi, solo dove in ombra fa meglio delle regole sui giri veri. Prima pre-carica e frenata
     dolce, poi le correzioni di sterzo. Il pavimento non passa mai al decisore.
   - **Solo allenamento:** non comanda mai. Serve a insegnare al piccolo Asmile, cioè a regolare soglie e regole di prudenza dove
     in ombra si è visto che è meglio, e a trovare i casi in cui le regole sono troppo rigide.
