const test = require('node:test');
const assert = require('node:assert/strict');
const PM = require('./probabilityMath.js');

const TOL = 0.001;

function approx(actual, expected, tol = TOL, msg = '') {
  assert.ok(
    Math.abs(actual - expected) <= tol,
    `${msg ? msg + ': ' : ''}expected ${expected} ± ${tol}, got ${actual}`
  );
}

test('Canonical Bayes posteriors (Stage 2)', () => {
  const f = PM.evaluateRule('bayes', {
    partitions: [
      { name: 'Royal', pA: PM.GAME_CONFIG.pRoyal, pBgivenA: PM.GAME_CONFIG.pFlickerGivenRoyal },
      { name: 'Decoy', pA: PM.GAME_CONFIG.pDecoy, pBgivenA: PM.GAME_CONFIG.pFlickerGivenDecoy },
    ],
    targetIndex: 0,
  });
  assert.equal(f.valid, true);
  approx(f.value, 0.6316, TOL, 'P(Royal | flicker)');
  approx(PM.CANON.pRF, 0.6316, TOL, 'CANON P(Royal | flicker)');

  const s = PM.evaluateRule('bayes', {
    partitions: [
      { name: 'Royal', pA: PM.GAME_CONFIG.pRoyal, pBgivenA: 1 - PM.GAME_CONFIG.pFlickerGivenRoyal },
      { name: 'Decoy', pA: PM.GAME_CONFIG.pDecoy, pBgivenA: 1 - PM.GAME_CONFIG.pFlickerGivenDecoy },
    ],
    targetIndex: 0,
  });
  assert.equal(s.valid, true);
  approx(s.value, 0.0968, TOL, 'P(Royal | steady)');
  approx(PM.CANON.pRS, 0.0968, TOL, 'CANON P(Royal | steady)');
});

test('Stage 1 total probability for 1 random gold jar', () => {
  const res = PM.evaluateRule('total_prob', {
    partitions: [
      { name: 'Royal', pA: 0.30, pBgivenA: 9 / 12 },
      { name: 'Decoy', pA: 0.70, pBgivenA: 4 / 12 },
    ],
  });
  assert.equal(res.valid, true);
  approx(res.value, 0.458, TOL, 'P(1 random jar gold)');
});

test('Hypergeometric 2 jars all gold (Royal & Decoy)', () => {
  const r = PM.evaluateRule('hypergeometric', { N: 12, K: 9, n: 2, allSuccess: true });
  const d = PM.evaluateRule('hypergeometric', { N: 12, K: 4, n: 2, allSuccess: true });
  assert.equal(r.valid, true);
  assert.equal(d.valid, true);
  approx(r.value, 36 / 66, TOL, 'Royal 36/66');
  approx(r.value, 0.5455, TOL, 'Royal 0.5455');
  assert.equal(r.asFraction, '6/11');
  approx(d.value, 6 / 66, TOL, 'Decoy 6/66');
  approx(d.value, 0.0909, TOL, 'Decoy 0.0909');
  assert.equal(d.asFraction, '1/11');
});

test('Stage 3 win probabilities and expected winnings', () => {
  approx(PM.CANON.jars[1].pwF, 0.378, TOL, 'P(win) flicker + 2 jars');
  approx(PM.CANON.jars[1].ebF, 75.6, 0.05, 'E[B] flicker + 2 jars');
  approx(PM.CANON.jars[0].pwS, 0.374, TOL, 'P(win) steady + 1 jar');
  approx(PM.CANON.jars[0].ebS, 37.4, 0.05, 'E[B] steady + 1 jar');
});

test('Stage 4 exponential survival and doubling threshold', () => {
  const t = 6.931;
  const e = PM.evaluateRule('exponential', { rate: 0.1, t, mode: 'gt' });
  assert.equal(e.valid, true);
  approx(e.value, 0.5, TOL, 'P(mummy asleep at 6.931 min)');
  approx(PM.GAME_CONFIG.doublingThreshold, 6.931, TOL, '10 ln 2 threshold');
  const em = PM.evaluateRule('exponential', { paramMode: 'mean', mean: 10, t, mode: 'le' });
  approx(em.value, 0.5, TOL, 'P(W <= 6.931) via mean=10');
});

test('Jackpot probability and expected winnings per game (optimal strategy)', () => {
  const pJackpot = 0.38 * 0.37799043 * (5 / 12);
  approx(pJackpot, 0.060, TOL, 'Jackpot per game formula');
  approx(PM.CANON.pJackpotOpt, 0.060, TOL, 'CANON pJackpotOpt');
  approx(PM.CANON.exOpt, 65.1638, TOL, 'CANON exact E[X*]');
  assert.equal(PM.CANON.exOpt.toFixed(1), '65.2');
});

test('All remaining calculator rules work accurately', () => {
  approx(PM.evaluateRule('classical', { favorable: 9, total: 12 }).value, 0.75, TOL);
  approx(PM.evaluateRule('complement', { pA: 0.3 }).value, 0.7, TOL);
  approx(PM.evaluateRule('addition', { pA: 0.5, pB: 0.4, pAB: 0.2 }).value, 0.7, TOL);
  approx(PM.evaluateRule('multiplication', { pA: 0.3, pBgivenA: 0.8, independent: false }).value, 0.24, TOL);
  approx(PM.evaluateRule('multiplication', { pA: 0.5, pB: 0.4, independent: true }).value, 0.2, TOL);
  approx(PM.evaluateRule('conditional', { pAB: 0.24, pB: 0.38 }).value, 0.6316, TOL);
  approx(PM.evaluateRule('binomial', { n: 100, p: 79 / 1320, k: 6, mode: 'eq' }).value, 0.1657, TOL);
  approx(PM.evaluateRule('binomial', { n: 10, p: 0.5, k: 5, mode: 'le' }).value, 0.6230, TOL);
  approx(PM.evaluateRule('binomial', { n: 10, p: 0.5, k: 6, mode: 'ge' }).value, 0.3770, TOL);
  const pois = PM.evaluateRule('poisson', { lambda: 100 * (79 / 1320), k: 6, mode: 'eq', compare: true, compareN: 100, compareP: 79 / 1320 });
  approx(pois.value, 0.1606, TOL);
  assert.ok(pois.extra.comparison.diff < 0.01);
  approx(PM.evaluateRule('uniform', { min: 0, max: 12, a: 0, b: 6.9315 }).value, 0.5776, TOL);
  approx(PM.evaluateRule('normal', { mu: 4836.23, sigma: 3549.06, x: 0, mode: 'ge' }).value, 0.9135, TOL);
  const ev = PM.evaluateRule('expected_value', { rows: [{ x: 200, p: 0.378 }, { x: 0, p: 0.622 }] });
  approx(ev.value, 75.6, 0.05);
  const va = PM.evaluateRule('variance', { rows: [{ x: 200, p: 0.378 }, { x: 0, p: 0.622 }] });
  approx(va.extra.sd, 96.98, 0.1);
  const sg = PM.evaluateRule('sum_games', { n: 100, mu: 65.1638, sigma: 112.2311 });
  approx(sg.extra.eS, 6516.38, 0.1);
  approx(sg.extra.sdS, 1122.31, 0.1);
  const cv = PM.evaluateRule('covariance', {
    xVals: [1, 0],
    yVals: [0, 200],
    grid: [[0.2, 0.3], [0.4, 0.1]],
  });
  assert.equal(cv.valid, true);
  assert.equal(cv.extra.independent, false);
  approx(cv.extra.cov, 20, TOL);
});

test('Validation guards & overflow safety (never throws or returns NaN)', () => {
  assert.equal(PM.evaluateRule('classical', { favorable: 5, total: 0 }).valid, false);
  assert.equal(PM.evaluateRule('classical', { favorable: 13, total: 12 }).valid, false);
  assert.equal(PM.evaluateRule('addition', { pA: 0.8, pB: 0.8, pAB: 0.1 }).valid, false);
  assert.equal(PM.evaluateRule('conditional', { pAB: 0.5, pB: 0.3 }).valid, false);
  assert.equal(PM.evaluateRule('hypergeometric', { N: 12, K: 9, n: 15, k: 2 }).valid, false);
  assert.equal(PM.evaluateRule('hypergeometric', { N: 12, K: 4, n: 5, k: 5 }).valid, false);
  assert.equal(PM.evaluateRule('exponential', { rate: 0, t: 5 }).valid, false);
  assert.equal(PM.evaluateRule('normal', { mu: 0, sigma: -2, x: 1 }).valid, false);
  assert.equal(PM.evaluateRule('uniform', { min: 10, max: 5, a: 6, b: 8 }).valid, false);
  // Warning when partition or table probs do not sum to 1
  const w1 = PM.evaluateRule('total_prob', {
    partitions: [{ name: 'A', pA: 0.4, pBgivenA: 0.5 }, { name: 'B', pA: 0.4, pBgivenA: 0.5 }],
  });
  assert.equal(w1.valid, true);
  assert.ok(w1.warning && w1.warning.includes('0.8000'));
  // Overflow safety for large combinations
  const bigBin = PM.evaluateRule('binomial', { n: 500, p: 0.4, k: 200, mode: 'eq' });
  assert.equal(bigBin.valid, true);
  assert.ok(Number.isFinite(bigBin.value) && bigBin.value > 0);
  const bigPois = PM.evaluateRule('poisson', { lambda: 150, k: 150, mode: 'eq' });
  assert.equal(bigPois.valid, true);
  assert.ok(Number.isFinite(bigPois.value) && bigPois.value > 0);
});
