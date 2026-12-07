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
    chk("tetto 10 h (carica lentissima 0,8 mV/min da 3,50)", corri(&c, 3.50f, 0.8f, 40000, &q) == L02_CARICA_DORMI_TETTO, true);
    /* 07/12: LED rosso lampeggiante a cavo staccato da un pezzo -> se la tensione non sale si torna a dormire */
    l02_carica_sveglia_azzera(&c);
    chk("07/12 entrata falsa, 3,75 V fermi: dorme", corri(&c, 3.75f, 0, 3000, &q) == L02_CARICA_DORMI_STACCATA, true);
    chk("... a 20 min, non prima", q >= 1190 && q <= 1215, true);
    l02_carica_sveglia_azzera(&c);
    { l02_carica_esito_t e = L02_CARICA_CONTINUA; int i;
      for (i = 0; i < 4000 && e == L02_CARICA_CONTINUA; i++) e = l02_carica_sveglia(&c, 3.72f + 0.025f * (1 - expf(-i / 120.0f)));
      chk("assestamento dopo il carico (+25 mV in pochi min) senza cavo: dorme", e == L02_CARICA_DORMI_STACCATA && i < 1300, true); }
    l02_carica_sveglia_azzera(&c);
    chk("carica vera 07/12 (1,6 mV/min a 3,55): continua 2 h", corri(&c, 3.55f, 1.6f, 7200, NULL) == L02_CARICA_CONTINUA, true);
    l02_carica_sveglia_azzera(&c);
    chk("carica a 1 mV/min: continua 1 h", corri(&c, 3.80f, 1.0f, 3600, NULL) == L02_CARICA_CONTINUA, true);
    l02_carica_sveglia_azzera(&c);
    chk("vicino alla piena (4,12 V fermi): decide la piena, non la verifica", corri(&c, 4.12f, 0, 3000, NULL) == L02_CARICA_CONTINUA, true);


    /* --- da sveglio (02/12 pomeriggio) --- */
    {
        l02_carica_desta_t d; int quando;
#define DESTA(v0, sec, car) do { quando = -1; for (int i = 0; i < (sec); i++) if (l02_carica_desta(&d, (v0), (car)) && quando < 0) quando = i; } while (0)
        const int R = L02_CARICO_REC, S = L02_CARICO_SCARICO;
        l02_carica_desta_azzera(&d);
        DESTA(3.90f, 120, 0);
        chk("sveglia ferma senza cavo: non in carica", d.in_carica, false);
        DESTA(3.98f, 60, 0);
        chk("cavo attaccato da ferma (+80 mV): in carica entro 40 s", d.in_carica && quando >= 0 && quando <= 40, true);
        bool fisso = true;
        chk("3,98 V in carica: arancione che lampeggia", l02_carica_desta_colore(&d, &fisso) == 2 && !fisso, true);
        DESTA(3.90f, 30, 0);
        chk("cavo staccato: torna normale entro 20 s", !d.in_carica && quando >= 0 && quando < 20, true);

        l02_carica_desta_azzera(&d);                    /* il caso di oggi: batteria piena, cavo attaccato */
        DESTA(4.16f, 120, 0);
        DESTA(4.22f, 60, 0);
        chk("batteria piena (4,16) + cavo: verde FISSO", d.in_carica && l02_carica_desta_colore(&d, &fisso) == 1 && fisso, true);

        l02_carica_desta_azzera(&d);                    /* camere in pausa: il carico scende, la tensione sale da sola */
        DESTA(3.90f, 120, R | S);
        DESTA(3.95f, 300, S);
        chk("camere in pausa (+50 mV da sole): NON in carica", d.in_carica, false);
        DESTA(3.99f, 300, 0);
        chk("scarico finito (+40 mV da solo): NON in carica", d.in_carica, false);

        l02_carica_desta_azzera(&d);                    /* 03/12: registrando il salto non conta (08:24 LED rosso senza cavo) */
        DESTA(3.90f, 120, R);
        DESTA(3.98f, 60, R);
        chk("registrando, +80 mV: NON in carica (solo da ferma)", d.in_carica, false);
        l02_carica_desta_azzera(&d);                    /* le medie vere di 10 s delle 08:22:50-08:24:40, registrando */
        {
            const float m[] = {3.740f, 3.744f, 3.737f, 3.746f, 3.731f, 3.732f, 3.744f, 3.719f, 3.769f, 3.766f, 3.782f, 3.737f};
            bool mai = true, prima = true;              /* prima: la regola vecchia (salto anche registrando) ci cadeva */
            l02_carica_desta_t v; l02_carica_desta_azzera(&v);
            for (size_t k = 0; k < sizeof(m) / sizeof(m[0]); k++)
                for (int i = 0; i < L02_CARICA_BLOCCO; i++) {
                    l02_carica_desta(&d, m[k], R | S); if (d.in_carica) mai = false;
                    l02_carica_desta(&v, m[k], 0); if (v.in_carica) prima = false;
                }
            chk("03/12 08:24, stesse medie da ferma: scatta (il caso e' riprodotto)", prima, false);
            chk("03/12 08:24 registrando (3,719 -> 3,782): MAI in carica", mai, true);
        }

        l02_carica_desta_azzera(&d);                    /* cavo da ferma, poi le camere ripartono */
        DESTA(3.90f, 120, 0);
        DESTA(3.96f, 60, 0);
        DESTA(3.96f, 60, R | S);
        chk("in carica, camere che ripartono (carico che sale): resta in carica", d.in_carica, true);
        DESTA(3.94f, 60, R);
        chk("in carica, scarico finito (carico scende): resta in carica", d.in_carica, true);
        DESTA(3.94f, 60, R | S);
        chk("in carica, parte uno scarico (-20 mV): non scambiato per stacco", d.in_carica, true);

        l02_carica_desta_azzera(&d);
        for (int i = 0; i < 600; i++) l02_carica_desta(&d, 3.90f + ((i / 3) % 2 ? 0.015f : -0.015f), R | S);
        chk("rumore wifi +-15 mV: mai in carica", d.in_carica, false);
        l02_carica_desta_azzera(&d);                    /* il caso delle 12:30: cavo gia' attaccato all'avvio, 4,27 V */
        DESTA(4.27f, 60, R);
        chk("cavo gia' attaccato all'accensione (4,27 V): in carica entro 40 s", d.in_carica && quando >= 0 && quando <= 40, true);
        l02_carica_desta_azzera(&d);
        DESTA(4.20f, 300, R);
        chk("batteria piena senza cavo (4,20 V): NON in carica", d.in_carica, false);
        {
            l02_carica_sonno_t sn; l02_carica_sonno_azzera(&sn);
            l02_carica_sonno(&sn, 4.26f, L02_CARICA_PASSO_S);
            chk("dormendo, primo risveglio gia' a 4,26 V: in carica", l02_carica_sonno(&sn, 4.26f, L02_CARICA_PASSO_S), true);
        }
        l02_carica_desta_azzera(&d);
        DESTA(NAN, 100, R);
        chk("batteria non leggibile: mai in carica", d.in_carica, false);
    }

    printf(bad ? "\nQUALCOSA NON VA\n" : "\ntutto ok\n");
    return bad;
}
