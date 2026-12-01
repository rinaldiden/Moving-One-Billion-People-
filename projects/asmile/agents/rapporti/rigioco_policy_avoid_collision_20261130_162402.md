# Rigioco policy deterministica su avoid_collision_20261130_162402.jsonl

campioni 7052, durata 417 s; parametri config/policy_001.json
stati della policy (campioni): {"CAUTIOUS": 448, "BLOCKED": 2957, "EMERGENCY_BRAKE": 1717, "YIELDING": 879, "RECOVERY": 786, "NORMAL_CRUISE": 202, "AVOIDING": 63}

**in moto (>= 5 km/h, guidava Daniele): 91 s; la policy avrebbe voluto fermarsi/frenare per 45 s (50%), avoid per 19 s (21%)**

| | episodi |
|---|---|
| avoid (frenata/emergenza/stretto) | 43 |
| policy (fuori crociera) | 13 |
| comuni (+-1 s) | 43 |
| solo avoid | 0 |
| solo policy | 2 |
| EMERGENZE di avoid | 30 |
| emergenze avoid senza stop/frenata della policy | 0 |

## Emergenze di avoid senza stop della policy (da guardare una per una nel video)
- nessuna

## Solo avoid
- nessuno

## Solo policy
- t 7643.1-7646.2 s (3.2 s), v max 10.2 km/h, ostacolo min 3.27 m, AVOIDING/CAUTIOUS/RECOVERY
- t 7664.5-7665.7 s (1.2 s), v max 10.3 km/h, ostacolo min 10.73 m, CAUTIOUS

## Lettura (notte 01/12)
- La policy copre tutte le 30 emergenze di avoid (0 scoperte), ma e' in crociera solo nel 3% dei campioni:
  BLOCKED 42%, EMERGENCY_BRAKE 24%. In moto (>= 5 km/h) vuole fermarsi/frenare il 50% del tempo contro il 21% di avoid,
  che il 30/11 frenava gia' troppo (muri in curva). **Oggi la policy e' piu' nervosa di avoid: NON pronta.**
- Cause probabili: blob della stereo senza classe (categoria ignota = prudente), muri a bordo curva visti come ostacoli,
  BLOCKED che resta agganciato finche' c'e' un ostacolo davanti anche quando la bici riparte.
- Confronto sporcato: in questo giro avoid COMANDAVA, quindi la bici si fermava davvero. Il confronto pulito e' sul registro
  in OMBRA di stasera 01/12 21:53 (sul Pi, /data/logging/avoid_collision/) e sui giri di domani (seg_ombra + avoid in ombra).
- Il banco virtuale (0 urti) non misurava le fermate inutili: da aggiungere al banco la stessa misura "ferma in moto".
- Prima di qualsiasi uso: tarare uscita da BLOCKED, conferma e categoria con la segmentazione (classi dal modello piccolino),
  e rigiocare finche' "ferma in moto" scende sotto avoid senza perdere nessuna emergenza vera.
