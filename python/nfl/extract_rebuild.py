"""Rebuild of the lost NFL game-extraction step. Variant chosen by REPRODUCTION:
it must reproduce the engine's installed 12/9 ratings (193 games) before any refit.
usage: python3 -I extract_rebuild.py PBP_DIR VARIANT OUT_JSON"""
import csv, gzip, json, sys
from collections import defaultdict
D, variant, out = sys.argv[1], sys.argv[2], sys.argv[3]
G = []
for yr in range(2021, 2027):
    acc = {}
    with gzip.open(f'{D}/pbp_{yr}.csv.gz', 'rt') as f:
        for r in csv.DictReader(f):
            if r['season_type'] != 'REG': continue
            g = r['game_id']
            if g not in acc:
                try: res = float(r['result'])
                except ValueError: res = None
                acc[g] = dict(yr=yr, wk=int(r['week']), h=r['home_team'], a=r['away_team'], res=res,
                              e={'h': [], 'a': []}, s={'h': [], 'a': []}, gid=g)
            pt = r['play_type']; pos = r['posteam']
            if not pos or r['epa'] in ('', 'NA'): continue
            if variant == 'passrun' and pt not in ('pass', 'run'): continue
            if variant == 'flags' and not (r.get('pass') == '1' or r.get('rush') == '1'): continue
            if variant == 'flags_play' and not ((r.get('pass') == '1' or r.get('rush') == '1') and r.get('play') == '1'): continue
            if variant == 'passrun_play' and (pt not in ('pass', 'run') or r.get('play') != '1'): continue
            if variant == 'passrun_down' and (pt not in ('pass', 'run') or r.get('down') in ('', 'NA')): continue
            if variant == 'passrun_nokneel' and (pt not in ('pass', 'run') or r.get('qb_kneel') == '1' or r.get('qb_spike') == '1'): continue
            side = 'h' if pos == acc[g]['h'] else ('a' if pos == acc[g]['a'] else None)
            if side is None: continue
            acc[g]['e'][side].append(float(r['epa']))
            try: acc[g]['s'][side].append(float(r['success']))
            except ValueError: pass
    for g in acc.values():
        if g['res'] is None or not g['e']['h'] or not g['e']['a']: continue
        m = lambda x: sum(x) / len(x)
        G.append(dict(yr=g['yr'], wk=g['wk'], h=g['h'], a=g['a'], res=g['res'], gid=g['gid'],
                      hepa=m(g['e']['h']), aepa=m(g['e']['a']), hsr=m(g['s']['h']), asr=m(g['s']['a'])))
G.sort(key=lambda g: (g['yr'], g['wk'], g['gid']))
json.dump(G, open(out, 'w'))
print(variant, len(G), 'games;', sum(1 for g in G if g['yr'] == 2026), 'in 2026')
