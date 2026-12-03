/*
 * logger02_cane.c — cane da guardia hardware: il RWDT del dominio LP, che conta anche nel deep sleep.
 *
 * 02/12, Daniele: «l'ho dovuto resettare da bottone altrimenti non si accendeva ... a scuoterlo non partiva ... non deve
 * piu' capitare». La A era andata a dormire pulita alle 18:12; alle 18:42 scosse forti e niente, solo il reset l'ha
 * ripresa. Bloccata nel sonno o in un risveglio a tempo, e nessuno la riprendeva: il task WDT avvisa e basta
 * (CONFIG_ESP_TASK_WDT_PANIC spento) e il RWDT del bootloader lo spegne l'avvio.
 *
 *   avvio            90 s per arrivare a "pronto" (il risveglio a tempo della carica sta dentro), poi un task lo nutre
 *                    ogni 5 s: se si pianta tutto per 60 s, riavvio
 *   logger02_dormi   il task smette di nutrire: 120 s per arrivare al deep sleep (dentro c'e' l'attesa del formato SD)
 *   deep sleep A     300 s; i risvegli a tempo (ogni 120 s) lo riarmano. Se non si sveglia piu': riavvio entro 5 minuti
 *   deep sleep B     spento: la sveglia la A col filo WAKE
 *   modo carica      60 s, nutrito a ogni giro del ciclo
 *
 * Stadio 0 riavvio di sistema (la RTC resta: dove era e il passo del sonno sopravvivono), stadio 1 dopo 10 s riavvio
 * completo se il primo non basta. Al riavvio dopo, una riga nel registro errori dice dove era e quanti risvegli a tempo.
 */
#include <stdbool.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_attr.h"
#include "esp_log.h"
#include "esp_sleep.h"
#include "esp_system.h"
#include "hal/wdt_hal.h"
#include "hal/rwdt_ll.h"
#include "hal/pmu_ll.h"
#include "driver/rtc_io.h"
#include "soc/rtc.h"
#include "logger02.h"

#define CANE_MAGIC 0xCA9Eu
#define CANE_SVEGLIO_S 60
#define CANE_AVVIO_S 90
#define CANE_VERSO_SONNO_S 120
#define CANE_SONNO_S 300            /* > 2 risvegli a tempo da 120 s */
#define CANE_CARICA_S 60

RTC_NOINIT_ATTR static uint32_t s_dove;      /* CANE_MAGIC<<16 | dove era all'ultimo armo */
RTC_NOINIT_ATTR static uint32_t s_sveglie;   /* CANE_MAGIC<<16 | risvegli a tempo dall'ultimo avvio vero */
static uint32_t s_dove_prima, s_sveglie_prima;
static volatile bool s_nutri;
static const char *TAG = "cane";
static const char *const s_nomi[] = {"?", "avvio", "verso il sonno", "deep sleep", "modo carica", "sveglio"};

static void arma(uint32_t s, uint32_t dove)
{
    wdt_hal_context_t c = RWDT_HAL_CONTEXT_DEFAULT();
    uint32_t hz = rtc_clk_slow_freq_get_hz();
    wdt_hal_init(&c, WDT_RWDT, 0, false);
    wdt_hal_write_protect_disable(&c);
    wdt_hal_config_stage(&c, WDT_STAGE0, s * hz, WDT_STAGE_ACTION_RESET_SYSTEM);
    wdt_hal_config_stage(&c, WDT_STAGE1, 10 * hz, WDT_STAGE_ACTION_RESET_RTC);
    rwdt_ll_set_pause_in_sleep_en(c.rwdt_dev, false);   /* wdt_hal_init lo mette in pausa nel sonno: qui deve contare */
    /* 03/12: e anche il PMU lo mette in pausa nel sonno (dig_pause_wdt = 1 di default, pmu_param.c). Prova del 02/12 senza
     * questo: 3 minuti in deep sleep e nessun riavvio */
    pmu_ll_hp_set_pause_watchdog(&PMU, PMU_MODE_HP_SLEEP, false);
    wdt_hal_enable(&c);
    wdt_hal_write_protect_enable(&c);
    s_dove = (CANE_MAGIC << 16) | dove;
}

static void spegni(void)
{
    wdt_hal_context_t c = RWDT_HAL_CONTEXT_DEFAULT();
    wdt_hal_write_protect_disable(&c);
    wdt_hal_disable(&c);
    wdt_hal_write_protect_enable(&c);
}

void logger02_cane_nutri(void)
{
    wdt_hal_context_t c = RWDT_HAL_CONTEXT_DEFAULT();
    wdt_hal_write_protect_disable(&c);
    wdt_hal_feed(&c);
    wdt_hal_write_protect_enable(&c);
}

void logger02_cane_avvio(void)
{
    s_dove_prima = s_dove;
    s_sveglie_prima = s_sveglie;
    arma(CANE_AVVIO_S, 1);
}

void logger02_cane_sveglia_a_tempo(void)
{
    uint32_t n = (s_sveglie >> 16) == CANE_MAGIC ? (s_sveglie & 0xFFFF) : 0;
    if (n < 0xFFFF) n++;
    s_sveglie = (CANE_MAGIC << 16) | n;
}

void logger02_cane_carica(void)
{
    arma(CANE_CARICA_S, 4);
}

static void cane_task(void *arg)
{
    while (1) {
        if (s_nutri) logger02_cane_nutri();
        vTaskDelay(pdMS_TO_TICKS(5000));
    }
}

void logger02_cane_pronto(void)
{
    esp_reset_reason_t r = esp_reset_reason();
    uint32_t dove = (s_dove_prima >> 16) == CANE_MAGIC ? (s_dove_prima & 0xFFFF) : 0;
    uint32_t n = (s_sveglie_prima >> 16) == CANE_MAGIC ? (s_sveglie_prima & 0xFFFF) : 0;
    if (dove >= sizeof(s_nomi) / sizeof(s_nomi[0])) dove = 0;
    if (r == ESP_RST_WDT || r == ESP_RST_INT_WDT || r == ESP_RST_TASK_WDT)
        ESP_LOGE(TAG, "RIAVVIO DAL CANE DA GUARDIA (riavvio %d): era in \"%s\", %lu risvegli a tempo nel sonno",
                 (int)r, s_nomi[dove], (unsigned long)n);
    else
        ESP_LOGW(TAG, "avvio (riavvio %d, risveglio %d): prima era in \"%s\", %lu risvegli a tempo nel sonno",
                 (int)r, (int)esp_sleep_get_wakeup_cause(), s_nomi[dove], (unsigned long)n);
    s_sveglie = CANE_MAGIC << 16;
    arma(CANE_SVEGLIO_S, 5);
    s_nutri = true;
    xTaskCreate(cane_task, "cane", 2048, NULL, 1, NULL);   /* priorita' 1: se non gira neanche lui, il sistema e' piantato */
}

void logger02_cane_verso_sonno(void)
{
    s_nutri = false;
    arma(CANE_VERSO_SONNO_S, 2);
}

void logger02_cane_dormi(void)
{
    s_nutri = false;
    if (!logger02_ruolo()->is_a) { spegni(); s_dove = (CANE_MAGIC << 16) | 3; return; }
    arma(g_dormi_prova_s ? g_dormi_prova_s + CANE_SONNO_S : CANE_SONNO_S, 3);
}

void logger02_cane_prova(int sonno)
{
    ESP_LOGW(TAG, "prova del cane: %s", sonno ? "deep sleep, il cane deve riavviarlo in 30 s (sveglia di scorta a 120 s)" :
                                               "nessuno lo nutre piu', deve ripartire da solo in 30 s");
    vTaskDelay(pdMS_TO_TICKS(500));
    s_nutri = false;
    arma(30, sonno ? 3 : 5);
    if (sonno) {                         /* 03/12: mai piu' senza sveglie (02/12 restato morto fino al reset) */
        logger02_led_tieni_spento();
        esp_sleep_disable_wakeup_source(ESP_SLEEP_WAKEUP_ALL);
        rtc_gpio_pulldown_en(L02_PIN_IMU_INT);
        esp_sleep_enable_ext1_wakeup_io(1ULL << L02_PIN_IMU_INT, ESP_EXT1_WAKEUP_ANY_HIGH);
        esp_sleep_enable_timer_wakeup(120ULL * 1000000ULL);
        esp_deep_sleep_start();
    }
    while (1) vTaskDelay(portMAX_DELAY);     /* come un blocco: il resto gira, ma il cane non e' piu' nutrito */
}
