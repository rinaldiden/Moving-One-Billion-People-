/* Logica pura "resto sveglio per lo scarico" (nessuna dipendenza IDF: si prova sul Mac, vedi ../host_test/). Tempi in us.
 * 25/11 (Daniele): i pezzi registrati con la bici IN MOVIMENTO (pezzi_moto, A + B) tengono sveglio come sotto.
 * 06/12 (Daniele: "il logger deve scaricare al mac i video se ha connessione"; la calibrazione da ferma restava a meta'):
 * anche i pezzi registrati DA FERMO (pezzi = tutti i video, A + B) tengono sveglio, ma SOLO col wifi e solo mentre CALANO
 * (il Mac li scarica e li cancella): 5 min di attesa del primo calo, poi 5 min senza calo = dorme. Un trasferimento aperto
 * o le visite del Mac non contano per loro (il caso del 25/11: Mac che scaricava pezzi da fermo, sveglia fino a 3 h). */
#pragma once
#include <stdbool.h>
#include <stdint.h>
#define ATTESA_SCARICO_S  300    /* pezzi da scaricare, nessuno ancora sceso (03/12: 600 -> 300: il Mac passa ogni 120 s; B senza
                                  * wifi = il Mac non ci arriva mai, e la A restava sveglia 10 min per niente) */
#define SENZA_RICHIESTE_S 300    /* 03/12: i pezzi in moto non CALANO da 5 minuti: dormo */
#define DOPO_SCARICO_S    60
#define RETE_GIU_S        180
#define TRASF_STALLO_S    180    /* trasferimento aperto ma senza blocchi inviati da 3 min = appeso: non conta */
#define MAX_DAL_FERMO_S   10800  /* tetto totale 3 h dal fermo; non vale per un trasferimento attivo con blocchi in corso */
#define FERMO_S_L         120

typedef struct {
    int64_t ultimo_moto, ultimo_blocco, ultimo_inizio, rete_vista;   /* us; ultimo_blocco = ultimo byte VERO inviato (non /api/files) */
    int64_t ultimo_calo;       /* 03/12: ultima volta che pezzi_moto e' sceso (un pezzo in moto scaricato e cancellato) */
    int trasf, pezzi_moto;     /* pezzi_moto: pezzi video IN MOTO ancora da scaricare (A + B) */
    int pezzi;                 /* 06/12: TUTTI i pezzi video ancora da scaricare (A + B), in moto e da fermo */
    bool rete;
} l02_sveglio_in_t;

static inline bool l02_resto_sveglio(int64_t t, const l02_sveglio_in_t *i)
{
    int64_t u = i->ultimo_blocco > i->ultimo_inizio ? i->ultimo_blocco : i->ultimo_inizio;
    if (i->pezzi_moto > 0 && i->trasf > 0 && t - u < TRASF_STALLO_S * 1000000LL) return true;
    int64_t fermo_da = i->ultimo_moto + FERMO_S_L * 1000000LL;
    if (t - fermo_da > MAX_DAL_FERMO_S * 1000000LL) return false;
    if (!i->rete)
        return i->pezzi_moto > 0 && i->rete_vista > i->ultimo_moto && t - i->rete_vista < RETE_GIU_S * 1000000LL;
    /* 03/12: conta che i pezzi in moto CALINO, non che il Mac passi. B senza wifi coi suoi pezzi in moto + Mac che ogni 2 min
     * scaricava i file piccoli della A = A sveglia fino al tetto di 3 h (ferma da 15 min alle 09:15) */
    bool calato = i->ultimo_calo > i->ultimo_moto;
    if (i->pezzi_moto > 0) {
        if (!calato) return t - fermo_da < ATTESA_SCARICO_S * 1000000LL;
        return t - i->ultimo_calo < SENZA_RICHIESTE_S * 1000000LL;
    }
    /* 06/12: solo pezzi da fermo (calibrazione...): sveglio solo mentre il Mac li fa CALARE */
    if (i->pezzi > 0) {
        if (!calato) return t - fermo_da < ATTESA_SCARICO_S * 1000000LL;
        return t - i->ultimo_calo < SENZA_RICHIESTE_S * 1000000LL;
    }
    /* nessun pezzo: 60 s dal fermo e basta. Le visite del Mac NON allungano (prima: ogni blocco dava altri 60 s e il Mac
     * che scaricava i pezzi da fermo lo teneva sveglio fino al tetto di 3 h, 25/11) */
    return t - fermo_da < DOPO_SCARICO_S * 1000000LL;
}
