/* logger02 (HW3): 2 × Waveshare ESP32-P4-Module-DEV-KIT. Stesso firmware su A e B e su tutti i logger HW3: nome/ruolo/IP dalla NVS "ident" (flasha_nuovo.sh).
 * Orologio unico: esp_timer (µs dal boot) di ogni scheda; B converte i suoi tempi in quelli di A col filo SYNC. */
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include "esp_err.h"
#include "sdkconfig.h"

#define L02_SD          "/sd"
#define L02_REC_DIR     L02_SD "/rec"

/* pin (PIN_logger002.md) */
#if CONFIG_L02_SCHEDA_JC
/* Guition JC-ESP32P4-M3-DEV (logger03, logger04): pettine JP1 a 26 pin, schema Guition 09/12 (PIN_logger03_JC.md).
 * Sulla JC GPIO38 = RX della console (CH340), GPIO26 = RS485, GPIO48 = uscita del codec, GPIO53 = partitore batteria
 * di bordo, GPIO21-23 = touch/retroilluminazione: nessuno di questi va usato. */
#define L02_PIN_IMU_INT     4       /* JP1 pin 13, LP GPIO */
#define L02_PIN_WAKE        5       /* JP1 pin 15: A out → B in */
#define L02_PIN_SYNC_A      3       /* JP1 pin 11: A out → B pin 11 */
#define L02_PIN_SYNC_B      3
#define L02_PIN_UART_TX     46      /* JP1 pin 12 → pin 10 dell'altra scheda */
#define L02_PIN_UART_RX     47      /* JP1 pin 10 */
#define L02_PIN_BATT_ADC    20      /* JP1 pin 17: partitore 100k/33k esterno, come logger02 */
#define L02_PIN_C6_EN       54      /* C6_CHIP_PU */
#define L02_PIN_SD_PWR      45      /* JP1 pin 14: sulla JC NON va alla SD (R10 non montata): pin da lasciare libero */
#define L02_PIN_ETH_RST     51      /* PHY_RSTN */
#define L02_PIN_PA          11      /* PA_CTRL */
#define L02_PIN_LED_R       33      /* JP1 pin 21 */
#define L02_PIN_LED_G       32      /* JP1 pin 19 */
#define L02_PIN_LED_B       2       /* JP1 pin 9; "-" del KY-016 su GND pin 5 */
#else
#define L02_PIN_IMU_INT     4       /* A: INT MPU6050, LP GPIO → risveglio dal deep sleep */
#define L02_PIN_WAKE        5       /* A out → B in (LP GPIO su B) */
#define L02_PIN_SYNC_A      3       /* A out (pin 19) → B GPIO21 (pin 11): impulso ogni secondo per allineare gli orologi */
#define L02_PIN_SYNC_B      21
/* 01/12: TX sul GPIO38 = pin 10 del pettine (lo schema v6 diceva "pin 10 = GPIO22": sbagliato, GPIO22 e' il pin 12;
 * le schede del 29/11 sono cablate sul pin 10). GPIO38 e' anche la RX della console USB: con il cavo USB attaccato i due
 * driver si contendono il filo, quindi cavo solo per flashare (in download mode l'app non gira). */
#define L02_PIN_UART_TX     38
#define L02_PIN_UART_RX     23
#define L02_PIN_BATT_ADC    20      /* A: partitore 100k/33k */
#define L02_PIN_C6_EN       54      /* reset della C6 (wifi): basso prima del deep sleep */
#define L02_PIN_SD_PWR      45
#define L02_PIN_ETH_RST     51      /* PHY Ethernet (non usato): tenuto in reset = consuma meno */
#define L02_PIN_PA          53      /* amplificatore audio */
#define L02_PIN_LED_R       33      /* A: KY-016 R (pettine pin 29) — LED che respira, Daniele 26/11 (logger02_led.c) */
#define L02_PIN_LED_G       26      /* A: KY-016 G (pin 31) */
#define L02_PIN_LED_B       48      /* A: KY-016 B (pin 33); "-" del KY-016 su GND pin 30 */
#endif

typedef struct {
    bool is_a;            /* A = master: IMU, batteria, BLE, faccia verso l'esterno; B = slave */
    char base[12];        /* nome del logger: "logger02", "logger03"... (Tailscale) */
    char nome[16];        /* hostname = base + a/b (NetBIOS: max 15 caratteri) */
    const char *ip;       /* IP fisso su EOLO; NULL = DHCP (la B dei logger nuovi) */
} logger02_ruolo_t;

const logger02_ruolo_t *logger02_ruolo(void);
/* LED batteria (solo A): respira verde 3,6-4,2 V, arancione 3,3-3,6, rosso sotto (logger02_led_logic.h) */
void logger02_led_start(void);
void logger02_led_spegni(void);               /* prima del deep sleep */
void logger02_cane_avvio(void);              /* 02/12: cane da guardia hardware (RWDT), conta anche nel deep sleep */
void logger02_cane_pronto(void);
void logger02_cane_nutri(void);
void logger02_cane_sveglia_a_tempo(void);
void logger02_cane_carica(void);
void logger02_cane_verso_sonno(void);
void logger02_cane_dormi(void);
void logger02_cane_prova(void);
enum { TRACCIA_DORME = 1, TRACCIA_SVEGLIATA, TRACCIA_CAMERA, TRACCIA_RETE, TRACCIA_PRONTA };
void logger02_traccia(uint8_t fase);         /* 03/12: fase in flash (sopravvive al reset da bottone) */
void logger02_led_tieni_spento(void);         /* 02/12: prima del deep sleep, pin del LED a massa e tenuti (niente rosso dormendo) */
const char *logger02_led_stato(void);         /* "verde" / "arancione" / "rosso" / "spento" */
float logger02_batteria_media_v(void);         /* A: tensione vera media (ultime 5 letture), -1 = non leggibile */
/* carica vista dalla tensione (solo A, Daniele 02/12, logger02_carica.c): risveglio a tempo dormendo, modo carica = solo LED */
float logger02_batteria_riposo_v(int n);       /* media di n letture (anche prima di imu_start), -1 = non leggibile */
void logger02_carica_risveglio(void);          /* inizio di app_main: risveglio a tempo -> controlla e ridorme, o modo carica */
void logger02_carica_arma_sonno(void);         /* da logger02_dormi (A): aggiunge il risveglio a tempo */
void logger02_carica_desta(float v, int carico);  /* 02/12: da sveglio, 1 al secondo (IMU): carico = bit L02_CARICO_* */
const char *logger02_carica_desta_nome(void);
int logger02_carica_led(bool *fisso);          /* -1 = non in carica; se no colore (l02_led_colore_t), fisso = piena */
void logger02_carica_registro(void);           /* avvio normale, SD montata: ultima carica nel registro */
const char *logger02_carica_json(void);
extern uint32_t g_dormi_prova_s;
esp_err_t logger02_saluto(void);              /* "Narmade Har!" dall'altoparlante, una volta a ogni accensione */
esp_err_t logger02_ip_fisso(void);            /* dopo example_connect(): passa da DHCP all'IP fisso del ruolo */
void logger02_ora_init(void);                 /* SNTP + fuso Italia */
bool logger02_ora_valida(void);
void logger02_nome_sessione(char *out, size_t n);  /* YYYYmmdd_HHMMSS, o bootNNNN se l'ora non c'è ancora */

esp_err_t logger02_sd_monta(void);
uint64_t logger02_sd_libero_mb(void);
esp_err_t logger02_sd_formatta(void);        /* cancella tutto: solo con l'ok di Daniele */
bool logger02_sd_formatto(void);             /* vero mentre la SD si sta formattando */
int64_t logger02_sd_montata_us(void);        /* quando la SD e' stata montata (0 = mai) */

/* sync A↔B */
esp_err_t logger02_link_init(void);
int64_t logger02_t_a(int64_t t_locale_us);    /* tempo locale → tempo della A (su A è identità) */
void logger02_link_invia(const char *riga);   /* comando all'altra scheda via UART (riga senza \n) */
void logger02_sync_stato(char *json, size_t n);

/* registrazione */
esp_err_t logger02_rec_start(void);
void logger02_rec_stop(void);                 /* chiude i file (prima del deep sleep) */
uint32_t logger02_rec_frame(void);            /* indice dell'ultimo fotogramma */
uint32_t logger02_rec_scritti(void);
void logger02_rec_pausa(bool p);              /* bici ferma: chiude il pezzo e non ne apre altri finché p */
int logger02_rec_da_scaricare(void);           /* pezzi video chiusi ancora sulla SD (contatore, niente scansioni) */
int logger02_rec_da_scaricare_moto(void);      /* 25/11: di questi, quelli registrati con la bici IN MOVIMENTO (solo loro tengono sveglio) */
void logger02_rec_pezzo_tolto(const char *nome);  /* lo scarico ha cancellato un pezzo (nome del .h264) */
void logger02_rec_moto(void);                  /* 25/11: movimento vero adesso (A: IMU; B: "M" dalla A) */
int logger02_b_da_scaricare(void);             /* A: pezzi della B (detti dalla B ogni 10 s), -1 se non noto */          /* fotogrammi scritti su SD */
int logger02_b_da_scaricare_tutti(void);   /* 06/12: tutti i pezzi video della B (anche da fermo), -1 se non noto */
void logger02_rec_stato(char *json, size_t n);
size_t logger02_rec_jpeg(uint8_t *out, size_t max);   /* ultimo fotogramma in JPEG per lo streaming (0 = niente) */
void logger02_rec_ultimi(char *json, size_t n);       /* ultimi tempi dei fotogrammi, già in tempo A */
void logger02_rec_fase(int64_t *t_ultimo_locale, uint32_t *frame, double *periodo_us);
void logger02_rec_riferimento(int64_t t_rif_a, uint32_t f_rif, double p_us);   /* B: numerazione comune */
void logger02_rec_ritarda(int64_t us);                          /* B: sposta la fase della camera */
uint32_t logger02_rec_correzioni(void);
void logger02_rec_standby(void);
void logger02_rec_esposizione(uint32_t exp16, uint32_t gain);  /* B: valori decisi dalla A */              /* camera in standby software (prima del deep sleep) */
double logger02_rec_riga_us(void);

/* A: IMU, batteria, autospegnimento */
esp_err_t logger02_imu_start(void);
void logger02_imu_stato(char *json, size_t n);
float logger02_batteria_v(void);              /* <0 se non collegata */
void logger02_crash_precedente(void);        /* 27/11: riassunto del core dump nel registro errori, poi lo cancella */
bool logger02_in_chiusura(void);             /* 27/11: dormi/riavvio partito: niente piu' accessi alla SD */
bool logger02_guardia_sonno_scattata(void);  /* 27/11: l'ultimo sonno l'ha forzato la guardia (una volta sola) */
void logger02_spegni_batteria(const char *motivo, float media_v);   /* 07/12: A sotto 3,2 V, deep sleep senza risvegli */
void logger02_batt_avvio(void);
void logger02_batt_risveglio(void);          /* 07/12: PRIMA di tutto in app_main: spenta per batteria, ricontrollo a tempo */
void logger02_conferma_moto(void);           /* 18/12: risveglio dal moto (o guardia): parte solo con moto vero, se no ridorme */
void logger02_carica_disarma(void);          /* 07/12: niente modo carica sul risveglio a tempo della batteria */
void logger02_cane_controllo_batt(void);
void logger02_cane_spegni_batt(void);              /* 07/12: A all'avvio, sotto 3,3 V non avvia e si spegne del tutto */
void logger02_dormi(const char *motivo);      /* chiude tutto e va in deep sleep (A sveglia con IMU, B con WAKE) */
void logger02_scarico_inizio(void);           /* 24/11: trasferimento aperto (/dl, proxy /b): contatore >0 = mai dormire */
void logger02_scarico_fine(void);             /* da chiamare SEMPRE in uscita, anche in errore */
void logger02_scarico_visto(void);            /* il Mac sta scaricando (web): A resta sveglia finché finisce */
/* 25/11: rete di sicurezza (logger02_wifi.c) */
bool logger02_in_pausa(void);                 /* A: bici ferma, registrazione in pausa */
void logger02_calib_modo(int minuti);         /* A: modalita' calibrazione, registra da ferma per N minuti */
int logger02_calib_resta_s(void);
bool logger02_scarico_in_corso(void);         /* trasferimento aperto e non appeso (blocchi negli ultimi 3 min) */
void logger02_prova_sveglio(int s);           /* prove: non dormire per s secondi (anche dopo un riavvio pulito) */
void logger02_riavvio_init(void);             /* all'avvio: riprende lo stato salvato da logger02_riavvio_pulito */
void logger02_riavvio_pulito(const char *motivo);  /* chiude registrazione e file come prima del sonno, poi riavvia */
int logger02_rete_riavvii(void);              /* riavvii della rete di sicurezza in questo risveglio */
esp_err_t logger02_rete_sicurezza_start(void);   /* eventi wifi nel registro + (A) rete di sicurezza */
int logger02_rete_rssi(void);                 /* 0 = non noto */
void logger02_rete_stato(char *json, size_t n);
esp_err_t logger02_rete_prova(const char *azione, char *out, size_t n);
esp_err_t logger02_c6_ota(uint8_t *buf, size_t len);   /* aggiorna il C6 (esp_hosted slave); prende buf (PSRAM) */
const char *logger02_c6_ota_esito(void);

/* salute (A e B): una riga al secondo + errori del log, come asmile_health.csv del logger001 */
void logger02_salute_presto(void);            /* all'avvio, prima di tutto: aggancia il log, conta il riavvio */
esp_err_t logger02_salute_start(void);        /* dopo la SD */
void logger02_salute_chiudi(void);            /* prima del deep sleep */
void logger02_salute_stato(char *json, size_t n);
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
extern SemaphoreHandle_t logger02_analogico;  /* ADC batteria e sensore di temperatura: uno alla volta */

/* A: sensore ruota BLE (CSC 0x1816) via C6, accoppiamento automatico (logger02_ruota.c) */
esp_err_t logger02_ruota_start(void);
void logger02_ruota_stato(char *json, size_t n);
void logger02_ruota_dimentica(void);
void logger02_ruota_pausa(bool si);           /* 22/12: niente ricerche BLE (scansione LTE) */
esp_err_t logger02_lte_start(void);           /* 22/12: scansione LTE col C6 (logger02_lte.c) */
esp_err_t logger02_lte_avvia(const char *mhz, int raffiche, char *out, size_t n);
const char *logger02_lte_stato(void);
bool logger02_lte_in_corso(void);
esp_err_t logger02_c6_riavvia_lte(void);    /* 22/12: C6 nel programma -lte, Wi-Fi NULL, senza BLE */
void logger02_c6_reset(void);                 /* reset del C6 come la rete di sicurezza (GPIO54, wifi da capo) */
bool logger02_c6_reset_in_corso(void);          /* cancella il sensore salvato: al prossimo giro ne accoppia uno nuovo */
void logger02_ruota_chiudi(void);             /* chiude il CSV (prima del deep sleep / riavvio pulito) */
bool logger02_imu_in_moto(void);              /* movimento vero negli ultimi 2 s (non l'IMU che non risponde) */

esp_err_t logger02_web_start(void);
esp_err_t logger02_tailscale_start(void);       /* A: MicroLink, nome "logger02" */
void logger02_tailscale_stato(char *out, size_t n);
esp_err_t logger02_tailscale_salva_chiave(const char *k);   /* scrive la chiave auth nella NVS (mai nel firmware) */
