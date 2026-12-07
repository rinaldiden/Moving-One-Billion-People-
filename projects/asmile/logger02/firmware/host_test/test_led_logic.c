/* Prova a secco del LED che respira (logger02_led_logic.h): cc -I../main test_led_logic.c -lm && ./a.out */
#include <stdio.h>
#include "logger02_led_logic.h"
static int bad;
static void chk(const char *n, bool got, bool want){ printf("%s %s\n", got==want?"ok  ":"KO  ", n); if(got!=want) bad=1; }
#define S L02_LED_SPENTO
#define V L02_LED_VERDE
#define A L02_LED_ARANCIO
#define R L02_LED_ROSSO
int main(void){
    /* fasce di Daniele 26/11, partendo da spento (accensione) */
    chk("4,20 V verde", l02_led_colore(S, 4.20f)==V, true);
    chk("3,60 V verde", l02_led_colore(S, 3.60f)==V, true);
    chk("4,30 V (in carica) verde", l02_led_colore(S, 4.30f)==V, true);
    chk("3,59 V arancione", l02_led_colore(S, 3.59f)==A, true);
    chk("3,40 V arancione (07/12: confine 3,4)", l02_led_colore(S, 3.40f)==A, true);
    chk("3,29 V rosso", l02_led_colore(S, 3.29f)==R, true);
    chk("3,20 V rosso", l02_led_colore(S, 3.20f)==R, true);
    chk("07/12: 3,10 V (sotto lo spegnimento a 3,2) spento", l02_led_colore(S, 3.10f)==S, true);
    chk("07/12: rosso a 3,15 V si spegne", l02_led_colore(R, 3.15f)==S, true);
    chk("07/12: 2,94 V (stamattina) spento", l02_led_colore(R, 2.94f)==S, true);
    chk("non leggibile (-1) spento", l02_led_colore(V, -1.0f)==S, true);
    chk("NaN spento", l02_led_colore(A, NAN)==S, true);
    /* isteresi: vicino al confine resta il colore di prima, oltre l'isteresi cambia */
    chk("verde a 3,58 resta verde", l02_led_colore(V, 3.58f)==V, true);
    chk("verde a 3,56 passa arancione", l02_led_colore(V, 3.56f)==A, true);
    chk("arancione a 3,62 resta arancione", l02_led_colore(A, 3.62f)==A, true);
    chk("arancione a 3,64 passa verde", l02_led_colore(A, 3.64f)==V, true);
    chk("arancione a 3,38 resta arancione", l02_led_colore(A, 3.38f)==A, true);
    chk("arancione a 3,36 passa rosso", l02_led_colore(A, 3.36f)==R, true);
    chk("rosso a 3,42 resta rosso", l02_led_colore(R, 3.42f)==R, true);
    chk("rosso a 3,44 passa arancione", l02_led_colore(R, 3.44f)==A, true);
    chk("rosso a 4,1 (messo in carica) passa verde", l02_led_colore(R, 4.10f)==V, true);
    /* sfarfallio: tensione che oscilla 3,39/3,41 col carico non cambia colore a ogni lettura */
    { l02_led_colore_t c = A; int cambi = 0;
      for (int i = 0; i < 100; i++) { l02_led_colore_t n = l02_led_colore(c, (i%2)?3.41f:3.39f); if (n!=c) cambi++; c = n; }
      chk("3,39/3,41 alternati: nessun cambio", cambi==0, true); }
    /* respiro */
    chk("respiro: buio a inizio", l02_led_respiro(0) < 0.001f, true);
    chk("respiro: pieno a meta'", fabsf(l02_led_respiro(L02_LED_RESPIRO_MS/2)-1.0f) < 0.001f, true);
    chk("respiro: buio a fine (un respiro intero = 0)", l02_led_respiro(L02_LED_RESPIRO_MS) < 0.001f, true);
    chk("respiro: simmetrico (1/4 = 3/4)", fabsf(l02_led_respiro(L02_LED_RESPIRO_MS/4)-l02_led_respiro(L02_LED_RESPIRO_MS*3/4)) < 0.001f, true);
    { int sale = 1; float p = -1; for (uint32_t t = 0; t <= L02_LED_RESPIRO_MS/2; t += 20) { float b = l02_led_respiro(t); if (b < p - 1e-6f) sale = 0; p = b; }
      chk("respiro: sale senza scatti fino a meta'", sale, true); }
    chk("respiro: piano all'inizio (a 1/8 sotto il 15%)", l02_led_respiro(L02_LED_RESPIRO_MS/8) < 0.15f, true);   /* 01/12: 5 s, prima 8 */
    /* colori */
    { float c[3]; l02_led_rgb(V, 1.0f, c); chk("verde: solo G, al massimo", c[0]==0 && c[2]==0 && fabsf(c[1]-L02_LED_MAX)<1e-6f, true); }
    { float c[3]; l02_led_rgb(A, 1.0f, c); chk("arancione: R pieno + un quarto di G", c[0]>c[1] && c[1]>0 && c[2]==0, true); }
    { float c[3]; l02_led_rgb(R, 0.5f, c); chk("rosso a meta' respiro: solo R, meta'", c[1]==0 && c[2]==0 && fabsf(c[0]-0.5f*L02_LED_MAX)<1e-6f, true); }
    { float c[3]; l02_led_rgb(S, 1.0f, c); chk("spento: tutto 0", c[0]==0 && c[1]==0 && c[2]==0, true); }
    printf(bad ? "\nQUALCOSA NON VA\n" : "\ntutto ok\n");
    return bad;
}
