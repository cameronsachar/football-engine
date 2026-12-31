"""CFP simulator from the quarterfinals on. usage: python3 -I sim_cfp_qf.py DATA_DIR YEAR HL LAM N
QF (all neutral): posted market — vig-free ML when |spread| < 10 and both MLs posted, else the CFB curve
P = Phi(0.06813 * spread). SF/final neutral: P = Phi(0.06813 * rating gap), one shock per team sd 3.09.
Ratings: mkt_cfb.fit on every 2026 FBS regular-season closing line + the four first-round lines (home
sites) + the four QF lines (neutral). Lines: Fox Sports / SI / five books via rg.org, 12/28."""
import sys, math, numpy as np
sys.path.insert(0, '/home/claude/cfp'); from mkt_cfb import load, fit
from statistics import NormalDist
nd = NormalDist(); D, YR, HL, LAM, N = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), int(sys.argv[5])
B, SHOCK = 0.06813, 4.37 / math.sqrt(2)
R1 = [('BYU', 'Indiana', -1.5), ('Tennessee', 'Iowa', 4.0), ('Texas', 'Boise State', 18.5), ('Miami', 'Texas Tech', 7.0)]
# QF: (fav, dog, fav spread, fav ML, dog ML)  — None = not posted for that side
QF = [('Georgia', 'BYU', 17.5, [(-1111,680),(-909,600),(-1111,650),(-909,600),(-909,625)]), ('Miami', 'Utah', 1.5, [(-114,-105),(-115,-105),(-115,-108),(-116,-105),(-118,100)]),
      ('Notre Dame', 'Iowa', 10.0, [(-435,330),(-400,310),(-455,335),(-385,290),(-400,310)]), ('Texas', 'Wake Forest', 3.5, [(-179,146),(-167,140),(-185,150),(-172,140),(-167,142)])]
obs = [o for o in load(D, YR) if not o['post']]; lw = max(o['wk'] for o in obs)
obs += [dict(h=h, a=a, neu=False, line=sp, wk=lw + 1) for h, a, sp in R1]
obs += [dict(h=f, a=d, neu=True, line=sp, wk=lw + 2) for f, d, sp, _ in QF]
R, hfa = fit(obs, HL, LAM)
imp = lambda m: -m / (-m + 100) if m < 0 else 100 / (m + 100)
def pq(sp, mls):
    if abs(sp) < 10: return float(np.median([imp(f)/(imp(f)+imp(d)) for f, d in mls])), 'median vig-free ML'
    return nd.cdf(B * sp), 'curve'
rng = np.random.default_rng(20261229)
T = sorted({t for q in QF for t in q[:2]}); ix = {t: i for i, t in enumerate(T)}
rat = np.array([R[t] for t in T])[:, None] + rng.normal(0, SHOCK, (len(T), N))
def game(a, b, p=None):
    if p is None: p = np.array([nd.cdf(B * x) for x in (rat[a, np.arange(N)] - rat[b, np.arange(N)])])
    return np.where(rng.random(N) < p, a, b)
W = []
for f, d, sp, mls in QF:
    p, how = pq(sp, mls); print(f'QF {f} over {d}: {p*100:.1f}% ({how}, {f} -{sp})')
    W.append(game(np.full(N, ix[f]), np.full(N, ix[d]), p))
sf1 = game(W[0], W[3]); sf2 = game(W[1], W[2]); ch = game(sf1, sf2)   # (UGA/BYU v TEX/WAKE), (MIA/UTAH v ND/IOWA)
print(f'ratings hl={HL:g} lam={LAM:g}; {N} brackets')
for t in sorted(T, key=lambda t: -np.mean(ch == ix[t])):
    k = ix[t]; print(f'  {t:12} rating {R[t]:+6.2f}  semis {np.mean(np.any([w == k for w in W], axis=0))*100:5.1f}  final {np.mean((sf1 == k) | (sf2 == k))*100:5.1f}  title {np.mean(ch == k)*100:5.1f}')
