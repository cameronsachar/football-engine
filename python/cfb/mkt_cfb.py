"""Market-implied CFB ratings from closing spreads (ridge, recency-weighted).
load(dir, yr) -> list of obs dicts; fit(obs, hl, lam) -> (ratings dict, hfa)."""
import csv, statistics as st, numpy as np
def load(d, yr):
    G = {r['id']: r for r in csv.DictReader(open(f'{d}/games_{yr}.csv'))}
    sp = {}
    for r in csv.DictReader(open(f'{d}/lines_{yr}.csv')):
        try: sp.setdefault(r['gameId'], []).append(float(r['spread']))
        except (ValueError, TypeError): pass
    out = []
    for gid, v in sp.items():
        g = G.get(gid)
        if not g or g['homeClassification'] != 'fbs' or g['awayClassification'] != 'fbs': continue
        post = g['seasonType'] == 'postseason'
        res = None
        if g['homePoints'] not in ('', 'NA') and g['awayPoints'] not in ('', 'NA'):
            res = float(g['homePoints']) - float(g['awayPoints'])
        out.append(dict(gid=gid, yr=yr, wk=int(g['week']) + (20 if post else 0), post=post,
                        h=g['homeTeam'], a=g['awayTeam'], neu=g['neutralSite'] in ('true', 'True'),
                        line=-st.median(v), res=res, cfp='College Football Playoff' in (g.get('notes') or '')
                        or 'CFP' in (g.get('notes') or ''), notes=g.get('notes') or ''))
    return sorted(out, key=lambda o: o['wk'])
def fit(obs, hl, lam):
    T = sorted({o['h'] for o in obs} | {o['a'] for o in obs}); ix = {t: i for i, t in enumerate(T)}; n = len(T)
    last = max(o['wk'] for o in obs)
    A = np.zeros((len(obs), n + 1)); y = np.zeros(len(obs)); w = np.zeros(len(obs))
    for k, o in enumerate(obs):
        A[k, ix[o['h']]] = 1; A[k, ix[o['a']]] = -1; A[k, n] = 0 if o['neu'] else 1
        y[k] = o['line']; w[k] = 0.5 ** ((last - o['wk']) / hl)
    sw = np.sqrt(w); Aw = A * sw[:, None]; P = np.zeros((n + 1, n + 1)); P[:n, :n] = np.eye(n) * lam
    anc = np.zeros((1, n + 1)); anc[0, :n] = 1
    s = np.linalg.solve(Aw.T @ Aw + P + 1e3 * anc.T @ anc, Aw.T @ (y * sw))
    return {t: s[ix[t]] for t in T}, s[n]
