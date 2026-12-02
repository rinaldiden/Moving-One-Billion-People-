/* A: batteria in carica vista dalla tensione (Daniele 02/12/2026, logica in logger02_carica_logic.h).
 * Dormendo la A si sveglia a tempo ogni L02_CARICA_PASSO_S: logger02_carica_risveglio(), PRIMA di tutto in app_main, legge la
 * tensione a riposo e, se non e' in carica, torna a dormire subito (pin ancora tenuti dal sonno: C6, SD, PHY, audio spenti;
 * niente camere, wifi, saluto, B). In carica: modo carica = solo LED (lampeggio 1 s col colore del livello, verde fisso a
 * piena) finche' il cavo si stacca o la carica finisce, poi di nuovo a dormire. Movimento (INT dell'IMU) = avvio normale.
 * Registro: l'ultima carica (inizio, fine, come e' finita) resta in memoria RTC e va nel registro errori al prossimo avvio
 * normale + /api/stato imu.ultima_carica (REGOLA decisioni registrate e ispezionabili). */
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
RTC_DATA_ATTR static struct { uint32_t magic; float v_inizio, v_fine; uint32_t durata_s; uint8_t esito; } s_ultima;

static l02_carica_sveglia_t s_c;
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
    esp_sleep_disable_wakeup_source(ESP_SLEEP_WAKEUP_ALL);
    rtc_gpio_pulldown_en(L02_PIN_IMU_INT);
    esp_sleep_enable_ext1_wakeup_io(1ULL << L02_PIN_IMU_INT, ESP_EXT1_WAKEUP_ANY_HIGH);   /* IMU ancora armata dal sonno */
    esp_sleep_enable_timer_wakeup((uint64_t)L02_CARICA_PASSO_S * 1000000ULL);
    esp_deep_sleep_start();
}

static void registra_fine(int esito)
{
    s_ultima.magic = CARICA_MAGIC;
    s_ultima.v_fine = s_c.ultimo;
    s_ultima.durata_s = s_c.t_s;
    s_ultima.esito = (uint8_t)esito;
}

static void modo_carica(float v0)
{
    s_magic = 0;
    s_ultima.magic = CARICA_MAGIC; s_ultima.v_inizio = v0; s_ultima.v_fine = v0; s_ultima.durata_s = 0; s_ultima.esito = 0xFF;
    l02_carica_sveglia_azzera(&s_c);
    rtc_gpio_init(L02_PIN_IMU_INT);                    /* INT dell'IMU letto qui mentre si carica (movimento = avvio normale) */
    rtc_gpio_set_direction(L02_PIN_IMU_INT, RTC_GPIO_MODE_INPUT_ONLY);
    rtc_gpio_pulldown_en(L02_PIN_IMU_INT);
    s_in_carica = true;
    logger02_led_start();
    ESP_LOGI(TAG, "in carica (%.3f V a riposo): solo LED", v0);
    while (1) {
        vTaskDelay(pdMS_TO_TICKS(1000));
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
    esp_ota_img_states_t st;                           /* immagine OTA da confermare: avvio normale, mai interferire */
    if (esp_ota_get_state_partition(esp_ota_get_running_partition(), &st) == ESP_OK && st == ESP_OTA_IMG_PENDING_VERIFY) return;
    if (!logger02_ruolo()->is_a) return;
    float v = logger02_batteria_riposo_v(16);
    s_ultimo_campione_us = esp_rtc_get_time_us();
    if (l02_carica_sonno(&s_sonno, v, L02_CARICA_PASSO_S)) modo_carica(v);   /* non ritorna */
    ridormi();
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
    esp_sleep_enable_timer_wakeup((uint64_t)L02_CARICA_PASSO_S * 1000000ULL);
}

int logger02_carica_led(bool *fisso)
{
    if (!s_in_carica) return -1;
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
