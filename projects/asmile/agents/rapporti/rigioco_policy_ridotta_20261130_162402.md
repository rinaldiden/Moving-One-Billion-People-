# Rigioco policy deterministica su avoid_collision_20261130_162402.jsonl

campioni 7052, durata 417 s; parametri config/policy_001.json
stati della policy (campioni): {"CAUTO": 1861, "EMERGENZA": 1195, "STOP": 3186, "NORMALE": 810}

**in moto (>= 5 km/h, guidava Daniele): 91 s; la policy avrebbe voluto fermarsi/frenare per 16 s (18%), avoid per 19 s (21%)**

| | episodi |
|---|---|
| avoid (frenata/emergenza/stretto) | 43 |
| policy (fuori crociera) | 26 |
| comuni (+-1 s) | 43 |
| solo avoid | 0 |
| solo policy | 5 |
| EMERGENZE di avoid | 30 |
| emergenze avoid senza stop/frenata della policy | 2 |

## Emergenze di avoid senza stop della policy (da guardare una per una nel video)
- t 7647.3-7648.2 s (1.0 s), v max 9.8 km/h, ostacolo min 3.45 m, ostacolo nel corridoio entro lo spazio di emergenza/tengo (emergenza)
- t 7720.9-7721.8 s (0.9 s), v max 10.0 km/h, ostacolo min 1.83 m, ostacolo nel corridoio entro lo spazio di emergenza/tengo (emergenza)

## Solo avoid
- nessuno

## Solo policy
- t 7613.5-7614.8 s (1.3 s), v max 9.4 km/h, ostacolo min 1.58 m, CAUTO
- t 7615.9-7619.7 s (3.8 s), v max 10.5 km/h, ostacolo min 3.42 m, CAUTO/EMERGENZA
- t 7664.5-7665.7 s (1.2 s), v max 10.3 km/h, ostacolo min 10.73 m, CAUTO
- t 7711.5-7713.7 s (2.2 s), v max 10.8 km/h, ostacolo min 2.96 m, CAUTO
- t 7749.2-7751.9 s (2.8 s), v max 6.2 km/h, ostacolo min 5.02 m, CAUTO
