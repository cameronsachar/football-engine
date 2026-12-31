"""Rebuild of the lost CFB ratings fit. usage: python3 -I cfb_fit.py GAMES_JSON OUT_JSON [YPP_CARRY] [ENGINE_TABLE_JSON]
Frozen HPs (engine note): margin/ppd/scr lam 3, half-life 600 games, carry 1.0; ypp lam 30, hl 100.
Non-FBS teams lumped to __NONFBS__. Ratings sum to zero (anchor). HFA column = 0 at neutral sites."""
import json, sys, numpy as np
G = json.load(open(sys.argv[1])); OUT = sys.argv[2]
YC = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
HP = {'margin': (3, 600, 1.0), 'ppd': (3, 600, 1.0), 'ypp': (30, 100, YC), 'scr': (3, 600, 1.0)}
nm = lambda g, side: g[side] if g[side + 'fbs'] else '__NONFBS__'
G = [g for g in G if g['hfbs'] or g['afbs']]
T = sorted({nm(g, 'h') for g in G} | {nm(g, 'a') for g in G}); ix = {t: i for i, t in enumerate(T)}; n = len(T)
cur = max(g['yr'] for g in G); N = len(G)
out = {'ratings': {}, 'n2026': sum(1 for g in G if g['yr'] == cur), 'ngames': N}
for ch, (lam, hl, carry) in HP.items():
    A = np.zeros((N, n + 1)); y = np.zeros(N); w = np.zeros(N)
    for k, g in enumerate(G):
        A[k, ix[nm(g, 'h')]] += 1; A[k, ix[nm(g, 'a')]] -= 1; A[k, n] = 0 if g['neu'] else 1
        y[k] = g['res'] if ch == 'margin' else g[ch]
        w[k] = 0.5 ** ((N - 1 - k) / hl) * (1.0 if g['yr'] == cur else carry)
    sw = np.sqrt(w); Aw = A * sw[:, None]; P = np.zeros((n + 1, n + 1)); P[:n, :n] = np.eye(n) * lam
    anc = np.zeros((1, n + 1)); anc[0, :n] = 1
    s = np.linalg.solve(Aw.T @ Aw + P + 1e3 * anc.T @ anc, Aw.T @ (y * sw))
    out['ratings'][ch] = {'r': {t: float(s[ix[t]]) for t in T}, 'hfa': float(s[n])}
json.dump(out, open(OUT, 'w'))
print(f'{N} games, {out["n2026"]} in {cur}, {n} teams')
if len(sys.argv) > 4:
    E = json.load(open(sys.argv[4]))
    for i, ch in enumerate(HP):
        d = [abs(out['ratings'][ch]['r'][t] - E['R'][t][i]) for t in E['R'] if t in out['ratings'][ch]['r']]
        miss = [t for t in E['R'] if t not in out['ratings'][ch]['r']]
        c = np.corrcoef([out['ratings'][ch]['r'][t] for t in E['R'] if t in out['ratings'][ch]['r']], [E['R'][t][i] for t in E['R'] if t in out['ratings'][ch]['r']])[0, 1]
        print(f'  {ch:6} max|diff| {max(d):.4f} mean {np.mean(d):.4f} corr {c:.6f}  HFA {out["ratings"][ch]["hfa"]:.4f} vs {E["HFA"][i]:.4f}  missing {len(miss)}')
