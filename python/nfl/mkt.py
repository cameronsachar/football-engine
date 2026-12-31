"""Market-implied NFL power ratings: ridge fit of closing spread_line (+ = home favoured)
on team dummies + HFA, recency-weighted by week. Used for games with no posted line."""
import csv, math, numpy as np
TEAMS=['ARI','ATL','BAL','BUF','CAR','CHI','CIN','CLE','DAL','DEN','DET','GB','HOU','IND','JAX','KC',
       'LA','LAC','LV','MIA','MIN','NE','NO','NYG','NYJ','PHI','PIT','SEA','SF','TB','TEN','WAS']
IX={t:i for i,t in enumerate(TEAMS)}
def load(path):
    out=[]
    for r in csv.DictReader(open(path)):
        try: yr=int(r['season']); wk=int(r['week'])
        except ValueError: continue
        if yr<2021: continue
        def f(x):
            try: return float(x)
            except (ValueError,TypeError): return None
        out.append(dict(yr=yr,wk=wk,typ=r['game_type'],h=r['home_team'],a=r['away_team'],
             sp=f(r['spread_line']),res=f(r['result']),hml=f(r['home_moneyline']),aml=f(r['away_moneyline']),
             neutral=r['location']=='Neutral',gid=r['game_id']))
    return out
def fit(games, upto_wk, yr, hl, lam=1.0, carry=0.0):
    """games of season `yr` with week < upto_wk (lines known) + prior season scaled by carry."""
    rows=[g for g in games if g['sp'] is not None and g['typ']=='REG' and
          ((g['yr']==yr and g['wk']<upto_wk) or (carry>0 and g['yr']==yr-1))]
    n=len(rows); A=np.zeros((n,33)); y=np.zeros(n); w=np.zeros(n)
    for k,g in enumerate(rows):
        A[k,IX[g['h']]]=1; A[k,IX[g['a']]]=-1; A[k,32]=0 if g['neutral'] else 1; y[k]=g['sp']
        age=(upto_wk-g['wk']) if g['yr']==yr else (upto_wk+18-g['wk'])
        w[k]=0.5**(age/hl)*(1 if g['yr']==yr else carry)
    sw=np.sqrt(w); Aw=A*sw[:,None]; P=np.eye(33)*lam; P[32,32]=0
    anc=np.zeros((1,33)); anc[0,:32]=1
    sol=np.linalg.solve(Aw.T@Aw+P+1e3*anc.T@anc, Aw.T@(y*sw))
    return {t:sol[IX[t]] for t in TEAMS}, sol[32]
