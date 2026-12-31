"""Market/data blend test. Weight tuned on 2022-23, judged once on 2024-26.
Data path: walk-forward weekly refits, frozen HPs, engine stage-2 and probit.
Market: engine rule (vig-free ML if |spread|<10, else curve)."""
import json, csv, math, numpy as np
from statistics import NormalDist
nd=NormalDist(); Phi=np.vectorize(nd.cdf); inv=np.vectorize(nd.inv_cdf)
G=json.load(open('/home/claude/work/g1227_passrun.json')); G.sort(key=lambda g:(g['yr'],g['wk']))
S={r['game_id']:r for r in csv.DictReader(open('/home/claude/sched1227/games.csv'))}
T=sorted({g['h'] for g in G}|{g['a'] for g in G}); IX={t:i for i,t in enumerate(T)}; NT=len(T)
HP=[(3,64,1.0),(3,64,1.0),(10,1e9,.25)]
Y=np.array([[g['res'],(g['hepa']-g['aepa'])*60,(g['hsr']-g['asr'])*100] for g in G],float)
yr=np.array([g['yr'] for g in G]); wk=np.array([g['wk'] for g in G]); n=len(G)
A=np.zeros((n,NT+1))
for k,g in enumerate(G): A[k,IX[g['h']]]=1;A[k,IX[g['a']]]=-1;A[k,NT]=1
def fit(m,c,cur):
    lam,hl,car=HP[c]; w=.5**((m-1-np.arange(m))/hl)*np.where(yr[:m]!=cur,car,1); X=A[:m]
    M=(X*w[:,None]).T@X; M[:NT,:NT]+=np.eye(NT)*lam+1e3
    return np.linalg.solve(M,X.T@(w*Y[:m,c]))
B=[.38363,.87045,-.32354,.96318]
imp=lambda m:-m/(-m+100) if m<0 else 100/(m+100)
rows=[]
for key in sorted({(a,b) for a,b in zip(yr,wk) if a>=2022}):
    idx=[k for k in range(n) if (yr[k],wk[k])==key]; m=idx[0]; R=[fit(m,c,key[0]) for c in range(3)]
    for k in idx:
        g=G[k]; s=S[g['gid']]; nn=s['location']!='Neutral'
        if g['res']==0 or not s['spread_line']: continue
        mg=(B[0] if nn else 0)+sum(B[c+1]*(R[c][IX[g['h']]]-R[c][IX[g['a']]]+(R[c][NT] if nn else 0)) for c in range(3))
        pd=nd.cdf(-.03+.07*mg); sp=float(s['spread_line'])
        if abs(sp)<10 and s['home_moneyline'] and s['away_moneyline']:
            h,a=imp(float(s['home_moneyline'])),imp(float(s['away_moneyline'])); pm=h/(h+a)
        else: pm=nd.cdf(-.0228+.09055*sp)
        rows.append((key[0],key[1],pd,pm,float(g['res']>0)))
D=np.array(rows); tr=D[:,0]<2024; te=~tr
bl=lambda w,X:Phi(w*inv(X[:,2])+(1-w)*inv(X[:,3])); br=lambda p,X:np.mean((p-X[:,4])**2); ll=lambda p,X:-np.mean(np.log(np.where(X[:,4]==1,p,1-p)))
print('n tune',tr.sum(),'holdout',te.sum(),'| check: data-only holdout Brier (12/14 record .22364):',round(br(D[te,2],D[te]),5))
W=np.arange(0,1.01,.05); t=[br(bl(w,D[tr]),D[tr]) for w in W]; ws=W[int(np.argmin(t))]
print('weight on data   tune     holdout   (holdout shown for all; choice uses tune only)')
for w,b in zip(W,t):
    if round(w*100)%10==0 or w==ws: print(f'  {w:.2f}         {b:.5f}  {br(bl(w,D[te]),D[te]):.5f}'+('  <- chosen' if w==ws else ''))
rng=np.random.default_rng(1); X=D[te]; cl=X[:,0]*100+X[:,1]; U=np.unique(cl)
for w in sorted({.1,.2,.3,float(ws)}):
    d=(bl(w,X)-X[:,4])**2-(X[:,3]-X[:,4])**2; c=np.array([d[cl==u].sum() for u in U]); z=c.sum()/math.sqrt(((c-c.mean())**2).sum()) if w else 0
    print(f'w={w:.2f} blend minus market on holdout {d.mean():+.5f} (+ = worse), week-clustered z {z:+.2f}; logloss {ll(bl(w,X),X):.4f} vs {ll(X[:,3],X):.4f}')
for y in (2024,2025,2026):
    Z=D[D[:,0]==y]; print(y,len(Z),'market',round(br(Z[:,3],Z),5),'data',round(br(Z[:,2],Z),5),'blend .1',round(br(bl(.1,Z),Z),5),'blend .3',round(br(bl(.3,Z),Z),5))
dis=(X[:,2]>.5)!=(X[:,3]>.5); print('sides differ:',dis.sum(),'market right',round(100*np.mean((X[dis,3]>.5)==(X[dis,4]==1)),1),'%')
