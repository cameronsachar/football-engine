"""12-team CFP bracket simulator. usage: python3 -I sim_cfp.py DATA_DIR YEAR HL LAM N
Ratings: market-implied (mkt_cfb.fit) on all 2026 FBS regular-season closing lines PLUS the four
posted first-round lines (freshest market info). First-round games priced from the posted market
(vig-free ML if |spread|<10, else the CFB curve, home site). QF/SF/final neutral: P=Phi(B*(rA-rB)).
Uncertainty: one rating shock per team, sd SHOCK (CFP line RMSE 4.37 on 2021-23 / sqrt 2)."""
import sys, math, numpy as np
sys.path.insert(0, '/home/claude/cfp'); from mkt_cfb import load, fit
from statistics import NormalDist
Phi = np.vectorize(lambda z: NormalDist().cdf(z))
D, YR, HL, LAM, N = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), int(sys.argv[5])
# optional 6th arg: first-round overrides 'homeSeed=P(home)' comma-separated (final = 1/0, live = live model)
OVR = {int(k): float(v) for k, v in (x.split('=') for x in sys.argv[6].split(','))} if len(sys.argv) > 6 else {}
WP_A, WP_B, SHOCK = 0.0139, 0.06813, 4.37 / math.sqrt(2)
SEED = {1: 'Georgia', 2: 'Utah', 3: 'Notre Dame', 4: 'Wake Forest', 5: 'Texas', 6: 'Tennessee', 7: 'Miami',
        8: 'BYU', 9: 'Indiana', 10: 'Texas Tech', 11: 'Iowa', 12: 'Boise State'}
# first round: (home seed, away seed, home spread (+ = home favoured), home ML, away ML)
# 12/18 Fox Sports; 12/19 update: Texas -18.5 consensus (VegasInsider), Miami -7 -278/+225 (DraftKings)
R1 = [(8, 9, -1.5, -102, -118), (6, 11, 4.0, -198, 164), (5, 12, 18.5, -1100, 700), (7, 10, 7.0, -278, 225)]
obs = [o for o in load(D, YR) if not o['post']]
lastwk = max(o['wk'] for o in obs)
for h, a, sp, _, _ in R1: obs.append(dict(h=SEED[h], a=SEED[a], neu=False, line=sp, wk=lastwk + 1))
R, hfa = fit(obs, HL, LAM)
for t in SEED.values(): assert t in R, t
imp = lambda m: -m / (-m + 100) if m < 0 else 100 / (m + 100)
def p_r1(sp, hm, am):
    if abs(sp) < 10: return imp(hm) / (imp(hm) + imp(am))
    return NormalDist().cdf(WP_A + WP_B * sp)
rng = np.random.default_rng(20261218)
rat = {s: R[t] + rng.normal(0, SHOCK, N) for s, t in SEED.items()}
def play(a, b, p=None):  # a, b: arrays of seeds; returns winner seeds
    if p is None:
        ra = np.choose(np.searchsorted(sorted(SEED), a), [rat[s] for s in sorted(SEED)])
        rb = np.choose(np.searchsorted(sorted(SEED), b), [rat[s] for s in sorted(SEED)])
        p = Phi(WP_B * (ra - rb))
    return np.where(rng.random(N) < p, a, b)
full = lambda s: np.full(N, s)
w = {h: play(full(h), full(a), OVR.get(h, p_r1(sp, hm, am))) for h, a, sp, hm, am in R1}
for h, a, sp, hm, am in R1: print(f'R1 {SEED[h]} v {SEED[a]}: P(home) {OVR.get(h, p_r1(sp, hm, am))*100:.1f}' + (' [override]' if h in OVR else ''))
qf1, qf2, qf3, qf4 = play(full(1), w[8]), play(full(2), w[7]), play(full(3), w[6]), play(full(4), w[5])
sf1, sf2 = play(qf1, qf4), play(qf2, qf3)
champ = play(sf1, sf2)
print(f'ratings hl={HL:g} lam={LAM:g}, market HFA {hfa:+.2f}, shock sd {SHOCK:.2f}, {N} brackets')
print(f"{'seed':>4} {'team':12} {'rating':>7} {'QF':>6} {'SF':>6} {'final':>6} {'title':>6}")
for s, t in SEED.items():
    r1 = 100.0 if s <= 4 else (np.mean(w[s] == s) * 100 if s in w else np.mean(w[{9: 8, 10: 7, 11: 6, 12: 5}[s]] == s) * 100)
    sf = np.mean(np.isin(s, 0) | ((qf1 == s) | (qf2 == s) | (qf3 == s) | (qf4 == s))) * 100
    fn = np.mean((sf1 == s) | (sf2 == s)) * 100; ti = np.mean(champ == s) * 100
    print(f'{s:>4} {t:12} {R[t]:+7.2f} {r1:6.1f} {sf:6.1f} {fn:6.1f} {ti:6.1f}')
