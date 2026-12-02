/* Prova a secco della carica vista dalla tensione (logger02_carica_logic.h): cc -I../main test_carica_logic.c -lm && ./a.out */
#include <stdio.h>
#include "logger02_carica_logic.h"
static int bad;
static void chk(const char *n, bool got, bool want){ printf("%s %s\n", got==want?"ok  ":"KO  ", n); if(got!=want) bad=1; }

/* dormendo: serie di tensioni a riposo, una ogni passo; ritorna il risveglio (1..) in cui vede la carica, 0 = mai */
static int sonno(const float *v, int n)
{
    l02_carica_sonno_t s; l02_carica_sonno_azzera(&s);
    for (int i = 0; i < n; i++) if (l02_carica_sonno(&s, v[i], L02_CARICA_PASSO_S)) return i + 1;
    return 0;
}

/* sveglia: tensione costante o rampa per sec secondi; ritorna l'esito finale e il secondo in cui arriva */
static l02_carica_esito_t corri(l02_carica_sveglia_t *c, float v0, float mv_min, int sec, int *quando)
{
    for (int i = 0; i < sec; i++) {
        l02_carica_esito_t e = l02_carica_sveglia(c, v0 + mv_min / 1000.0f * i / 60.0f);
        if (e != L02_CARICA_CONTINUA) { if (quando) *quando = i; return e; }
    }
    return L02_CARICA_CONTINUA;
}

int main(void){
    /* --- dormendo --- */
    float ferma[20]; for (int i = 0; i < 20; i++) ferma[i] = 3.90f - 0.0005f * i;        /* cala piano: non carica */
    chk("a riposo che cala: mai in carica", sonno(ferma, 20) == 0, true);
    float rilasso[20]; for (int i = 0; i < 20; i++) rilasso[i] = 3.80f + 0.025f * (1 - expf(-i / 2.0f));   /* risale da sola dopo il giro */
    chk("risalita dopo il giro (assestamento): non carica", sonno(rilasso, 20) == 0, true);
    float attacca[10] = {3.80f, 3.80f, 3.80f, 3.86f, 3.87f};
    chk("caricatore attaccato (+60 mV): vista al 4o risveglio", sonno(attacca, 5) == 4, true);
    float piano[20]; for (int i = 0; i < 20; i++) piano[i] = i < 6 ? 3.70f : 3.70f + 0.008f * (i - 5);   /* salita lenta, niente salto */
    chk("salita lenta 8 mV/passo dopo l'assestamento: vista", sonno(piano, 20) > 0, true);
    float rumore[20]; for (int i = 0; i < 20; i++) rumore[i] = 3.85f + ((i % 2) ? 0.004f : -0.004f);
    chk("rumore +-4 mV: mai in carica", sonno(rumore, 20) == 0, true);
    float persa[6] = {3.80f, -1.0f, 3.86f, 3.87f, 3.92f};
    chk("lettura persa in mezzo: non scambia il ritorno per un salto", sonno(persa, 3) == 0, true);

    /* --- sveglia in carica --- */
    l02_carica_sveglia_t c; int q = -1;
    l02_carica_sveglia_azzera(&c);
    chk("carica che sale: continua", corri(&c, 3.70f, 4.0f, 600, NULL) == L02_CARICA_CONTINUA, true);
    chk("colore a 3,74 V sotto carica: rosso", l02_carica_colore(&c) == 3, true);
    float v = c.ultimo;
    chk("cavo staccato (-60 mV): dorme entro 20 s", corri(&c, v - 0.060f, 0, 60, &q) == L02_CARICA_DORMI_STACCATA && q < 20, true);

    l02_carica_sveglia_azzera(&c);
    corri(&c, 3.95f, 0, 30, NULL);
    chk("3,95 V sotto carica: arancione", l02_carica_colore(&c) == 2, true);
    l02_carica_sveglia_azzera(&c);
    corri(&c, 4.12f, 0, 30, NULL);
    chk("4,12 V sotto carica: verde (lampeggia)", l02_carica_colore(&c) == 1 && c.stato == L02_CARICA_IN_CARICA, true);

    l02_carica_sveglia_azzera(&c);                                       /* tensione costante 4,20: dopo 1 h piena */
    chk("4,20 costante: ancora in carica dopo 50 min", corri(&c, 4.20f, 0, 3000, NULL) == L02_CARICA_CONTINUA && c.stato == L02_CARICA_IN_CARICA, true);
    corri(&c, 4.20f, 0, 700, NULL);
    chk("4,20 costante oltre 1 h: piena, verde fisso", c.stato == L02_CARICA_PIENA && l02_carica_colore(&c) == 1, true);
    chk("piena: dopo 30 min dorme", corri(&c, 4.20f, 0, 2000, &q) == L02_CARICA_DORMI_PIENA, true);

    l02_carica_sveglia_azzera(&c);                                       /* caricatore che finisce: cala piano dal picco */
    corri(&c, 4.20f, 0, 300, NULL);
    corri(&c, 4.20f, -1.0f, 1200, NULL);
    chk("caricatore finito (cala 1 mV/min dal picco): piena", c.stato == L02_CARICA_PIENA, true);

    l02_carica_sveglia_azzera(&c);
    chk("letture perse (NaN) non staccano", corri(&c, NAN, 0, 100, NULL) == L02_CARICA_CONTINUA, true);
    l02_carica_sveglia_azzera(&c);
    chk("tetto 10 h", corri(&c, 3.90f, 0.2f, 40000, &q) == L02_CARICA_DORMI_TETTO, true);

    printf(bad ? "\nQUALCOSA NON VA\n" : "\ntutto ok\n");
    return bad;
}
