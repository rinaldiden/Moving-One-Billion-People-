# Campo visivo 210° — risposta del tavolo (15/12)
Agenti: ricercatore (hardware), calib (geometria), bordo-snello (carico Pi), costi-scettico (PASSA parziale).

**Scelta:** coppia stereo frontale INVARIATA + 2 camere USB global shutter mono con ottica M12 ~100-105° rettilinea,
puntate a ±52° (fino a ±65°), processo separato a 2-5 Hz, solo movimento 320x200 + distanza dal piano strada,
mai per agire (tengono d'occhio chi entra nel corridoio; quando entra misura la coppia, D "due camere sempre").
- Angolo: da 59° a ~200-210° (sovrapposizione ~10° con la frontale, nessuna zona morta).
- Profondità/risoluzione frontali: identiche (f·B 262 px·m), nessuna ricalibrazione della coppia.
- Tempi seg/depth: invariati; laterali ~2-4% di un core (stima, da misurare sul Pi).
- Sincro: timestamp software (va bene: i laterali non fanno stereo).
- Costo stimato 55-120 € (camere+ottiche+cavi), prezzo vero NON VERIFICATO.

**Scartate:** fisheye sulla coppia (pixel e depth /3, stereo muore oltre ±70°, rifare tutto), camere divergenti
(niente stereo davanti), 3 camere CSI (porte finite, depth +50-100%), Camarray 4 canali ($296, rifà la coppia),
OAK-D W (baseline 75 mm, depth 11x peggio, $429), panorama cucito (+90..175 ms).
**Dopo, se servono classi ai lati:** Hailo-8L (~70 $): unica opzione che fa GUADAGNARE ms alla catena frontale.

**Da verificare prima di comprare:** prezzo camera+ottica; mA sul 5 V di #001 (già al limite: misurare EXT5V);
2 porte USB libere; fascia cieca entro ~1 m a lato ruota (piano strada solo oltre ~1,5 m);
prova a banco con UNA camera: pedone a 5 m ≥40 px, ritardo <0,2 s.
Dettagli: hardware_ricercatore.md, geometria_calib.md, carico_pi.md.
