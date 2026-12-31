"""Weekly walk-forward fits for the 2024-26 holdout with the rebuilt pipeline.
For each target (yr, wk): fit on ALL games strictly before it, frozen HPs. Writes the
rating tables + target games; engine math (stage-2, probit) applied in Node."""
import json, csv, sys, numpy as np
G = json.load(open('/home/claude/work/g_passrun.json')); G.sort(key=lambda g: (g['yr'], g['wk']))
NEU = {r['game_id']: r['location'] == 'Neutral' for r in csv.DictReader(open('/home/claude/sched1214/games.csv'))}
TEAMS = sorted({g['h'] for g in G} | {g['a'] for g in G}); IX = {t: i for i, t in enumerate(TEAMS)}; NT = len(TEAMS)
HP = {'margin': (3, 64, 1.0), 'epa': (3, 64, 1.0), 'sr': (10, 1e9, 0.25)}
def resp(g, ch): return g['res'] if ch == 'margin' else ((g['hepa']-g['aepa'])*60.0 if ch == 'epa' else (g['hsr']-g['asr'])*100.0)
def fit(hist, ch, lam, hl, carry, cur):
    n = len(hist); A = np.zeros((n, NT+1)); y = np.zeros(n); w = np.zeros(n)
    for k, g in enumerate(hist):
        A[k, IX[g['h']]] = 1; A[k, IX[g['a']]] = -1; A[k, NT] = 1; y[k] = resp(g, ch)
        w[k] = 0.5**((n-1-k)/hl) * (carry if g['yr'] != cur else 1)
    sw = np.sqrt(w); Aw = A*sw[:, None]; P = np.zeros((NT+1, NT+1)); P[:NT, :NT] = np.eye(NT)*lam
    anc = np.zeros((1, NT+1)); anc[0, :NT] = 1
    s = np.linalg.solve(Aw.T@Aw + P + 1e3*anc.T@anc, Aw.T@(y*sw)); return s[:NT], s[NT]
out = []
keys = sorted({(g['yr'], g['wk']) for g in G if g['yr'] >= 2024})
for key in keys:
    hist = [g for g in G if (g['yr'], g['wk']) < key]
    R = {ch: fit(hist, ch, *HP[ch], key[0]) for ch in HP}
    tbl = {t: [float(R[c][0][IX[t]]) for c in HP] for t in TEAMS}; hfa = [float(R[c][1]) for c in HP]
    for g in G:
        if (g['yr'], g['wk']) == key:
            out.append(dict(yr=g['yr'], wk=g['wk'], h=g['h'], a=g['a'], res=g['res'], neu=NEU.get(g['gid'], False), tbl=tbl, hfa=hfa))
json.dump(out, open('/home/claude/work/holdout_rebuild.json', 'w'))
print(len(out), 'holdout games written')
