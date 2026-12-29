(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.PharaohMath = factory();
  }
}(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  // Single source of truth for all game probability rules and constants.
  const GAME_CONFIG = Object.freeze({
    pRoyal: 0.30,
    pDecoy: 0.70,
    totalJars: 12,
    goldRoyal: 9,
    goldDecoy: 4,
    pFlickerGivenRoyal: 0.80,
    pFlickerGivenDecoy: 0.20,
    coinsPerJar: 100,
    minJars: 1,
    maxJars: 4,
    escapeMin: 0,
    escapeMax: 12,
    mummyRate: 0.1,        // lambda (per minute)
    mummyMean: 10,         // theta = 1 / lambda (minutes)
    doubleMultiplier: 2,
    doublingThreshold: 10 * Math.log(2), // 6.9314718...
  });

  // --- Safe numeric & special functions (no overflow) ---
  function logGamma(z) {
    const g = 7;
    const p = [
      0.99999999999980993,
      676.5203681218851,
      -1259.1392167224028,
      771.32342877765313,
      -176.61502916214059,
      12.507343278686905,
      -0.13857109526572012,
      9.9843695780195716e-6,
      1.5056327351493116e-7,
    ];
    if (z < 0.5) return Math.log(Math.PI / Math.sin(Math.PI * z)) - logGamma(1 - z);
    let zz = z - 1;
    let x = p[0];
    for (let i = 1; i < g + 2; i++) x += p[i] / (zz + i);
    const t = zz + g + 0.5;
    return 0.5 * Math.log(2 * Math.PI) + (zz + 0.5) * Math.log(t) - t + Math.log(x);
  }

  function logFactorial(n) {
    if (!Number.isInteger(n) || n < 0) return NaN;
    if (n <= 1) return 0;
    if (n <= 20) {
      let s = 0;
      for (let i = 2; i <= n; i++) s += Math.log(i);
      return s;
    }
    return logGamma(n + 1);
  }

  function logChoose(n, k) {
    if (!Number.isInteger(n) || !Number.isInteger(k) || n < 0 || k < 0 || k > n) return -Infinity;
    const kk = Math.min(k, n - k);
    if (kk === 0) return 0;
    if (kk <= 100) {
      let s = 0;
      for (let i = 1; i <= kk; i++) {
        s += Math.log(n - kk + i) - Math.log(i);
      }
      return s;
    }
    return logFactorial(n) - logFactorial(kk) - logFactorial(n - kk);
  }

  // Iterative product for exact small combinations, falls back cleanly via exp(logChoose).
  function choose(n, k) {
    if (!Number.isInteger(n) || !Number.isInteger(k) || n < 0 || k < 0 || k > n) return 0;
    const kk = Math.min(k, n - k);
    if (kk === 0) return 1;
    if (n <= 60) {
      let r = 1;
      for (let i = 1; i <= kk; i++) r = (r * (n - kk + i)) / i;
      return Math.round(r);
    }
    return Math.exp(logChoose(n, kk));
  }

  function gcd(a, b) {
    let x = Math.abs(Math.round(a));
    let y = Math.abs(Math.round(b));
    while (y !== 0) {
      const t = x % y;
      x = y;
      y = t;
    }
    return x || 1;
  }

  function formatFraction(num, den) {
    if (!Number.isFinite(num) || !Number.isFinite(den) || den <= 0) return null;
    if (!Number.isInteger(num) || !Number.isInteger(den)) return null;
    if (Math.abs(num) > 1e9 || Math.abs(den) > 1e9) return null;
    if (num === 0) return '0';
    const d = gcd(num, den);
    const rn = num / d;
    const rd = den / d;
    return rd === 1 ? String(rn) : `${rn}/${rd}`;
  }

  function erf(x) {
    const sign = x < 0 ? -1 : 1;
    const ax = Math.abs(x);
    const a1 = 0.254829592;
    const a2 = -0.284496736;
    const a3 = 1.421413741;
    const a4 = -1.453152027;
    const a5 = 1.061405429;
    const p = 0.3275911;
    const t = 1 / (1 + p * ax);
    const y = 1 - (((((a5 * t + a4) * t + a3) * t + a2) * t + a1) * t * Math.exp(-ax * ax));
    return sign * y;
  }

  function normPdf(x, mu = 0, sigma = 1) {
    const z = (x - mu) / sigma;
    return Math.exp(-0.5 * z * z) / (sigma * Math.sqrt(2 * Math.PI));
  }

  function normCdf(z) {
    return 0.5 * (1 + erf(z / Math.SQRT2));
  }

  function betacf(a, b, x) {
    const fpmin = 1e-300;
    const qab = a + b;
    const qap = a + 1;
    const qam = a - 1;
    let c = 1;
    let d = 1 - (qab * x) / qap;
    if (Math.abs(d) < fpmin) d = fpmin;
    d = 1 / d;
    let h = d;
    for (let m = 1; m <= 160; m++) {
      const m2 = 2 * m;
      let aa = (m * (b - m) * x) / ((qam + m2) * (a + m2));
      d = 1 + aa * d;
      if (Math.abs(d) < fpmin) d = fpmin;
      c = 1 + aa / c;
      if (Math.abs(c) < fpmin) c = fpmin;
      d = 1 / d;
      h *= d * c;
      aa = (-(a + m) * (qab + m) * x) / ((a + m2) * (qap + m2));
      d = 1 + aa * d;
      if (Math.abs(d) < fpmin) d = fpmin;
      c = 1 + aa / c;
      if (Math.abs(c) < fpmin) c = fpmin;
      d = 1 / d;
      const del = d * c;
      h *= del;
      if (Math.abs(del - 1) < 1e-11) break;
    }
    return h;
  }

  function betai(a, b, x) {
    if (x <= 0) return 0;
    if (x >= 1) return 1;
    const bt = Math.exp(logGamma(a + b) - logGamma(a) - logGamma(b) + a * Math.log(x) + b * Math.log(1 - x));
    if (x < (a + 1) / (a + b + 2)) return (bt * betacf(a, b, x)) / a;
    return 1 - (bt * betacf(b, a, 1 - x)) / b;
  }

  function tPval2(t, df) {
    return df <= 0 ? 1 : betai(0.5 * df, 0.5, df / (df + t * t));
  }

  function tCrit95(df) {
    let lo = 1.95;
    let hi = 13;
    for (let i = 0; i < 50; i++) {
      const mid = 0.5 * (lo + hi);
      if (tPval2(mid, df) > 0.05) lo = mid;
      else hi = mid;
    }
    return 0.5 * (lo + hi);
  }

  // --- Distribution helpers (overflow-safe) ---
  function hypergeomPmf(N, K, n, k) {
    if (![N, K, n, k].every(Number.isInteger)) return NaN;
    if (N < 1 || K < 0 || K > N || n < 0 || n > N || k < 0 || k > n || k > K || (n - k) > (N - K)) return 0;
    return Math.exp(logChoose(K, k) + logChoose(N - K, n - k) - logChoose(N, n));
  }

  function hypAllGold(k, N = GAME_CONFIG.totalJars, M = GAME_CONFIG.goldRoyal) {
    return hypergeomPmf(N, M, k, k);
  }

  function binomPmf(n, p, k) {
    if (!Number.isInteger(n) || !Number.isInteger(k) || n < 0 || k < 0 || k > n || p < 0 || p > 1) return 0;
    if (p === 0) return k === 0 ? 1 : 0;
    if (p === 1) return k === n ? 1 : 0;
    return Math.exp(logChoose(n, k) + k * Math.log(p) + (n - k) * Math.log(1 - p));
  }

  function binomMode(n, p, k, mode) {
    if (mode === 'eq') return binomPmf(n, p, k);
    let sum = 0;
    if (mode === 'le') {
      for (let i = 0; i <= k; i++) sum += binomPmf(n, p, i);
      return Math.min(1, sum);
    }
    if (mode === 'ge') {
      for (let i = k; i <= n; i++) sum += binomPmf(n, p, i);
      return Math.min(1, sum);
    }
    return NaN;
  }

  function poisPmf(lambda, k) {
    if (!Number.isInteger(k) || k < 0 || lambda < 0) return 0;
    if (lambda === 0) return k === 0 ? 1 : 0;
    return Math.exp(-lambda + k * Math.log(lambda) - logFactorial(k));
  }

  function poisMode(lambda, k, mode) {
    if (mode === 'eq') return poisPmf(lambda, k);
    let cdf = 0;
    const end = mode === 'ge' ? k - 1 : k;
    for (let i = 0; i <= end; i++) cdf += poisPmf(lambda, i);
    cdf = Math.min(1, Math.max(0, cdf));
    return mode === 'le' ? cdf : Math.max(0, 1 - cdf);
  }

  function expSurvival(rate, t) {
    return Math.exp(-rate * t);
  }

  // --- Full analytical game model (parameterized from GAME_CONFIG) ---
  function solveGameModel(
    pR = GAME_CONFIG.pRoyal,
    pFR = GAME_CONFIG.pFlickerGivenRoyal,
    pFD = GAME_CONFIG.pFlickerGivenDecoy,
    cfg = GAME_CONFIG
  ) {
    const pD = 1 - pR;
    const pSR = 1 - pFR;
    const pSD = 1 - pFD;
    const pF = pFR * pR + pFD * pD;
    const pS = pSR * pR + pSD * pD;
    const pRF = pF > 0 ? (pFR * pR) / pF : pR;
    const pDF = 1 - pRF;
    const pRS = pS > 0 ? (pSR * pR) / pS : pR;
    const pDS = 1 - pRS;

    const jars = [];
    let optKF = cfg.minJars;
    let optEBF = -1;
    let optKS = cfg.minJars;
    let optEBS = -1;
    for (let k = cfg.minJars; k <= cfg.maxJars; k++) {
      const pr = hypergeomPmf(cfg.totalJars, cfg.goldRoyal, k, k);
      const pd = hypergeomPmf(cfg.totalJars, cfg.goldDecoy, k, k);
      const pwF = pRF * pr + pDF * pd;
      const pwS = pRS * pr + pDS * pd;
      const ebF = cfg.coinsPerJar * k * pwF;
      const ebS = cfg.coinsPerJar * k * pwS;
      const sdF = cfg.coinsPerJar * k * Math.sqrt(Math.max(0, pwF * (1 - pwF)));
      const sdS = cfg.coinsPerJar * k * Math.sqrt(Math.max(0, pwS * (1 - pwS)));
      if (ebF > optEBF) { optEBF = ebF; optKF = k; }
      if (ebS > optEBS) { optEBS = ebS; optKS = k; }
      jars.push({ k, pr, pd, pwF, pwS, ebF, ebS, sdF, sdS });
    }

    const span = cfg.escapeMax - cfg.escapeMin;
    const tStar = Math.log(cfg.doubleMultiplier) / cfg.mummyRate; // 10 ln 2
    const pDoubleReg = Math.max(0, Math.min(1, (tStar - cfg.escapeMin) / span));
    const pKeepReg = 1 - pDoubleReg;
    const pWinEsc = (1 / (cfg.mummyRate * span)) * (Math.exp(-cfg.mummyRate * cfg.escapeMin) - Math.exp(-cfg.mummyRate * Math.min(cfg.escapeMax, tStar)));
    const pCurseEsc = Math.max(0, pDoubleReg - pWinEsc);
    const eMult = cfg.doubleMultiplier * pWinEsc + pKeepReg;
    const eMult2 = (cfg.doubleMultiplier ** 2) * pWinEsc + pKeepReg;
    const pSurvAlwaysDouble = (1 / (cfg.mummyRate * span)) * (Math.exp(-cfg.mummyRate * cfg.escapeMin) - Math.exp(-cfg.mummyRate * cfg.escapeMax));

    const pwOptF = jars[optKF - 1].pwF;
    const pwOptS = jars[optKS - 1].pwS;
    const ebOpt = pF * optEBF + pS * optEBS;
    const eb2Opt = pF * (cfg.coinsPerJar * optKF) ** 2 * pwOptF + pS * (cfg.coinsPerJar * optKS) ** 2 * pwOptS;
    const exOpt = ebOpt * eMult;
    const ex2Opt = eb2Opt * eMult2;
    const varOpt = ex2Opt - exOpt ** 2;
    const sdOpt = Math.sqrt(Math.max(0, varOpt));

    const h1 = {
      0: pF * ((1 - pwOptF) + pwOptF * pCurseEsc),
      100: 0,
      200: pF * pwOptF * pKeepReg,
      400: pF * pwOptF * pWinEsc,
    };
    const h0 = {
      0: pS * ((1 - pwOptS) + pwOptS * pCurseEsc),
      100: pS * pwOptS * pKeepReg,
      200: pS * pwOptS * pWinEsc,
      400: 0,
    };
    const gX = {
      0: h1[0] + h0[0],
      100: h1[100] + h0[100],
      200: h1[200] + h0[200],
      400: h1[400] + h0[400],
    };
    const eC = pF;
    const varC = pF * pS;
    const eCX = cfg.coinsPerJar * optKF * pF * pwOptF * eMult;
    const covCX = eCX - eC * exOpt;
    const corrCX = varC > 0 && varOpt > 0 ? covCX / Math.sqrt(varC * varOpt) : 0;
    const pSingleRandomGold = pR * (cfg.goldRoyal / cfg.totalJars) + pD * (cfg.goldDecoy / cfg.totalJars);
    const pJackpotOpt = pF * pwOptF * pWinEsc;

    return {
      pR, pD, pFR, pFD, pSR, pSD, pF, pS, pRF, pDF, pRS, pDS,
      jars, optKF, optKS, optEBF, optEBS,
      tStar, pDoubleReg, pKeepReg, pWinEsc, pCurseEsc, pSurvAlwaysDouble,
      eMult, eMult2, ebOpt, exOpt, varOpt, sdOpt,
      h1, h0, gX, eC, varC, eCX, covCX, corrCX,
      pSingleRandomGold, pJackpotOpt,
      jKeys: Array.from(new Set([0, 100, 200, 400, 100 * optKF, 200 * optKF, 100 * optKS, 200 * optKS])).sort((a, b) => a - b),
    };
  }

  const CANON = solveGameModel();

  function stratExact(kf, ks, tc) {
    const m = CANON;
    const pwf = m.jars[kf - 1].pwF;
    const pws = m.jars[ks - 1].pwS;
    const eb = m.pF * GAME_CONFIG.coinsPerJar * kf * pwf + m.pS * GAME_CONFIG.coinsPerJar * ks * pws;
    const eb2 = m.pF * (GAME_CONFIG.coinsPerJar * kf) ** 2 * pwf + m.pS * (GAME_CONFIG.coinsPerJar * ks) ** 2 * pws;
    const span = GAME_CONFIG.escapeMax - GAME_CONFIG.escapeMin;
    const em = (GAME_CONFIG.doubleMultiplier / (GAME_CONFIG.mummyRate * span)) * (1 - Math.exp(-GAME_CONFIG.mummyRate * tc)) + (span - tc) / span;
    const em2 = ((GAME_CONFIG.doubleMultiplier ** 2) / (GAME_CONFIG.mummyRate * span)) * (1 - Math.exp(-GAME_CONFIG.mummyRate * tc)) + (span - tc) / span;
    const ex = eb * em;
    const ex2 = eb2 * em2;
    const sd = Math.sqrt(Math.max(0, ex2 - ex * ex));
    return { eb, em, ex, sd };
  }

  function roundEvAudit(rec) {
    const isF = (rec.torch || '').toLowerCase().startsWith('f');
    const k = Number(rec.jar_count || 0);
    const optK = isF ? CANON.optKF : CANON.optKS;
    const ebOpt = isF ? CANON.jars[optK - 1].ebF : CANON.jars[optK - 1].ebS;
    const ebChosen = k >= GAME_CONFIG.minJars && k <= GAME_CONFIG.maxJars
      ? (isF ? CANON.jars[k - 1].ebF : CANON.jars[k - 1].ebS)
      : 0;
    const evLossJar = (ebOpt - ebChosen) * CANON.eMult;
    let optEsc = '';
    let evLossEsc = 0;
    if ((rec.decision === 'Keep' || rec.decision === 'Double') && rec.escape_minutes !== '' && rec.escape_minutes != null) {
      const t = Number(rec.escape_minutes);
      const shouldD = t < CANON.tStar;
      optEsc = shouldD ? 'Double' : 'Keep';
      const b = Number(rec.base_coins || GAME_CONFIG.coinsPerJar * k);
      const emO = Math.max(1, GAME_CONFIG.doubleMultiplier * expSurvival(GAME_CONFIG.mummyRate, t));
      const emC = rec.decision === 'Double' ? GAME_CONFIG.doubleMultiplier * expSurvival(GAME_CONFIG.mummyRate, t) : 1;
      evLossEsc = b * (emO - emC);
    }
    return { optK, optEsc, evLossJar, evLossEsc, evLossTotal: evLossJar + evLossEsc };
  }

  function stageExactAnswer(stageKey, state) {
    const cfg = GAME_CONFIG;
    const m = CANON;
    if (stageKey === 'tomb') {
      return {
        value: m.pSingleRandomGold,
        label: 'P(1 random jar holds gold)',
        unit: 'probability',
        ruleName: 'Total probability',
        ruleId: 'total_prob',
      };
    }
    if (stageKey === 'torch') {
      const isF = Boolean(state && state.flicker);
      return {
        value: isF ? m.pRF : m.pRS,
        label: isF ? 'P(Royal | flicker)' : 'P(Royal | steady)',
        unit: 'probability',
        ruleName: "Bayes' theorem",
        ruleId: 'bayes',
      };
    }
    if (stageKey === 'jars') {
      const isF = Boolean(state && state.flicker);
      const n = Math.max(cfg.minJars, Math.min(cfg.maxJars, Number(state && state.n) || 1));
      const j = m.jars[n - 1];
      return {
        value: isF ? j.pwF : j.pwS,
        expectedWinnings: isF ? j.ebF : j.ebS,
        label: `P(all ${n} jar${n > 1 ? 's' : ''} gold | ${isF ? 'flicker' : 'steady'})`,
        unit: 'probability',
        ruleName: 'Hypergeometric + Total probability',
        ruleId: 'hypergeometric',
      };
    }
    if (stageKey === 'escape') {
      const t = Number(state && state.time != null ? state.time : 0);
      const v = Number(state && state.base != null ? state.base : 0);
      const pAsleep = expSurvival(cfg.mummyRate, t);
      return {
        value: pAsleep,
        doubleEV: cfg.doubleMultiplier * v * pAsleep,
        keepEV: v,
        optimalAction: t < m.tStar ? 'Double' : 'Keep',
        label: `P(mummy still asleep at ${t.toFixed(2)} min)`,
        unit: 'probability',
        ruleName: 'Exponential distribution',
        ruleId: 'exponential',
      };
    }
    return null;
  }

  // --- Formatting helper for worked solutions ---
  function fmt(x, d = 4) {
    if (!Number.isFinite(x)) return '—';
    const v = Math.abs(x) < 1e-12 ? 0 : x;
    return v.toFixed(d);
  }

  function pct(p, d = 2) {
    if (!Number.isFinite(p)) return '—';
    return `${(p * 100).toFixed(d)}%`;
  }

  function isProb(x) {
    return typeof x === 'number' && Number.isFinite(x) && x >= 0 && x <= 1;
  }

  function isFiniteNum(x) {
    return typeof x === 'number' && Number.isFinite(x);
  }

  function bad(msg) {
    return { valid: false, error: msg };
  }

  function okProb(value, eventLabel, workedLines, extra = {}) {
    if (!Number.isFinite(value)) return bad('Result is undefined.');
    const clamped = Math.max(0, Math.min(1, value));
    const hasRisk = extra.hasRisk !== false;
    return {
      valid: true,
      kind: 'probability',
      value: clamped,
      eventLabel,
      asPercent: pct(clamped, 2),
      asDecimal: fmt(clamped, 4),
      asFraction: extra.fraction || null,
      risk: hasRisk ? Math.max(0, 1 - clamped) : null,
      riskLabel: extra.riskLabel || (hasRisk ? `1 − ${eventLabel}` : null),
      warning: extra.warning || null,
      workedLines,
      extra,
    };
  }

  function okNumber(value, valueLabel, workedLines, extra = {}) {
    if (!Number.isFinite(value)) return bad('Result is undefined.');
    return {
      valid: true,
      kind: 'number',
      value,
      eventLabel: valueLabel,
      asPercent: null,
      asDecimal: fmt(value, extra.decimals != null ? extra.decimals : 4),
      asFraction: null,
      risk: null,
      riskLabel: null,
      warning: extra.warning || null,
      workedLines,
      extra,
    };
  }

  // --- All 17 Calculator Rules (pure, zero DOM) ---
  function evaluateRule(ruleId, inputs = {}) {
    switch (ruleId) {
      case 'classical': {
        const fav = Number(inputs.favorable);
        const tot = Number(inputs.total);
        if (!isFiniteNum(fav) || !isFiniteNum(tot)) return bad('Enter numbers for favorable and total outcomes.');
        if (!Number.isInteger(fav) || !Number.isInteger(tot)) return bad('Favorable and total must be whole numbers.');
        if (tot <= 0) return bad('Total outcomes must be greater than 0.');
        if (fav < 0 || fav > tot) return bad('Favorable outcomes must be between 0 and total.');
        const val = fav / tot;
        const frac = formatFraction(fav, tot);
        const lbl = inputs.label || `P(A) (${fav} of ${tot})`;
        return okProb(val, lbl, [
          'P(A) = favorable / total',
          `P(A) = ${fav} / ${tot}${frac && frac !== `${fav}/${tot}` ? ` = ${frac}` : ''}`,
          `P(A) = ${fmt(val, 4)} (${pct(val)})`,
        ], { fraction: frac });
      }

      case 'complement': {
        const pA = Number(inputs.pA);
        if (!isProb(pA)) return bad('P(A) must be between 0 and 1.');
        const val = 1 - pA;
        return okProb(val, "P(A') (not A)", [
          "P(A') = 1 − P(A)",
          `P(A') = 1 − ${fmt(pA, 4)}`,
          `P(A') = ${fmt(val, 4)} (${pct(val)})`,
        ], { riskLabel: 'P(A) (complement)' });
      }

      case 'addition': {
        const pA = Number(inputs.pA);
        const pB = Number(inputs.pB);
        const pAB = Number(inputs.pAB);
        if (!isProb(pA) || !isProb(pB) || !isProb(pAB)) return bad('All probabilities must be between 0 and 1.');
        if (pAB > Math.min(pA, pB) + 1e-12) return bad('P(A and B) cannot exceed P(A) or P(B).');
        const val = pA + pB - pAB;
        if (val > 1 + 1e-9) return bad('Invalid combination: P(A or B) exceeds 1. Increase P(A and B) or lower P(A)/P(B).');
        return okProb(Math.min(1, val), 'P(A or B)', [
          'P(A or B) = P(A) + P(B) − P(A and B)',
          `P(A or B) = ${fmt(pA, 4)} + ${fmt(pB, 4)} − ${fmt(pAB, 4)}`,
          `P(A or B) = ${fmt(Math.min(1, val), 4)} (${pct(Math.min(1, val))})`,
        ]);
      }

      case 'multiplication': {
        const pA = Number(inputs.pA);
        const indep = Boolean(inputs.independent);
        const pB = Number(inputs.pB);
        const pBgivenA = indep ? pB : Number(inputs.pBgivenA);
        if (!isProb(pA)) return bad('P(A) must be between 0 and 1.');
        if (indep && !isProb(pB)) return bad('P(B) must be between 0 and 1.');
        if (!indep && !isProb(pBgivenA)) return bad('P(B|A) must be between 0 and 1.');
        const val = pA * pBgivenA;
        return okProb(val, 'P(A and B)', [
          indep ? 'Independent: P(A and B) = P(A) × P(B)' : 'P(A and B) = P(A) × P(B | A)',
          `P(A and B) = ${fmt(pA, 4)} × ${fmt(pBgivenA, 4)}`,
          `P(A and B) = ${fmt(val, 4)} (${pct(val)})`,
        ]);
      }

      case 'conditional': {
        const pAB = Number(inputs.pAB);
        const pB = Number(inputs.pB);
        if (!isProb(pAB) || !isProb(pB)) return bad('Probabilities must be between 0 and 1.');
        if (pB <= 0) return bad('P(B) must be greater than 0.');
        if (pAB > pB + 1e-12) return bad('P(A and B) cannot be larger than P(B).');
        const val = pAB / pB;
        return okProb(Math.min(1, val), 'P(A | B)', [
          'P(A | B) = P(A and B) / P(B)',
          `P(A | B) = ${fmt(pAB, 4)} / ${fmt(pB, 4)}`,
          `P(A | B) = ${fmt(Math.min(1, val), 4)} (${pct(Math.min(1, val))})`,
        ]);
      }

      case 'total_prob': {
        const parts = Array.isArray(inputs.partitions) ? inputs.partitions : [];
        if (parts.length < 2 || parts.length > 4) return bad('Provide between 2 and 4 partitions.');
        let sumA = 0;
        let sumB = 0;
        const terms = [];
        for (let i = 0; i < parts.length; i++) {
          const pAi = Number(parts[i].pA);
          const pBgi = Number(parts[i].pBgivenA);
          const nm = parts[i].name || `A${i + 1}`;
          if (!isProb(pAi) || !isProb(pBgi)) return bad(`Row "${nm}": probabilities must be between 0 and 1.`);
          sumA += pAi;
          const prod = pAi * pBgi;
          sumB += prod;
          terms.push({ nm, pAi, pBgi, prod });
        }
        const warning = Math.abs(sumA - 1) > 0.001
          ? `Warning: Partition probabilities sum to ${fmt(sumA, 4)} (should equal 1.0000).`
          : null;
        if (sumB > 1 + 1e-9 && !warning) return bad('Result exceeds 1 — check partition probabilities.');
        const lines = [
          'P(B) = Σ P(B | Ai) · P(Ai)',
          ...terms.map((t) => `${t.nm}: ${fmt(t.pBgi, 4)} × ${fmt(t.pAi, 4)} = ${fmt(t.prod, 4)}`),
          `P(B) = ${terms.map((t) => fmt(t.prod, 4)).join(' + ')} = ${fmt(sumB, 4)} (${pct(Math.min(1, sumB))})`,
        ];
        return okProb(Math.min(1, sumB), 'P(B) (total probability)', lines, { warning });
      }

      case 'bayes': {
        const parts = Array.isArray(inputs.partitions) ? inputs.partitions : [];
        if (parts.length < 2 || parts.length > 4) return bad('Provide between 2 and 4 partitions.');
        const idx = Number(inputs.targetIndex ?? 0);
        if (!Number.isInteger(idx) || idx < 0 || idx >= parts.length) return bad('Select a valid target partition.');
        let sumA = 0;
        let denom = 0;
        const terms = [];
        for (let i = 0; i < parts.length; i++) {
          const pAi = Number(parts[i].pA);
          const pBgi = Number(parts[i].pBgivenA);
          const nm = parts[i].name || `A${i + 1}`;
          if (!isProb(pAi) || !isProb(pBgi)) return bad(`Row "${nm}": probabilities must be between 0 and 1.`);
          sumA += pAi;
          const prod = pAi * pBgi;
          denom += prod;
          terms.push({ nm, pAi, pBgi, prod });
        }
        if (denom <= 0) return bad('Evidence probability P(B) is 0; cannot condition on an impossible event.');
        const warning = Math.abs(sumA - 1) > 0.001
          ? `Warning: Prior probabilities sum to ${fmt(sumA, 4)} (should equal 1.0000).`
          : null;
        const target = terms[idx];
        const post = target.prod / denom;
        const lines = [
          `P(${target.nm} | B) = [P(B | ${target.nm}) · P(${target.nm})] / Σ P(B | Aj) · P(Aj)`,
          `Numerator = ${fmt(target.pBgi, 4)} × ${fmt(target.pAi, 4)} = ${fmt(target.prod, 4)}`,
          `Denominator P(B) = ${terms.map((t) => fmt(t.prod, 4)).join(' + ')} = ${fmt(denom, 4)}`,
          `P(${target.nm} | B) = ${fmt(target.prod, 4)} / ${fmt(denom, 4)} = ${fmt(post, 4)} (${pct(post)})`,
        ];
        return okProb(post, `P(${target.nm} | B)`, lines, { warning, denominator: denom, numerator: target.prod });
      }

      case 'hypergeometric': {
        const N = Number(inputs.N);
        const K = Number(inputs.K);
        const n = Number(inputs.n);
        const allSuccess = Boolean(inputs.allSuccess);
        const k = allSuccess ? n : Number(inputs.k);
        if (![N, K, n, k].every((v) => isFiniteNum(v) && Number.isInteger(v))) {
          return bad('N, K, n, and k must all be whole numbers.');
        }
        if (N < 1) return bad('Population size N must be at least 1.');
        if (K < 0 || K > N) return bad('Successes K must be between 0 and N.');
        if (n < 0 || n > N) return bad('Draws n must be between 0 and N.');
        if (k < 0 || k > n) return bad('k must be between 0 and n.');
        if (k > K) return bad(`Cannot draw k = ${k} successes when only K = ${K} exist.`);
        if (n - k > N - K) return bad(`Cannot draw ${n - k} failures when only ${N - K} exist.`);
        const val = hypergeomPmf(N, K, n, k);
        let frac = null;
        if (N <= 30) {
          const num = choose(K, k) * choose(N - K, n - k);
          const den = choose(N, n);
          if (den <= 1e8 && Number.isInteger(num) && Number.isInteger(den)) frac = formatFraction(num, den);
        }
        const ev = allSuccess ? `P(all ${n} draw${n === 1 ? '' : 's'} gold/success)` : `P(X = ${k} in ${n} draws)`;
        const cKk = N <= 30 ? choose(K, k) : Math.exp(logChoose(K, k));
        const cNK = N <= 30 ? choose(N - K, n - k) : Math.exp(logChoose(N - K, n - k));
        const cNn = N <= 30 ? choose(N, n) : Math.exp(logChoose(N, n));
        return okProb(val, ev, [
          'P(X = k) = C(K, k) · C(N − K, n − k) / C(N, n)',
          `P(X = ${k}) = C(${K}, ${k}) · C(${N - K}, ${n - k}) / C(${N}, ${n})`,
          `P(X = ${k}) = ${fmt(cKk, 0)} × ${fmt(cNK, 0)} / ${fmt(cNn, 0)}${frac ? ` = ${frac}` : ''}`,
          `P(X = ${k}) = ${fmt(val, 4)} (${pct(val)})`,
        ], { fraction: frac });
      }

      case 'binomial': {
        const n = Number(inputs.n);
        const p = Number(inputs.p);
        const k = Number(inputs.k);
        const mode = inputs.mode || 'eq';
        if (!isFiniteNum(n) || !Number.isInteger(n) || n < 0 || n > 10000) return bad('n must be a whole number from 0 to 10,000.');
        if (!isProb(p)) return bad('p must be between 0 and 1.');
        if (!isFiniteNum(k) || !Number.isInteger(k) || k < 0 || k > n) return bad('k must be a whole number between 0 and n.');
        const val = binomMode(n, p, k, mode);
        const op = mode === 'le' ? '≤' : mode === 'ge' ? '≥' : '=';
        const lbl = `P(X ${op} ${k}) ~ Bin(${n}, ${fmt(p, 4)})`;
        const lines = mode === 'eq'
          ? [
            'P(X = k) = C(n, k) · p^k · (1 − p)^(n − k)',
            `P(X = ${k}) = C(${n}, ${k}) · (${fmt(p, 4)})^${k} · (${fmt(1 - p, 4)})^${n - k}`,
            `P(X = ${k}) = ${fmt(val, 4)} (${pct(val)})`,
          ]
          : [
            `P(X ${op} ${k}) = Σ C(${n}, i) · (${fmt(p, 4)})^i · (${fmt(1 - p, 4)})^(${n} − i)`,
            mode === 'le' ? `Summing i = 0 to ${k}` : `Summing i = ${k} to ${n}`,
            `P(X ${op} ${k}) = ${fmt(val, 4)} (${pct(val)})`,
          ];
        return okProb(val, lbl, lines, { mean: n * p, variance: n * p * (1 - p) });
      }

      case 'poisson': {
        const lambda = Number(inputs.lambda);
        const k = Number(inputs.k);
        const mode = inputs.mode || 'eq';
        if (!isFiniteNum(lambda) || lambda < 0 || lambda > 10000) return bad('λ must be a number ≥ 0 (up to 10,000).');
        if (!isFiniteNum(k) || !Number.isInteger(k) || k < 0 || k > 10000) return bad('k must be a whole number ≥ 0.');
        const val = poisMode(lambda, k, mode);
        const op = mode === 'le' ? '≤' : mode === 'ge' ? '≥' : '=';
        const lines = mode === 'eq'
          ? [
            'P(X = k) = e^(−λ) · λ^k / k!',
            `P(X = ${k}) = e^(−${fmt(lambda, 4)}) · (${fmt(lambda, 4)})^${k} / ${k}!`,
            `P(X = ${k}) = ${fmt(val, 4)} (${pct(val)})`,
          ]
          : [
            `P(X ${op} ${k}) using Poisson(λ = ${fmt(lambda, 4)})`,
            mode === 'le' ? `Summing i = 0 to ${k}` : `1 − Σ (i = 0 to ${Math.max(0, k - 1)})`,
            `P(X ${op} ${k}) = ${fmt(val, 4)} (${pct(val)})`,
          ];
        let comparison = null;
        if (inputs.compare) {
          const cn = Number(inputs.compareN);
          const cp = Number(inputs.compareP);
          if (Number.isInteger(cn) && cn >= 0 && cn <= 10000 && isProb(cp) && k <= cn) {
            const bVal = binomMode(cn, cp, k, mode);
            const pSame = poisMode(cn * cp, k, mode);
            comparison = {
              n: cn, p: cp, lambda: cn * cp, binom: bVal, poisson: pSame, diff: Math.abs(bVal - pSame),
            };
          }
        }
        return okProb(val, `P(X ${op} ${k}) ~ Pois(${fmt(lambda, 3)})`, lines, { comparison });
      }

      case 'uniform': {
        const min = Number(inputs.min);
        const max = Number(inputs.max);
        const a = Number(inputs.a);
        const b = Number(inputs.b);
        if (![min, max, a, b].every(isFiniteNum)) return bad('All inputs must be valid numbers.');
        if (max <= min) return bad('max must be greater than min.');
        if (a > b) return bad('Lower bound a must be ≤ upper bound b.');
        if (a < min || b > max) return bad(`Interval [a, b] must lie inside [min, max] = [${min}, ${max}].`);
        const val = (b - a) / (max - min);
        return okProb(val, `P(${fmt(a, 2)} ≤ T ≤ ${fmt(b, 2)})`, [
          'P(a ≤ T ≤ b) = (b − a) / (max − min)',
          `P(${fmt(a, 2)} ≤ T ≤ ${fmt(b, 2)}) = (${fmt(b, 2)} − ${fmt(a, 2)}) / (${fmt(max, 2)} − ${fmt(min, 2)})`,
          `= ${fmt(b - a, 4)} / ${fmt(max - min, 4)} = ${fmt(val, 4)} (${pct(val)})`,
        ], { mean: (min + max) / 2, variance: ((max - min) ** 2) / 12 });
      }

      case 'exponential': {
        const useMean = inputs.paramMode === 'mean';
        const raw = Number(useMean ? inputs.mean : inputs.rate);
        const t = Number(inputs.t);
        const mode = inputs.mode || 'gt';
        if (!isFiniteNum(raw) || raw <= 0) return bad(`${useMean ? 'Mean' : 'Rate λ'} must be greater than 0.`);
        if (!isFiniteNum(t) || t < 0) return bad('Time t must be ≥ 0.');
        const rate = useMean ? 1 / raw : raw;
        const mean = 1 / rate;
        const surv = expSurvival(rate, t);
        const val = mode === 'le' ? 1 - surv : surv;
        const op = mode === 'le' ? '≤' : '>';
        const lbl = mode === 'le' ? `P(W ≤ ${fmt(t, 2)})` : `P(W > ${fmt(t, 2)}) (asleep at ${fmt(t, 2)} min)`;
        const lines = mode === 'le'
          ? [
            'P(W ≤ t) = 1 − e^(−rate · t)',
            `rate = ${fmt(rate, 4)}/min (mean = ${fmt(mean, 2)} min)`,
            `P(W ≤ ${fmt(t, 2)}) = 1 − e^(−${fmt(rate, 4)} × ${fmt(t, 2)}) = ${fmt(val, 4)} (${pct(val)})`,
          ]
          : [
            'P(W > t) = e^(−rate · t)',
            `rate = ${fmt(rate, 4)}/min (mean = ${fmt(mean, 2)} min)`,
            `P(W > ${fmt(t, 2)}) = e^(−${fmt(rate, 4)} × ${fmt(t, 2)}) = ${fmt(val, 4)} (${pct(val)})`,
          ];
        return okProb(val, lbl, lines, {
          rate, mean, thresholdLn2: Math.log(2) / rate,
          riskLabel: mode === 'le' ? `P(W > ${fmt(t, 2)})` : `P(W ≤ ${fmt(t, 2)}) (mummy wakes before ${fmt(t, 2)} min)`,
        });
      }

      case 'normal': {
        const mu = Number(inputs.mu);
        const sigma = Number(inputs.sigma);
        const x = Number(inputs.x);
        const mode = inputs.mode || 'le';
        if (![mu, sigma, x].every(isFiniteNum)) return bad('mu, sigma, and x must be valid numbers.');
        if (sigma <= 0) return bad('Standard deviation σ must be greater than 0.');
        const z = (x - mu) / sigma;
        const cdf = normCdf(z);
        const val = mode === 'ge' ? 1 - cdf : cdf;
        const op = mode === 'ge' ? '≥' : '≤';
        return okProb(val, `P(X ${op} ${fmt(x, 2)})`, [
          'z = (x − μ) / σ',
          `z = (${fmt(x, 2)} − ${fmt(mu, 2)}) / ${fmt(sigma, 2)} = ${fmt(z, 4)}`,
          mode === 'ge'
            ? `P(X ≥ ${fmt(x, 2)}) = 1 − Φ(${fmt(z, 4)}) = ${fmt(val, 4)} (${pct(val)})`
            : `P(X ≤ ${fmt(x, 2)}) = Φ(${fmt(z, 4)}) = ${fmt(val, 4)} (${pct(val)})`,
        ], { z });
      }

      case 'expected_value': {
        const rows = Array.isArray(inputs.rows) ? inputs.rows : [];
        if (rows.length < 1) return bad('Add at least one outcome row.');
        let sumP = 0;
        let ex = 0;
        const terms = [];
        for (let i = 0; i < rows.length; i++) {
          const x = Number(rows[i].x);
          const p = Number(rows[i].p);
          if (!isFiniteNum(x) || !isProb(p)) return bad(`Row ${i + 1}: enter a numeric outcome x and probability p in [0, 1].`);
          sumP += p;
          ex += x * p;
          terms.push(`${fmt(x, 2)}(${fmt(p, 4)})`);
        }
        const warning = Math.abs(sumP - 1) > 0.001
          ? `Warning: Probabilities sum to ${fmt(sumP, 4)} (should equal 1.0000).`
          : null;
        return okNumber(ex, 'E[X] (expected value)', [
          'E[X] = Σ x · p(x)',
          `E[X] = ${terms.join(' + ')}`,
          `E[X] = ${fmt(ex, 4)}`,
        ], { decimals: 2, sumP, warning });
      }

      case 'variance': {
        const rows = Array.isArray(inputs.rows) ? inputs.rows : [];
        if (rows.length < 1) return bad('Add at least one outcome row.');
        let sumP = 0;
        let ex = 0;
        let ex2 = 0;
        for (let i = 0; i < rows.length; i++) {
          const x = Number(rows[i].x);
          const p = Number(rows[i].p);
          if (!isFiniteNum(x) || !isProb(p)) return bad(`Row ${i + 1}: enter a numeric outcome x and probability p in [0, 1].`);
          sumP += p;
          ex += x * p;
          ex2 += x * x * p;
        }
        const warning = Math.abs(sumP - 1) > 0.001
          ? `Warning: Probabilities sum to ${fmt(sumP, 4)} (should equal 1.0000).`
          : null;
        const vRaw = ex2 - ex * ex;
        const variance = Math.max(0, vRaw);
        const sd = Math.sqrt(variance);
        return okNumber(variance, 'Var(X)', [
          'Var(X) = E[X²] − (E[X])²',
          `E[X] = ${fmt(ex, 4)},  E[X²] = ${fmt(ex2, 4)}`,
          `Var(X) = ${fmt(ex2, 4)} − (${fmt(ex, 4)})² = ${fmt(variance, 4)}`,
          `SD(X) = √Var(X) = ${fmt(sd, 4)}`,
        ], { decimals: 2, mean: ex, ex2, sd, sumP, warning });
      }

      case 'sum_games': {
        const n = Number(inputs.n);
        const mu = Number(inputs.mu);
        const sigma = Number(inputs.sigma);
        if (!isFiniteNum(n) || !Number.isInteger(n) || n < 1) return bad('n must be a whole number ≥ 1.');
        if (!isFiniteNum(mu)) return bad('μ must be a valid number.');
        if (!isFiniteNum(sigma) || sigma < 0) return bad('σ must be ≥ 0.');
        const eS = n * mu;
        const varS = n * sigma * sigma;
        const sdS = Math.sqrt(varS);
        return okNumber(eS, `E[S] over ${n} independent games`, [
          'E[S] = n · μ,   Var(S) = n · σ²,   SD(S) = √n · σ',
          `E[S] = ${n} × ${fmt(mu, 2)} = ${fmt(eS, 2)}`,
          `Var(S) = ${n} × (${fmt(sigma, 2)})² = ${fmt(varS, 2)}`,
          `SD(S) = √${n} × ${fmt(sigma, 2)} = ${fmt(sdS, 2)}`,
        ], { decimals: 2, eS, varS, sdS });
      }

      case 'covariance': {
        const xVals = Array.isArray(inputs.xVals) ? inputs.xVals.map(Number) : [];
        const yVals = Array.isArray(inputs.yVals) ? inputs.yVals.map(Number) : [];
        const grid = Array.isArray(inputs.grid) ? inputs.grid : [];
        if (xVals.length < 2 || yVals.length < 2 || grid.length !== xVals.length) {
          return bad('Provide a valid 2×2 or 2×3 joint probability table.');
        }
        let sum = 0;
        const gX = Array(xVals.length).fill(0);
        const gY = Array(yVals.length).fill(0);
        for (let i = 0; i < xVals.length; i++) {
          if (!isFiniteNum(xVals[i])) return bad(`X value ${i + 1} must be a number.`);
          if (!Array.isArray(grid[i]) || grid[i].length !== yVals.length) return bad('Joint grid dimensions do not match.');
          for (let j = 0; j < yVals.length; j++) {
            if (!isFiniteNum(yVals[j])) return bad(`Y value ${j + 1} must be a number.`);
            const pij = Number(grid[i][j]);
            if (!isProb(pij)) return bad(`Cell (${i + 1}, ${j + 1}) probability must be between 0 and 1.`);
            gX[i] += pij;
            gY[j] += pij;
            sum += pij;
          }
        }
        const warning = Math.abs(sum - 1) > 0.001
          ? `Warning: Joint probabilities sum to ${fmt(sum, 4)} (should equal 1.0000).`
          : null;
        let eX = 0; let eX2 = 0; let eY = 0; let eY2 = 0; let eXY = 0;
        for (let i = 0; i < xVals.length; i++) {
          eX += xVals[i] * gX[i];
          eX2 += xVals[i] * xVals[i] * gX[i];
        }
        for (let j = 0; j < yVals.length; j++) {
          eY += yVals[j] * gY[j];
          eY2 += yVals[j] * yVals[j] * gY[j];
        }
        let maxIndepDiff = 0;
        for (let i = 0; i < xVals.length; i++) {
          for (let j = 0; j < yVals.length; j++) {
            const pij = Number(grid[i][j]);
            eXY += xVals[i] * yVals[j] * pij;
            maxIndepDiff = Math.max(maxIndepDiff, Math.abs(pij - gX[i] * gY[j]));
          }
        }
        const varX = Math.max(0, eX2 - eX * eX);
        const varY = Math.max(0, eY2 - eY * eY);
        const cov = eXY - eX * eY;
        const denom = Math.sqrt(varX * varY);
        const corr = denom > 0 ? Math.max(-1, Math.min(1, cov / denom)) : 0;
        const independent = maxIndepDiff < 1e-6;
        return okNumber(corr, 'Correlation ρ(X, Y)', [
          'Cov(X, Y) = E[XY] − E[X] · E[Y]',
          `E[X] = ${fmt(eX, 4)},  E[Y] = ${fmt(eY, 4)},  E[XY] = ${fmt(eXY, 4)}`,
          `Cov(X, Y) = ${fmt(eXY, 4)} − (${fmt(eX, 4)})(${fmt(eY, 4)}) = ${fmt(cov, 4)}`,
          denom > 0
            ? `ρ(X, Y) = ${fmt(cov, 4)} / √(${fmt(varX, 4)} × ${fmt(varY, 4)}) = ${fmt(corr, 4)}`
            : 'ρ(X, Y) undefined (zero variance)',
          `Independence check: max |h(x,y) − gX(x)gY(y)| = ${fmt(maxIndepDiff, 4)} → ${independent ? 'Independent' : 'Dependent'}`,
        ], { decimals: 4, gX, gY, eX, eY, varX, varY, eXY, cov, corr, independent, maxIndepDiff, warning });
      }

      default:
        return bad(`Unknown rule: ${ruleId}`);
    }
  }

  return {
    GAME_CONFIG,
    logGamma,
    logFactorial,
    logChoose,
    choose,
    gcd,
    formatFraction,
    erf,
    normPdf,
    normCdf,
    betai,
    tPval2,
    tCrit95,
    hypergeomPmf,
    hypAllGold,
    binomPmf,
    binomMode,
    poisPmf,
    poisMode,
    expSurvival,
    solveGameModel,
    CANON,
    stratExact,
    roundEvAudit,
    stageExactAnswer,
    evaluateRule,
  };
}));
