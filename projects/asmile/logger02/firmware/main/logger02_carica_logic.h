/* Batteria in carica vista dalla sola tensione (solo A). Logica pura (nessuna dipendenza IDF, si prova sul Mac:
 * ../host_test/test_carica_logic.c). Richiesta di Daniele 02/12/2026: «il partitore vede il voltaggio della batteria: se
 * aumenta in un certo lasso di tempo e' perche' e' in carica» -> niente filo in piu' dalla USB-C dell'HW-775.
 *
 * DORMENDO: la A si sveglia a tempo ogni L02_CARICA_PASSO_S, legge la tensione A RIPOSO (carico minimo e sempre uguale:
 * segnale pulito) e torna a dormire in meno di mezzo secondo. In carica se:
 *  - salto: +L02_CARICA_SALTO_V fra due risvegli (attaccare il caricatore alza subito la tensione della caduta sulla
 *    resistenza interna, ~50-70 mV a 1 A sul pacco 2P con protezione e fusibile), oppure
 *  - salita lenta: +L02_CARICA_SALITA_V per L02_CARICA_SALITE risvegli di fila, contata solo dopo L02_CARICA_ASSESTA_S
 *    di sonno (appena dopo il giro la cella "risale" da sola di qualche mV per alcuni minuti: non e' carica).
 * IN CARICA (sveglia, solo LED, niente camere/wifi/B; la alimenta il caricatore): blocchi di 10 s, media di 10 letture.
 *  - staccata: un blocco L02_CARICA_STACCO_V sotto il massimo degli ultimi 60 s (togliere la corrente fa cadere la tensione
 *    della stessa caduta di prima) -> si torna a dormire;
 *  - piena: sopra L02_CARICA_ALTA_V e poi (a) la tensione cala piano di L02_CARICA_CALO_V dal picco = il caricatore ha
 *    finito, oppure (b) sopra soglia da L02_CARICA_CV_MAX_S (fase a tensione costante finita da un pezzo);
 *    piena = verde fisso per L02_CARICA_PIENA_S, poi dorme (a carica finita la tensione da sola non dice piu' se il cavo
 *    e' attaccato: non si resta svegli per ore col LED acceso a cavo staccato).
 *  - tetto: dopo L02_CARICA_MAX_S comunque a dormire.
 * Colore durante la carica, dalla tensione SOTTO CARICA (piu' alta di quella a riposo: le fasce del respiro direbbero
 * "verde" gia' al 10 %): rosso < 3,8 V, arancione < 4,1 V, verde sopra (circa < 25 %, 25-65 %, oltre). */
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <math.h>

#define L02_CARICA_PASSO_S      120u     /* risveglio a tempo dormendo: ~0,4 s a ~50 mA = ~4 mAh al giorno */
#define L02_CARICA_SALTO_V      0.030f
#define L02_CARICA_ASSOLUTA_V      4.24f    /* 02/12: una cella senza caricatore non sta sopra ~4,20 (letti 4,17-4,19 a piena):
                                         * sopra = cavo attaccato, anche senza salto (cavo gia' li' all'accensione) */
#define L02_CARICA_SALITA_V     0.006f
#define L02_CARICA_SALITE       3
#define L02_CARICA_ASSESTA_S    600u
#define L02_CARICA_STACCO_V     0.025f
#define L02_CARICA_ALTA_V       4.17f
#define L02_CARICA_CALO_V       0.012f
#define L02_CARICA_CV_MAX_S     3600u
#define L02_CARICA_PIENA_S      1800u
#define L02_CARICA_MAX_S        36000u
#define L02_CARICA_ROSSO_V      3.80f
#define L02_CARICA_ARANCIO_V    4.10f
/* 07/12 (Daniele: LED rosso lampeggiante "non e' in carica. e' staccato da un pezzo"): entrata falsa da sveglio (finito un
 * carico che i bit non vedono, es. cancellazioni dal Mac -> la cella risale da sola) e lo stacco guarda solo un CALO, che a
 * cavo assente non arriva mai -> fino a 10 h di LED. Prova: col caricatore la tensione SALE (07/12: 1,6-2,2 mV/min a
 * 3,5-3,65 V), senza resta ferma dopo l'assestamento. Fra 5 e 20 min dall'entrata deve salire di almeno 10 mV, se no
 * si torna a dormire. Vicino alla piena (sopra 4,10 V) decide la logica della piena. */
#define L02_CARICA_VERIFICA_DA_S   300u
#define L02_CARICA_VERIFICA_A_S    1200u
#define L02_CARICA_VERIFICA_V      0.010f
#define L02_CARICA_BLOCCO       10       /* letture (1 al secondo) per blocco */
#define L02_CARICA_FINESTRA     6        /* blocchi = 60 s per lo stacco */

static inline bool l02_carica_valida(float v) { return !isnan(v) && v >= 2.0f && v <= 5.0f; }

/* ---- dormendo: un campione a ogni risveglio a tempo ---- */
typedef struct {
    float v_prec;          /* < 0 = nessun campione */
    uint32_t dorme_s;      /* da quanto dorme (somma dei passi) */
    int salite;
} l02_carica_sonno_t;

static inline void l02_carica_sonno_azzera(l02_carica_sonno_t *s) { s->v_prec = -1; s->dorme_s = 0; s->salite = 0; }

/* true = in carica (si sveglia in modo carica) */
static inline bool l02_carica_sonno(l02_carica_sonno_t *s, float v, uint32_t passo_s)
{
    if (!l02_carica_valida(v)) { s->v_prec = -1; s->salite = 0; return false; }   /* non leggibile: non invento */
    s->dorme_s += passo_s;
    if (s->v_prec < 0) { s->v_prec = v; return false; }
    float d = v - s->v_prec;
    s->v_prec = v;
    if (d >= L02_CARICA_SALTO_V || v >= L02_CARICA_ASSOLUTA_V) return true;   /* sopra 4,24 a riposo = caricatore */
    if (s->dorme_s < L02_CARICA_ASSESTA_S) { s->salite = 0; return false; }
    s->salite = d >= L02_CARICA_SALITA_V ? s->salite + 1 : 0;
    return s->salite >= L02_CARICA_SALITE;
}

/* ---- sveglia in carica: una lettura al secondo ---- */
typedef enum { L02_CARICA_IN_CARICA = 0, L02_CARICA_PIENA = 1 } l02_carica_stato_t;
typedef enum { L02_CARICA_CONTINUA = 0, L02_CARICA_DORMI_STACCATA = 1, L02_CARICA_DORMI_PIENA = 2, L02_CARICA_DORMI_TETTO = 3 }
    l02_carica_esito_t;

typedef struct {
    l02_carica_stato_t stato;
    float somma; int n;                         /* blocco in corso */
    float m[L02_CARICA_FINESTRA]; int nm, im;   /* ultimi blocchi */
    float ultimo;                               /* media dell'ultimo blocco (per il colore), < 0 = ancora nessuno */
    float picco;
    float v_verifica;                           /* media del primo blocco dopo L02_CARICA_VERIFICA_DA_S, < 0 = non ancora */
    uint32_t t_s, alta_da_s, piena_da_s;        /* alta_da/piena_da: 0 = non ancora (t_s parte da 1) */
} l02_carica_sveglia_t;

static inline void l02_carica_sveglia_azzera(l02_carica_sveglia_t *c)
{
    c->stato = L02_CARICA_IN_CARICA; c->somma = 0; c->n = 0; c->nm = 0; c->im = 0; c->ultimo = -1; c->picco = 0;
    c->v_verifica = -1; c->t_s = 0; c->alta_da_s = 0; c->piena_da_s = 0;
}

static inline l02_carica_esito_t l02_carica_sveglia(l02_carica_sveglia_t *c, float v)
{
    c->t_s++;
    if (c->t_s >= L02_CARICA_MAX_S) return L02_CARICA_DORMI_TETTO;
    if (c->stato == L02_CARICA_PIENA && c->t_s - c->piena_da_s >= L02_CARICA_PIENA_S) return L02_CARICA_DORMI_PIENA;
    if (!l02_carica_valida(v)) return L02_CARICA_CONTINUA;          /* una lettura persa non decide niente */
    c->somma += v;
    if (++c->n < L02_CARICA_BLOCCO) return L02_CARICA_CONTINUA;
    float b = c->somma / c->n;
    c->somma = 0; c->n = 0;
    float mx = -1;
    for (int k = 0; k < c->nm; k++) if (c->m[k] > mx) mx = c->m[k];
    c->m[c->im] = b; c->im = (c->im + 1) % L02_CARICA_FINESTRA;
    if (c->nm < L02_CARICA_FINESTRA) c->nm++;
    c->ultimo = b;
    if (mx > 0 && b <= mx - L02_CARICA_STACCO_V) return L02_CARICA_DORMI_STACCATA;
    if (c->v_verifica < 0 && c->t_s >= L02_CARICA_VERIFICA_DA_S) c->v_verifica = b;
    if (c->stato == L02_CARICA_IN_CARICA && c->v_verifica > 0 && c->v_verifica < L02_CARICA_ARANCIO_V
        && c->t_s >= L02_CARICA_VERIFICA_A_S && b < c->v_verifica + L02_CARICA_VERIFICA_V)
        return L02_CARICA_DORMI_STACCATA;                               /* non sale: nessun caricatore */
    if (b > c->picco) c->picco = b;
    if (c->stato == L02_CARICA_IN_CARICA) {
        if (b >= L02_CARICA_ALTA_V) { if (!c->alta_da_s) c->alta_da_s = c->t_s; }
        bool finita = c->picco >= L02_CARICA_ALTA_V && b <= c->picco - L02_CARICA_CALO_V;
        bool cv_lunga = c->alta_da_s && c->t_s - c->alta_da_s >= L02_CARICA_CV_MAX_S;
        if (finita || cv_lunga) { c->stato = L02_CARICA_PIENA; c->piena_da_s = c->t_s; }
    }
    return L02_CARICA_CONTINUA;
}

/* colore durante la carica (valori di l02_led_colore_t: 1 verde, 2 arancione, 3 rosso; 0 = ancora nessun blocco) */
static inline int l02_carica_colore(const l02_carica_sveglia_t *c)
{
    if (c->stato == L02_CARICA_PIENA) return 1;
    if (c->ultimo < 0) return 0;
    return c->ultimo >= L02_CARICA_ARANCIO_V ? 1 : c->ultimo >= L02_CARICA_ROSSO_V ? 2 : 3;
}

/* ---- da SVEGLIO, avvio normale (Daniele 02/12 pomeriggio: «non vedo il led si ricarica lampeggiare») ----
 * Prima la carica si vedeva solo dormendo: col cavo attaccato da sveglio (scarico in corso, bici appena posata) il LED
 * restava il respiro normale, e al primo sonno la tensione era gia' quella del caricatore = salto mai visto.
 * Da sveglio il carico cambia (camere in pausa, wifi dello scarico): blocchi di 10 s (media di 10 letture), in carica se
 * L02_CARICA_SV_CONFERME blocchi di fila stanno L02_CARICA_SV_SALTO_V sopra il minimo degli ultimi 60 s.
 * Solo un carico che SCENDE (camere in pausa, scarico finito) puo' far salire la tensione da solo -> lì si riparte a
 * contare. Un carico che SALE (registra di nuovo, scarico che parte: anche toccando la scatola per attaccare il cavo) puo'
 * solo nascondere la carica, mai inventarla -> la finestra resta; da in carica invece si riparte, se no sembrerebbe uno
 * stacco. Staccato = un blocco L02_CARICA_STACCO_V sotto il massimo degli ultimi 60 s.
 * Piena subito (punto 2): se la tensione PRIMA del caricatore era gia' >= L02_CARICA_PIENA_SUBITO_V = verde fisso.
 * Non cambia quando dorme: il LED dice solo che il cavo e' preso; al sonno si passa al modo carica (logger02_carica.c). */
#define L02_CARICA_SV_SALTO_V      0.040f   /* da sveglio il carico fa rumore: piu' dei 30 mV del sonno */
#define L02_CARICA_SV_CONFERME     3        /* 3 blocchi = 30 s */
#define L02_CARICA_SV_STORIA       3        /* blocchi di storia (30 s) prima di giudicare */
#define L02_CARICA_PIENA_SUBITO_V  4.15f    /* a riposo ~95%: attaccare il cavo qui = gia' piena */
#define L02_CARICO_REC             1        /* bit del carico: camere che registrano */
#define L02_CARICO_SCARICO         2        /* bit del carico: il Mac sta scaricando */

typedef struct {
    float somma; int n;
    float m[L02_CARICA_FINESTRA]; int nm, im;
    int carico, sopra;
    bool in_carica, piena;
    float v_prima, ultimo;
} l02_carica_desta_t;

static inline void l02_carica_desta_azzera(l02_carica_desta_t *d)
{
    d->somma = 0; d->n = 0; d->nm = 0; d->im = 0; d->carico = -1; d->sopra = 0;
    d->in_carica = false; d->piena = false; d->v_prima = -1; d->ultimo = -1;
}

static inline void l02_carica_desta_finestra_via(l02_carica_desta_t *d) { d->somma = 0; d->n = 0; d->nm = 0; d->im = 0; d->sopra = 0; }

/* una lettura al secondo; carico = bit L02_CARICO_*. Ritorna true quando cambia lo stato (in carica / staccata) */
static inline bool l02_carica_desta(l02_carica_desta_t *d, float v, int carico)
{
    if (d->carico >= 0 && carico != d->carico) {
        bool sceso = (d->carico & ~carico) != 0;     /* un bit acceso si e' spento */
        if (sceso || d->in_carica) l02_carica_desta_finestra_via(d);
    }
    d->carico = carico;
    if (!l02_carica_valida(v)) return false;
    d->somma += v;
    if (++d->n < L02_CARICA_BLOCCO) return false;
    float b = d->somma / d->n;
    d->somma = 0; d->n = 0;
    d->ultimo = b;
    float mn = 1e9f, mx = 0;
    for (int k = 0; k < d->nm; k++) { if (d->m[k] < mn) mn = d->m[k]; if (d->m[k] > mx) mx = d->m[k]; }
    bool cambia = false;
    if (!d->in_carica) {
        /* 03/12: il salto relativo solo da ferma (carico 0). Registrando la media di 10 s balla fino a 0,06 V (08:24:
         * 3,719 -> 3,769/3,766/3,782 = LED rosso lampeggiante senza cavo). Registrando vale solo la soglia assoluta */
        if ((carico == 0 && d->nm >= L02_CARICA_SV_STORIA && b >= mn + L02_CARICA_SV_SALTO_V) || b >= L02_CARICA_ASSOLUTA_V) {
            if (++d->sopra >= L02_CARICA_SV_CONFERME) {
                d->in_carica = true; d->v_prima = d->nm ? mn : -1; d->piena = d->nm && mn >= L02_CARICA_PIENA_SUBITO_V && mn < L02_CARICA_ASSOLUTA_V;
                d->sopra = 0; cambia = true;
            }
        } else d->sopra = 0;
    } else if (d->nm > 0 && b <= mx - L02_CARICA_STACCO_V) {
        d->in_carica = false; d->piena = false;
        l02_carica_desta_finestra_via(d);
        return true;                                   /* il blocco di prima del distacco non entra nella finestra nuova */
    }
    d->m[d->im] = b; d->im = (d->im + 1) % L02_CARICA_FINESTRA;
    if (d->nm < L02_CARICA_FINESTRA) d->nm++;
    return cambia;
}

/* colore da sveglio in carica (1 verde, 2 arancione, 3 rosso), -1 = non in carica; fisso = piena */
static inline int l02_carica_desta_colore(const l02_carica_desta_t *d, bool *fisso)
{
    if (!d->in_carica) return -1;
    *fisso = d->piena;
    if (d->piena) return 1;
    return d->ultimo >= L02_CARICA_ARANCIO_V ? 1 : d->ultimo >= L02_CARICA_ROSSO_V ? 2 : 3;
}
