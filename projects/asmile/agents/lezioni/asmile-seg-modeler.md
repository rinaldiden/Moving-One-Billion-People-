# Lezioni di asmile-seg-modeler

Scritte da palla.py (VETO dei critici + bilanci giusto/sbagliato). Leggile prima di ogni lavoro.

- 2026-12-09 GIUSTO: regola stop a terra trasversale provata (165941 STOP preso con la copia, 171444 f845 scartato 14/14 anche fingendo la classe); VF toglie 'veicolo' da tronchi e muretto senza perdere veicoli veri nel banco (9/14 = 9/14); c1+v1.1e uguale o meglio su tutto; copia g1 stessi ms di c1; ASMILE_REGOLE=v11c rifa' la v1.1c identica
- 2026-12-09 SBAGLIATO: prima versione della regola troppo stretta (la classe prende anche la scritta STOP: 114254 scartata per forma) e VF toglieva 2 veicoli che entravano di lato (C6, 173452): visti nel banco e corretti prima del verdetto; la copia g1 perde lo stop di Daniele del cancello e l'auto lontana di 171444 01:35.5: candidato NO; un altro agente ha messo nel suo commit b8eef334 una parte delle mie modifiche a meta' lavoro
- 2026-12-10 GIUSTO (`projects/asmile/training/virtuale/asmile_v1_2.json`): Ripartito dalla v1.2 di ieri cambiando solo X1 e il conteggio; v12c e v11c riverificate identiche serie per serie
- 2026-12-10 GIUSTO (`projects/asmile/training/virtuale/asmile_v1_2.json`): Prima versione (1,5 x spazio di frenata, giovani solo allerta) scartata appena ho visto che toglieva il caso #6 del 08/12 sui giri 07/12
- 2026-12-10 GIUSTO (`projects/asmile/training/virtuale/asmile_v1_2.json`): v1.1 e ieri ricontate sullo stesso metro (58) senza rigiocare
- 2026-12-10 SBAGLIATO (`projects/asmile/training/virtuale/asmile_v1_2.json`): 104 (rallentare giusto per Daniele) resta persa: non ho trovato un motivo visibile con la c1 senza riaprire 106; l'ho lasciata alla visione invece di provare una regola 'incrocio'
- 2026-12-10 SBAGLIATO (`projects/asmile/training/virtuale/asmile_v1_2.json`): Il primo riconta usava un 'dopo' diverso da asmile_nuovo (09:59.9 DA SPIEGARE): sistemato, ma andava allineato subito
- 2026-12-10 GIUSTO (`projects/asmile/training/virtuale/regole_asmile.py`): Causa trovata guardando i fotogrammi (lettere della scritta separate + riga dipinta freccia) invece di toccare 3/5 o 0,68 a caso
- 2026-12-10 GIUSTO (`projects/asmile/training/virtuale/regole_asmile.py`): Sviluppato in una copia nello scratchpad: le regole del repo non sono cambiate mentre bordo-snello rigiocava
- 2026-12-10 GIUSTO (`projects/asmile/training/virtuale/regole_asmile.py`): Scritta da sola provata e scartata subito per un falso stop sui 7 giri
- 2026-12-10 SBAGLIATO (`projects/asmile/training/virtuale/regole_asmile.py`): Con c1 101 resta tardi: la regola non basta senza la visione nuova; non ho guardato a occhio gli altri 13 stop senza linea
