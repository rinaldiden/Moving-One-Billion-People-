/* Due programmi nelle due partizioni OTA del C6 della JC (22/12/2026, dopo la prova su logger04):
 *  - "normale": esp_hosted 2.13.1 come oggi + il comando LTE_MODO (questo file). Memoria come oggi.
 *  - "lte" (versione "...-lte"): esp_hosted + esp-sdr col blocco 0x40840000 riservato, senza BLE e con meno buffer
 *    Wi-Fi. Il blocco fisso nel programma normale toglieva troppa memoria: il Wi-Fi non si collegava e l'accensione
 *    del BLE mandava il C6 in crash (logger04, 22/12 12:00).
 * LTE_MODO (dal P4): se nell'altra partizione c'è il programma "-lte", diventa quella d'avvio; il P4 poi resetta il C6.
 * Il programma "-lte", come PRIMA cosa all'avvio, rimette d'avvio l'altra partizione: qualunque reset dopo (crash
 * compreso, o il reset del P4 a fine scansione) torna al programma normale. Mai bloccati nel modo LTE. */
#include <string.h>
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_app_desc.h"
#include "esp_sdr_hosted.h"

static const char *TAG = "modo_lte";

static bool e_lte(const esp_app_desc_t *d)
{
    size_t n = strlen(d->version);
    return n > 4 && !strcmp(d->version + n - 4, "-lte");
}

/* l'altra partizione OTA e la descrizione del programma che contiene (false se vuota o rovinata) */
static const esp_partition_t *altra(esp_app_desc_t *d)
{
    const esp_partition_t *p = esp_ota_get_next_update_partition(NULL);
    if (!p || esp_ota_get_partition_description(p, d) != ESP_OK) return NULL;
    return p;
}

#if ESP_SDR_HOSTED_LTE
void esp_sdr_hosted_early(void)
{
    esp_app_desc_t d;
    const esp_partition_t *p = altra(&d);
    if (p && !e_lte(&d) && esp_ota_set_boot_partition(p) == ESP_OK)
        ESP_LOGW(TAG, "modo LTE: al prossimo avvio torna %s (%s)", d.version, p->label);
    else
        ESP_LOGE(TAG, "modo LTE: nell'altra partizione non c'e' il programma normale!");
}
#else
void esp_sdr_hosted_early(void) {}

static esp_sdr_hosted_send_fn s_send;

static void rispondi(const char *s)
{
    s_send(ESP_SDR_HOSTED_MSG_OUT, (const uint8_t *)s, strlen(s));
}

static void su_msg(uint32_t id, const uint8_t *dati, size_t n, void *ctx)
{
    (void)id; (void)ctx;
    if (n >= 8 && !memcmp(dati, "LTE_MODO", 8)) {
        esp_app_desc_t d;
        const esp_partition_t *p = altra(&d);
        if (!p || !e_lte(&d)) { rispondi("ERR niente_lte\n"); return; }
        if (esp_ota_set_boot_partition(p) != ESP_OK) { rispondi("ERR avvio\n"); return; }
        ESP_LOGW(TAG, "LTE_MODO: al prossimo reset parte %s (%s)", d.version, p->label);
        rispondi("OK LTE_MODO\n");
    } else {
        rispondi("ERR modo_normale\n");      /* SYNC e comandi di esp-sdr: qui no */
    }
}

esp_err_t esp_sdr_hosted_start(esp_sdr_hosted_register_fn reg, esp_sdr_hosted_send_fn send)
{
    s_send = send;
    return reg(ESP_SDR_HOSTED_MSG_IN, su_msg, NULL);
}
#endif
