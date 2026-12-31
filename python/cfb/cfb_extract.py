"""Rebuild of the lost CFB game-row extraction (spec in the engine's CFB SPECIFICS note).
usage: python3 -I cfb_extract.py OUT_JSON VARIANT DIR:YEARS [DIR:YEARS ...]
  e.g. /home/claude/cfbhist:2021-2025 /home/claude/cfb1219:2026
One row per game with BOTH teams' drives present and a final score:
  margin = homePoints - awayPoints; ppd = points per drive (x12); ypp = yards/play (x70);
  scr = scoring-drive share (x100); each as home minus away.
VARIANTS: base (all drives, periods 1-4+OT, points = end-start offense score),
  reg (periods 1-4 only), res (points from driveResult), noend (drop END OF HALF/GAME drives)."""
import csv, json, sys
from collections import defaultdict
OUT, VAR = sys.argv[1], sys.argv[2]
PTS = {'TD': 6, 'PASSING TD': 6, 'RUSHING TD': 6, 'FG': 3}  # used only by 'res'
def f(x):
    try: return float(x)
    except (TypeError, ValueError): return None
rows = []
for spec in sys.argv[3:]:
    d, yrs = spec.split(':'); a, b = (yrs.split('-') + [yrs])[:2]
    for yr in range(int(a), int(b) + 1):
        G = {}
        for r in csv.DictReader(open(f'{d}/games_{yr}.csv')):
            hp, ap = f(r['homePoints']), f(r['awayPoints'])
            if hp is None or ap is None: continue
            G[r['id']] = dict(yr=yr, wk=int(r['week']) + (20 if r['seasonType'] == 'postseason' else 0), date=r['startDate'],
                              gid=r['id'], h=r['homeTeam'], a=r['awayTeam'], hfbs=r['homeClassification'] == 'fbs',
                              afbs=r['awayClassification'] == 'fbs', neu=r['neutralSite'] in ('true', 'True'), res=hp - ap)
        acc = defaultdict(lambda: defaultdict(lambda: [0, 0.0, 0.0, 0, 0]))  # gid -> team -> [drives, pts, yards, plays, scoring]
        for r in csv.DictReader(open(f'{d}/drives_{yr}.csv')):
            g = G.get(r['gameId'])
            if not g: continue
            p = int(f(r['startPeriod']) or 0)
            if VAR == 'reg' and not (1 <= p <= 4): continue
            if VAR == 'noend' and (r['driveResult'] or '').upper().startswith('END OF'): continue
            t = r['offense']
            if t not in (g['h'], g['a']): continue
            pl = int(f(r['plays']) or 0); yd = f(r['yards']) or 0.0
            if VAR == 'res': pts = PTS.get((r['driveResult'] or '').upper(), 0)
            elif VAR == 'res7': pts = {'TD': 7, 'FG': 3}.get((r['driveResult'] or '').upper(), 0)
            else:
                e, s = f(r['endOffenseScore']), f(r['startOffenseScore'])
                pts = (e - s) if (e is not None and s is not None) else 0.0
                if VAR == 'clip': pts = min(max(pts, 0.0), 8.0)
                if VAR == 'clip0': pts = max(pts, 0.0)
                if VAR == 'clip8': pts = min(pts, 8.0)
                if VAR == 'scoreonly': pts = pts if r['scoring'] in ('true', 'True', 'TRUE') else 0.0
            sc = 1 if r['scoring'] in ('true', 'True', 'TRUE') else 0
            v = acc[g['gid']][t]; v[0] += 1; v[1] += pts; v[2] += yd; v[3] += pl; v[4] += sc
        for gid, tm in acc.items():
            g = G[gid]
            if g['h'] not in tm or g['a'] not in tm: continue
            H, A = tm[g['h']], tm[g['a']]
            if H[0] == 0 or A[0] == 0 or H[3] == 0 or A[3] == 0: continue
            g = dict(g); g.update(ppd=(H[1] / H[0] - A[1] / A[0]) * 12, ypp=(H[2] / H[3] - A[2] / A[3]) * 70,
                                  scr=(H[4] / H[0] - A[4] / A[0]) * 100)
            rows.append(g)
rows.sort(key=lambda g: (g['yr'], g['date'], g['gid']))
json.dump(rows, open(OUT, 'w'))
print(VAR, len(rows), 'games;', sum(1 for g in rows if g['yr'] == 2026), 'in 2026')
