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
 *   deep sleep       spento (03/12: il PMU del P4 lo ferma nel sonno, e il sonno torna semplice: solo IMU)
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
#include "soc/rtc.h"
#include "nvs.h"
#include "logger02.h"

#define CANE_MAGIC 0xCA9Eu
#define CANE_SVEGLIO_S 60
#define CANE_AVVIO_S 90
#define CANE_VERSO_SONNO_S 120
#define CANE_CARICA_S 60

RTC_NOINIT_ATTR static uint32_t s_dove;      /* CANE_MAGIC<<16 | dove era all'ultimo armo */
RTC_NOINIT_ATTR static uint32_t s_sveglie;   /* CANE_MAGIC<<16 | risvegli a tempo dall'ultimo avvio vero */
static uint32_t s_dove_prima, s_sveglie_prima;
static volatile bool s_nutri;
static const char *TAG = "cane";
static const char *const s_nomi[] = {"?", "avvio", "verso il sonno", "deep sleep", "modo carica", "sveglio", "controllo batteria"};

/* 03/12, Daniele: «devi sapere il motivo per cui non si e' svegliata quando stava dormendo». Il reset da bottone cancella la
 * RTC (02/12: nessuna traccia), la flash no. Poche scritture a ogni sveglia, niente nel sonno. Al primo avvio dopo, la riga
 * nel registro dice dov'era: "dorme" = il tocco non l'ha svegliata; "svegliata"/"camera ok"/"rete ok" = piantata all'avvio */
static const char *const s_fasi[] = {"?", "dorme", "svegliata", "camera ok", "rete ok", "pronta"};
static uint8_t s_fase_prima;

void logger02_traccia(uint8_t fase)
{
    nvs_handle_t h;
    if (nvs_open("traccia", NVS_READWRITE, &h) != ESP_OK) return;
    nvs_set_u8(h, "fase", fase);
    nvs_commit(h);
    nvs_close(h);
}

static void arma(uint32_t s, uint32_t dove)
{
    wdt_hal_context_t c = RWDT_HAL_CONTEXT_DEFAULT();
    uint32_t hz = rtc_clk_slow_freq_get_hz();
    wdt_hal_init(&c, WDT_RWDT, 0, false);
    wdt_hal_write_protect_disable(&c);
    wdt_hal_config_stage(&c, WDT_STAGE0, s * hz, WDT_STAGE_ACTION_RESET_SYSTEM);
    wdt_hal_config_stage(&c, WDT_STAGE1, 10 * hz, WDT_STAGE_ACTION_RESET_RTC);
    rwdt_ll_set_pause_in_sleep_en(c.rwdt_dev, false);   /* wdt_hal_init lo mette in pausa nel sonno: qui deve contare */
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
    nvs_handle_t h;
    if (nvs_open("traccia", NVS_READONLY, &h) == ESP_OK) { nvs_get_u8(h, "fase", &s_fase_prima); nvs_close(h); }
    if (s_fase_prima >= sizeof(s_fasi) / sizeof(s_fasi[0])) s_fase_prima = 0;
    logger02_traccia(TRACCIA_SVEGLIATA);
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

/* 07/12: risveglio a tempo da spenta per batteria (logger02_batt_risveglio): 10 s per leggere la batteria e decidere, se si
 * pianta riavvio. Nessuna scrittura in flash qui (la traccia NVS la fa solo l'avvio vero). */
void logger02_cane_controllo_batt(void)
{
    arma(10, 6);
}

void logger02_cane_spegni_batt(void)
{
    spegni();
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
    bool da_sonno = r == ESP_RST_DEEPSLEEP;
    if (!da_sonno && s_fase_prima == TRACCIA_DORME)
        ESP_LOGE(TAG, "TRACCIA: dormiva e si e' riavviata senza svegliarsi dal sonno (riavvio %d): il tocco non l'aveva svegliata",
                 (int)r);
    else if (!da_sonno && s_fase_prima >= TRACCIA_SVEGLIATA && s_fase_prima < TRACCIA_PRONTA)
        ESP_LOGE(TAG, "TRACCIA: piantata all'avvio dopo \"%s\" (riavvio %d)", s_fasi[s_fase_prima], (int)r);
    else
        ESP_LOGW(TAG, "traccia prima di questo avvio: \"%s\"", s_fasi[s_fase_prima]);
    logger02_traccia(TRACCIA_PRONTA);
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
    spegni();                            /* 03/12: nel sonno niente cane (niente piu' risvegli a tempo che lo riarmino) */
    s_dove = (CANE_MAGIC << 16) | 3;
    logger02_traccia(TRACCIA_DORME);
}

void logger02_cane_prova(void)
{
    ESP_LOGW(TAG, "prova del cane: nessuno lo nutre piu', deve ripartire da solo in 30 s");
    vTaskDelay(pdMS_TO_TICKS(500));
    s_nutri = false;
    arma(30, 5);
    while (1) vTaskDelay(portMAX_DELAY);     /* come un blocco: il resto gira, ma il cane non e' piu' nutrito */
}
