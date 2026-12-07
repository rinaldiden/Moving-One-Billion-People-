/* A: batteria in carica vista dalla tensione (Daniele 02/12/2026, logica in logger02_carica_logic.h).
 * 03/12: il risveglio a tempo nel sonno e' tolto (resta solo quello di 1 s col cavo visto da sveglio). Prima:
 * dormendo la A si svegliava a tempo ogni L02_CARICA_PASSO_S: logger02_carica_risveglio(), PRIMA di tutto in app_main, legge la
 * tensione a riposo e, se non e' in carica, torna a dormire subito (pin ancora tenuti dal sonno: C6, SD, PHY, audio spenti;
 * niente camere, wifi, saluto, B). In carica: modo carica = solo LED (lampeggio 1 s col colore del livello, verde fisso a
 * piena) finche' il cavo si stacca o la carica finisce, poi di nuovo a dormire. Movimento (INT dell'IMU) = avvio normale.
 * Registro: l'ultima carica (inizio, fine, come e' finita) resta in memoria RTC e va nel registro errori al prossimo avvio
 * normale + /api/stato imu.ultima_carica (REGOLA decisioni registrate e ispezionabili).
 * 02/12 pomeriggio: carica vista anche da SVEGLIO (logger02_carica_desta, chiamata dall'IMU una volta al secondo): il LED
 * lampeggia subito (verde fisso se la batteria era gia' piena); al sonno la A non dorme davvero ma passa al modo carica
 * dopo 1 s (s_forza), cosi' il caricatore gia' attaccato non si perde. Stato in /api/stato imu.in_carica. */
#include <stdio.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_sleep.h"
#include "esp_attr.h"
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_system.h"
#include "driver/rtc_io.h"
#include "esp_rtc_time.h"
#include "logger02.h"
#include "logger02_carica_logic.h"

static const char *TAG = "carica";

#define CARICA_MAGIC   0xCA21C0DEu
#define TENUTA_MAX_US  (15LL * 60 * 1000000)   /* v_prec del sonno di prima vale se la A e' stata sveglia meno di 15 min */

RTC_DATA_ATTR static uint32_t s_magic;          /* il sonno l'ha armato logger02_carica_arma_sonno (A) */
RTC_DATA_ATTR static l02_carica_sonno_t s_sonno;
RTC_DATA_ATTR static int64_t s_ultimo_campione_us;   /* orologio RTC (sopravvive al deep sleep) */
RTC_DATA_ATTR static uint32_t s_forza;          /* = CARICA_MAGIC: in carica vista da sveglio, al risveglio modo carica */
RTC_DATA_ATTR static uint8_t s_forza_piena;
RTC_DATA_ATTR static float s_forza_v;            /* ultimo blocco da sveglio col cavo (sotto carico: a riposo e' piu' alta) */
RTC_DATA_ATTR static uint8_t s_piena_col_cavo;   /* finita piena e cavo ancora li' (sopra 4,24): il giro dopo verde fisso subito */
RTC_DATA_ATTR static struct { uint32_t magic; float v_inizio, v_fine; uint32_t durata_s; uint8_t esito; } s_ultima;

static l02_carica_sveglia_t s_c;
static l02_carica_desta_t s_desta;
static bool s_desta_ok;
static volatile bool s_in_carica;
static char s_json[96] = "nessuna";

static const char *esito_nome(int e)
{
    return e == L02_CARICA_DORMI_STACCATA ? "cavo staccato" : e == L02_CARICA_DORMI_PIENA ? "piena" :
           e == L02_CARICA_DORMI_TETTO ? "tetto 10 h" : "movimento";
}

static void ridormi(void)
{
    s_magic = CARICA_MAGIC;
    logger02_led_tieni_spento();                       /* dopo il modo carica: LED a massa anche dormendo */
    esp_sleep_disable_wakeup_source(ESP_SLEEP_WAKEUP_ALL);
    rtc_gpio_pulldown_en(L02_PIN_IMU_INT);
    esp_sleep_enable_ext1_wakeup_io(1ULL << L02_PIN_IMU_INT, ESP_EXT1_WAKEUP_ANY_HIGH);   /* IMU ancora armata dal sonno */
    logger02_cane_dormi();
    esp_deep_sleep_start();
}

static void registra_fine(int esito)
{
    s_piena_col_cavo = esito == L02_CARICA_DORMI_PIENA;
    s_ultima.magic = CARICA_MAGIC;
    s_ultima.v_fine = s_c.ultimo;
    s_ultima.durata_s = s_c.t_s;
    s_ultima.esito = (uint8_t)esito;
}

static void modo_carica(float v0, bool piena)
{
    s_magic = 0;
    s_ultima.magic = CARICA_MAGIC; s_ultima.v_inizio = v0; s_ultima.v_fine = v0; s_ultima.durata_s = 0; s_ultima.esito = 0xFF;
    l02_carica_sveglia_azzera(&s_c);
    if (piena) { s_c.stato = L02_CARICA_PIENA; s_c.piena_da_s = s_c.t_s; }   /* gia' piena prima del cavo: verde fisso subito */
    rtc_gpio_init(L02_PIN_IMU_INT);                    /* INT dell'IMU letto qui mentre si carica (movimento = avvio normale) */
    rtc_gpio_set_direction(L02_PIN_IMU_INT, RTC_GPIO_MODE_INPUT_ONLY);
    rtc_gpio_pulldown_en(L02_PIN_IMU_INT);
    s_in_carica = true;
    logger02_cane_carica();
    logger02_led_start();
    ESP_LOGI(TAG, "in carica (%.3f V a riposo%s): solo LED", v0, piena ? ", gia' piena" : "");
    while (1) {
        vTaskDelay(pdMS_TO_TICKS(1000));
        logger02_cane_nutri();
        if (rtc_gpio_get_level(L02_PIN_IMU_INT)) {          /* la bici si muove: avvio normale (cavo staccato e via) */
            registra_fine(0xFE);
            s_in_carica = false;
            logger02_led_spegni();
            esp_restart();
        }
        l02_carica_esito_t e = l02_carica_sveglia(&s_c, logger02_batteria_riposo_v(4));
        if (e != L02_CARICA_CONTINUA) {
            registra_fine(e);
            s_in_carica = false;
            logger02_led_spegni();
            l02_carica_sonno_azzera(&s_sonno);
            s_ultimo_campione_us = 0;
            ridormi();
        }
    }
}

void logger02_carica_risveglio(void)
{
    if (esp_sleep_get_wakeup_cause() != ESP_SLEEP_WAKEUP_TIMER || s_magic != CARICA_MAGIC) { s_magic = 0; return; }
    s_magic = 0;
    logger02_cane_sveglia_a_tempo();
    esp_ota_img_states_t st;                           /* immagine OTA da confermare: avvio normale, mai interferire */
    if (esp_ota_get_state_partition(esp_ota_get_running_partition(), &st) == ESP_OK && st == ESP_OTA_IMG_PENDING_VERIFY) return;
    if (!logger02_ruolo()->is_a) return;
    float v = logger02_batteria_riposo_v(16);
    s_ultimo_campione_us = esp_rtc_get_time_us();
    if (s_forza == CARICA_MAGIC) {                     /* in carica vista da sveglio un secondo fa */
        s_forza = 0;
        /* cavo ancora li': a riposo col caricatore la tensione non scende sotto quella vista sotto carico. Staccato proprio
         * nell'ultimo secondo = piu' bassa -> sonno normale (se no il modo carica non vedrebbe mai lo stacco) */
        if (l02_carica_valida(v) && v >= s_forza_v - 0.010f) modo_carica(v, s_forza_piena || s_piena_col_cavo);   /* non ritorna */
        l02_carica_sonno_azzera(&s_sonno);
    }
    if (!l02_carica_valida(v) || v < L02_CARICA_ASSOLUTA_V) s_piena_col_cavo = 0;   /* sotto 4,24 a riposo: cavo tolto */
    float prima = s_sonno.v_prec;
    if (l02_carica_sonno(&s_sonno, v, L02_CARICA_PASSO_S))
        modo_carica(v, s_piena_col_cavo || (prima >= L02_CARICA_PIENA_SUBITO_V && prima < L02_CARICA_ASSOLUTA_V));   /* non ritorna */
    ridormi();
}

/* 07/12: spenta per batteria = il risveglio a tempo e' quello della batteria, mai il modo carica */
void logger02_carica_disarma(void)
{
    s_magic = 0;
    s_forza = 0;
}

void logger02_carica_arma_sonno(void)
{
    if (!logger02_ruolo()->is_a || g_dormi_prova_s) return;
    /* sveglia da poco (cavo attaccato toccando la scatola = IMU = avvio normale): tengo la tensione del sonno di prima,
     * cosi' il salto del caricatore si vede al primo risveglio. Sveglia a lungo: si riparte da zero. */
    if (!s_ultimo_campione_us || s_sonno.v_prec < 0 || esp_rtc_get_time_us() - s_ultimo_campione_us > TENUTA_MAX_US)
        l02_carica_sonno_azzera(&s_sonno);
    else { s_sonno.dorme_s = 0; s_sonno.salite = 0; }
    s_magic = CARICA_MAGIC;
    if (s_desta_ok && s_desta.in_carica) {             /* cavo attaccato da sveglio: modo carica fra 1 s */
        s_forza = CARICA_MAGIC; s_forza_piena = s_desta.piena; s_forza_v = s_desta.ultimo;
        ESP_LOGW(TAG, "dormo col cavo attaccato (%.2f V): fra 1 s modo carica%s", s_desta.ultimo, s_desta.piena ? " (piena)" : "");
        esp_sleep_enable_timer_wakeup(1000000ULL);
        return;
    }
    s_forza = 0;
    /* 03/12, Daniele: «semplice semplice»: niente risveglio a tempo ogni 120 s nel sonno. E' il pezzo nuovo del 02/12 che
     * girava dormendo (crash 11:54, blocco 18:12). Il cavo si attacca toccando la scatola: l'IMU la sveglia e la carica la
     * vede da sveglia (logger02_carica_desta). Dorme e si sveglia solo con l'IMU, come prima del 02/12 */
}

void logger02_carica_desta(float v, int carico)
{
    if (!logger02_ruolo()->is_a) return;
    if (!s_desta_ok) { l02_carica_desta_azzera(&s_desta); s_desta_ok = true; }
    if (l02_carica_desta(&s_desta, v, carico)) {       /* REGOLA decisioni registrate: ogni cambio nel registro errori */
        if (s_desta.in_carica) ESP_LOGW(TAG, "in carica vista da sveglio: %.2f -> %.2f V%s", s_desta.v_prima, s_desta.ultimo,
                                        s_desta.piena ? " (gia' piena: verde fisso)" : "");
        else ESP_LOGW(TAG, "cavo staccato da sveglio (%.2f V)", s_desta.ultimo);
    }
}

const char *logger02_carica_desta_nome(void)
{
    if (!s_desta_ok || !s_desta.in_carica) return "no";
    return s_desta.piena ? "si, piena" : "si";
}

int logger02_carica_led(bool *fisso)
{
    if (!s_in_carica) return s_desta_ok ? l02_carica_desta_colore(&s_desta, fisso) : -1;   /* da sveglio */
    *fisso = s_c.stato == L02_CARICA_PIENA;
    return l02_carica_colore(&s_c);
}

void logger02_carica_registro(void)
{
    if (s_ultima.magic != CARICA_MAGIC) return;
    snprintf(s_json, sizeof(s_json), "%.2f -> %.2f V in %lu min, %s", s_ultima.v_inizio, s_ultima.v_fine,
             (unsigned long)(s_ultima.durata_s / 60), esito_nome(s_ultima.esito));
    ESP_LOGW(TAG, "ultima carica vista dormendo: %s", s_json);
    s_ultima.magic = 0;
}

const char *logger02_carica_json(void)
{
    return s_json;
}
