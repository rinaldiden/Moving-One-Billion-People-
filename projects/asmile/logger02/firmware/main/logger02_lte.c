/* 22/12: scansione LTE col C6 della JC (logger03/04), solo ricezione — esp32/nomodem/c6/README.md.
 * Il C6 gira esp_hosted 2.13.1 con esp-sdr dentro (esp32/nomodem/c6/hosted): stesso Wi-Fi/BLE di sempre, più i
 * comandi di esp-sdr sul canale peer data (MSG_IN righe P4->C6, MSG_OUT risposte e raffiche C6->P4).
 * Il C6 ha due programmi (c6/hosted/modo_lte.c): il normale (Wi-Fi/BLE di sempre) e il "-lte" (esp-sdr, gira
 * solo durante la scansione). Una scansione (POST /lte_scan, solo A, solo a bici ferma):
 *   ruota BLE ferma -> LTE_MODO al C6 normale -> reset del C6: parte il -lte, Wi-Fi in modo NULL ->
 *   per ogni MHz n raffiche CAP16 da 16380 campioni a 16 MS/s, controllate col CRC, su SD in /sd/lte/ ->
 *   reset del C6 (GPIO54, come la rete di sicurezza): riparte il normale, Wi-Fi e BLE da zero.
 * La rete di sicurezza non conta il tempo della scansione (logger02_lte_in_corso()).
 * Il file si scarica con GET /lte_iq?f=<nome>; le celle le trova il Mac (lte_c6.py --file). */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <sys/stat.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/stream_buffer.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "esp_heap_caps.h"
#include "esp_rom_crc.h"
#include "esp_hosted.h"
#include "esp_hosted_misc.h"
#include "logger02.h"

static const char *TAG = "lte";

#define MSG_IN  0x53445231u              /* = ESP_SDR_HOSTED_MSG_IN del C6 */
#define MSG_OUT 0x53445232u
#define LTE_DIR L02_SD "/lte"
#define CAMPIONI 16380
#define MAX_MHZ 16
#define MAX_RAFF 80

static StreamBufferHandle_t s_rx;
static volatile bool s_in_corso;
static struct {
    unsigned mhz[MAX_MHZ];
    int n_mhz, raffiche;
} s_piano;
static char s_stato[256] = "{\"fase\":\"mai fatta\"}";

bool logger02_lte_in_corso(void)
{
    return s_in_corso;
}

static void su_dati(uint32_t id, const uint8_t *d, size_t n, void *ctx)
{
    (void)id; (void)ctx;
    if (xStreamBufferSend(s_rx, d, n, pdMS_TO_TICKS(200)) != n) ESP_LOGW(TAG, "dati dal C6 persi (%u byte)", (unsigned)n);
}

static bool leggi(void *buf, size_t n, int ms)
{
    uint8_t *p = buf;
    int64_t fine = esp_timer_get_time() + (int64_t)ms * 1000;
    while (n) {
        int64_t resta = (fine - esp_timer_get_time()) / 1000;
        if (resta <= 0) return false;
        size_t k = xStreamBufferReceive(s_rx, p, n, pdMS_TO_TICKS(resta));
        p += k;
        n -= k;
    }
    return true;
}

static bool riga(char *r, size_t cap, int ms)
{
    size_t u = 0;
    for (;;) {
        char c;
        if (!leggi(&c, 1, ms)) return false;
        if (c == '\r') continue;
        if (c == '\n') { r[u] = 0; return true; }
        if (u < cap - 1) r[u++] = c;
    }
}

static bool comando(const char *cmd, char *risposta, size_t cap, int ms)
{
    char b[64];
    int n = snprintf(b, sizeof(b), "%s\n", cmd);
    if (esp_hosted_send_custom_data(MSG_IN, (const uint8_t *)b, n) != ESP_OK) return false;
    if (!riga(risposta, cap, ms)) { snprintf(risposta, cap, "(muto)"); return false; }
    return strncmp(risposta, "ERR", 3) != 0;
}

static void stato(const char *fase, const char *file, int ok, int ko, const char *heap)
{
    snprintf(s_stato, sizeof(s_stato), "{\"fase\":\"%s\",\"file\":\"%s\",\"raffiche_ok\":%d,\"raffiche_ko\":%d,\"heap_c6\":\"%s\"}",
             fase, file, ok, ko, heap);
}

static void scansione(void *arg)
{
    (void)arg;
    char r[96], heap[48] = "?", nome[48] = "";
    int ok = 0, ko = 0;
    uint8_t *iq = heap_caps_malloc(CAMPIONI * 2, MALLOC_CAP_SPIRAM);
    xStreamBufferReset(s_rx);
    esp_hosted_register_custom_callback(MSG_OUT, su_dati, NULL);   /* dopo un reset del C6 esp_hosted riparte da zero */
    logger02_ruota_pausa(true);
    FILE *f = NULL;
    bool c6_toccato = false;
    ESP_LOGW(TAG, "scansione: %d MHz x %d raffiche", s_piano.n_mhz, s_piano.raffiche);
    if (!iq) { stato("errore: memoria", "", 0, 0, heap); goto fine; }
    /* 1. il programma normale del C6 rende d'avvio il programma "-lte" (se c'e' nell'altra partizione) */
    if (!comando("LTE_MODO", r, sizeof(r), 3000) || strcmp(r, "OK LTE_MODO")) {
        ESP_LOGE(TAG, "LTE_MODO -> %s: C6 senza i due programmi (c6/hosted/prepara_c6_lte.sh)?", r);
        stato("errore: il C6 non ha il programma LTE", "", 0, 0, heap);
        goto fine;
    }
    /* 2. reset del C6: parte il programma -lte (che rimette subito d'avvio il normale), Wi-Fi in modo NULL */
    c6_toccato = true;
    if (logger02_c6_riavvia_lte() != ESP_OK) { stato("errore: C6 nel modo LTE non risponde", "", 0, 0, heap); goto fine; }
    xStreamBufferReset(s_rx);
    esp_hosted_register_custom_callback(MSG_OUT, su_dati, NULL);
    vTaskDelay(pdMS_TO_TICKS(500));
    if (!comando("SYNC 4242", r, sizeof(r), 3000) || strcmp(r, "SYNC 4242")) {
        ESP_LOGE(TAG, "il C6 nel modo LTE non risponde a SYNC (%s)", r);
        stato("errore: esp-sdr non risponde", "", 0, 0, heap);
        goto fine;
    }
    if (comando("HEAP?", r, sizeof(r), 1000)) strlcpy(heap, r + 5, sizeof(heap));
    if (!comando("GAIN HARDWARE", r, sizeof(r), 2000)) { stato("errore: GAIN", "", 0, 0, heap); goto fine; }
    mkdir(LTE_DIR, 0775);
    snprintf(nome, sizeof(nome), "lte_%lld.iq", (long long)(esp_timer_get_time() / 1000000));
    char p[96];
    snprintf(p, sizeof(p), LTE_DIR "/%s", nome);
    f = fopen(p, "wb");
    if (!f) { stato("errore: SD", nome, 0, 0, heap); goto fine; }
    fprintf(f, "LTEIQ1 fs=16000000 formato=i8,-q8 c6heap=%s\n", heap);
    for (int i = 0; i < s_piano.n_mhz; i++) {
        char c[24];
        snprintf(c, sizeof(c), "FREQ %u", s_piano.mhz[i]);
        if (!comando(c, r, sizeof(r), 5000)) { ESP_LOGW(TAG, "%s -> %s", c, r); ko++; continue; }
        for (int k = 0; k < s_piano.raffiche; k++) {
            unsigned ns = 0, us = 0, crc = 0;
            if (!comando("CAP16 16380 6", r, sizeof(r), 3000) || sscanf(r, "DATA %u %x %u", &ns, &crc, &us) != 3 || ns != CAMPIONI) {
                ESP_LOGW(TAG, "CAP16 a %u MHz -> %s", s_piano.mhz[i], r);
                ko++;
                xStreamBufferReset(s_rx);
                continue;
            }
            if (!leggi(iq, ns * 2, 3000) || esp_rom_crc32_le(0, iq, ns * 2) != crc) { ko++; xStreamBufferReset(s_rx); continue; }
            fprintf(f, "B %u %u %u\n", s_piano.mhz[i], ns, us);
            fwrite(iq, 1, ns * 2, f);
            ok++;
        }
        stato("in corso", nome, ok, ko, heap);
    }
    comando("RELEASE", r, sizeof(r), 1000);
    stato("finita, riparte il wifi", nome, ok, ko, heap);
fine:
    if (f) fclose(f);
    free(iq);
    ESP_LOGW(TAG, "scansione finita: %d raffiche buone, %d perse, file %s", ok, ko, nome);
    if (c6_toccato) {                                          /* programma normale, Wi-Fi e BLE da zero */
        logger02_c6_reset();
        vTaskDelay(pdMS_TO_TICKS(500));
        for (int i = 0; i < 60 && logger02_c6_reset_in_corso(); i++) vTaskDelay(pdMS_TO_TICKS(500));
    }
    logger02_ruota_pausa(false);
    if (!strstr(s_stato, "errore")) stato("finita", nome, ok, ko, heap);
    s_in_corso = false;
    vTaskDelete(NULL);
}

/* mhz = "2116,2126,..." (1950-2850, il PLL del C6), raffiche 1-80 */
esp_err_t logger02_lte_avvia(const char *mhz, int raffiche, char *out, size_t n)
{
    if (!logger02_ruolo()->is_a) return ESP_ERR_NOT_SUPPORTED;
    if (s_in_corso) { snprintf(out, n, "scansione gia' in corso"); return ESP_ERR_INVALID_STATE; }
    if (logger02_imu_in_moto()) { snprintf(out, n, "solo a bici ferma"); return ESP_ERR_INVALID_STATE; }
    s_piano.n_mhz = 0;
    for (const char *q = mhz; *q && s_piano.n_mhz < MAX_MHZ;) {
        unsigned v = strtoul(q, (char **)&q, 10);
        if (v < 1950 || v > 2850) { snprintf(out, n, "MHz fuori dal C6 (1950-2850): %u", v); return ESP_ERR_INVALID_ARG; }
        s_piano.mhz[s_piano.n_mhz++] = v;
        while (*q == ',' || *q == ' ') q++;
    }
    if (!s_piano.n_mhz || raffiche < 1 || raffiche > MAX_RAFF) { snprintf(out, n, "serve mhz=... e raffiche 1-%d", MAX_RAFF); return ESP_ERR_INVALID_ARG; }
    s_piano.raffiche = raffiche;
    s_in_corso = true;
    logger02_prova_sveglio(900);
    if (xTaskCreate(scansione, "lte", 6144, NULL, 4, NULL) != pdPASS) { s_in_corso = false; return ESP_ERR_NO_MEM; }
    snprintf(out, n, "{\"avviata\":true,\"mhz\":%d,\"raffiche\":%d,\"wifi_giu_s\":\"~%d\"}", s_piano.n_mhz, raffiche,
             10 + s_piano.n_mhz * raffiche / 20);
    return ESP_OK;
}

const char *logger02_lte_stato(void)
{
    return s_stato;
}

esp_err_t logger02_lte_start(void)
{
    if (!logger02_ruolo()->is_a) return ESP_OK;
    s_rx = xStreamBufferCreateWithCaps(64 * 1024, 1, MALLOC_CAP_SPIRAM);
    if (!s_rx) return ESP_ERR_NO_MEM;
    return esp_hosted_register_custom_callback(MSG_OUT, su_dati, NULL);
}
