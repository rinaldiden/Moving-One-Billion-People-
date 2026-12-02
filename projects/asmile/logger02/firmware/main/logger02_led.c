/* A: LED RGB KY-016 (catodo comune) che respira col colore della batteria (Daniele 26/11/2026, logger02_led_logic.h).
 * Tre canali LEDC (timer 3, canali 5-7: lontani da quelli che userebbe l'XCLK di una camera SPI, qui non usata),
 * 4 kHz 13 bit, aggiornati a 50 Hz. Pin in logger02.h (L02_PIN_LED_*), cablaggio in ../../logger/hw3/PIN_logger002.md.
 * Tensione: logger02_batteria_media_v() (vera, tarata 1,025*lettura+0,01, media mobile delle ultime 5 letture, 1 al secondo).
 * Sonno: logger02_led_spegni() da spegni_periferiche(); poi logger02_led_tieni_spento(): pin a massa e TENUTI (02/12, Daniele:
 * «il rosso che vedo dal led quando e' in sleep perche'? deve essere spento»: lasciati liberi in deep sleep il GPIO33 del
 * rosso non stava a zero e il LED restava rosso). Si liberano solo in logger02_led_start(). */
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/ledc.h"
#include "driver/gpio.h"
#include "esp_timer.h"
#include "esp_log.h"
#include "logger02.h"
#include "logger02_led_logic.h"

static const char *TAG = "led";

#define LED_TIMER   LEDC_TIMER_3
#define LED_MODO    LEDC_LOW_SPEED_MODE
#define LED_BIT     LEDC_TIMER_13_BIT
#define LED_PIENO   ((1 << 13) - 1)

static const int s_pin[3] = {L02_PIN_LED_R, L02_PIN_LED_G, L02_PIN_LED_B};
static const ledc_channel_t s_ch[3] = {LEDC_CHANNEL_5, LEDC_CHANNEL_6, LEDC_CHANNEL_7};
static volatile bool s_acceso;
static volatile l02_led_colore_t s_colore = L02_LED_SPENTO;

static void led_task(void *arg)
{
    TickType_t t0 = xTaskGetTickCount();
    while (s_acceso) {
        vTaskDelayUntil(&t0, pdMS_TO_TICKS(20));
        uint32_t ms = (uint32_t)(esp_timer_get_time() / 1000);
        bool fisso = false;
        int cc = logger02_carica_led(&fisso);       /* 02/12: in carica lampeggio col colore del livello, piena = verde fisso */
        float rgb[3];
        if (cc >= 0) {
            s_colore = (l02_led_colore_t)cc;
            l02_led_rgb(s_colore, fisso ? 1.0f : l02_led_lampeggio(ms), rgb);
        } else {
            s_colore = l02_led_colore(s_colore, logger02_batteria_media_v());
            l02_led_rgb(s_colore, l02_led_respiro(ms), rgb);
        }
        for (int k = 0; k < 3 && s_acceso; k++) {
            ledc_set_duty(LED_MODO, s_ch[k], (uint32_t)(rgb[k] * LED_PIENO));
            ledc_update_duty(LED_MODO, s_ch[k]);
        }
    }
    vTaskDelete(NULL);
}

void logger02_led_start(void)
{
    if (!logger02_ruolo()->is_a || s_acceso) return;
    for (int k = 0; k < 3; k++) gpio_hold_dis(s_pin[k]);   /* tenuti a massa dal sonno */
    ledc_timer_config_t tc = {.speed_mode = LED_MODO, .duty_resolution = LED_BIT, .timer_num = LED_TIMER,
                              .freq_hz = 4000, .clk_cfg = LEDC_AUTO_CLK};
    if (ledc_timer_config(&tc) != ESP_OK) { ESP_LOGW(TAG, "timer LEDC non configurato: LED spento"); return; }
    for (int k = 0; k < 3; k++) {
        ledc_channel_config_t cc = {.gpio_num = s_pin[k], .speed_mode = LED_MODO, .channel = s_ch[k],
                                    .timer_sel = LED_TIMER, .duty = 0, .hpoint = 0};
        if (ledc_channel_config(&cc) != ESP_OK) { ESP_LOGW(TAG, "canale LED %d non configurato: LED spento", k); return; }
    }
    s_acceso = true;
    xTaskCreatePinnedToCore(led_task, "led", 3072, NULL, 3, NULL, 1);   /* priorita' bassa: e' solo una luce */
    ESP_LOGI(TAG, "LED batteria: respiro %u ms, verde >= %.1f V, arancione >= %.1f V, sotto rosso",
             L02_LED_RESPIRO_MS, L02_LED_VERDE_V, L02_LED_ARANCIO_V);
}

void logger02_led_spegni(void)
{
    if (!s_acceso) return;
    s_acceso = false;
    for (int k = 0; k < 3; k++) ledc_stop(LED_MODO, s_ch[k], 0);   /* uscita bassa = LED spento */
    s_colore = L02_LED_SPENTO;
}

void logger02_led_tieni_spento(void)
{
    if (!logger02_ruolo()->is_a) return;
    for (int k = 0; k < 3; k++) {
        gpio_hold_dis(s_pin[k]);
        gpio_config_t c = {.pin_bit_mask = 1ULL << s_pin[k], .mode = GPIO_MODE_OUTPUT, .pull_up_en = 0, .pull_down_en = 1,
                           .intr_type = GPIO_INTR_DISABLE};   /* GPIO normale (stacca il segnale LEDC), a massa */
        gpio_config(&c);
        gpio_set_level(s_pin[k], 0);
        gpio_hold_en(s_pin[k]);
    }
}

const char *logger02_led_stato(void)
{
    return l02_led_nome(s_colore);
}
