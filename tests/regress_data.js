/* Regression suite for the data instrument (11/24). Run: node regress_data.js */
global.document = {
  getElementById: () => ({ value: '0', style: {}, textContent: '', innerHTML: '',
    classList: { add(){}, remove(){}, toggle(){} }, addEventListener(){},
    appendChild(){}, setAttribute(){} }),
  querySelectorAll: () => [], querySelector: () => null,
  createElement: () => ({ style: {}, classList: { add(){}, remove(){} },
    appendChild(){}, setAttribute(){} }),
  addEventListener(){}
};
const C = require('/home/claude/mc.js');
const N = require('/home/claude/mn.js');

let fails = 0, n = 0;
function pass(ok, label, extra){
  n++;
  if (ok) console.log('  pass ' + label + (extra ? '  ' + extra : ''));
  else { fails++; console.log('  FAIL ' + label + (extra ? '  ' + extra : '')); }
}
function near(a, b, tol, label){
  pass(Math.abs(a - b) <= tol, label, `(${a.toFixed(6)} vs ${b.toFixed(6)})`);
}

for (const [lg, E, t1, t2] of [['CFB', C, 'Ohio State', 'Kent State'],
                               ['NFL', N, 'BUF', 'NYJ']]) {

  console.log(`\n=== ${lg}: rating table is well formed ===`);
  const teams = Object.keys(E.DATA_R);
  pass(teams.length > 20, `${teams.length} teams in DATA_R`);
  let bad = 0, badLen = 0;
  for (const t of teams) {
    const r = E.DATA_R[t];
    if (!Array.isArray(r) || r.length !== E.DATA_CH.length) badLen++;
    else if (r.some(x => !isFinite(x))) bad++;
  }
  pass(badLen === 0, 'every team has one rating per channel', `channels=${E.DATA_CH.length}`);
  pass(bad === 0, 'every rating is finite');
  pass(E.DATA_B.length === E.DATA_CH.length + 1, 'stage-2 has a const plus one coef per channel');
  pass(isFinite(E.DATA_PA) && E.DATA_PB > 0, 'probit constants sane',
       `a=${E.DATA_PA} b=${E.DATA_PB}`);

  console.log(`\n=== ${lg}: refuses rather than guesses ===`);
  pass(E.dataMargin('__NO_SUCH_TEAM__', t2, false, true) === null, 'unknown home team -> null');
  pass(E.dataMargin(t1, '__NO_SUCH_TEAM__', false, true) === null, 'unknown away team -> null');
  pass(E.dataWP('__NO_SUCH_TEAM__', t2, false, true) === null, 'dataWP unknown team -> null');
  pass(E.pregameInstrument('__NO_SUCH_TEAM__', t2, false, null) === null,
       'router with an unpriceable team -> null, NOT a number');

  console.log(`\n=== ${lg}: antisymmetry and home-field ===`);
  const ab = E.dataMargin(t1, t2, true, true), ba = E.dataMargin(t2, t1, true, true);
  near(ab, -ba, 1e-9, 'neutral-site margin is exactly antisymmetric');
  const home = E.dataMargin(t1, t2, false, true), neu = E.dataMargin(t1, t2, true, true);
  /* the neutral flag must remove BOTH home-site terms: the fitted per-channel
     HFA and the stage-2 home-site constant DATA_B[0]. */
  let hfaSum = E.DATA_B[0];
  for (let i = 0; i < E.DATA_CH.length; i++) hfaSum += E.DATA_B[i + 1] * E.DATA_HFA[i];
  near(home - neu, hfaSum, 1e-9,
       'neutral flag removes exactly the fitted HFA AND the home-site constant');
  pass(E.dataMargin(t1, t2, true, true) !== E.dataMargin(t1, t2, false, true),
       'neutral and home readings actually differ');

  console.log(`\n=== ${lg}: probabilities bounded, monotone, and SIGN-CONSISTENT ===`);
  /* the Clemson/Duke class of error: a positive expected margin must never
     price below 50%. This is the assertion that bug earned. */
  let oob = 0, signErr = 0, prev = -1, mono = true;
  for (const t of teams) {
    for (const u of [t1, t2]) {
      if (t === u) continue;
      const m = E.dataMargin(t, u, false, true), p = E.dataWP(t, u, false, true);
      if (m === null) continue;
      if (!(p >= 0 && p <= 1)) oob++;
      if (m > 0.5 && p <= 0.5) signErr++;
      if (m < -0.5 && p >= 0.5) signErr++;
    }
  }
  pass(oob === 0, 'every dataWP lies in [0,1]');
  pass(signErr === 0, 'a positive expected margin NEVER prices below 50% (and vice versa)',
       `checked ${teams.length * 2} pairs`);
  for (let m = -40; m <= 40; m += 0.5) {
    const p = (lg === 'CFB' ? C.Phi : N.spreadToWPz)(E.DATA_PA + E.DATA_PB * m);
    if (p < prev - 1e-12) mono = false;
    prev = p;
  }
  pass(mono, 'the data probit is non-decreasing in expected margin');

  console.log(`\n=== ${lg}: router honours DATA_MODE and never invents a line ===`);
  const save = E.DATA_MODE;
  /* DATA_MODE lives in the module scope; exercise the three branches by the
     documented contract rather than by mutating the export binding. */
  const withLine = E.pregameInstrument(t1, t2, false, 7.0);
  pass(withLine !== null, 'auto + a line returns a reading');
  pass(withLine.instrument === 'market', 'auto PREFERS the market when a line exists',
       `-> ${withLine.instrument}`);
  pass(withLine.acc && withLine.acc.brier === E.DATA_ACC.market.brier,
       'the market reading carries the market accuracy row');
  /* WITHOUT a line the behaviour depends on FEED STATE, not on which league this
     is: a current feed falls back to the data path, a stale one refuses. Both are
     correct; asserting one unconditionally was a bug in this test. */
  const noLine = E.pregameInstrument(t1, t2, false, null);
  if (E.dataRefusalReason()) {
    pass(noLine === null, 'auto WITHOUT a line REFUSES while the feed is stale',
         `${E.dataStaleDays()} days old`);
    pass(E.pregameInstrument(t1, t2, false, NaN) === null, 'NaN line refuses too, while stale');
  } else {
    pass(noLine !== null, 'auto WITHOUT a line still returns a reading (the 11/24 gap)');
    pass(noLine.instrument === 'data', 'auto falls back to the data path',
         `-> ${noLine.instrument}`);
    pass(noLine.acc && noLine.acc.brier === E.DATA_ACC.data.brier,
         'the data reading carries the DATA accuracy row, not the market one');
    pass(noLine.p > 0 && noLine.p < 1, 'the fallback probability is usable', `p=${noLine.p.toFixed(4)}`);
    pass(E.pregameInstrument(t1, t2, false, NaN) !== null, 'NaN line is treated as no line');
    pass(withLine.p !== noLine.p, 'the two instruments genuinely disagree (not aliased)');
  }
  pass(save === 'auto', "DATA_MODE ships as 'auto'", `-> ${save}`);

  console.log(`\n=== ${lg}: the documented accuracy cost is recorded, and in the right direction ===`);
  pass(E.DATA_ACC.data.brier > E.DATA_ACC.market.brier,
       'DATA_ACC states the data path is WORSE than the market',
       `data ${E.DATA_ACC.data.brier} vs market ${E.DATA_ACC.market.brier}`);
  pass(E.DATA_ACC.data.mae > E.DATA_ACC.market.mae, 'and worse on MAE too',
       `${E.DATA_ACC.data.mae} vs ${E.DATA_ACC.market.mae}`);
  pass(E.DATA_ACC.data.acc < E.DATA_ACC.market.acc, 'and on pick accuracy',
       `${(E.DATA_ACC.data.acc*100).toFixed(1)}% vs ${(E.DATA_ACC.market.acc*100).toFixed(1)}%`);
}

console.log('\n=== CFB: the 11/24 retro number reproduces exactly ===');
/* (11/30) Once the feed published week 13, the LIVE table contains the
   Miami (OH)-WMU game itself, so it can no longer reproduce a PRE-game number:
   the old test would have been asserting against post-game information. The
   archived pre-week-13 rows (11/21 fit) are swapped in, run through the engine's
   own dataWP and stage-2, then restored. Same code path, honest inputs. */
const ARCH = { 'Western Michigan': [0.072, 0.823, -23.459, 1.254],
               'Miami (OH)':       [-2.265, -2.392, -9.978, -2.017],
               HFA: [3.7679, 3.4891, 23.5054, 4.1042] };
const saved = { w: C.DATA_R['Western Michigan'], m: C.DATA_R['Miami (OH)'], h: C.DATA_HFA.slice() };
C.DATA_R['Western Michigan'] = ARCH['Western Michigan'];
C.DATA_R['Miami (OH)'] = ARCH['Miami (OH)'];
ARCH.HFA.forEach((v, i) => { C.DATA_HFA[i] = v; });
const wp = C.dataWP('Western Michigan', 'Miami (OH)', false, true);
C.DATA_R['Western Michigan'] = saved.w; C.DATA_R['Miami (OH)'] = saved.m;
saved.h.forEach((v, i) => { C.DATA_HFA[i] = v; });
near(wp * 100, 61.18, 0.05, 'Miami (OH) at Western Michigan -> WMU 61.2% (archived pre-game rows)');
pass(C.DATA_R['Western Michigan'] === saved.w && C.DATA_HFA[0] === saved.h[0],
     'live table restored after the archived reproduction');
console.log('  (ACTUAL RESULT: Miami (OH) won 28-24. The data path would have been WRONG TOO,');
console.log('   just less confidently: Brier 0.374 against my 0.436. It fixes the basis, not the pick.)');
/* (11/30) stamps track the feed; pin the 11/30 state, which must be updated
   deliberately on the next refresh rather than drift silently. */
pass(C.DATA_WEEK === 14, 'CFB ratings stamped week 14 (championship week partial, 12/7)', `-> ${C.DATA_WEEK}`);
pass(N.DATA_WEEK === 16, 'NFL ratings stamped week 16 (partial, 15 of 16, 12/28)', `-> ${N.DATA_WEEK}`);

console.log('\n=== (11/28) THE STALENESS REFUSAL ACTUALLY FIRES ===');
/* A guard with no test is a guard I have only claimed to install. CFB is 7 days
   stale and must REFUSE; NFL is 1 day stale and must work. */
pass(C.DATA_STALE_REFUSE_DAYS === 6 && N.DATA_STALE_REFUSE_DAYS === 6,
     'both engines use the structural 6-day threshold (a full slate unrecorded)',
     `${C.DATA_STALE_REFUSE_DAYS}`);
const cDays = C.dataStaleDays(), nDays = N.dataStaleDays();
pass(typeof cDays === 'number' && typeof nDays === 'number',
     'both compute staleness in days from DATA_ASOF', `CFB ${cDays}d, NFL ${nDays}d`);

/* (11/30) STATE-AWARE. The refusal must fire exactly when the feed is stale,
   and stay quiet exactly when it is not — both directions are asserted, for
   whichever state each engine is in today. A suite that only checked the stale
   branch would have passed on a guard that refused forever. */
function refusalBehaves(lg, E, h, a) {
  const days = E.dataStaleDays(), why = E.dataRefusalReason();
  const stale = days >= E.DATA_STALE_REFUSE_DAYS;
  pass(stale === (typeof why === 'string' && why.length > 0),
       `${lg} refuses iff >= ${E.DATA_STALE_REFUSE_DAYS} days stale`, `${days}d, refusal=${why}`);
  if (stale) {
    pass(E.dataWP(h, a, false) === null, `${lg} (stale) dataWP returns null without allowStale`);
    pass(E.dataMargin(h, a, false) === null, `${lg} (stale) dataMargin refuses too`);
    pass(E.pregameInstrument(h, a, false, null) === null, `${lg} (stale) no-line router refuses`);
  } else {
    pass(E.dataWP(h, a, false) !== null, `${lg} (current) dataWP returns a number`);
    pass(E.dataMargin(h, a, false) !== null, `${lg} (current) dataMargin returns a number`);
    const r = E.pregameInstrument(h, a, false, null);
    pass(r !== null && r.instrument === 'data', `${lg} (current) no-line router falls back to data`,
         `-> ${r && r.instrument}`);
  }
  pass(E.dataWP(h, a, false, true) !== null, `${lg} allowStale always computes (archival use)`);
}
/* (12/19) CFB is in POSTSEASON MODE (DATA_PS.on): refusal is team-by-team, not by
   calendar. Both directions asserted, for whatever the clock says today. */
function postseasonBehaves(E) {
  const PS = E.DATA_PS;
  pass(PS && PS.on === true, 'CFB postseason mode is on');
  const n = new Date(), today = Date.UTC(n.getUTCFullYear(), n.getUTCMonth(), n.getUTCDate());
  const expired = today > new Date(PS.validThru + 'T00:00:00Z').getTime();
  pass(expired === (typeof E.dataRefusalReason() === 'string'),
       'team-less call refuses iff the postseason check has expired', `validThru ${PS.validThru}`);
  if (expired) {
    pass(E.dataWP('Ohio State', 'Kent State', false) === null, 'expired check: even an idle team refuses');
  } else {
    pass(E.dataWP('Ohio State', 'Kent State', false) !== null, 'idle teams (last game in the fit) are priced');
    pass(E.pregameInstrument('Ohio State', 'Kent State', false, null).instrument === 'data',
         'no-line router falls back to data for idle teams');
    for (const t of PS.played) {
      pass(typeof E.dataRefusalReason(t, 'Ohio State') === 'string' && E.dataWP(t, 'Ohio State', true) === null,
           `${t} has played since the fit: refused (either side)`);
      pass(E.dataWP('Ohio State', t, true) === null, `${t} refused as the away side too`);
    }
    for (const [t, ko] of Object.entries(PS.next)) {
      const started = n.getTime() >= new Date(ko).getTime();
      pass(started === (E.dataWP(t, 'Ohio State', true) === null),
           `${t}: refused iff its kickoff (${ko}) has passed`, started ? 'started' : 'not yet');
    }
    pass(E.pregameInstrument('Georgia', 'BYU', true, null) === null, 'Georgia v BYU, no line: refused, not guessed');
    pass(E.pregameInstrument('Georgia', 'BYU', true, -10).instrument === 'market', 'with a line the market path still works');
  }
  pass(E.dataWP('Georgia', 'BYU', true, true) !== null, 'allowStale still computes (archival use)');
  for (const t of PS.played.concat(Object.keys(PS.next)))
    pass(E.DATA_R[t] !== undefined, `postseason list name "${t}" exists in the rating table`);
}
postseasonBehaves(C);
/* (12/3) the 11/30 pin "CFB is CURRENT" was removed: it was a test that would
   fail from the passage of time alone, with no code change. The both-branch check
   above covers today's state, whichever it is. */
refusalBehaves('NFL', N, 'KC', 'LV');
const cWithLine = C.pregameInstrument('Ohio State', 'Kent State', false, 7.0);
pass(cWithLine !== null && cWithLine.instrument === 'market',
     'CFB router WITH a line still works: the market path needs no ratings',
     `-> ${cWithLine && cWithLine.instrument}`);

pass(N.dataRefusalReason() === null,
     'NFL does NOT refuse: its feed is current', `${nDays} days old`);
pass(N.dataWP('BUF', 'NYJ', false) !== null,
     'NFL dataWP works with no bypass needed');
pass(N.pregameInstrument('BUF', 'NYJ', false, null) !== null,
     'NFL router still falls back to the data path when no line exists');

console.log('\n=== completeness and staleness are DECLARED, not assumed (11/26) ===');
/* I claimed "through week 12" twice without checking week 12 was full. These
   assertions make the claim checkable instead of rhetorical. */
for (const [lg, E, lastfull] of [['CFB', C, 13], ['NFL', N, 15]]) {
  pass(typeof E.DATA_ASOF === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(E.DATA_ASOF),
       `${lg} declares DATA_ASOF (newest game in the fit)`, `${E.DATA_ASOF}`);
  pass(typeof E.DATA_PARTIAL === 'boolean', `${lg} declares DATA_PARTIAL`, `${E.DATA_PARTIAL}`);
  pass(E.DATA_LASTFULL === lastfull,
       `${lg} DATA_LASTFULL is the last COMPLETE week, not the highest week seen`,
       `lastfull ${E.DATA_LASTFULL} vs DATA_WEEK ${E.DATA_WEEK}`);
  pass(E.DATA_LASTFULL <= E.DATA_WEEK, `${lg} last full week cannot exceed the stamped week`);
  pass(!E.DATA_PARTIAL || E.DATA_LASTFULL < E.DATA_WEEK,
       `${lg} if PARTIAL is set, the stamped week is genuinely ahead of the last full one`);
  pass(E.DATA_PARTIAL || E.DATA_LASTFULL === E.DATA_WEEK,
       `${lg} if NOT partial, the stamped week IS the last full week (12/3)`);
  pass(typeof E.DATA_NG === 'number' && E.DATA_NG > 100, `${lg} declares its 2026 game count`,
       `${E.DATA_NG}`);
}

console.log('\n=== the market path is untouched by any of this ===');
near(C.WP_A, 0.0139, 1e-12, 'CFB WP_A unchanged');
near(C.WP_B, 0.06813, 1e-12, 'CFB WP_B unchanged');
near(N.WP_A, -0.0228, 1e-12, 'NFL WP_A unchanged');
near(N.WP_B, 0.09055, 1e-12, 'NFL WP_B unchanged');
near(C.LINE_DECAY_G, 0.90, 1e-12, 'CFB LINE_DECAY_G unchanged');
near(N.LINE_DECAY_G, 0.90, 1e-12, 'NFL LINE_DECAY_G unchanged');
near(C.VAR_FLOOR, 0.040, 1e-12, 'CFB VAR_FLOOR unchanged');
near(N.LIVE_K0, 1.00, 1e-12, 'NFL anchor LIVE_K0 still exactly 1');
/* 11/25: this asserted "HFA is negative" on 11/24. It no longer is (+0.82), and
   the assertion was testing a one-day-old claim that 14 games overturned. What is
   actually worth pinning is the surviving, weaker statement: 2026 home advantage
   is running well BELOW the +2.06 baseline of 2021-25 — depressed, not inverted. */
/* (12/9) the "depressed, below +1.5" pin failed when HFA reached +1.586 with week 13
   complete — a test asserting a MEASUREMENT instead of checking CODE. Measurements
   belong in the dated log; the test bounds plausibility only. */
pass(N.DATA_HFA[0] > -3 && N.DATA_HFA[0] < 5,
     'NFL data HFA is within the plausible range (-3, +5) points',
     `${N.DATA_HFA[0].toFixed(4)} (trajectory: -0.19 on 11/24, +0.79 11/30, +1.59 12/9; 2021-25 baseline +2.06)`);
pass(C.DATA_HFA[0] > 2, 'CFB data HFA is the usual positive value', `${C.DATA_HFA[0].toFixed(4)}`);

console.log(`\n${fails === 0 ? 'ALL DATA-INSTRUMENT CHECKS PASSED' : fails + ' CHECK(S) FAILED'}`
            + `  (${n} assertions)`);
process.exit(fails === 0 ? 0 : 1);
