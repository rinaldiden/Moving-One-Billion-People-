/* esp-sdr dentro esp_hosted sul C6 della JC (logger03/04). 22/12/2026, GPL-3.0 come esp-sdr.
 *
 * Il trasporto di esp-sdr (burst_serial.c: UART/USB) è sostituito dal canale peer data di esp_hosted:
 * le righe arrivano dal P4 (MSG_IN), risposte e raffiche tornano al P4 (MSG_OUT) a pezzi da 4 KB.
 * Guardie, nella struttura:
 *  - solo i comandi di ricezione passano (permesso()); GPIO, SPEC, anello e baud no: i GPIO del C6 sulla JC
 *    sono l'SDIO verso il P4, e il blocco 0x40820000 del modo continuo qui non è riservato.
 *  - la radio passa a esp-sdr solo col Wi-Fi in modo NULL (il P4 ha staccato la stazione): mai sotto un
 *    collegamento vivo. Si torna al Wi-Fi solo col reset del C6 dal P4 (GPIO54): stato radio sempre pulito.
 *  - burst_serial_port() dice UART: anche se SPEC passasse, receiver.c rifiuta il modo continuo su UART. */
#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/stream_buffer.h"
#include "freertos/task.h"
#include "esp_log.h"
#include "esp_wifi.h"
#include "esp_heap_caps.h"
#include "burst_serial.h"
#include "burst_gpio.h"
#include "spectrum.h"
#include "ring_capture.h"
#include "esp_sdr_hosted.h"

static const char *TAG = "sdr_hosted";
static StreamBufferHandle_t s_in;
static esp_sdr_hosted_send_fn s_send;
static uint8_t s_out[4096];
static size_t s_used;
static bool s_sdr;

extern void esp_sdr_hosted_serve(void);

static void su_msg(uint32_t id, const uint8_t *d, size_t n, void *ctx)
{
    (void)id; (void)ctx;
    if (xStreamBufferSend(s_in, d, n, 0) != n) ESP_LOGW(TAG, "comando perso (%u byte)", (unsigned)n);
}

static bool svuota(void)
{
    if (!s_used) return true;
    esp_err_t r = ESP_ERR_NO_MEM;
    for (int i = 0; i < 50 && (r = s_send(ESP_SDR_HOSTED_MSG_OUT, s_out, s_used)) == ESP_ERR_NO_MEM; i++)
        vTaskDelay(pdMS_TO_TICKS(2));
    s_used = 0;
    vTaskDelay(1);                       /* passo: la coda degli eventi RPC verso il P4 non si riempie */
    return r == ESP_OK;
}

/* --- trasporto di esp-sdr (burst_serial.h) --- */
void burst_serial_init(void) {}
burst_serial_port_t burst_serial_port(void) { return BURST_SERIAL_UART; }
unsigned burst_serial_baud(void) { return 2000000; }
bool burst_serial_stop_requested(void) { return false; }

bool burst_serial_send(const void *data, size_t size)
{
    const uint8_t *p = data;
    while (size) {
        size_t k = sizeof(s_out) - s_used;
        if (k > size) k = size;
        memcpy(s_out + s_used, p, k);
        s_used += k;
        p += k;
        size -= k;
        if (s_used == sizeof(s_out) && !svuota()) return false;
    }
    return true;
}

size_t burst_serial_try_send(const void *data, size_t size) { return burst_serial_send(data, size) ? size : 0; }

int burst_serial_poll_line(char *line, size_t capacity) { (void)line; (void)capacity; return 0; }

/* --- pezzi di esp-sdr che qui non servono e non devono girare --- */
bool burst_gpio_command(const char *line) { (void)line; return false; }
bool spectrum_command(const char *line, unsigned f, spectrum_acquire_fn acq)
{
    (void)line; (void)f; (void)acq;
    return false;
}
void ring_capture_init(void) {}
unsigned ring_capture_rate_hz(unsigned rate) { (void)rate; return 0; }   /* -> "ERR spec_args", nessuna cattura */
void ring_capture_run(const ring_config_t *cfg, ring_result_t *r) { (void)cfg; memset(r, 0, sizeof(*r)); }

static bool permesso(const char *l)
{
    static const char *const ok[] = {"SYNC ", "INFO", "CAPS", "VERSION?", "TRANSPORT?", "LIMITS?", "RANGE?",
                                     "FREQ ", "GAIN ", "GAIN?", "BANDWIDTH ", "ALPF", "CAP16 ", "CAP20 ", NULL};
    for (int i = 0; ok[i]; i++)
        if (!strncmp(l, ok[i], strlen(ok[i]))) return true;
    return false;
}

static bool entra(void)
{
    wifi_mode_t m;
    if (esp_wifi_get_mode(&m) != ESP_OK || m != WIFI_MODE_NULL) return false;
    esp_wifi_set_ps(WIFI_PS_NONE);
    if (esp_wifi_set_promiscuous(true) != ESP_OK) return false;
    if (esp_wifi_set_channel(1, WIFI_SECOND_CHAN_NONE) != ESP_OK) return false;
    ESP_LOGW(TAG, "radio a esp-sdr (torna al Wi-Fi col reset del C6)");
    return true;
}

static void rispondi(const char *s)
{
    burst_serial_send(s, strlen(s));
    svuota();
}

static void (*s_handle)(char *line);

void burst_serial_serve(void (*handle)(char *line))
{
    char line[128];
    size_t used = 0;
    bool troppo = false;
    for (;;) {
        uint8_t c;
        if (xStreamBufferReceive(s_in, &c, 1, portMAX_DELAY) != 1) continue;
        if (c == '\r') continue;
        if (c != '\n') {
            if (used < sizeof(line) - 1) line[used++] = (char)c;
            else troppo = true;
            continue;
        }
        line[used] = '\0';
        used = 0;
        if (troppo) { troppo = false; rispondi("ERR command_length\n"); continue; }
        if (!line[0]) continue;
        if (!strcmp(line, "RELEASE")) { rispondi("OK\n"); continue; }
        if (!strcmp(line, "HEAP?")) {            /* memoria libera del C6 col blocco della cattura riservato */
            char h[80];
            snprintf(h, sizeof(h), "HEAP %u %u %u\n", (unsigned)esp_get_free_heap_size(),
                     (unsigned)esp_get_minimum_free_heap_size(),
                     (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_8BIT));
            rispondi(h);
            continue;
        }
        if (!permesso(line)) { rispondi("ERR non_qui\n"); continue; }
        if (!s_sdr && strncmp(line, "SYNC ", 5) && strcmp(line, "INFO")) {
            if (!entra()) { rispondi("ERR wifi_attivo\n"); continue; }
            s_sdr = true;
        }
        handle(line);
        svuota();
    }
}

static void servi(void *arg)
{
    (void)arg;
    esp_sdr_hosted_serve();
}

esp_err_t esp_sdr_hosted_start(esp_sdr_hosted_register_fn reg, esp_sdr_hosted_send_fn send)
{
    static StaticStreamBuffer_t sb;
    static uint8_t sb_mem[512];
    static StackType_t stack[6144 / sizeof(StackType_t)];   /* in .bss, fuori dal blocco della cattura */
    static StaticTask_t tcb;
    s_send = send;
    s_in = xStreamBufferCreateStatic(sizeof(sb_mem) - 1, 1, sb_mem, &sb);
    esp_err_t r = reg(ESP_SDR_HOSTED_MSG_IN, su_msg, NULL);
    if (r != ESP_OK) return r;
    xTaskCreateStatic(servi, "sdr_hosted", sizeof(stack) / sizeof(StackType_t), NULL, 4, stack, &tcb);
    return ESP_OK;
}
