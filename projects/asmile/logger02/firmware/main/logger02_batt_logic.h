/* Protezione batteria di logger02: logica pura (nessuna dipendenza IDF, si prova sul Mac: ../host_test/test_batt_logic.c).
 * 24/11: celle finite a 1,9 V, il modulo step-up non stacca. 07/12 (Daniele): il BMS 1S non stacca sotto i 3 V e stamattina
 * la scheda, rossa e scarica, si e' impallata alla riaccensione col caricatore: «sotto ai 3,2 V deve spegnersi del tutto»,
 * «i led si devono spegnere e si accendono quando il voltaggio e' superiore».
 *
 *  - Tensione VERA: la taratura (1,025 * lettura + 0,01, Daniele 25/11) la fa gia' leggi_batteria_adc() in logger02_imu.c.
 *    Qui arrivano solo tensioni vere: NON ritararle.
 *  - Spegnimento: media mobile di L02_BATT_FINESTRA letture (1 al secondo); media sotto L02_BATT_OFF_V per L02_BATT_OFF_S
 *    secondi CONSECUTIVI (un solo ritorno sopra azzera il conteggio); finestra piena. Un picco di carico non spegne.
 *  - Avvio: media delle prime letture sotto L02_BATT_START_V = non avvio. Isteresi 0,1 V sopra lo spegnimento: la cella appena
 *    spenta risale a vuoto e senza isteresi ripartirebbe, crollerebbe, si spegnerebbe (avvio-crollo-avvio).
 *  - Batteria assente / lettura impossibile (NaN o < L02_BATT_ASSENTE_V): NON spegne (potrebbe essere il partitore scollegato),
 *    azzera il conteggio e segnala L02_BATT_ASSENTE. */
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <math.h>

#define L02_BATT_OFF_V      3.2f     /* 07/12 Daniele (era 3,0 il 24/11, mai attivata) */
#define L02_BATT_OFF_S      10
#define L02_BATT_START_V    3.3f
#define L02_BATT_ASSENTE_V  0.5f
#define L02_BATT_FINESTRA   5

typedef enum { L02_BATT_OK = 0, L02_BATT_ASSENTE = 1, L02_BATT_SPEGNI = 2 } l02_batt_esito_t;

typedef struct {
    float buf[L02_BATT_FINESTRA];
    int n, i;                  /* letture valide nella finestra, prossima posizione */
    int64_t sotto_da;          /* us da cui la media e' sotto soglia, 0 = non lo e' */
    float media;
} l02_batt_t;

static inline bool l02_batt_valida(float v) { return !isnan(v) && v >= L02_BATT_ASSENTE_V; }

/* una lettura (tensione vera, 1 al secondo). t in us (> 0). */
static inline l02_batt_esito_t l02_batt_campione(l02_batt_t *b, int64_t t, float v)
{
    if (!l02_batt_valida(v)) {         /* assente: non spegne, e il conteggio riparte da zero quando torna */
        b->n = 0; b->i = 0; b->sotto_da = 0;
        return L02_BATT_ASSENTE;
    }
    b->buf[b->i] = v;
    b->i = (b->i + 1) % L02_BATT_FINESTRA;
    if (b->n < L02_BATT_FINESTRA) b->n++;
    float s = 0;
    for (int k = 0; k < b->n; k++) s += b->buf[k];
    b->media = s / b->n;
    if (b->n < L02_BATT_FINESTRA || b->media >= L02_BATT_OFF_V) { b->sotto_da = 0; return L02_BATT_OK; }
    if (b->sotto_da == 0) b->sotto_da = t;
    return t - b->sotto_da >= (int64_t)L02_BATT_OFF_S * 1000000LL ? L02_BATT_SPEGNI : L02_BATT_OK;
}

/* avvio: tensioni vere dei primi secondi. true = si puo' avviare. *media = media delle valide (-1 se nessuna).
 * Nessuna lettura valida (batteria assente) = si avvia (e si segnala). */
static inline bool l02_batt_avvio_ok(const float *v, int n, float *media)
{
    float s = 0; int k = 0;
    for (int j = 0; j < n; j++) if (l02_batt_valida(v[j])) { s += v[j]; k++; }
    if (media) *media = k ? s / k : -1.0f;
    return k == 0 || s / k >= L02_BATT_START_V;
}
