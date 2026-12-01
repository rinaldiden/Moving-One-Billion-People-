"""python3 -m policy  -> stampa i parametri caricati (controllo veloce della config)."""
import json
from policy.parametri import carica
print(json.dumps(carica(), indent=1, ensure_ascii=False)[:3000])
