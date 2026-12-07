/* Protezione batteria di logger02: logica pura (nessuna dipendenza IDF, si prova sul Mac: ../host_test/test_batt_logic.c).
 * 24/11: celle finite a 1,9 V, il modulo step-up non stacca. 07/12 (Daniele): il BMS 1S non stacca sotto i 3 V e stamattina
 * la scheda, rossa e scarica, si e' impallata alla riaccensione col caricatore: «sotto ai 3,2 V deve spegnersi del tutto»,
 * «i led si devono spegnere e si accendono quando il voltaggio e' superiore».
 *
 *  - Tensione VERA: la taratura (1,025 * lettura + 0,01, Daniele 25/11) e poi la correzione sul MULTIMETRO di Daniele
 *    (l02_batt_multimetro, 07/12) le fa leggi_batteria_adc() in logger02_imu.c. Qui arrivano solo tensioni vere.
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
/* 07/12 Daniele: «voglio che parta da solo dopo che e' stato ricaricato e va sopra la soglia dei 3.3V». Spenta per batteria
 * la A dorme col solo timer: ogni L02_BATT_RICONTROLLO_S legge L02_BATT_RICONTROLLO_N volte la batteria e riparte se almeno
 * 3 letture DI FILA sono sopra L02_BATT_START_V (un picco isolato non basta). */
#define L02_BATT_RICONTROLLO_S 300
#define L02_BATT_RICONTROLLO_N 5
#define L02_BATT_RICONTROLLO_FILA 3

/* 07/12 Daniele: «sistema le soglie dei V rispetto a quelli che ti do io con il multimetro». In basso l'ADC legge di piu'
 * del vero (retta del 25/11 fatta su 3,33 e 4,16 V): 10:51 multimetro 3,23 / logger 3,29; 10:53 3,21 / 3,28-3,31;
 * 11:03 spenta a 3,18 letti (media sotto carico), 3,14 a riposo subito dopo (sotto carico era piu' bassa, ~3,10).
 * Tabella (lettura gia' tarata -> multimetro), interpolata a tratti (6 punti del 07/12, 3,10-3,64 V veri); sotto il primo punto e sopra l'ultimo vale la
 * differenza del punto estremo. Si aggiunge un punto per ogni lettura di Daniele (stesso istante, scheda ferma). */
static const float L02_BATT_TAB[][2] = {      /* lettura tarata (1,025*x+0,01) -> multimetro di Daniele, 07/12 */
    {3.180f, 3.100f},          /* 11:03 spenta dalla protezione (3,14 a riposo subito dopo: sotto carico ~3,10) */
    {3.2925f, 3.220f},         /* 10:51 3,29 -> 3,23 e 10:53 3,295 -> 3,21 */
    {3.589f, 3.485f},          /* 11:33 multimetro 3,48-3,49 */
    {3.626f, 3.520f},          /* 11:44 multimetro 3,52 */
    {3.672f, 3.580f},          /* 12:07 multimetro 3,58 */
    {3.7275f, 3.640f},         /* 12:34 multimetro 3,64 */
};                             /* sopra: stessa differenza dell'ultimo punto (-0,09). Il punto del 25/11 (4,16 = 4,16) tolto:
                                * non torna con le letture di oggi. Si aggiungono i punti a 3,9 e 4,1 quando Daniele li da'. */
#define L02_BATT_TAB_N ((int)(sizeof(L02_BATT_TAB) / sizeof(L02_BATT_TAB[0])))

static inline float l02_batt_multimetro(float v)
{
    if (isnan(v) || v < L02_BATT_ASSENTE_V) return v;
    if (v <= L02_BATT_TAB[0][0]) return v + (L02_BATT_TAB[0][1] - L02_BATT_TAB[0][0]);
    for (int k = 1; k < L02_BATT_TAB_N; k++) {
        if (v <= L02_BATT_TAB[k][0]) {
            float f = (v - L02_BATT_TAB[k - 1][0]) / (L02_BATT_TAB[k][0] - L02_BATT_TAB[k - 1][0]);
            return L02_BATT_TAB[k - 1][1] + f * (L02_BATT_TAB[k][1] - L02_BATT_TAB[k - 1][1]);
        }
    }
    return v + (L02_BATT_TAB[L02_BATT_TAB_N - 1][1] - L02_BATT_TAB[L02_BATT_TAB_N - 1][0]);
}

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

/* risveglio a tempo da spenta per batteria: tensioni vere (gia' tarate e corrette). true = riparti (avvio normale completo).
 * Riparte se almeno L02_BATT_RICONTROLLO_FILA letture valide consecutive sono >= L02_BATT_START_V, o se nessuna lettura e'
 * valida (batteria non leggibile = come l'avvio di oggi: si parte e si segnala). *media = media delle valide (-1 se nessuna). */
static inline bool l02_batt_riparti(const float *v, int n, float *media)
{
    float s = 0; int k = 0, fila = 0, max_fila = 0;
    for (int j = 0; j < n; j++) {
        if (l02_batt_valida(v[j])) { s += v[j]; k++; }
        fila = (l02_batt_valida(v[j]) && v[j] >= L02_BATT_START_V) ? fila + 1 : 0;
        if (fila > max_fila) max_fila = fila;
    }
    if (media) *media = k ? s / k : -1.0f;
    return k == 0 || max_fila >= L02_BATT_RICONTROLLO_FILA;
}
