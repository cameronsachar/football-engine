"""Ridge fit, verbatim logic of the original ratings_nfl.fit, frozen hyperparameters.
usage: python3 -I fit_rebuild.py GAMES_JSON MAX_WEEK_2026 [ENGINE_HTML]"""
import json, re, sys, numpy as np
G = json.load(open(sys.argv[1])); maxwk = int(sys.argv[2])
G = [g for g in G if g['yr'] < 2026 or g['wk'] <= maxwk]
G.sort(key=lambda g: (g['yr'], g['wk']))
TEAMS = sorted({g['h'] for g in G} | {g['a'] for g in G}); IX = {t: i for i, t in enumerate(TEAMS)}; NT = len(TEAMS)
HP = {'margin': (3, 64, 1.0), 'epa': (3, 64, 1.0), 'sr': (10, 1e9, 0.25)}
def resp(g, ch):
    return g['res'] if ch == 'margin' else ((g['hepa']-g['aepa'])*60.0 if ch == 'epa' else (g['hsr']-g['asr'])*100.0)
def fit(hist, ch, lam, hl, carry, cur_yr):
    n = len(hist); A = np.zeros((n, NT+1)); y = np.zeros(n); w = np.zeros(n)
    for k, g in enumerate(hist):
        A[k, IX[g['h']]] = 1.0; A[k, IX[g['a']]] = -1.0; A[k, NT] = 1.0; y[k] = resp(g, ch)
        ww = 0.5**((n-1-k)/hl)
        if g['yr'] != cur_yr: ww *= carry
        w[k] = ww
    sw = np.sqrt(w); Aw = A*sw[:, None]; yw = y*sw
    P = np.zeros((NT+1, NT+1)); P[:NT, :NT] = np.eye(NT)*lam
    anc = np.zeros((1, NT+1)); anc[0, :NT] = 1.0
    sol = np.linalg.solve(Aw.T@Aw + P + 1e3*(anc.T@anc), Aw.T@yw)
    return sol[:NT], sol[NT]
R = {ch: fit(G, ch, *HP[ch], 2026) for ch in HP}
out = {'ratings': {ch: {'r': {t: float(R[ch][0][IX[t]]) for t in TEAMS}, 'hfa': float(R[ch][1])} for ch in HP},
       'n2026': sum(1 for g in G if g['yr'] == 2026)}
json.dump(out, open(sys.argv[1].replace('.json', f'_fit{maxwk}.json'), 'w'))
print(f"2026 games {out['n2026']}  HFA {[round(R[c][1],4) for c in HP]}")
if len(sys.argv) > 3:
    s = open(sys.argv[3]).read()
    blk = re.search(r'var DATA_R = \{([\s\S]*?)\n\};', s).group(1)
    eng = {m[0]: [float(x) for x in m[1].split(',')] for m in re.findall(r'"(\w+)":\[([^\]]+)\]', blk)}
    hfa = [float(x) for x in re.search(r'var DATA_HFA  = \[([^\]]+)\]', s).group(1).split(',')]
    worst = max(abs(eng[t][i]-round(R[c][0][IX[t]], 3)) for t in TEAMS for i, c in enumerate(HP))
    print(f'  vs engine: max |rating diff| {worst:.4f}   HFA engine {hfa}  diff {[round(hfa[i]-R[c][1],4) for i,c in enumerate(HP)]}')
