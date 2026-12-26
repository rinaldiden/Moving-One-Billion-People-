"""rete.py -- il decisore: rete piccola (SCHEMA_ALLENAMENTO.md §5).
 per-oggetto condiviso (F_OGG -> 24 -> 24) + massimo e somma sugli oggetti presenti (ordine e numero non contano)
 per passo: [glob, max, somma] -> 32;  GRU 48 sulla storia di 5 passi;  teste: azione (7), decel, sterzo lato (3), sterzo_m, regola (K).
 Pesi ~20 mila (verdetto: 10-20 mila; GRU 48 e non 64 per stare nel tetto)."""
import torch
import torch.nn as nn
import codifica as C


class Decisore(nn.Module):
    def __init__(self, n_azioni=7, n_regole=40, h_ogg=24, h_passo=32, h_gru=48):
        super().__init__()
        self.ogg = nn.Sequential(nn.Linear(C.F_OGG, h_ogg), nn.ReLU(), nn.Linear(h_ogg, h_ogg), nn.ReLU())
        self.passo = nn.Sequential(nn.Linear(C.G_GLOB + 2 * h_ogg, h_passo), nn.ReLU())
        self.gru = nn.GRU(h_passo, h_gru, batch_first=True)
        self.t_az = nn.Linear(h_gru, n_azioni)
        self.t_dec = nn.Linear(h_gru, 1)
        self.t_lato = nn.Linear(h_gru, 3)
        self.t_sm = nn.Linear(h_gru, 1)
        self.t_reg = nn.Linear(h_gru, n_regole)

    def forward(self, ogg, glob):
        """ogg [B,S,N,F], glob [B,S,G] -> dict"""
        B, S, N, F = ogg.shape
        pres = ogg[..., 0:1]                                        # colonna 'presente'
        e = self.ogg(ogg.reshape(B * S * N, F)).reshape(B, S, N, -1) * pres
        mx = (e - 1e4 * (1 - pres)).max(2).values.clamp(min=0.0)    # senza oggetti -> 0
        sm = e.sum(2) / 4.0
        x = self.passo(torch.cat([glob, mx, sm], -1))
        h, _ = self.gru(x)
        h = h[:, -1]
        return dict(az=self.t_az(h), dec=self.t_dec(h).squeeze(-1), lato=self.t_lato(h), sm=self.t_sm(h).squeeze(-1), reg=self.t_reg(h))


def n_pesi(m):
    return sum(p.numel() for p in m.parameters())
