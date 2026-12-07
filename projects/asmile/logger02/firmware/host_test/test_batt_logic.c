/* Prova a secco della logica reale (logger02_batt_logic.h): cc -I../main test_batt_logic.c -lm && ./a.out
 * Soglie 07/12 (Daniele): spegne sotto 3,2 V veri (10 s consecutivi di media), non avvia sotto 3,3 V. */
#include <stdio.h>
#include "logger02_batt_logic.h"
#define S 1000000LL
static int bad;
static void chk(const char *n, bool got, bool want){ printf("%s %s\n", got==want?"ok  ":"KO  ", n); if(got!=want) bad=1; }
/* simula 1 Hz; ritorna il secondo in cui scatta SPEGNI (-1 = mai) */
static int run(l02_batt_t *b, const float *v, int n, int t0){
    for (int k=0;k<n;k++) if (l02_batt_campione(b,(int64_t)(t0+k)*S,v[k])==L02_BATT_SPEGNI) return k;
    return -1;
}
int main(void){
    /* 1) sotto 3,2 costante: scatta dopo 10 s (finestra piena a 5 s, poi 10 s) */
    { l02_batt_t b={0}; float v[40]; for(int i=0;i<40;i++) v[i]=3.1f; int k=run(&b,v,40,1);
      chk("3,1 V costante: spegne", k>=0, true);
      chk("... non prima di 10 s dalla finestra piena", k>=4+10, true);
      chk("... e non oltre 4+10 s", k<=4+10, true); }
    /* 2) esattamente 3,2 V non spegne; 3,25 nemmeno */
    { l02_batt_t b={0}; float v[60]; for(int i=0;i<60;i++) v[i]=3.2f; chk("3,20 V costante: non spegne", run(&b,v,60,1)==-1, true); }
    { l02_batt_t b={0}; float v[60]; for(int i=0;i<60;i++) v[i]=3.25f; chk("3,25 V: non spegne", run(&b,v,60,1)==-1, true); }
    /* 3) caso di stamattina 07/12: 3,13 -> 2,94 V registrando (letture ogni secondo, rumore di carico +-0,04) */
    { l02_batt_t b={0}; float v[60]; for(int i=0;i<60;i++) v[i]=3.13f-0.19f*i/59.0f+((i%3)-1)*0.04f; int k=run(&b,v,60,1);
      chk("07/12 3,13 -> 2,94 V registrando: spegne", k>=0, true);
      chk("... entro 15 s (era gia' sotto 3,2)", k>=0 && k<=15, true); }
    /* 4) lettura che salta sotto carico: media sopra soglia, nessuno spegnimento per i picchi */
    { float v[120]; for(int i=0;i<120;i++) v[i]=(i%2)?3.9f:2.6f; l02_batt_t c={0};
      chk("a dente di sega 2,6/3,9 (media 3,25): non spegne", run(&c,v,120,1)==-1, true); }
    /* 5) picco singolo basso in batteria sana */
    { l02_batt_t b={0}; float v[60]; for(int i=0;i<60;i++) v[i]=3.9f; v[20]=1.0f; v[21]=0.9f; v[40]=2.0f;
      chk("picchi isolati a 1,0 V in batteria 3,9: non spegne", run(&b,v,60,1)==-1, true); }
    /* 6) calo breve e ritorno sopra */
    { l02_batt_t b={0}; float v[80]; for(int i=0;i<80;i++) v[i]=3.7f; for(int i=10;i<16;i++) v[i]=2.5f;
      chk("calo breve (6 s a 2,5 V in cella a 3,7): non spegne", run(&b,v,80,1)==-1, true); }
    { l02_batt_t b={0}; float v[80]; for(int i=0;i<80;i++) v[i]=3.1f; for(int i=0;i<8;i++) v[i]=3.6f;
      for(int i=15;i<25;i++) v[i]=3.9f;    /* messo in carica a meta': il conteggio riparte */
      int k=run(&b,v,80,1);
      chk("ritorno sopra 3,2 V a meta': scatta solo 10 s DOPO il nuovo calo", k>=25, true); }
    /* 7) batteria assente: non spegne, segnala; poi azzera il conteggio */
    { l02_batt_t b={0}; chk("lettura -1: assente", l02_batt_campione(&b,S,-1.0f)==L02_BATT_ASSENTE, true);
      chk("NaN: assente", l02_batt_campione(&b,2*S,NAN)==L02_BATT_ASSENTE, true);
      chk("0,4 V: assente", l02_batt_campione(&b,3*S,0.4f)==L02_BATT_ASSENTE, true);
      float v[50]; for(int i=0;i<50;i++) v[i]=-1; chk("50 s senza lettura: non spegne", run(&b,v,50,10)==-1, true);
      for(int i=0;i<8;i++) l02_batt_campione(&b,(int64_t)(100+i)*S,3.0f);
      l02_batt_campione(&b,108*S,-1.0f);   /* lettura persa a meta' calo: conteggio azzerato */
      float w[30]; for(int i=0;i<30;i++) w[i]=3.0f; int k=run(&b,w,30,109);
      chk("dopo lettura persa il calo riparte da zero (finestra 5 s + 10 s)", k>=4+10, true); }
    /* 8) avvio: isteresi 3,3 */
    { float m;
      float a[6]={3.13f,3.12f,3.15f,3.11f,3.13f,3.14f}; chk("avvio a 3,13 V (stamattina): rifiuta", !l02_batt_avvio_ok(a,6,&m), true);
      float c[6]={3.25f,3.27f,3.26f,3.28f,3.25f,3.26f}; chk("avvio a 3,26 V (fra 3,2 e 3,3): rifiuta", !l02_batt_avvio_ok(c,6,&m), true);
      float d[6]={3.3f,3.3f,3.3f,3.3f,3.3f,3.3f}; chk("avvio a 3,30 V: parte", l02_batt_avvio_ok(d,6,&m), true);
      float e[6]={3.9f,3.9f,1.0f,3.9f,3.9f,3.9f}; chk("avvio 3,9 V con un picco a 1,0: parte (media 3,4)", l02_batt_avvio_ok(e,6,&m), true);
      float f[6]={2.9f,4.1f,2.9f,2.9f,3.0f,2.9f}; chk("avvio con un picco alto isolato in cella vuota: rifiuta", !l02_batt_avvio_ok(f,6,&m), true);
      float g[6]={-1,-1,-1,-1,-1,-1}; chk("avvio con batteria assente: parte", l02_batt_avvio_ok(g,6,&m), true);
      chk("... media -1", m==-1.0f, true);
      float h[6]={-1,-1,3.1f,-1,3.15f,-1}; chk("avvio con letture miste, valide basse: rifiuta", !l02_batt_avvio_ok(h,6,&m), true); }
    /* 07/12 correzione sul multimetro di Daniele (lettura gia' tarata -> vera) */
    { float x;
      x=l02_batt_multimetro(3.2925f); chk("multimetro: 3,2925 letti -> 3,22 veri (10:51-10:53)", fabsf(x-3.22f)<0.002f, true);
      x=l02_batt_multimetro(3.589f); chk("multimetro: 3,589 letti -> 3,485 veri (11:33)", fabsf(x-3.485f)<0.002f, true);
      x=l02_batt_multimetro(3.7275f); chk("multimetro: 3,7275 letti -> 3,64 veri (12:34)", fabsf(x-3.64f)<0.002f, true);
      x=l02_batt_multimetro(3.18f);  chk("multimetro: 3,18 letti (spenta 11:03) -> 3,10 veri", fabsf(x-3.10f)<0.002f, true);
      x=l02_batt_multimetro(3.10f);  chk("multimetro: sotto il primo punto stessa differenza (-0,08)", fabsf(x-3.02f)<0.002f, true);
      x=l02_batt_multimetro(4.20f);  chk("multimetro: sopra l'ultimo punto stessa differenza (-0,0875)", fabsf(x-4.1125f)<0.002f, true);
      x=l02_batt_multimetro(3.65f);  chk("multimetro: in mezzo interpolato fra 3,626 e 3,672", x>3.52f && x<3.58f, true);
      x=l02_batt_multimetro(-1.0f);  chk("multimetro: batteria assente resta assente", x==-1.0f, true);
      float prev=0; int mono=1; for (float r=2.5f;r<4.5f;r+=0.01f){ float y=l02_batt_multimetro(r); if (y<prev) mono=0; prev=y; }
      chk("multimetro: sempre crescente 2,5-4,5 V", mono, true);
      /* stamattina con la correzione: il logger leggeva 3,28-3,31 a 3,21 veri -> ora spegne li' e non a ~3,12 */
      l02_batt_t b={0}; int64_t t=1; l02_batt_esito_t e=L02_BATT_OK;
      for (int i=0;i<30 && e!=L02_BATT_SPEGNI;i++,t+=1000000) e=l02_batt_campione(&b,t,l02_batt_multimetro(3.27f));
      chk("multimetro: 3,27 letti (~3,197 veri) per 15 s = spegne", e==L02_BATT_SPEGNI, true); }
    /* 9) 07/12 risveglio a tempo da spenta per batteria: riparte da sola sopra 3,30 V */
    { float m;
      float a[5]={3.10f,3.10f,3.11f,3.09f,3.10f}; chk("ricontrollo 3,10 V: resta spenta", !l02_batt_riparti(a,5,&m), true);
      float b[5]={3.31f,3.33f,3.35f,3.32f,3.34f}; chk("ricontrollo 3,31-3,35 V: riparte", l02_batt_riparti(b,5,&m), true);
      float c[5]={3.25f,3.31f,3.32f,3.33f,3.28f}; chk("ricontrollo 3 letture di fila sopra 3,30: riparte", l02_batt_riparti(c,5,&m), true);
      float d[5]={3.10f,3.45f,3.12f,3.11f,3.10f}; chk("ricontrollo picco singolo alto: resta spenta", !l02_batt_riparti(d,5,&m), true);
      float e[5]={3.31f,3.32f,3.20f,3.31f,3.33f}; chk("ricontrollo sopra 3,30 ma mai 3 di fila: resta spenta", !l02_batt_riparti(e,5,&m), true);
      float f[5]={-1,-1,-1,-1,-1}; chk("ricontrollo batteria non leggibile: riparte (come l'avvio)", l02_batt_riparti(f,5,&m), true);
      chk("... media -1", m==-1.0f, true);
      float g[5]={3.31f,-1,3.32f,3.33f,3.34f}; chk("ricontrollo lettura persa in mezzo: 3 di fila dopo, riparte", l02_batt_riparti(g,5,&m), true);
      float h[5]={3.31f,3.32f,-1,3.33f,3.12f}; chk("ricontrollo lettura persa che spezza la fila: resta spenta", !l02_batt_riparti(h,5,&m), true);
      float k[5]={3.30f,3.30f,3.30f,3.29f,3.29f}; chk("ricontrollo esattamente 3,30 x3: riparte", l02_batt_riparti(k,5,&m), true); }
    printf(bad?"ERRORE\n":"TUTTO OK\n");
    return bad;
}
