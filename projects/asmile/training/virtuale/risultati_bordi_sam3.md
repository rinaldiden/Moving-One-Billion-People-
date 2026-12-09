# Contorni di Asmile contro SAM 3 (24 fotogrammi in moto, session_20261201_151327, session_20261203_114254)

Misura al ritaglio 1152x648. F dei bordi = (precisione, richiamo, F) dei pixel di bordo entro t px. LIMITE_512/128 = SAM 3 stesso ridotto a 512x288 / 128x72 e ringrandito (il meglio possibile a quella griglia).

| famiglia | variante | IoU | IoU bordi (5 px) | F bordi 2 px | F bordi 5 px | F bordi 10 px |
|---|---|---|---|---|---|---|
| oggetti | ASMILE | 0.572 | 0.105 | 0.155 | 0.302 | 0.461 |
| oggetti | LIMITE_512 | 0.954 | 0.64 | 0.964 | 0.996 | 0.999 |
| oggetti | LIMITE_128 | 0.87 | 0.275 | 0.394 | 0.719 | 0.965 |
| persona | ASMILE | 0.762 | 0.121 | 0.166 | 0.316 | 0.517 |
| persona | LIMITE_512 | 0.966 | 0.65 | 0.956 | 0.999 | 1.0 |
| persona | LIMITE_128 | 0.896 | 0.272 | 0.394 | 0.729 | 0.986 |
| veicolo | ASMILE | 0.698 | 0.087 | 0.108 | 0.231 | 0.405 |
| veicolo | LIMITE_512 | 0.986 | 0.655 | 0.957 | 0.998 | 0.999 |
| veicolo | LIMITE_128 | 0.954 | 0.265 | 0.374 | 0.695 | 0.984 |
| bici/moto | ASMILE | 0.003 | 0.004 | 0.012 | 0.023 | 0.038 |
| bici/moto | LIMITE_512 | 0.947 | 0.657 | 0.976 | 1.0 | 1.0 |
| bici/moto | LIMITE_128 | 0.821 | 0.248 | 0.327 | 0.713 | 0.996 |
| animale | ASMILE | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| animale | LIMITE_512 | 0.895 | 0.627 | 0.949 | 1.0 | 1.0 |
| animale | LIMITE_128 | 0.693 | 0.267 | 0.422 | 0.749 | 0.999 |
| stop | ASMILE | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| stop | LIMITE_512 | 0.542 | 0.492 | 0.958 | 0.992 | 0.999 |
| stop | LIMITE_128 | 0.302 | 0.239 | 0.407 | 0.639 | 0.836 |
| ostacolo | ASMILE | 0.398 | 0.103 | 0.158 | 0.305 | 0.451 |
| ostacolo | LIMITE_512 | 0.934 | 0.648 | 0.969 | 0.998 | 0.999 |
| ostacolo | LIMITE_128 | 0.804 | 0.28 | 0.394 | 0.731 | 0.981 |
| strada | ASMILE | 0.383 | 0.079 | 0.156 | 0.275 | 0.372 |
| strada | LIMITE_512 | 0.975 | 0.577 | 0.932 | 0.98 | 0.988 |
| strada | LIMITE_128 | 0.937 | 0.205 | 0.342 | 0.642 | 0.865 |
