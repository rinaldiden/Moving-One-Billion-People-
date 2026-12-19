/* A: MPU6050 a 50 Hz (CSV con lo stesso orologio dei fotogrammi), batteria, autospegnimento e deep sleep.
 * Porta di logger_autospegni.py + imu_wake.py del logger001:
 *   fermo = gyro < 3 °/s e variazione accel < 30 mg; dopo FERMO_S secondi fermo (e almeno MIN_ACCESO_S acceso; col wifi aspetta lo scarico del Mac)
 *   → chiude i file, addormenta la B, arma il motion interrupt dell'IMU (soglia di Daniele 17/11: al minimo)
 *   e va in deep sleep. Si sveglia quando l'INT (GPIO4) si alza. */
#include <stdio.h>
#include <string.h>
#include <math.h>
#include <unistd.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/semphr.h"
#include "driver/i2c_master.h"
#include "driver/gpio.h"
#include "driver/rtc_io.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_sleep.h"
#include "esp_system.h"
#include "esp_attr.h"
#include "esp_timer.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "protocol_examples_common.h"
#include "logger02.h"
#include "logger02_carica_logic.h"   /* L02_CARICO_*: carico per la carica vista da sveglio */
#include "logger02_sleep_logic.h"
#include "logger02_batt_logic.h"     /* 07/12: spegnimento a 3,2 V, non avvio sotto 3,3 V */
#include "esp_ota_ops.h"
#include "nvs.h"

static const char *TAG = "imu";

#define MPU         0x68
#define FERMO_S     120         /* Daniele 21/11: deep sleep dopo 2 minuti fermo (era 5) */
#define MIN_ACCESO_S 120
#define MOTO_FILA   3           /* movimento vero = 3 campioni di fila (60 ms): un campione storto non tiene sveglio */
/* a casa col wifi: resta sveglio finché il Mac scarica (Daniele 21/11) */
/* 23/11 (Daniele: «deve essere così sempre»): ferma col wifi → registrazione in pausa (pezzi chiusi) e resta sveglia
 * finché sulla SD di A e B ci sono pezzi da scaricare e il Mac li sta prendendo; poi dorme.
 * 25/11 (Daniele): contano solo i pezzi registrati IN MOVIMENTO (marcatori, logger02_rec.c). */
#define MOT_THR     2           /* soglia di risveglio IMU (LSB MPU6050), era 1 = minimo */
#define GYRO_FERMO  3.0f
#define ACC_FERMO_G 0.030f

static i2c_master_dev_handle_t s_mpu;
static FILE *s_csv;
/* 27/11: lo scrive imu_task, lo chiudono dormi()/riavvio_pulito() da altri task (web, rete, SD): mutex */
static SemaphoreHandle_t s_csv_m;
static volatile int64_t s_ultimo_moto;
static float s_ax, s_ay, s_az, s_gx, s_gy, s_gz;
static uint32_t s_campioni, s_errori;
static adc_oneshot_unit_handle_t s_adc;
static adc_cali_handle_t s_cali;
static float s_batt = -1;
/* 07/12 protezione batteria (Daniele: il BMS 1S non stacca sotto i 3 V): logger02_batt_logic.h */
static l02_batt_t s_bl;
static volatile bool s_per_sempre;               /* spenta per batteria: niente IMU/WAKE, solo timer del ricontrollo (07/12) */
static float s_batt_avvio_v = -1;
/* 07/12 «voglio che parta da solo dopo che e' stato ricaricato e va sopra la soglia dei 3.3V»: spenta per batteria la A dorme col
 * SOLO timer (L02_BATT_RICONTROLLO_S). RTC_DATA_ATTR = azzerate dal bootloader a ogni accensione/reset, tenute solo nel deep
 * sleep; valide solo col loro magic (il crash del 02/12 era un passo in RTC NON inizializzata). */
#define RB_MAGIC  0xBA77E5A1u
#define RIP_MAGIC 0xBA77E5A2u
RTC_DATA_ATTR static uint32_t s_rb_magic, s_rb_controlli;
RTC_DATA_ATTR static float s_rb_ultima_v;
RTC_DATA_ATTR static uint32_t s_rip_magic, s_rip_n;
RTC_DATA_ATTR static float s_rip_v;
static void batt_arma_ricontrollo(void)
{
    s_rb_magic = RB_MAGIC;
    s_rb_controlli = 0;
    s_rb_ultima_v = -1;
    logger02_carica_disarma();
    esp_sleep_disable_wakeup_source(ESP_SLEEP_WAKEUP_ALL);
    esp_sleep_enable_timer_wakeup((uint64_t)L02_BATT_RICONTROLLO_S * 1000000ULL);
}
static void batt_registro(void);
static bool imu_presto_apri(void);
static void imu_presto_chiudi(void);
static bool arma_imu(void);
static void dormi_col_moto(void);
/* 18/12: risvegli dal moto senza moto vero, riaddormentati prima di camere e wifi (logger02_conferma_moto): detti al prossimo avvio */
#define FV_MAGIC 0xF15E0A17u
RTC_DATA_ATTR static uint32_t s_fv_magic, s_fv_n;
static float s_batt_buf[5];                     /* 26/11: media mobile delle ultime 5 letture (1 al secondo) per il LED */
static int s_batt_n, s_batt_i;
static volatile int64_t s_ultimo_scarico;      /* ultimo BLOCCO davvero inviato (non /api/files) */
static volatile int64_t s_ultimo_inizio;
static int s_moto_fila;
static volatile int64_t s_moto_vero;           /* ultimo movimento VERO (s_ultimo_moto si sposta anche con l'IMU muta) */

bool logger02_imu_in_moto(void)
{
    return s_moto_vero && esp_timer_get_time() - s_moto_vero < 2000000LL;
}
static bool s_in_pausa;
static int64_t s_calib_fino;     /* 27/11 modalita' calibrazione (solo logger02): registra anche da ferma, niente pausa ne' sonno */

void logger02_calib_modo(int minuti)
{
    s_calib_fino = esp_timer_get_time() + (int64_t)minuti * 60000000LL;
    ESP_LOGW(TAG, "modalita' calibrazione: registro anche da ferma per %d minuti", minuti);
}

int logger02_calib_resta_s(void)
{
    int64_t r = s_calib_fino - esp_timer_get_time();
    return r > 0 ? (int)(r / 1000000) : 0;
}

void logger02_scarico_visto(void)
{
    s_ultimo_scarico = esp_timer_get_time();
}

/* 24/11 (Daniele: «mentre si scarica l'apparecchio resta sveglio»): contatore dei trasferimenti aperti */
static volatile int s_trasf;
static volatile int64_t s_rete_vista;
void logger02_scarico_inizio(void)
{
    s_ultimo_inizio = esp_timer_get_time();
    __atomic_add_fetch(&s_trasf, 1, __ATOMIC_SEQ_CST);
}
void logger02_scarico_fine(void)
{
    if (__atomic_sub_fetch(&s_trasf, 1, __ATOMIC_SEQ_CST) < 0) __atomic_store_n(&s_trasf, 0, __ATOMIC_SEQ_CST);
}

bool logger02_in_pausa(void)
{
    return s_in_pausa;
}

bool logger02_scarico_in_corso(void)
{
    int64_t u = s_ultimo_scarico > s_ultimo_inizio ? s_ultimo_scarico : s_ultimo_inizio;
    return __atomic_load_n(&s_trasf, __ATOMIC_SEQ_CST) > 0 && esp_timer_get_time() - u < TRASF_STALLO_S * 1000000LL;
}

/* prove (rete di sicurezza, OTA del C6): resta sveglia fino a s_sveglio_fino */
static volatile int64_t s_sveglio_fino;
void logger02_prova_sveglio(int s)
{
    s_sveglio_fino = esp_timer_get_time() + (int64_t)s * 1000000LL;
}

/* 25/11: riavvio pulito della rete di sicurezza. Lo stato del sonno passa il riavvio (RAM .noinit, valida solo dopo
 * un riavvio software): da quanto è ferma, da quanto non vede rete, la prova in corso. Così il riavvio NON allunga
 * l'accensione: la logica del sonno vede gli stessi tempi di prima (niente MIN_ACCESO da capo, niente fermo da capo). */
#define SALVA_MAGIC 0x4C303252u
typedef struct { uint32_t magic, riavvii; int64_t fermo_us, rete_eta_us, sveglio_us; } salva_t;
static __NOINIT_ATTR salva_t s_salva;
static int s_riavvii;                 /* della rete di sicurezza, in questo risveglio */
static bool s_ripreso;                /* stato del sonno ripreso dal riavvio pulito */
static volatile int s_chiusura;       /* dormi o riavvio pulito: il primo che arriva chiude i file, l'altro aspetta */

static void chiudi_csv_imu(void)
{
    if (s_csv_m) xSemaphoreTake(s_csv_m, portMAX_DELAY);     /* imu_task finisce la riga che sta scrivendo */
    if (s_csv) { fclose(s_csv); s_csv = NULL; }
    if (s_csv_m) xSemaphoreGive(s_csv_m);                    /* dopo: s_chiusura impedisce di riaprirlo */
}

/* 27/11 GUARDIA DEL SONNO: andare in deep sleep non deve mai restare appeso (un task che non molla, la SD, il BLE).
 * Partita la chiusura, se fra GUARDIA_SONNO_S non siamo ancora in deep sleep ci si va comunque da qui (task esp_timer):
 * C6 in reset, SD spenta, risveglio dall'IMU se gia' armata, se no fra 1 s (riparte pulita e riprova a dormire).
 * Al risveglio logger02_guardia_sonno_scattata() lo dice nel registro errori. */
#define GUARDIA_SONNO_S 20
static volatile bool s_imu_armata;
static RTC_NOINIT_ATTR uint32_t s_guardia_magic;
/* 02/12: crash 11:54 entrando nel sonno (primo sonno col firmware carica) senza core dump (partizione mai flashata col
 * cavo) = riga ignota. Ogni passo di logger02_dormi() scrive il suo numero in RTC non inizializzata (sopravvive al crash);
 * al riavvio che NON viene dal deep sleep imu_start lo scrive nel registro errori. */
#define PASSO_MAGIC 0x50A55Eu
RTC_NOINIT_ATTR static uint32_t s_passo_sonno;
#define PASSO(n) (s_passo_sonno = (PASSO_MAGIC << 8) | (uint32_t)(n))
static const char *const s_passi[] = {"", "Z alla B", "guardia", "rec_stop", "csv imu", "ruota", "salute", "scarichi",
                                      "camera standby", "LED", "pin tenuti", "IMU armata", "ext1", "carica_arma_sonno",
                                      "esp_deep_sleep_start", "guardia scattata"};

static esp_timer_handle_t s_guardia_t;

static void forza_sonno(void *arg)
{
    s_guardia_magic = 0x6A5D1E77;
    PASSO(15);
    logger02_led_tieni_spento();
    const int giu[] = {L02_PIN_C6_EN, L02_PIN_SD_PWR};
    const int liv[] = {0, 1};
    for (int i = 0; i < 2; i++) {
        gpio_set_direction(giu[i], GPIO_MODE_OUTPUT);
        gpio_set_level(giu[i], liv[i]);
        gpio_hold_en(giu[i]);
    }
    esp_sleep_disable_wakeup_source(ESP_SLEEP_WAKEUP_ALL);
    if (logger02_ruolo()->is_a) {
        gpio_set_direction(L02_PIN_WAKE, GPIO_MODE_OUTPUT);
        gpio_set_level(L02_PIN_WAKE, 0);
        if (s_per_sempre) {
            gpio_hold_en(L02_PIN_WAKE);                  /* 07/12 batteria: B tenuta a dormire, solo il timer del ricontrollo */
            batt_arma_ricontrollo();
        } else if (s_imu_armata) {
            rtc_gpio_pulldown_en(L02_PIN_IMU_INT);
            esp_sleep_enable_ext1_wakeup_io(1ULL << L02_PIN_IMU_INT, ESP_EXT1_WAKEUP_ANY_HIGH);
        } else {
            esp_sleep_enable_timer_wakeup(1000000ULL);
        }
    } else {
        rtc_gpio_pulldown_en(L02_PIN_WAKE);
        esp_sleep_enable_ext1_wakeup_io(1ULL << L02_PIN_WAKE, ESP_EXT1_WAKEUP_ANY_HIGH);
    }
    logger02_cane_dormi();
    esp_deep_sleep_start();
}

static void guardia_sonno_arma(void)
{
    const esp_timer_create_args_t a = {.callback = forza_sonno, .name = "guardia_sonno"};
    if (!s_guardia_t && esp_timer_create(&a, &s_guardia_t) != ESP_OK) return;
    esp_timer_start_once(s_guardia_t, GUARDIA_SONNO_S * 1000000ULL);
}

bool logger02_in_chiusura(void)
{
    return __atomic_load_n(&s_chiusura, __ATOMIC_SEQ_CST) != 0;
}

/* prima di spegnere la SD: lo scarico dal web che sta leggendo un file finisce il blocco ed esce (max 3 s) */
static void aspetta_scarichi(void)
{
    for (int i = 0; i < 30 && __atomic_load_n(&s_trasf, __ATOMIC_SEQ_CST) > 0; i++) vTaskDelay(pdMS_TO_TICKS(100));
}

bool logger02_guardia_sonno_scattata(void)
{
    bool s = s_guardia_magic == 0x6A5D1E77;
    s_guardia_magic = 0;
    return s;
}

void logger02_riavvio_init(void)
{
    if (esp_reset_reason() != ESP_RST_SW || s_salva.magic != SALVA_MAGIC) {
        memset(&s_salva, 0, sizeof(s_salva));     /* accensione, risveglio, crash: si riparte da zero */
        return;
    }
    s_riavvii = s_salva.riavvii;
}

int logger02_rete_riavvii(void)
{
    return s_riavvii;
}

void logger02_riavvio_pulito(const char *motivo)
{
    if (__atomic_exchange_n(&s_chiusura, 1, __ATOMIC_SEQ_CST)) return;     /* sta già dormendo o riavviando */
    for (int i = 0; i < 600 && logger02_sd_formatto(); i++) vTaskDelay(pdMS_TO_TICKS(100));   /* 26/11: mai a meta' formato */
    int64_t t = esp_timer_get_time();
    ESP_LOGW(TAG, "riavvio pulito: %s (ferma da %lld s)", motivo, (long long)((t - s_ultimo_moto) / 1000000));
    s_salva = (salva_t){.magic = SALVA_MAGIC, .riavvii = (uint32_t)s_riavvii + 1, .fermo_us = t - s_ultimo_moto,
                        .rete_eta_us = t - s_rete_vista, .sveglio_us = s_sveglio_fino > t ? s_sveglio_fino - t : 0};
    logger02_rec_stop();
    chiudi_csv_imu();
    logger02_ruota_chiudi();
    logger02_salute_chiudi();
    aspetta_scarichi();
    vTaskDelay(pdMS_TO_TICKS(200));
    esp_restart();
}

static bool rete_ok(void)
{
    esp_netif_t *n = get_example_netif();
    esp_netif_ip_info_t ip;
    return n && esp_netif_is_netif_up(n) && esp_netif_get_ip_info(n, &ip) == ESP_OK && ip.ip.addr != 0;
}

/* fermo da FERMO_S: dorme, salvo scarico in corso. Logica pura in logger02_sleep_logic.h (host_test). */
static bool resto_sveglio_per_scarico(int64_t t)
{
    if (t < s_sveglio_fino) return true;          /* prova in corso (rete di sicurezza, OTA del C6) */
    int b = logger02_b_da_scaricare(), bt = logger02_b_da_scaricare_tutti();
    int pezzi = logger02_rec_da_scaricare_moto() + (b > 0 ? b : 0);
    int tutti = logger02_rec_da_scaricare() + (bt > 0 ? bt : 0);   /* 06/12: anche i pezzi da fermo */
    static int prec = -1;
    static int64_t calo;
    if (prec >= 0 && tutti < prec) calo = t;           /* 03/12: un pezzo e' andato sul Mac (06/12: anche da fermo) */
    prec = tutti;
    l02_sveglio_in_t in = {.ultimo_moto = s_ultimo_moto, .ultimo_blocco = s_ultimo_scarico, .ultimo_inizio = s_ultimo_inizio,
                           .rete_vista = s_rete_vista, .ultimo_calo = calo, .trasf = __atomic_load_n(&s_trasf, __ATOMIC_SEQ_CST),
                           .pezzi_moto = pezzi, .pezzi = tutti, .rete = rete_ok()};
    return l02_resto_sveglio(t, &in);
}

static esp_err_t w(uint8_t reg, uint8_t v)
{
    uint8_t b[2] = {reg, v};
    return i2c_master_transmit(s_mpu, b, 2, 50);
}

static esp_err_t r(uint8_t reg, uint8_t *out, size_t n)
{
    return i2c_master_transmit_receive(s_mpu, &reg, 1, out, n, 50);
}

static char s_sess[24];
static uint32_t s_pezzo;
static int64_t s_pezzo_t0;

/* un file IMU al minuto (come i pezzi video): chiuderlo è l'unico modo sicuro di salvarlo senza fsync */
static void apri_csv(void)
{
    char p[112];
    if (!s_sess[0]) logger02_nome_sessione(s_sess, sizeof(s_sess));
    snprintf(p, sizeof(p), L02_REC_DIR "/sensors_%s_%05lu.csv", s_sess, (unsigned long)s_pezzo++);
    s_pezzo_t0 = esp_timer_get_time();
    s_csv = fopen(p, "w");
    if (s_csv) {
        setvbuf(s_csv, NULL, _IOFBF, 16 * 1024);
        fprintf(s_csv, "t_us,frame,imu_ax_g,imu_ay_g,imu_az_g,imu_gx_dps,imu_gy_dps,imu_gz_dps,batt_v\n");
        ESP_LOGI(TAG, "scrivo %s", p);
    }
}

static float leggi_batteria_adc(void);

static void batt_adc_init(void)                 /* idempotente: la chiama anche il controllo carica prima di imu_start */
{
    if (s_adc) return;
    adc_oneshot_unit_init_cfg_t uc = {.unit_id = ADC_UNIT_1};
    if (adc_oneshot_new_unit(&uc, &s_adc) == ESP_OK) {
        adc_oneshot_chan_cfg_t cc = {.atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT};
        adc_oneshot_config_channel(s_adc, ADC_CHANNEL_4, &cc);      /* GPIO20 = ADC1_CH4 */
        adc_cali_curve_fitting_config_t cf = {.unit_id = ADC_UNIT_1, .chan = ADC_CHANNEL_4, .atten = ADC_ATTEN_DB_12,
                                              .bitwidth = ADC_BITWIDTH_DEFAULT};
        adc_cali_create_scheme_curve_fitting(&cf, &s_cali);
    }
}

static float leggi_batteria(void)
{
    if (logger02_analogico) xSemaphoreTake(logger02_analogico, portMAX_DELAY);
    float v = leggi_batteria_adc();
    if (logger02_analogico) xSemaphoreGive(logger02_analogico);
    return v;
}

static float leggi_batteria_adc(void)
{
    int raw, mv;
    if (!s_adc) return -1;
    /* Pin scollegato = galleggia e legge numeri a caso (18/11: "10,56 V" senza partitore né batteria, Daniele).
     * Prova: col pull-down interno (~45 kΩ) un pin libero va a ~0 V; col partitore 100k/33k collegato resta
     * sopra (12 V → ~1,9 V). Poi tolgo il pull-down e leggo il valore vero. */
    gpio_pulldown_en(L02_PIN_BATT_ADC);
    vTaskDelay(pdMS_TO_TICKS(2));
    bool libero = adc_oneshot_read(s_adc, ADC_CHANNEL_4, &raw) != ESP_OK ||
                  (s_cali && adc_cali_raw_to_voltage(s_cali, raw, &mv) == ESP_OK && mv < 150);
    gpio_pulldown_dis(L02_PIN_BATT_ADC);
    if (libero) return -1;
    vTaskDelay(pdMS_TO_TICKS(2));
    if (adc_oneshot_read(s_adc, ADC_CHANNEL_4, &raw) != ESP_OK) return -1;
    if (s_cali && adc_cali_raw_to_voltage(s_cali, raw, &mv) == ESP_OK) {
        float v = mv / 1000.0f * (100.0f + 33.0f) / 33.0f;
        if (v < 2.0f) return -1;                   /* sotto 2 V = partitore non collegato (sul valore grezzo) */
        v = 1.025f * v + 0.01f;                    /* taratura Daniele 25/11: tester 4,0 V contro 3,87 letti */
        v = l02_batt_multimetro(v);                /* 07/12: correzione sul multimetro di Daniele (logger02_batt_logic.h) */
        return v;
    }
    return -1;
}

static void imu_task(void *arg)
{
    uint8_t d[14];
    float pax = 0, pay = 0, paz = 0;
    TickType_t t0 = xTaskGetTickCount();
    while (1) {
        vTaskDelayUntil(&t0, pdMS_TO_TICKS(20));           /* 50 Hz */
        int64_t t = esp_timer_get_time();
        if (r(0x3B, d, 14) != ESP_OK) {
            s_errori++;
            s_ultimo_moto = t;                              /* IMU che non risponde = non spengo */
            continue;
        }
        int16_t v[7];
        for (int i = 0; i < 7; i++) v[i] = (int16_t)(d[2 * i] << 8 | d[2 * i + 1]);
        s_ax = v[0] / 16384.0f; s_ay = v[1] / 16384.0f; s_az = v[2] / 16384.0f;
        s_gx = v[4] / 131.0f;   s_gy = v[5] / 131.0f;   s_gz = v[6] / 131.0f;
        s_campioni++;
        float dacc = fmaxf(fabsf(s_ax - pax), fmaxf(fabsf(s_ay - pay), fabsf(s_az - paz)));
        float g = fmaxf(fabsf(s_gx), fmaxf(fabsf(s_gy), fabsf(s_gz)));
        if (g > GYRO_FERMO || dacc > ACC_FERMO_G) {
            if (++s_moto_fila >= MOTO_FILA) {
                s_ultimo_moto = t;
                s_moto_vero = t;
                logger02_rec_moto();                        /* 25/11: movimento VERO (non l'IMU che non risponde) */
                static int64_t m_inviato;
                if (t - m_inviato > 2000000LL) { m_inviato = t; logger02_link_invia("M"); }   /* alla B, max 1 ogni 2 s */
            }
        } else {
            s_moto_fila = 0;
        }
        pax = s_ax; pay = s_ay; paz = s_az;
        if (s_campioni % 50 == 0) {
            s_batt = leggi_batteria();
            if (s_batt > 0) { s_batt_buf[s_batt_i] = s_batt; s_batt_i = (s_batt_i + 1) % 5; if (s_batt_n < 5) s_batt_n++; }
            else s_batt_n = 0;                   /* non leggibile: il LED si spegne, non invento un colore */
            l02_batt_esito_t be = l02_batt_campione(&s_bl, t, s_batt > 0 ? s_batt : NAN);
            if (be == L02_BATT_SPEGNI) {
                char m[96];
                snprintf(m, sizeof(m), "batteria %.2f V (media %.2f) sotto %.2f V da %d s: mi spengo del tutto", s_batt, s_bl.media,
                         L02_BATT_OFF_V, L02_BATT_OFF_S);
                logger02_spegni_batteria(m, s_bl.media);        /* non ritorna */
            } else if (be == L02_BATT_ASSENTE && s_campioni % (50 * 60) == 0) {
                ESP_LOGW(TAG, "batteria non leggibile: protezione 3,2 V NON attiva");
            }
            if (rete_ok()) s_rete_vista = t;
            int64_t us = s_ultimo_scarico > s_ultimo_inizio ? s_ultimo_scarico : s_ultimo_inizio;   /* 02/12: carica da sveglio */
            logger02_carica_desta(s_batt, (s_in_pausa ? 0 : L02_CARICO_REC) |
                                          (us && t - us < 20000000LL ? L02_CARICO_SCARICO : 0));
        }
        if (s_csv_m && xSemaphoreTake(s_csv_m, pdMS_TO_TICKS(100)) == pdTRUE) {
          if (s_csv && !s_chiusura) {
            fprintf(s_csv, "%lld,%lu,%.4f,%.4f,%.4f,%.2f,%.2f,%.2f,", (long long)t, (unsigned long)logger02_rec_frame(),
                    s_ax, s_ay, s_az, s_gx, s_gy, s_gz);
            if (s_campioni % 50 == 0 && s_batt > 0) fprintf(s_csv, "%.2f", s_batt);
            fputc('\n', s_csv);
            if (t - s_pezzo_t0 > 60000000LL) { fclose(s_csv); s_csv = NULL; apri_csv(); }
          }
          xSemaphoreGive(s_csv_m);
        }
        bool ferma = (s_ripreso || t > MIN_ACCESO_S * 1000000LL) && t - s_ultimo_moto > FERMO_S * 1000000LL && t >= s_calib_fino;
        if (ferma != s_in_pausa && s_campioni % 25 == 0) {     /* pausa/ripresa su A e B (ogni 0,5 s al massimo) */
            s_in_pausa = ferma;
            logger02_rec_pausa(ferma);
            logger02_link_invia(ferma ? "P" : "R");
        }
        if (ferma && s_campioni % 50 == 0 && !resto_sveglio_per_scarico(t)) {     /* una volta al secondo basta */
            logger02_dormi("bici ferma da 2 minuti, niente da scaricare");
        }
    }
}

esp_err_t logger02_imu_start(void)
{
    i2c_master_bus_handle_t bus;
    if (i2c_master_get_bus_handle(0, &bus) != ESP_OK) {
        /* 09/12: il bus I2C 0 lo apre la camera; senza camera (flat staccato, scheda nuova) il vecchio ESP_ERROR_CHECK
         * faceva riavviare la scheda all'infinito. Lo apro io sugli stessi pin della SCCB. */
        i2c_master_bus_config_t bc = {.i2c_port = 0, .sda_io_num = CONFIG_EXAMPLE_MIPI_CSI_SCCB_SDA_PIN,
                                      .scl_io_num = CONFIG_EXAMPLE_MIPI_CSI_SCCB_SCL_PIN, .clk_source = I2C_CLK_SRC_DEFAULT,
                                      .glitch_ignore_cnt = 7, .flags.enable_internal_pullup = true};
        if (i2c_new_master_bus(&bc, &bus) != ESP_OK) {
            ESP_LOGE(TAG, "bus I2C 0 non apribile: niente IMU");
            return ESP_FAIL;
        }
        ESP_LOGW(TAG, "camera assente: bus I2C 0 aperto dall'IMU");
    }
    i2c_device_config_t dc = {.dev_addr_length = I2C_ADDR_BIT_LEN_7, .device_address = MPU, .scl_speed_hz = 100000};
    if (i2c_master_bus_add_device(bus, &dc, &s_mpu) != ESP_OK) {
        ESP_LOGE(TAG, "MPU6050 non aggiungibile al bus");
        return ESP_FAIL;
    }
    uint8_t who = 0;
    if (r(0x75, &who, 1) != ESP_OK || who != 0x68) {
        ESP_LOGE(TAG, "MPU6050 non risponde (WHO_AM_I 0x%02x)", who);
        return ESP_FAIL;
    }
    {   /* 27/11: perche' mi sono svegliato? nel registro errori (W), letto prima di riconfigurare l'IMU */
        uint8_t st = 0, pwr = 0, thr = 0;
        r(0x3A, &st, 1); r(0x6B, &pwr, 1); r(0x1F, &thr, 1);
        int causa = (int)esp_sleep_get_wakeup_cause();
        unsigned long long ext1 = causa == ESP_SLEEP_WAKEUP_EXT1 ? (unsigned long long)esp_sleep_get_ext1_wakeup_status() : 0;
        ESP_LOGW(TAG, "risveglio: causa %d (%s), ext1 0x%llx, pin INT %d, IMU INT_STATUS 0x%02x (moto %d), PWR 0x%02x, MOT_THR %u%s",
                 causa, causa == ESP_SLEEP_WAKEUP_EXT1 ? "pin" : causa == ESP_SLEEP_WAKEUP_TIMER ? "timer" :
                 causa == ESP_SLEEP_WAKEUP_UNDEFINED ? "non da sonno" : "altro", ext1, gpio_get_level(L02_PIN_IMU_INT),
                 st, (st & 0x40) ? 1 : 0, pwr, thr, logger02_guardia_sonno_scattata() ? ", GUARDIA SONNO scattata" : "");
    }
    if ((s_passo_sonno >> 8) == PASSO_MAGIC) {         /* 02/12: dov'era il sonno se non ci siamo arrivati */
        uint32_t n = s_passo_sonno & 0xFF;
        if (esp_reset_reason() != ESP_RST_DEEPSLEEP)
            ESP_LOGE(TAG, "SONNO INTERROTTO (riavvio %d) al passo %lu: %s", (int)esp_reset_reason(), (unsigned long)n,
                     n < sizeof(s_passi) / sizeof(s_passi[0]) ? s_passi[n] : "?");
        s_passo_sonno = 0;
    }
    batt_registro();                   /* 07/12: spenta/non avviata per batteria prima di questo avvio -> registro errori */
    if (s_fv_magic == FV_MAGIC && s_fv_n) {   /* 18/12 */
        ESP_LOGW(TAG, "prima di questo avvio: %lu risvegli senza moto vero, riaddormentata subito (niente camere ne' wifi)",
                 (unsigned long)s_fv_n);
    }
    s_fv_magic = 0; s_fv_n = 0;
    if (s_rip_magic == RIP_MAGIC) {     /* 07/12: ripartita da sola dal ricontrollo a tempo */
        ESP_LOGW(TAG, "dopo la protezione batteria tornata pronta a %.2f V (%lu controlli ogni %d s): dormiva aspettando il moto",
                 s_rip_v, (unsigned long)s_rip_n, L02_BATT_RICONTROLLO_S);
        s_rip_magic = 0;
    }
    w(0x6B, 0x00); w(0x6C, 0x00);      /* sveglia, tutti gli assi */
    w(0x1A, 0x03);                      /* DLPF 44 Hz */
    w(0x1B, 0x00); w(0x1C, 0x00);       /* ±250 °/s, ±2 g */
    w(0x38, 0x00);
    uint8_t s; r(0x3A, &s, 1);          /* pulisce il latch dell'INT */

    batt_adc_init();

    s_csv_m = xSemaphoreCreateMutex();
    s_ultimo_moto = esp_timer_get_time();
    if (s_salva.magic == SALVA_MAGIC) {                 /* dopo un riavvio pulito: stessi tempi di prima */
        int64_t t = esp_timer_get_time();
        s_ultimo_moto = t - s_salva.fermo_us;
        s_rete_vista = t - s_salva.rete_eta_us;
        if (s_salva.sveglio_us > 0) s_sveglio_fino = t + s_salva.sveglio_us;
        s_ripreso = true;
        s_salva.magic = 0;
        ESP_LOGW(TAG, "dopo il riavvio pulito n.%d: ferma da %lld s, rete vista %lld s fa", s_riavvii,
                 (long long)(s_salva.fermo_us / 1000000), (long long)(s_salva.rete_eta_us / 1000000));
    }
    apri_csv();
    xTaskCreatePinnedToCore(imu_task, "imu", 4096, NULL, 9, NULL, 0);
    ESP_LOGI(TAG, "MPU6050 ok, 50 Hz; spegnimento dopo %d s fermo", FERMO_S);
    return ESP_OK;
}

float logger02_batteria_v(void)
{
    return s_batt;
}

float logger02_batteria_riposo_v(int n)
{
    batt_adc_init();
    float s = 0;
    int k = 0;
    for (int i = 0; i < n; i++) {
        float v = leggi_batteria();
        if (v > 0) { s += v; k++; }
    }
    return k ? s / k : -1;
}

float logger02_batteria_media_v(void)
{
    int n = s_batt_n;
    if (!n) return -1;
    float s = 0;
    for (int k = 0; k < n; k++) s += s_batt_buf[k];
    return s / n;
}

void logger02_imu_stato(char *json, size_t n)
{
    int64_t fermo = (esp_timer_get_time() - s_ultimo_moto) / 1000000;
    char bv[24];
    if (s_batt > 0) snprintf(bv, sizeof(bv), "%.2f", s_batt);
    else snprintf(bv, sizeof(bv), "\"non collegata\"");
    snprintf(json, n, "{\"campioni\":%lu,\"errori\":%lu,\"acc_g\":[%.3f,%.3f,%.3f],\"gyro_dps\":[%.2f,%.2f,%.2f],"
             "\"fermo_s\":%lld,\"spegne_dopo_s\":%d,\"batteria_v\":%s,\"batt_media_v\":%.2f,\"led\":\"%s\","
             "\"protezione_3v\":\"%s\",\"batt_avvio_v\":%.2f,\"calib_resta_s\":%d,\"ultima_carica\":\"%s\",\"in_carica\":\"%s\"}",
             (unsigned long)s_campioni, (unsigned long)s_errori, s_ax, s_ay, s_az, s_gx, s_gy, s_gz,
             (long long)fermo, FERMO_S, bv, logger02_batteria_media_v(), logger02_led_stato(),
             s_bl.n ? "attiva: spegne sotto 3,20 V, riparte da sola sopra 3,30 V (controllo ogni 5 min)" : "batteria non leggibile: NON attiva", s_batt_avvio_v,
             logger02_calib_resta_s(),
             logger02_carica_json(), logger02_carica_desta_nome());
}

/* arma il motion interrupt come imu_wake.py "arma" (taratura di stamattina) */
static bool arma_imu(void)
{
    w(0x6B, 0x00);
    w(0x1C, 0x04);          /* ±2 g + passa-alto 0,63 Hz */
    w(0x1F, MOT_THR);       /* 27/11: 1 -> 2 (Daniele: "proprio di un micro") */
    w(0x20, 1);             /* MOT_DUR 1 campione */
    w(0x69, 0x15);
    w(0x37, 0x20);          /* INT attivo alto, push-pull, latch */
    w(0x38, 0x40);          /* solo MOT_INT */
    vTaskDelay(pdMS_TO_TICKS(50));
    w(0x6C, (3 << 6) | 0x07);   /* basso consumo 40 Hz, giroscopio spento */
    w(0x6B, 0x28);              /* CYCLE */
    uint8_t s;
    r(0x3A, &s, 1);
    vTaskDelay(pdMS_TO_TICKS(300));
    r(0x3A, &s, 1);
    return !(s & 0x40) && !gpio_get_level(L02_PIN_IMU_INT);
}

uint32_t g_dormi_prova_s;   /* >0: sveglia anche a tempo (solo per le prove dal web) */

void logger02_dormi(const char *motivo)
{
    logger02_cane_verso_sonno();                     /* 02/12: anche l'attesa qui sotto, se non finisce, riparte */
    if (__atomic_exchange_n(&s_chiusura, 1, __ATOMIC_SEQ_CST)) {   /* riavvio pulito già in corso */
        vTaskDelay(portMAX_DELAY);
    }
    for (int i = 0; i < 600 && logger02_sd_formatto(); i++) vTaskDelay(pdMS_TO_TICKS(100));   /* 26/11: mai a meta' formato */
    ESP_LOGW(TAG, "deep sleep: %s", motivo);
    bool a = logger02_ruolo()->is_a;
    PASSO(1);
    if (a) logger02_link_invia("Z");                 /* prima la B */
    PASSO(2);
    guardia_sonno_arma();                            /* 27/11: se qualcosa qui sotto si appende, fra 20 s si dorme lo stesso */
    PASSO(3);
    logger02_rec_stop();
    PASSO(4);
    chiudi_csv_imu();
    PASSO(5);
    logger02_ruota_chiudi();                         /* il BLE muore col C6 in reset: basta chiudere il file */
    PASSO(6);
    logger02_salute_chiudi();
    PASSO(7);
    aspetta_scarichi();

    PASSO(8);
    logger02_rec_standby();                          /* camera in standby */
    PASSO(9);
    logger02_led_spegni();                           /* LED batteria: uscite basse */
    logger02_led_tieni_spento();                     /* 02/12: e tenute a massa nel sonno (liberi = rosso acceso) */
    /* tutto quello che non serve per svegliarsi: spento e tenuto spento durante il deep sleep */
    const struct { int pin, livello; } off[] = {
        {L02_PIN_C6_EN, 0},      /* wifi C6 in reset */
        {L02_PIN_SD_PWR, 1},     /* SD senza alimentazione */
        {L02_PIN_ETH_RST, 0},    /* PHY Ethernet in reset */
        {L02_PIN_PA, 0},         /* amplificatore audio spento */
    };
    PASSO(10);
    for (size_t i = 0; i < sizeof(off) / sizeof(off[0]); i++) {
        gpio_set_direction(off[i].pin, GPIO_MODE_OUTPUT);
        gpio_set_level(off[i].pin, off[i].livello);
        gpio_hold_en(off[i].pin);
    }

    if (a && s_per_sempre) {
        PASSO(11);
        w(0x6B, 0x40);                               /* 07/12 batteria: IMU in sleep, nessun risveglio dal movimento */
        PASSO(12);
        batt_arma_ricontrollo();                     /* solo timer: ogni 5 min legge la batteria, riparte sopra 3,30 V */
        gpio_set_direction(L02_PIN_WAKE, GPIO_MODE_OUTPUT);
        gpio_set_level(L02_PIN_WAKE, 0);
        gpio_hold_en(L02_PIN_WAKE);                  /* la B resta addormentata */
    } else if (a) {
        PASSO(11);
        if (!arma_imu()) {
            ESP_LOGW(TAG, "la bici si muove allo spegnimento: resto acceso");
            esp_restart();
        }
        s_imu_armata = true;
        PASSO(12);
        gpio_set_level(L02_PIN_WAKE, 0);
        rtc_gpio_pulldown_en(L02_PIN_IMU_INT);
        esp_sleep_enable_ext1_wakeup_io(1ULL << L02_PIN_IMU_INT, ESP_EXT1_WAKEUP_ANY_HIGH);
        if (g_dormi_prova_s) esp_sleep_enable_timer_wakeup((uint64_t)g_dormi_prova_s * 1000000ULL);
        PASSO(13);
        logger02_carica_arma_sonno();                /* 02/12: risveglio a tempo per vedere la carica (logger02_carica.c) */
    } else {
        rtc_gpio_pulldown_en(L02_PIN_WAKE);
        esp_sleep_enable_ext1_wakeup_io(1ULL << L02_PIN_WAKE, ESP_EXT1_WAKEUP_ANY_HIGH);
        for (int i = 0; i < 200 && gpio_get_level(L02_PIN_WAKE); i++) {
            vTaskDelay(pdMS_TO_TICKS(50));           /* aspetta che la A abbassi WAKE (max 10 s) */
        }
    }
    PASSO(14);
    logger02_cane_dormi();
    esp_deep_sleep_start();
}

/* ---------------------------------------------------------------- 07/12 protezione batteria (Daniele: spegnersi del tutto) */
/* Immagine OTA ancora da confermare: prima di un sonno senza risvegli la confermo, se no la guardia (3 min di rete) non arriva
 * mai e al riavvio il bootloader tornerebbe SILENZIOSAMENTE a una versione senza protezione. */
static void conferma_ota_se_pending(void)
{
    esp_ota_img_states_t st;
    if (esp_ota_get_state_partition(esp_ota_get_running_partition(), &st) == ESP_OK && st == ESP_OTA_IMG_PENDING_VERIFY) {
        esp_ota_mark_app_valid_cancel_rollback();
        ESP_LOGW(TAG, "firmware nuovo confermato prima dello spegnimento per batteria");
    }
}

/* il motivo resta in NVS (lo spegnimento chiude la SD prima che il registro errori venga riletto): al prossimo avvio
 * logger02_batt_registro() lo scrive nel registro errori. tipo 1 = spenta da accesa, 2 = non avviata */
static void batt_nvs_salva(uint8_t tipo, float media)
{
    nvs_handle_t h;
    if (nvs_open("batt", NVS_READWRITE, &h) != ESP_OK) return;
    uint32_t n = 0;
    nvs_get_u32(h, "n", &n);
    nvs_set_u32(h, "n", n + 1);
    nvs_set_u8(h, "tipo", tipo);
    nvs_set_u16(h, "mv", (uint16_t)(media > 0 ? media * 1000 : 0));
    nvs_commit(h);
    nvs_close(h);
}

static void batt_registro(void)
{
    nvs_handle_t h;
    if (nvs_open("batt", NVS_READWRITE, &h) != ESP_OK) return;
    uint8_t tipo = 0; uint16_t mv = 0; uint32_t n = 0;
    if (nvs_get_u8(h, "tipo", &tipo) == ESP_OK && tipo) {
        nvs_get_u16(h, "mv", &mv); nvs_get_u32(h, "n", &n);
        ESP_LOGE(TAG, "prima di questo avvio: %s per batteria a %.2f V (soglia %.2f V, volta n.%lu)",
                 tipo == 1 ? "SPENTA" : "NON AVVIATA", mv / 1000.0f, tipo == 1 ? L02_BATT_OFF_V : L02_BATT_START_V, (unsigned long)n);
        nvs_set_u8(h, "tipo", 0);
        nvs_commit(h);
    }
    nvs_close(h);
}

/* da accesa (task IMU, A): chiude tutto, B a dormire, LED a massa, deep sleep col SOLO timer del ricontrollo batteria */
void logger02_spegni_batteria(const char *motivo, float media_v)
{
    ESP_LOGE(TAG, "SPEGNIMENTO BATTERIA: %s", motivo);
    batt_nvs_salva(1, media_v);
    conferma_ota_se_pending();
    s_per_sempre = true;
    logger02_dormi(motivo);                          /* non ritorna */
}

/* all'avvio (solo A, in app_main prima di camere, wifi, saluto, registrazione): media di 6 letture in 3 s sotto 3,3 V =
 * non avvio niente: WAKE basso (la B dorme), LED a massa, periferiche spente, deep sleep col solo timer del ricontrollo.
 * Batteria non leggibile = avvio normale + avviso. */
void logger02_batt_avvio(void)
{
    if (!logger02_ruolo()->is_a) return;
    batt_adc_init();
    float v[6];
    for (int i = 0; i < 6; i++) {
        v[i] = leggi_batteria();
        vTaskDelay(pdMS_TO_TICKS(500));
    }
    float media;
    bool ok = l02_batt_avvio_ok(v, 6, &media);
    if (media < 0) {
        ESP_LOGW(TAG, "batteria non leggibile all'avvio: protezione 3,2 V NON attiva, avvio normale");
        return;
    }
    if (ok) {
        s_batt_avvio_v = media;
        ESP_LOGI(TAG, "batteria all'avvio %.2f V (non avvio sotto %.2f V)", media, L02_BATT_START_V);
        return;
    }
    ESP_LOGE(TAG, "batteria %.2f V sotto %.2f V all'avvio: non avvio, mi spengo del tutto", media, L02_BATT_START_V);
    batt_nvs_salva(2, media);
    conferma_ota_se_pending();
    logger02_led_tieni_spento();                     /* LED a massa e tenuti: niente rosso a scheda spenta */
    gpio_hold_dis(L02_PIN_WAKE);
    gpio_set_direction(L02_PIN_WAKE, GPIO_MODE_OUTPUT);
    gpio_set_level(L02_PIN_WAKE, 0);                 /* B: WAKE basso >3 s la fa dormire (wake_task) */
    vTaskDelay(pdMS_TO_TICKS(4000));
    gpio_hold_en(L02_PIN_WAKE);
    const struct { int pin, livello; } off[] = {
        {L02_PIN_C6_EN, 0}, {L02_PIN_SD_PWR, 1}, {L02_PIN_ETH_RST, 0}, {L02_PIN_PA, 0},
    };
    for (size_t i = 0; i < sizeof(off) / sizeof(off[0]); i++) {
        gpio_hold_dis(off[i].pin);
        gpio_set_direction(off[i].pin, GPIO_MODE_OUTPUT);
        gpio_set_level(off[i].pin, off[i].livello);
        gpio_hold_en(off[i].pin);
    }
    batt_arma_ricontrollo();                         /* solo timer: riparte da sola sopra 3,30 V */
    logger02_cane_dormi();
    esp_deep_sleep_start();
}

/* PRIMA di tutto in app_main (prima di NVS, cane dell'avvio, modo carica, camere, wifi, LED, B). Solo se il risveglio e' il
 * timer della batteria: legge la batteria e decide. Diverso dal risveglio a tempo tolto il 03/12 (carica, ogni 120 s, crash
 * 11:54 e blocco 18:12): qui niente NVS, niente SD, niente LED, niente log, niente rtc_gpio, variabili RTC azzerate a ogni
 * accensione e valide solo col magic, cane breve (10 s) armato all'ingresso e spento prima di dormire. Pin: restano tenuti
 * dal sonno (LED a massa, C6/SD/PHY/audio spenti, WAKE basso): qui non si tocca nessun pin. */
void logger02_batt_risveglio(void)
{
    if (esp_sleep_get_wakeup_cause() != ESP_SLEEP_WAKEUP_TIMER || s_rb_magic != RB_MAGIC) { s_rb_magic = 0; return; }
    logger02_cane_controllo_batt();
    batt_adc_init();
    float v[L02_BATT_RICONTROLLO_N], m;
    for (int i = 0; i < L02_BATT_RICONTROLLO_N; i++) {
        v[i] = leggi_batteria_adc();
        if (i + 1 < L02_BATT_RICONTROLLO_N) vTaskDelay(pdMS_TO_TICKS(20));
    }
    bool riparti = l02_batt_riparti(v, L02_BATT_RICONTROLLO_N, &m);
    if (s_rb_controlli < 0xFFFFFFu) s_rb_controlli++;
    s_rb_ultima_v = m;
    if (riparti) {
        s_rip_magic = RIP_MAGIC; s_rip_n = s_rb_controlli; s_rip_v = m;
        s_rb_magic = 0;
        /* 18/12 Daniele: «se era sopra e si stava caricando mica si deve svegliare»: la notte 17-18/12 l'avvio completo qui
         * (camere, wifi, scarico del Mac) la riportava sotto 3,2 V in 10-30 min, 10 volte, e la batteria non si caricava.
         * Ora torna solo PRONTA: IMU armata e deep sleep con la sola sveglia del moto, come dopo un giro. Se l'IMU non si arma
         * (non risponde, o la bici si muove proprio adesso) avvio normale: mai a dormire senza una sveglia. */
        bool armata = imu_presto_apri() && arma_imu();
        imu_presto_chiudi();
        logger02_cane_spegni_batt();                 /* il cane dell'avvio lo riarma logger02_cane_avvio */
        if (armata) dormi_col_moto();                /* non ritorna */
        return;
    }
    esp_sleep_disable_wakeup_source(ESP_SLEEP_WAKEUP_ALL);
    esp_sleep_enable_timer_wakeup((uint64_t)L02_BATT_RICONTROLLO_S * 1000000ULL);
    logger02_cane_spegni_batt();
    esp_deep_sleep_start();
}

/* ------------------------------------------------- 18/12 Daniele: «verifica se c'e' altro che lo fa svegliare... deve dormire» */
/* Dal 07/12 al 17/12 l'IMU (soglia al minimo, Daniele 17/11 e 27/11) ha acceso la A 14 volte con la bici ferma in officina
 * (sensori: nessun campione sopra 5 gradi/s per tutta l'accensione), 7 min ciascuna con camere, wifi e saluto. La soglia
 * resta al minimo (si vede ogni partenza): al risveglio la A guarda l'IMU per CONF_MOTO_S secondi PRIMA di camere, wifi,
 * saluto e B; parte solo con moto vero (CONF_MOTO_CAMPIONI campioni mossi, stessa regola del fermo), se no riarma l'IMU e
 * ridorme. Vale anche per il timer della guardia del sonno (che riavviava tutto per riprovare a dormire). */
#define CONF_MOTO_S        8
#define CONF_MOTO_CAMPIONI 25        /* 0,5 s di campioni mossi a 50 Hz: un colpo al banco no, una partenza si' */
static i2c_master_bus_handle_t s_bus_presto;

static bool imu_presto_apri(void)
{
    i2c_master_bus_config_t bc = {.i2c_port = 0, .sda_io_num = CONFIG_EXAMPLE_MIPI_CSI_SCCB_SDA_PIN,
                                  .scl_io_num = CONFIG_EXAMPLE_MIPI_CSI_SCCB_SCL_PIN, .clk_source = I2C_CLK_SRC_DEFAULT,
                                  .glitch_ignore_cnt = 7, .flags.enable_internal_pullup = true};
    if (i2c_new_master_bus(&bc, &s_bus_presto) != ESP_OK) { s_bus_presto = NULL; return false; }
    i2c_device_config_t dc = {.dev_addr_length = I2C_ADDR_BIT_LEN_7, .device_address = MPU, .scl_speed_hz = 100000};
    uint8_t who = 0;
    if (i2c_master_bus_add_device(s_bus_presto, &dc, &s_mpu) != ESP_OK) { s_mpu = NULL; return false; }
    return r(0x75, &who, 1) == ESP_OK && who == 0x68;
}

/* il bus lo riapre la camera (example_video_init) o imu_start */
static void imu_presto_chiudi(void)
{
    if (s_mpu) { i2c_master_bus_rm_device(s_mpu); s_mpu = NULL; }
    if (s_bus_presto) { i2c_del_master_bus(s_bus_presto); s_bus_presto = NULL; }
}

/* i pin restano tenuti dal sonno di prima (WAKE basso = B addormentata, LED a massa, C6/SD/PHY/audio spenti) */
static void dormi_col_moto(void)
{
    esp_sleep_disable_wakeup_source(ESP_SLEEP_WAKEUP_ALL);
    rtc_gpio_pulldown_en(L02_PIN_IMU_INT);
    esp_sleep_enable_ext1_wakeup_io(1ULL << L02_PIN_IMU_INT, ESP_EXT1_WAKEUP_ANY_HIGH);
    esp_deep_sleep_start();
}

void logger02_conferma_moto(void)
{
    esp_sleep_wakeup_cause_t c = esp_sleep_get_wakeup_cause();
    if (!logger02_ruolo()->is_a || (c != ESP_SLEEP_WAKEUP_EXT1 && c != ESP_SLEEP_WAKEUP_TIMER)) return;   /* accensione, reset: si parte */
    esp_ota_img_states_t st;                         /* immagine OTA da confermare: avvio normale, mai interferire */
    if (esp_ota_get_state_partition(esp_ota_get_running_partition(), &st) == ESP_OK && st == ESP_OTA_IMG_PENDING_VERIFY) return;
    if (!imu_presto_apri()) { imu_presto_chiudi(); return; }          /* IMU muta: avvio normale come prima */
    w(0x6B, 0x00); w(0x6C, 0x00); w(0x1A, 0x03); w(0x1B, 0x00); w(0x1C, 0x00); w(0x38, 0x00);
    uint8_t d[14], s;
    r(0x3A, &s, 1);
    float pax = 0, pay = 0, paz = 0;
    int mossi = 0, fila = 0;
    TickType_t t0 = xTaskGetTickCount();
    for (int i = 0; i < CONF_MOTO_S * 50 && mossi < CONF_MOTO_CAMPIONI; i++) {
        vTaskDelayUntil(&t0, pdMS_TO_TICKS(20));
        if (r(0x3B, d, 14) != ESP_OK) { imu_presto_chiudi(); return; }   /* IMU che non risponde = non dormo */
        int16_t v[7];
        for (int k = 0; k < 7; k++) v[k] = (int16_t)(d[2 * k] << 8 | d[2 * k + 1]);
        float ax = v[0] / 16384.0f, ay = v[1] / 16384.0f, az = v[2] / 16384.0f;
        float g = fmaxf(fabsf(v[4] / 131.0f), fmaxf(fabsf(v[5] / 131.0f), fabsf(v[6] / 131.0f)));
        float dacc = i ? fmaxf(fabsf(ax - pax), fmaxf(fabsf(ay - pay), fabsf(az - paz))) : 0;
        pax = ax; pay = ay; paz = az;
        fila = (g > GYRO_FERMO || dacc > ACC_FERMO_G) ? fila + 1 : 0;
        if (fila >= MOTO_FILA) mossi++;
        logger02_cane_nutri();
    }
    if (mossi >= CONF_MOTO_CAMPIONI) { imu_presto_chiudi(); return; }   /* moto vero: avvio normale */
    bool armata = arma_imu();
    imu_presto_chiudi();
    if (!armata) return;                             /* si muove proprio adesso: avvio normale */
    if (s_fv_magic != FV_MAGIC) { s_fv_magic = FV_MAGIC; s_fv_n = 0; }
    s_fv_n++;
    logger02_cane_dormi();
    dormi_col_moto();                                /* non ritorna */
}
