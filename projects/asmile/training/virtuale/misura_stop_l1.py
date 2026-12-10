#!/usr/bin/env python3
"""misura_stop_l1.py — 10/12 (Daniele: «deve riconoscere gli stop a terra»). Sui 7 giri del rigioco (5 + 07/12), per ogni frenata di
Daniele con causa 'stop': anticipo della PRIMA L1 (stop_linea) rispetto all'inizio della sua frenata (+ = prima di lui; finestra da
8 s prima a 3 s dopo), e L1 'falsi' (episodi L1 lontani da ogni stop di Daniele). Legge le serie salvate (nuovo_<sess>_<tag>.json).
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/misura_stop_l1.py nome=tag5giri:tag0712 ...
     es. c1=v1_2:v12 c1_v12d=v1_2_v12d:v12_v12d s4m_v12d=bsn_sns4m0:bsn_sns4m0"""
import json, os, sys
ASM = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, ASM + '/training/virtuale'); os.chdir(ASM)
import rigioca_corridoio_v5 as V5
R = V5.RUN; C = os.path.join(ASM, 'asmile-loggers', '_confronti_v11')
S5 = ["session_20261203_114254", "session_20261203_171330", "session_20261203_173452", "session_20261201_151327", "session_20261130_155957_39cced83"]
S2 = ["session_20261207_165941", "session_20261207_171444"]
def stops(s):
    testa, fot, ev, tf, *_ = V5.leggi(s)
    return [(x['t_ms'] / 1000, f"{int(x['t_video_s']//60):02d}:{x['t_video_s']%60:04.1f}") for x in ev if x['causa'] == 'stop'], ev
out = {}
for arg in sys.argv[1:]:
    nome, tags = arg.split('='); t5, t2 = tags.split(':')
    righe, falsi, n_ok, ant = [], [], 0, []
    for s in S5 + S2:
        tag = t5 if s in S5 else t2
        ser = json.load(open(os.path.join(R, f'nuovo_{s}_{tag}.json')))['serie']
        st, ev = stops(s)
        l1 = [x for x in ser if x[3] == 'L1' and x[2] == 'stop_linea']
        for t, vid in st:
            w = [x for x in l1 if t - 8 <= x[0] <= t + 3]
            a = round(t - w[0][0], 1) if w else None
            righe.append((s[8:], vid, a, w[0][4][:24] if w else ''))
        # episodi L1 (pause > 1 s = episodio nuovo) lontani dagli stop di Daniele
        ep = []
        for x in l1:
            if ep and x[0] - ep[-1][-1][0] <= 1.0: ep[-1].append(x)
            else: ep.append([x])
        for e in ep:
            if not any(t - 8 <= e[0][0] <= t + 3 for t, _ in st):
                falsi.append((s[8:], round(e[0][0], 1), len(e), e[0][4][:30]))
    out[nome] = dict(righe=righe, falsi=falsi)
nomi = list(out)
print('giro            stop    ' + '  '.join(f'{n:>12}' for n in nomi))
for i, r in enumerate(out[nomi[0]]['righe']):
    print(f"{r[0]:15} {r[1]}  " + '  '.join(f"{('-' if out[n]['righe'][i][2] is None else f'{out[n]['righe'][i][2]:+.1f}s'):>12}" for n in nomi))
for n in nomi:
    a = [r[2] for r in out[n]['righe'] if r[2] is not None]
    print(n, 'stop con L1', f"{len(a)}/{len(out[n]['righe'])}", 'L1 prima di Daniele', sum(x >= 0 for x in a), 'L1 falsi (lontani dagli stop)', len(out[n]['falsi']))
    for f in out[n]['falsi']: print('    falso', f)
