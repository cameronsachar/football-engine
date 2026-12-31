"""NFL seeding with the league's tiebreaking procedure (the steps that decide almost all
real cases). Division ties: head-to-head, division record, common games, conference
record, strength of victory, strength of schedule. Wild-card ties: same-division
teams first reduced by the division procedure; then head-to-head (2 teams: if they
met; 3+: only a sweep), conference record, common games (minimum 4), strength of
victory, strength of schedule. Whenever a step separates part of a group, the
separated subsets restart from step 1, as the NFL procedure does. Final fallback is
random (coin toss); net-points steps are not modelled.
Input: list of game results (home, away, margin) for one season."""
import random
from collections import defaultdict
DIV = {'AFC East':['BUF','MIA','NE','NYJ'],'AFC North':['BAL','CIN','CLE','PIT'],
       'AFC South':['HOU','IND','JAX','TEN'],'AFC West':['DEN','KC','LV','LAC'],
       'NFC East':['DAL','NYG','PHI','WAS'],'NFC North':['CHI','DET','GB','MIN'],
       'NFC South':['ATL','CAR','NO','TB'],'NFC West':['ARI','LA','SF','SEA']}
DIVOF = {t: d for d, ts in DIV.items() for t in ts}
CONFOF = {t: d[:3] for t, d in DIVOF.items()}

class Season:
    def __init__(self, games):
        self.rec = defaultdict(lambda: [0, 0, 0])          # w, l, t
        self.vs = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
        self.opp = defaultdict(list); self.beat = defaultdict(list)
        for h, a, m in games:
            for t, o, r in ((h, a, m), (a, h, -m)):
                k = 0 if r > 0 else (1 if r < 0 else 2)
                self.rec[t][k] += 1; self.vs[t][o][k] += 1; self.opp[t].append(o)
                if r > 0: self.beat[t].append(o)
                elif r == 0: self.beat[t].append((o, .5))
    @staticmethod
    def pct(w, l, t):
        g = w + l + t
        return (w + .5*t)/g if g else None
    def wp(self, t): return self.pct(*self.rec[t])
    def rec_vs(self, t, opps):
        w = l = x = 0
        for o in opps:
            r = self.vs[t].get(o)
            if r: w += r[0]; l += r[1]; x += r[2]
        return self.pct(w, l, x)
    def div_pct(self, t): return self.rec_vs(t, [o for o in DIV[DIVOF[t]] if o != t])
    def conf_pct(self, t): return self.rec_vs(t, [o for o in self.vs[t] if CONFOF[o] == CONFOF[t]])
    def sov(self, t):
        s = n = 0
        for b in self.beat[t]:
            if isinstance(b, tuple): s += .5*self.wp(b[0]); n += .5
            else: s += self.wp(b); n += 1
        return s/n if n else 0
    def sos(self, t): return sum(self.wp(o) for o in self.opp[t])/max(1, len(self.opp[t]))
    def common(self, group, minimum=0):
        sets = [set(self.vs[t]) for t in group]
        com = set.intersection(*sets) - set(group)
        if minimum and any(sum(sum(self.vs[t][o]) for o in com) < minimum for t in group): return None
        return {t: self.rec_vs(t, com) for t in group}

    def _split(self, group, vals, steps, rng):
        best = max(vals[t] for t in group)
        top = [t for t in group if vals[t] == best]
        if len(top) == len(group): return None
        rest = [t for t in group if t not in top]
        return self._order(top, steps, rng) + self._order(rest, steps, rng)

    def _order(self, group, steps, rng):
        if len(group) <= 1: return list(group)
        for step in steps:
            vals = step(self, group)
            if vals is None or any(v is None for v in vals.values()): continue
            out = self._split(group, vals, steps, rng)
            if out is not None: return out
        g = list(group); rng.shuffle(g); return g

    # ---- step functions: return {team: value} (higher is better) or None if step N/A
    def h2h_div(self, group): return {t: self.rec_vs(t, [o for o in group if o != t]) for t in group}
    def h2h_wc(self, group):
        if len(group) == 2:
            a, b = group
            if not self.vs[a].get(b): return None
            return {t: self.rec_vs(t, [o for o in group if o != t]) for t in group}
        # 3+: applies only if one team beat each of the others, or lost to each
        for t in group:
            others = [o for o in group if o != t]
            if all(self.vs[t].get(o) for o in others):
                p = [self.rec_vs(t, [o]) for o in others]
                if all(x == 1.0 for x in p): return {u: (1.0 if u == t else 0.0) for u in group}
                if all(x == 0.0 for x in p): return {u: (0.0 if u == t else 1.0) for u in group}
        return None
    def s_div(self, group): return {t: self.div_pct(t) for t in group}
    def s_conf(self, group): return {t: self.conf_pct(t) for t in group}
    def s_common(self, group): return self.common(group)
    def s_common4(self, group): return self.common(group, 4)
    def s_sov(self, group): return {t: self.sov(t) for t in group}
    def s_sos(self, group): return {t: self.sos(t) for t in group}
    DIV_STEPS = (h2h_div, s_div, s_common, s_conf, s_sov, s_sos)
    WC_STEPS = (h2h_wc, s_conf, s_common4, s_sov, s_sos)

    def rank(self, teams, rng, division=False):
        """Order teams best-first by win% then the right tiebreak procedure."""
        by = defaultdict(list)
        for t in teams: by[self.wp(t)].append(t)
        out = []
        for p in sorted(by, reverse=True):
            g = by[p]
            if division: out += self._order(g, self.DIV_STEPS, rng)
            else: out += self._wc_order(g, rng)
        return out
    def _wc_order(self, group, rng):
        """Wild-card procedure: within a tie group, take each division's best team first
        (by the division procedure), break among those, place the winner, repeat."""
        group = list(group); out = []
        while group:
            if len(group) == 1: out += group; break
            reps = []
            for d in {DIVOF[t] for t in group}:
                members = [t for t in group if DIVOF[t] == d]
                reps.append(self._order(members, self.DIV_STEPS, rng)[0] if len(members) > 1 else members[0])
            first = self._order(reps, self.WC_STEPS, rng)[0] if len(reps) > 1 else reps[0]
            out.append(first); group.remove(first)
        return out
    def seeds(self, conf, rng):
        winners = [self.rank(DIV[d], rng, division=True)[0] for d in DIV if d.startswith(conf)]
        top4 = self.rank(winners, rng)
        rest = [t for d in DIV if d.startswith(conf) for t in DIV[d] if t not in winners]
        return top4 + self.rank(rest, rng)[:3]
