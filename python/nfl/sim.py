"""NFL season + playoff Monte Carlo.
 - Completed games: actual results.
 - Unplayed games WITH a posted line: P(home) = vig-free moneyline when both prices exist,
   else the engine's fitted curve on the line (the band rule, |spread| >= 10 -> curve).
 - Unplayed games WITHOUT a line: market-implied ratings (mkt.fit, hl=4) -> curve.
 - Each simulation draws ONE rating shock per team (sd DRIFT), so a team that is
   better than its rating is better all season and in January — real uncertainty,
   not independent coin flips.
 - Seeding: 4 division winners (1-4) + 3 wild cards, by win% ; ties broken at random
   (the NFL's real tiebreakers are not modelled — stated, not hidden).
 - Playoffs: higher seed hosts; Super Bowl neutral. 1 seed byes.
usage: python3 -I sim.py GAMES_CSV SEASON CUT_WEEK [NSIMS] [--asof-lines WEEK]"""
import sys, math, json, numpy as np
sys.path.insert(0, '/home/claude/season')
from mkt import load, fit, TEAMS, IX
from tiebreak import Season
import random as _random
WP_A, WP_B = -0.0228, 0.09055          # engine's fitted NFL curve, P(home) = Phi(A + B*spread)
ML_BAND = 10
DIV = {'AFC East':['BUF','MIA','NE','NYJ'],'AFC North':['BAL','CIN','CLE','PIT'],
       'AFC South':['HOU','IND','JAX','TEN'],'AFC West':['DEN','KC','LV','LAC'],
       'NFC East':['DAL','NYG','PHI','WAS'],'NFC North':['CHI','DET','GB','MIN'],
       'NFC South':['ATL','CAR','NO','TB'],'NFC West':['ARI','LA','SF','SEA']}
CONF = {c:[d for d in DIV if d.startswith(c)] for c in ('AFC','NFC')}
from math import erf, sqrt
Phi = lambda z: 0.5*(1+erf(z/sqrt(2)))
def imp(x): return -x/(-x+100) if x < 0 else 100/(x+100)

def run(path, yr, cut_wk, nsims=20000, lines_thru=None, hl=4.0, drift=None, seed=7, verbose=True, override=None):
    G = load(path)
    for g in G:   # scoreboard override for a final the feed has not posted yet: {(away,home): home_minus_away}
        if override and g['yr'] == yr and (g['a'], g['h']) in override and g['res'] is None: g['res'] = override[(g['a'], g['h'])]
    lines_thru = cut_wk if lines_thru is None else lines_thru
    R, hfa = fit(G, lines_thru + 1, yr, hl)            # every line posted up to lines_thru
    reg = [g for g in G if g['yr'] == yr and g['typ'] == 'REG']
    done = [g for g in reg if g['wk'] <= cut_wk and g['res'] is not None]
    todo = [g for g in reg if not (g['wk'] <= cut_wk and g['res'] is not None)]
    rng = np.random.default_rng(seed)
    if drift is None: drift = 1.23   # measured 2021-25, wk14 -> wk18, n=160
    base_w = {t: 0.0 for t in TEAMS}; games_played = {t: 0 for t in TEAMS}
    for g in done:
        games_played[g['h']] += 1; games_played[g['a']] += 1
        if g['res'] > 0: base_w[g['h']] += 1
        elif g['res'] < 0: base_w[g['a']] += 1
        else: base_w[g['h']] += .5; base_w[g['a']] += .5
    # per-game fixed probabilities for games with a usable line (no shock applied: the line already prices them)
    fixed = []
    for g in todo:
        p = None
        if g['wk'] <= lines_thru and g['sp'] is not None:
            if abs(g['sp']) < ML_BAND and g['hml'] and g['aml']:
                ph, pa = imp(g['hml']), imp(g['aml']); p = ph/(ph+pa)
            else:
                p = Phi(WP_A + WP_B*g['sp'])
        fixed.append(p)
    T = len(TEAMS)
    shock = rng.normal(0, drift, size=(nsims, T))
    rat = np.array([R[t] for t in TEAMS])[None, :] + shock          # nsims x T
    W = np.tile(np.array([base_w[t] for t in TEAMS], float), (nsims, 1))
    HW = np.zeros((nsims, len(todo)), bool)
    for gi, (g, p) in enumerate(zip(todo, fixed)):
        hi, ai = IX[g['h']], IX[g['a']]
        if p is None:
            s = rat[:, hi] - rat[:, ai] + (0 if g['neutral'] else hfa)
            ph = 0.5*(1+np.vectorize(math.erf)((WP_A + WP_B*s)/math.sqrt(2)))
        else:
            ph = np.full(nsims, p)
        hw = rng.random(nsims) < ph
        HW[:, gi] = hw
        W[:, hi] += hw; W[:, ai] += ~hw
    tieb = rng.random((nsims, T)) * 1e-3                               # random tiebreak
    key = W + tieb
    res = {t: dict(div=0, playoff=0, seed1=0, conf=0, sb=0) for t in TEAMS}
    done_res = [(g['h'], g['a'], g['res']) for g in done]
    sb_teams = []
    def p_home(si, h, a, neutral):
        s = rat[si, IX[h]] - rat[si, IX[a]] + (0 if neutral else hfa)
        return Phi(WP_A + WP_B*s) if not neutral else Phi(WP_B*s)
    champs = []
    for si in range(nsims):
        finals = []
        season = Season(done_res + [(g['h'], g['a'], 1.0 if HW[si, gi] else -1.0) for gi, g in enumerate(todo)])
        trng = _random.Random(int(rng.integers(1 << 30)))
        for c in ('AFC', 'NFC'):
            seeds = season.seeds(c, trng)
            from tiebreak import DIV as _D
            for d in [d for d in _D if d.startswith(c)]:
                w = next(t for t in seeds[:4] if t in _D[d]); res[w]['div'] += 1
            for t in seeds: res[t]['playoff'] += 1
            res[seeds[0]]['seed1'] += 1
            # wild card: 2v7, 3v6, 4v5 ; seed 1 bye
            alive = [seeds[0]]
            for hs, as_ in ((1, 6), (2, 5), (3, 4)):
                h, a = seeds[hs], seeds[as_]
                alive.append(h if rng.random() < p_home(si, h, a, False) else a)
            # divisional: re-seed — top seed plays lowest remaining
            alive.sort(key=lambda t: seeds.index(t))
            r2 = []
            for h, a in ((alive[0], alive[3]), (alive[1], alive[2])):
                r2.append(h if rng.random() < p_home(si, h, a, False) else a)
            r2.sort(key=lambda t: seeds.index(t))
            h, a = r2
            cw = h if rng.random() < p_home(si, h, a, False) else a
            res[cw]['conf'] += 1; finals.append(cw)
        a, n = finals
        ch = a if rng.random() < p_home(si, a, n, True) else n
        res[ch]['sb'] += 1; champs.append(ch)
    out = {t: {k: v/nsims for k, v in d.items()} for t, d in res.items()}
    return out, R, hfa, {t: base_w[t] for t in TEAMS}, {t: games_played[t] for t in TEAMS}

if __name__ == '__main__':
    path, yr, cut = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    ns = int(sys.argv[4]) if len(sys.argv) > 4 else 20000
    lt = int(sys.argv[sys.argv.index('--asof-lines')+1]) if '--asof-lines' in sys.argv else cut
    ov = None
    if '--result' in sys.argv:
        a_, h_, m_ = sys.argv[sys.argv.index('--result')+1].split(',')
        ov = {(a_, h_): float(m_)}
    out, R, hfa, W, GP = run(path, yr, cut, ns, lt, override=ov)
    print(f'market HFA {hfa:+.2f}')
    for t in sorted(out, key=lambda t: -out[t]['sb']):
        o = out[t]
        print(f"{t:4} {W[t]:4.1f}-{GP[t]-W[t]:<4.1f} rating {R[t]:+6.2f}  div {o['div']*100:5.1f}  playoff {o['playoff']*100:5.1f}  "
              f"seed1 {o['seed1']*100:5.1f}  conf {o['conf']*100:5.1f}  SB {o['sb']*100:5.1f}")
