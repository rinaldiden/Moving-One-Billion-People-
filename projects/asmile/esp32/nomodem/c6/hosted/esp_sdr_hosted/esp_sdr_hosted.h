#pragma once
/* esp-sdr dentro esp_hosted (C6 della JC): il protocollo a righe di esp-sdr sul canale peer data verso il P4. */
#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"

#define ESP_SDR_HOSTED_MSG_IN  0x53445231u /* "SDR1": righe di comando, P4 -> C6 */
#define ESP_SDR_HOSTED_MSG_OUT 0x53445232u /* "SDR2": risposte e dati, C6 -> P4 */

typedef esp_err_t (*esp_sdr_hosted_send_fn)(uint32_t, const uint8_t *, size_t);
typedef esp_err_t (*esp_sdr_hosted_register_fn)(uint32_t,
    void (*)(uint32_t, const uint8_t *, size_t, void *), void *);

/* Primissima cosa in app_main: nel programma "-lte" rimette d'avvio il programma normale. */
void esp_sdr_hosted_early(void);

/* Da chiamare in app_main dopo esp_hosted_coprocessor_init(): le due funzioni peer data di esp_hosted
 * passano da qui perché un componente non può dipendere da main. */
esp_err_t esp_sdr_hosted_start(esp_sdr_hosted_register_fn reg, esp_sdr_hosted_send_fn send);
