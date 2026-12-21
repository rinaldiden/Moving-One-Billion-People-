# Moving-One-Billion-People- — istruzioni per Claude / agenti

> Per lo scopo e il funzionamento del progetto vedi `README.md` (e `SKILL.md`/`MANIFESTO.md` se presenti). Questo file aggiunge solo la regola trasversale sulla voce email.

## Voce email — scrivere/inviare per conto di Daniele
Se scrivi o invii email al posto di Daniele, la voce, i template, le firme e i guardrail sono in **`shared/email-voce-daniele.md`** (copia della fonte canonica `council/voce/email-pattern-antipattern.md`).

Regole dure, da non sbagliare mai:
- **Rinaldi Telai srl è liquidata** → oggi ditta individuale (P.IVA 01106140146). Mai firmare "FOUNDER&CEO"/"RINALDI TELAI SRL", mai disclaimer D.Lgs 196/2003, mai usare info@/sales@rinalditelai.it.
- Indirizzo di default per la missione: **daniele@movingonebillionpeople.org**.
- Firma corretta: **"Con profonda gratitudine 🙏 Daniele MM"** (o varianti in §1 della guida).
- Voce da tenere: `Buondì`, `Ciao` anche in inglese, "Persone" con la P maiuscola, 🙏. I refusi no.
- **Niente invio autonomo** quando l'email tocca denaro, numeri/impegni, nuove relazioni/cold pitch, o l'immagine/storia di una persona: bozza e chiedi conferma a Daniele (vedi §10 della guida).

## Fonderia (Foundry ai-native): commit a fine audit (Daniele 21/12/2026)
Tutto quello che in M1BP passa dalla Fonderia (agenti del plugin `ai-native`: aiengineer, aifinops, aicybersec,
aiinformationarchitect, aiagentops, ...): a fine audit gli agenti registrano **cosa hanno fatto, come e perché**.
1. Nel registro privato locale: `projects/asmile/fonderia/commit_audit.sh --agente .. --cosa .. --come .. --perche .. <file>`
   (ramo `fonderia`, mai un remote: dentro c'è la sicurezza).
2. Nel ramo dedicato della Foundry `field-report/2026-12-autonomous-ebike` di `fmondora/agentic-foundry` (copia di lavoro
   `~/progetti/_tools/agentic-foundry`): un rapporto **anonimizzato** in `docs/experiments/field-reports/AAAA-MM-GG-autonomous-ebike-*.md`
   (stesso formato dei precedenti), commit con WHAT/HOW/WHY e push. Mai sicurezza, IP, nomi, posizioni o dati personali.
