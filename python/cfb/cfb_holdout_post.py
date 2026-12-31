"""Walk-forward 2024-26 holdout for the rebuilt CFB pipeline. Frozen HPs (lam 3, hl 600, carry 1, all four
channels), engine stage-2 (DATA_B, DATA_PA/PB). For each (yr, wk) group: fit on all games strictly before it.
Scores games with a closing line (median spread) and compares to the market curve on the same games.
usage: python3 -I cfb_holdout.py GAMES_JSON MAX_WK_2026"""
import json, sys, csv, math, statistics as st, numpy as np
from statistics import NormalDist
G = json.load(open(sys.argv[1])); MAXW = int(sys.argv[2])
B = [-1.05255, 0.38021, 0.22652, 0.06689, 0.10853]; PA, PB = 0.0200, 0.0620; WA, WB = 0.0139, 0.06813
CH = ['res', 'ppd', 'ypp', 'scr']; Phi = NormalDist().cdf
LINE = {}
for yr, d in [(2024, '/home/claude/cfbhist'), (2025, '/home/claude/cfbhist'), (2026, '/home/claude/cfb1219')]:
    sp = {}
    for r in csv.DictReader(open(f'{d}/lines_{yr}.csv')):
        try: sp.setdefault(r['gameId'], []).append(float(r['spread']))
        except (ValueError, TypeError): pass
    LINE.update({k: -st.median(v) for k, v in sp.items()})
nm = lambda g, s: g[s] if g[s + 'fbs'] else '__NONFBS__'
G = [g for g in G if g['hfbs'] or g['afbs']]
def fit(hist):
    T = sorted({nm(g, 'h') for g in hist} | {nm(g, 'a') for g in hist}); ix = {t: i for i, t in enumerate(T)}; n = len(T); N = len(hist)
    A = np.zeros((N, n + 1)); w = np.array([0.5 ** ((N - 1 - k) / 600) for k in range(N)])
    for k, g in enumerate(hist): A[k, ix[nm(g, 'h')]] += 1; A[k, ix[nm(g, 'a')]] -= 1; A[k, n] = 0 if g['neu'] else 1
    sw = np.sqrt(w); Aw = A * sw[:, None]; P = np.zeros((n + 1, n + 1)); P[:n, :n] = np.eye(n) * 3
    anc = np.zeros((1, n + 1)); anc[0, :n] = 1; M = Aw.T @ Aw + P + 1e3 * anc.T @ anc
    S = np.linalg.solve(M, np.stack([Aw.T @ (np.array([g[c] for g in hist]) * sw) for c in CH], axis=1))
    return ix, S, n
keys = sorted({(g['yr'], g['wk']) for g in G if g['yr'] >= 2024 and (g['yr'] < 2026 or g['wk'] <= MAXW)})
sd = sm = ad = am = pk = pkm = 0; n = 0
for key in keys:
    hist = [g for g in G if (g['yr'], g['wk']) < key]; ix, S, nt = fit(hist)
    for g in G:
        if (g['yr'], g['wk']) != key or g['gid'] not in LINE or g['res'] == 0 or g['wk'] < 20: continue
        h, a = nm(g, 'h'), nm(g, 'a')
        if h not in ix or a not in ix: continue
        m = (0 if g['neu'] else B[0]) + sum(B[i + 1] * (S[ix[h], i] - S[ix[a], i] + (0 if g['neu'] else S[nt, i])) for i in range(4))
        pd = Phi(PA + PB * m); L = LINE[g['gid']]; pm = Phi(WA + WB * L) if not g['neu'] else Phi(WB * L)
        y = 1 if g['res'] > 0 else 0
        sd += (pd - y) ** 2; sm += (pm - y) ** 2; ad += abs(m - g['res']); am += abs(L - g['res'])
        pk += (m > 0) == (y == 1); pkm += (L > 0) == (y == 1); n += 1
print(f'POSTSEASON ONLY, holdout 2024-25, n={n}')
print(f'  rebuilt data path: Brier {sd/n:.5f}  MAE {ad/n:.3f}  pick {pk/n*100:.1f}%')
print(f'  closing line:      Brier {sm/n:.5f}  MAE {am/n:.3f}  pick {pkm/n*100:.1f}%')
print('  recorded original: data Brier 0.17292 MAE 13.185 pick 73.3% | market 0.15753 / 11.924 / 75.9% (n=2638)')
