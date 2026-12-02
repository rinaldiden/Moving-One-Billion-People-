# Rigioco policy deterministica su avoid_collision_20261130_162402.jsonl

campioni 7052, durata 417 s; parametri config/policy_001.json
stati della policy (campioni): {"NORMALE": 2939, "STOP": 46, "EMERGENZA": 4067}

**in moto (>= 5 km/h, guidava Daniele): 91 s; la policy avrebbe voluto fermarsi/frenare per 12 s (13%), avoid per 19 s (21%)**

**la policy CHIEDE DECELERAZIONE (qualsiasi stato, anche CAUTO) per 13 s (15%); fuori da NORMALE per 12 s (13%)**

| | episodi |
|---|---|
| avoid (frenata/emergenza/stretto) | 43 |
| policy (fuori crociera) | 16 |
| comuni (+-1 s) | 32 |
| solo avoid | 11 |
| solo policy | 1 |
| EMERGENZE di avoid | 30 |
| emergenze avoid senza stop/frenata della policy | 5 |

## Emergenze di avoid senza stop della policy (da guardare una per una nel video)
- t 7533.9-7535.1 s (1.2 s), v max 0.0 km/h, ostacolo min 1.21 m, ostacolo nel corridoio entro lo spazio di emergenza/tengo (emergenza)
- t 7647.3-7648.2 s (1.0 s), v max 9.8 km/h, ostacolo min 3.45 m, ostacolo nel corridoio entro lo spazio di emergenza/tengo (emergenza)
- t 7720.9-7721.8 s (0.9 s), v max 10.0 km/h, ostacolo min 1.83 m, ostacolo nel corridoio entro lo spazio di emergenza/tengo (emergenza)
- t 7734.5-7736.3 s (1.9 s), v max 10.8 km/h, ostacolo min 2.26 m, ostacolo nel corridoio entro lo spazio di emergenza/tengo (emergenza)
- t 7738.2-7740.7 s (2.5 s), v max 12.3 km/h, ostacolo min 3.48 m, ostacolo nel corridoio entro lo spazio di emergenza/tengo (emergenza)

## Solo avoid
- t 7533.9-7535.1 s (1.2 s), v max 0.0 km/h, ostacolo min 1.21 m, emergenza
- t 7621.8-7623.6 s (1.8 s), v max 9.2 km/h, ostacolo min 1.39 m, frenata/stretto
- t 7627.6-7630.2 s (2.5 s), v max 8.2 km/h, ostacolo min 1.58 m, stretto
- t 7635.6-7636.6 s (1.0 s), v max 10.0 km/h, ostacolo min 1.86 m, stretto
- t 7638.3-7639.2 s (0.9 s), v max 7.5 km/h, ostacolo min 7.18 m, frenata
- t 7647.3-7648.2 s (1.0 s), v max 9.8 km/h, ostacolo min 3.45 m, emergenza
- t 7720.9-7721.8 s (0.9 s), v max 10.0 km/h, ostacolo min 1.83 m, emergenza
- t 7725.8-7726.8 s (1.0 s), v max 9.3 km/h, ostacolo min 1.93 m, stretto
- t 7734.5-7736.3 s (1.9 s), v max 10.8 km/h, ostacolo min 2.26 m, emergenza
- t 7738.1-7740.7 s (2.6 s), v max 12.3 km/h, ostacolo min 3.48 m, emergenza/frenata
- t 7746.0-7747.4 s (1.4 s), v max 10.8 km/h, ostacolo min 1.27 m, stretto

## Solo policy
- t 7729.6-7730.7 s (1.0 s), v max 10.9 km/h, ostacolo min 3.49 m, EMERGENZA/STOP
