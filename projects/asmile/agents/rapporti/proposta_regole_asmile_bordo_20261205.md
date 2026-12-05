# PROPOSTA (05/12): portare a bordo il livello regole deterministico — SOLO OMBRA, da firmare da Daniele

Niente di questo e' stato toccato in `pi/`. Prima va firmato da Daniele (D017: la policy resta in OMBRA, `comanda=False`), poi
asmile-deploy + asmile-sicurezza + rollback-guardian, poi un giro in ombra con confronto contro Daniele.

## Cosa entra

1. `pi/autonomous/policy/regole_asmile.py` = copia di `training/virtuale/regole_asmile.py` (funzioni pure, solo `math`).
2. `pi/autonomous/policy/tracce_asmile.py` = copia di `training/virtuale/tracce_asmile.py` (solo `math`).
3. `pi/autonomous/piccolino/oggetti.py`: i campi in piu' per ogni blob che le regole leggono (oggi sul Mac li calcola
   `training/virtuale/asmile_nuovo.py`, classe `OggettiRicchi.misura`): `h_top` (= l'attuale `h`), `alto_fis`, `largo_fis`,
   `tocca_fondo`, `occlusione_ok`, `frac_muro`, `classe` fine (palo, fioriera, muri...), `cat`, e lo SPAZIO LIBERO applicato a tutti i
   fermi dentro il corridoio (oggi solo alle strutture). Costo: tutto su 36x64 celle.
4. Linea di STOP a bordo: `stop_dalle_maschere` (rigioca_corridoio_v5) + `riga_trasversale` (asmile_nuovo) + memoria con l'odometro.
   Oggi `oggetti.py` a bordo NON produce la linea di stop.
5. Corridoio: `training/traiettoria/corridoio_curva.py` (NUOVO: soglia curva |k| >= 0,12, L 3 m, uscita ferma a zero). Guadagno
   misurato piccolo: puo' anche restare T4.

## Diff proposto per l'ombra (da applicare solo dopo la firma)

```diff
--- a/pi/autonomous/policy/ombra.py
+++ b/pi/autonomous/policy/ombra.py
@@ class PolicyOmbra:
     def __init__(self, reg, unita="asmile-001"):
         self.reg, self.errori, self.attiva = reg, 0, True
+        self.regole2 = None                       # 05/12: livello regole deterministico (regole_asmile) in OMBRA accanto alla policy
         try:
             from policy.parametri import carica
             from policy.mondo import Mondo
             from policy.stati import Policy
             self.P = carica(unita); self.mondo, self.pol = Mondo(self.P), Policy(self.P)
             reg.scrivi("policy_avvio", parametri=self.P.get("_file"), stati=list(self.P["stati"]), comanda=False)
+            from policy import regole_asmile, tracce_asmile
+            self.regole2, self.tracce2, self.n_centro, self.frena_per = regole_asmile, tracce_asmile.Tracce(), {}, set()
         except Exception as e:
             self.attiva = False
             reg.scrivi("policy_spenta", motivo=f"avvio: {e!r}"[:300])
@@     def passo(self, seq, t_ms, v, blobs, cieco):
             o = self.pol.passo(t_ms / 1000.0, self.mondo.aggiorna(t_ms / 1000.0, v, bl, cieco=cieco))
             self.reg.scrivi("policy", seq=seq, t_ms=t_ms, stato=o["stato"], motivo=o["motivo"], regole=o["regole"], ombra=o["ombra"],
                             v=o["v"], v_obiettivo=o["v_obiettivo"], a_voluta=o["a_voluta"], spazio_frenata=o["spazio_frenata"],
                             spazio_emergenza=o["spazio_emergenza"], critico=o["critico"], allerta=o.get("allerta", False), comanda=False)
+            if self.regole2 is not None and all("h_top" in b for b in blobs):   # solo coi blob ricchi del nuovo oggetti.py
+                ric = [dict(b) for b in blobs]
+                self.tracce2.aggiorna(t_ms / 1000.0, v, ric, muso=0.30, yaw_dps=self.ultimo_yaw)
+                for b in ric:
+                    q, _ = self.regole2.penetrazione(b)
+                    b["n_centro"] = self.n_centro.get(b["id"], 0) + 1 if q >= self.regole2.P["P_BORDO"] else 0
+                self.n_centro = {b["id"]: b["n_centro"] for b in ric}
+                st = dict(v=v, k=self.ultimo_k, dk=self.ultimo_dk, dsterzo_dps=self.ultimo_dsterzo, k_recente=self.k_recente,
+                          a_mis=self.ultima_decel, oggetti=ric, linea_stop=self.linea_stop, varco=self.varco,
+                          margini=self.margini, frena_per=self.frena_per)
+                r2 = self.regole2.decidi(st)
+                self.frena_per = {r2["oid"]} if r2["regola"] in ("P1", "P2") else set()
+                self.reg.scrivi("regole_asmile", seq=seq, t_ms=t_ms, azione=r2["azione"], regola=r2["regola"], motivo=r2["motivo"],
+                                decel=r2["decel"], sterzo_lato=r2["sterzo_lato"], sterzo_m=r2["sterzo_m"], scartati=r2["scartati"][:20],
+                                comanda=False)
             return o
```

`self.ultimo_k/dk/dsterzo/k_recente/ultima_decel/ultimo_yaw` (corridoio + sensor_hub), `self.linea_stop` (memoria della linea) e
`self.varco/self.margini` (dagli oggetti tenuti) vanno riempiti dal chiamante (avoid_collision) come fa `asmile_nuovo.gira()`:
il codice di riferimento, riga per riga, e' quello del rigioco sul Mac.

## Cosa NON fa ancora (e perche' non va su strada adesso)

- I numeri sono una PROPOSTA (vedi REGOLE_DANIELE_dal_maestro_20261205.md §1c): sui giri della sera si perdono 5 frenate vere su 23
  rispetto alla policy di oggi. In ombra si misura, non si comanda.
- Sterzo: `sterzo_correzione` e' solo un numero nel registro; lo sterzo non si aziona senza Daniele alla bici e senza gli zeri
  rifatti (encoder smontato 04/12).
- Tempo sul Pi: sul Mac 6-7 us di mediana per chiamata (Python); sul Pi 5 NON VERIFICATO (atteso nello stesso ordine).
