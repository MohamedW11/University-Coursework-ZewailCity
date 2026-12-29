#!/usr/bin/env python3
"""
The Pharaoh's Gamble — Exact Probability Solver, Monte Carlo Simulator,
Empirical Data Analyzer, and Playable CLI Game.

Zero external dependencies (Python 3 stdlib only).
Aligned with Zewail City Probability & Statistics Lectures (Chapters 2–5):
  - Ch 2: Sample Space, Conditional Probability, Total Probability, Bayes, Independence
  - Ch 3: Discrete/Continuous RVs, PMF/PDF/CDF, Expectation E[X], Variance Var(X)
  - Ch 4: Binomial, Hypergeometric, Poisson, Uniform, Exponential EXP(theta), Normal
  - Ch 5: Joint PMF/PDF, Marginals, Independence, Covariance, Correlation, Sums of RVs

Usage:
  python3 pharaohs_gamble.py                    # Run exact proofs + 200,000-game simulation
  python3 pharaohs_gamble.py --n 2000000        # Run exact proofs + 2,000,000-game simulation
  python3 pharaohs_gamble.py --summary-json out.json
  python3 pharaohs_gamble.py --analyze data.csv # Statistical analysis of player CSV data
  python3 pharaohs_gamble.py --play             # Play interactively in the terminal
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import statistics
import sys
import time
from collections import Counter
from fractions import Fraction
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Game Parameters (Canonical)
# ---------------------------------------------------------------------------
P_ROYAL = Fraction(3, 10)
P_DECOY = Fraction(7, 10)
P_FLICKER_GIVEN_ROYAL = Fraction(4, 5)
P_FLICKER_GIVEN_DECOY = Fraction(1, 5)

TOTAL_JARS = 12
GOLD_ROYAL = 9
GOLD_DECOY = 4
COINS_PER_JAR = 100
MAX_JARS = 4

ESCAPE_MAX_MIN = 12.0  # T ~ U(0, 12)
MUMMY_MEAN_MIN = 10.0  # W ~ EXP(theta=10) in Zewail City parameterization (lambda = 1/theta = 0.1)


# ---------------------------------------------------------------------------
# Exact Analytical Model (Chapters 2–5)
# ---------------------------------------------------------------------------
def hypergeom_pmf(x: int, n: int, N: int, M: int) -> Fraction:
    """Exact Hypergeometric PMF h(x; n, N, M) = C(M,x)*C(N-M, n-x) / C(N, n)."""
    if x < 0 or x > n or x > M or (n - x) > (N - M):
        return Fraction(0)
    return Fraction(math.comb(M, x) * math.comb(N - M, n - x), math.comb(N, n))


def compute_exact_model() -> Dict:
    p_steady_given_royal = 1 - P_FLICKER_GIVEN_ROYAL
    p_steady_given_decoy = 1 - P_FLICKER_GIVEN_DECOY

    # Ch 2: Total Probability
    p_flicker = P_FLICKER_GIVEN_ROYAL * P_ROYAL + P_FLICKER_GIVEN_DECOY * P_DECOY
    p_steady = p_steady_given_royal * P_ROYAL + p_steady_given_decoy * P_DECOY

    # Ch 2: Bayes' Theorem
    p_royal_given_flicker = (P_FLICKER_GIVEN_ROYAL * P_ROYAL) / p_flicker
    p_decoy_given_flicker = 1 - p_royal_given_flicker
    p_royal_given_steady = (p_steady_given_royal * P_ROYAL) / p_steady
    p_decoy_given_steady = 1 - p_royal_given_steady

    # Ch 3–4: Stage 3 Hypergeometric & Expected Base Winnings
    jar_rows = []
    for k in range(1, MAX_JARS + 1):
        p_win_r = hypergeom_pmf(k, k, TOTAL_JARS, GOLD_ROYAL)
        p_win_d = hypergeom_pmf(k, k, TOTAL_JARS, GOLD_DECOY)
        p_win_f = p_royal_given_flicker * p_win_r + p_decoy_given_flicker * p_win_d
        p_win_s = p_royal_given_steady * p_win_r + p_decoy_given_steady * p_win_d
        eb_f = COINS_PER_JAR * k * p_win_f
        eb_s = COINS_PER_JAR * k * p_win_s
        var_f = (COINS_PER_JAR * k) ** 2 * p_win_f * (1 - p_win_f)
        var_s = (COINS_PER_JAR * k) ** 2 * p_win_s * (1 - p_win_s)
        jar_rows.append({
            "k": k,
            "p_win_royal": float(p_win_r),
            "p_win_royal_frac": str(p_win_r),
            "p_win_decoy": float(p_win_d),
            "p_win_decoy_frac": str(p_win_d),
            "p_win_flicker": float(p_win_f),
            "p_win_flicker_frac": str(p_win_f),
            "p_win_steady": float(p_win_s),
            "p_win_steady_frac": str(p_win_s),
            "eb_flicker": float(eb_f),
            "sd_flicker": math.sqrt(float(var_f)),
            "eb_steady": float(eb_s),
            "sd_steady": math.sqrt(float(var_s)),
        })

    # Ch 4–5: Stage 4 Escape Multiplier (T ~ U(0, 12), W ~ EXP(theta=10))
    t_star = MUMMY_MEAN_MIN * math.log(2.0)  # 10 ln 2
    p_double_region = t_star / ESCAPE_MAX_MIN
    p_keep_region = 1.0 - p_double_region
    p_surv_given_double_always = (MUMMY_MEAN_MIN / ESCAPE_MAX_MIN) * (1.0 - math.exp(-ESCAPE_MAX_MIN / MUMMY_MEAN_MIN))
    p_double_win_opt = (MUMMY_MEAN_MIN / ESCAPE_MAX_MIN) * (1.0 - math.exp(-t_star / MUMMY_MEAN_MIN))  # 5/12
    p_curse_opt = p_double_region - p_double_win_opt
    e_mult_opt = 2.0 * p_double_win_opt + p_keep_region  # (22 - 10 ln 2) / 12
    e_mult2_opt = 4.0 * p_double_win_opt + p_keep_region
    var_mult_opt = e_mult2_opt - e_mult_opt ** 2

    # Optimal base & total winnings (F:2, S:1, t<t*)
    pw_f2 = (
        p_royal_given_flicker * hypergeom_pmf(2, 2, TOTAL_JARS, GOLD_ROYAL)
        + p_decoy_given_flicker * hypergeom_pmf(2, 2, TOTAL_JARS, GOLD_DECOY)
    )
    pw_s1 = (
        p_royal_given_steady * hypergeom_pmf(1, 1, TOTAL_JARS, GOLD_ROYAL)
        + p_decoy_given_steady * hypergeom_pmf(1, 1, TOTAL_JARS, GOLD_DECOY)
    )
    e_b_opt_frac = p_flicker * 200 * pw_f2 + p_steady * 100 * pw_s1
    e_b2_opt_frac = p_flicker * (200 ** 2) * pw_f2 + p_steady * (100 ** 2) * pw_s1
    e_b_opt = float(e_b_opt_frac)
    e_b2_opt = float(e_b2_opt_frac)
    var_b_opt = e_b2_opt - e_b_opt ** 2

    e_x_opt = e_b_opt * e_mult_opt
    e_x2_opt = e_b2_opt * e_mult2_opt
    var_x_opt = e_x2_opt - e_x_opt ** 2
    sd_x_opt = math.sqrt(var_x_opt)

    # Value of Information (VOI)
    # No-torch optimal fixed k
    best_no_torch_k = 1
    best_no_torch_eb = -1.0
    for k in range(1, MAX_JARS + 1):
        p_win_uncond = float(
            P_ROYAL * hypergeom_pmf(k, k, TOTAL_JARS, GOLD_ROYAL)
            + P_DECOY * hypergeom_pmf(k, k, TOTAL_JARS, GOLD_DECOY)
        )
        eb = 100 * k * p_win_uncond
        if eb > best_no_torch_eb:
            best_no_torch_eb = eb
            best_no_torch_k = k
    # Perfect oracle optimal k: Royal->3 (300*84/220 = 114.55), Decoy->1 (100*1/3 = 33.33)
    best_oracle_eb = float(
        P_ROYAL * max(100 * k * hypergeom_pmf(k, k, TOTAL_JARS, GOLD_ROYAL) for k in range(1, 5))
        + P_DECOY * max(100 * k * hypergeom_pmf(k, k, TOTAL_JARS, GOLD_DECOY) for k in range(1, 5))
    )
    voi_torch = (e_b_opt - best_no_torch_eb) * e_mult_opt
    voi_perfect = (best_oracle_eb - best_no_torch_eb) * e_mult_opt

    # Ch 5: Joint PMF of (C, X) under Optimal Strategy; C=1 Flicker, C=0 Steady
    pf = float(p_flicker)
    ps = float(p_steady)
    pw_f2_f = float(pw_f2)
    pw_s1_f = float(pw_s1)
    joint_cx = {
        "1": {
            "0": pf * ((1 - pw_f2_f) + pw_f2_f * p_curse_opt),
            "100": 0.0,
            "200": pf * pw_f2_f * p_keep_region,
            "400": pf * pw_f2_f * p_double_win_opt,
        },
        "0": {
            "0": ps * ((1 - pw_s1_f) + pw_s1_f * p_curse_opt),
            "100": ps * pw_s1_f * p_keep_region,
            "200": ps * pw_s1_f * p_double_win_opt,
            "400": 0.0,
        },
    }
    marginal_x = {
        v: joint_cx["1"][v] + joint_cx["0"][v] for v in ["0", "100", "200", "400"]
    }
    e_c = pf
    var_c = pf * ps
    e_cx = sum(int(x) * joint_cx["1"][x] for x in ["0", "100", "200", "400"])
    cov_cx = e_cx - e_c * e_x_opt
    corr_cx = cov_cx / math.sqrt(var_c * var_x_opt)

    # Ch 4: Binomial vs Poisson for Jackpots (X=400) in n=100 games
    p_jackpot_frac = p_flicker * pw_f2 * Fraction(5, 12)  # 79 / 1320
    p_jackpot = float(p_jackpot_frac)
    lam_jackpot = 100 * p_jackpot
    jackpot_table = []
    for m in range(16):
        pb = math.comb(100, m) * (p_jackpot ** m) * ((1 - p_jackpot) ** (100 - m))
        pp = math.exp(-lam_jackpot) * (lam_jackpot ** m) / math.factorial(m)
        jackpot_table.append({"m": m, "binom": pb, "poisson": pp, "abs_diff": abs(pb - pp)})

    # Strategy table (exact)
    strategy_defs = [
        ("Optimal (F:2, S:1, t < 6.93)", 2, 1, t_star),
        ("Trust Torch (F:4, S:1, t < 6.93)", 4, 1, t_star),
        ("Naive (F:3, S:1, t < 6.00)", 3, 1, 6.0),
        ("Optimal Jars + Always Double", 2, 1, 12.0),
        ("Always 1 Jar + Opt Escape", 1, 1, t_star),
        ("Always 2 Jars + Opt Escape", 2, 2, t_star),
        ("Optimal Jars + Always Keep", 2, 1, 0.0),
        ("Ultra Safe (Always 1 + Keep)", 1, 1, 0.0),
        ("Ignore Torch (Always 2 + Keep)", 2, 2, 0.0),
        ("Max Greedy (Always 4 + Double)", 4, 4, 12.0),
    ]
    strategy_rows = []
    for name, kf, ks, tc in strategy_defs:
        pwf = float(
            p_royal_given_flicker * hypergeom_pmf(kf, kf, TOTAL_JARS, GOLD_ROYAL)
            + p_decoy_given_flicker * hypergeom_pmf(kf, kf, TOTAL_JARS, GOLD_DECOY)
        )
        pws = float(
            p_royal_given_steady * hypergeom_pmf(ks, ks, TOTAL_JARS, GOLD_ROYAL)
            + p_decoy_given_steady * hypergeom_pmf(ks, ks, TOTAL_JARS, GOLD_DECOY)
        )
        eb = pf * (100 * kf) * pwf + ps * (100 * ks) * pws
        eb2 = pf * ((100 * kf) ** 2) * pwf + ps * ((100 * ks) ** 2) * pws
        em = (2 * MUMMY_MEAN_MIN / ESCAPE_MAX_MIN) * (1 - math.exp(-tc / MUMMY_MEAN_MIN)) + (ESCAPE_MAX_MIN - tc) / ESCAPE_MAX_MIN
        em2 = (4 * MUMMY_MEAN_MIN / ESCAPE_MAX_MIN) * (1 - math.exp(-tc / MUMMY_MEAN_MIN)) + (ESCAPE_MAX_MIN - tc) / ESCAPE_MAX_MIN
        ex = eb * em
        ex2 = eb2 * em2
        sd = math.sqrt(ex2 - ex ** 2)
        strategy_rows.append({
            "name": name,
            "k_flicker": kf,
            "k_steady": ks,
            "t_cutoff": tc,
            "e_base": eb,
            "e_mult": em,
            "e_total": ex,
            "sd_total": sd,
            "house_profit_65": 65.0 - ex,
            "house_profit_70": 70.0 - ex,
            "ev_loss_vs_opt": e_x_opt - ex,
        })

    # Ch 4–5: Casino Profit Normal Approximation
    casino_rows = []
    for fee in [65, 70, 75]:
        for n_games in [100, 500, 1000]:
            mu_p = n_games * (fee - e_x_opt)
            sd_p = math.sqrt(n_games * var_x_opt)
            z0 = (0.0 - mu_p) / sd_p
            p_profit_pos = 0.5 * math.erfc(z0 / math.sqrt(2.0))
            casino_rows.append({
                "fee": fee,
                "n": n_games,
                "mean_profit": mu_p,
                "sd_profit": sd_p,
                "z_breakeven": z0,
                "p_profit_gt_0": p_profit_pos,
            })

    return {
        "priors": {"P_R": float(P_ROYAL), "P_D": float(P_DECOY)},
        "likelihoods": {
            "P_F_given_R": float(P_FLICKER_GIVEN_ROYAL),
            "P_F_given_D": float(P_FLICKER_GIVEN_DECOY),
            "P_S_given_R": float(p_steady_given_royal),
            "P_S_given_D": float(p_steady_given_decoy),
        },
        "total_probability": {
            "P_F": pf, "P_F_frac": str(p_flicker),
            "P_S": ps, "P_S_frac": str(p_steady),
        },
        "bayes": {
            "P_R_given_F": float(p_royal_given_flicker), "P_R_given_F_frac": str(p_royal_given_flicker),
            "P_D_given_F": float(p_decoy_given_flicker), "P_D_given_F_frac": str(p_decoy_given_flicker),
            "P_R_given_S": float(p_royal_given_steady), "P_R_given_S_frac": str(p_royal_given_steady),
            "P_D_given_S": float(p_decoy_given_steady), "P_D_given_S_frac": str(p_decoy_given_steady),
        },
        "jars": jar_rows,
        "escape": {
            "t_star": t_star,
            "p_double_region": p_double_region,
            "p_keep_region": p_keep_region,
            "p_surv_always_double": p_surv_given_double_always,
            "p_double_win_opt": p_double_win_opt,
            "p_curse_opt": p_curse_opt,
            "e_mult_opt": e_mult_opt,
            "e_mult2_opt": e_mult2_opt,
            "var_mult_opt": var_mult_opt,
        },
        "optimal_summary": {
            "e_base_exact_frac": str(e_b_opt_frac),
            "e_base": e_b_opt,
            "var_base": var_b_opt,
            "sd_base": math.sqrt(var_b_opt),
            "e_total": e_x_opt,
            "e_total2": e_x2_opt,
            "var_total": var_x_opt,
            "sd_total": sd_x_opt,
            "best_no_torch_k": best_no_torch_k,
            "voi_torch": voi_torch,
            "voi_perfect": voi_perfect,
            "voi_capture_pct": 100.0 * voi_torch / voi_perfect,
        },
        "joint_cx": {
            "table": joint_cx,
            "marginal_c": {"1": pf, "0": ps},
            "marginal_x": marginal_x,
            "e_c": e_c,
            "var_c": var_c,
            "e_x": e_x_opt,
            "var_x": var_x_opt,
            "e_cx": e_cx,
            "cov_cx": cov_cx,
            "corr_cx": corr_cx,
        },
        "jackpots_100": {
            "p_jackpot_frac": str(p_jackpot_frac),
            "p_jackpot": p_jackpot,
            "lambda_100": lam_jackpot,
            "max_abs_diff": max(r["abs_diff"] for r in jackpot_table),
            "rows": jackpot_table,
        },
        "strategies": strategy_rows,
        "casino_normal": casino_rows,
    }


# ---------------------------------------------------------------------------
# Fast Monte Carlo Simulator
# ---------------------------------------------------------------------------
def simulate_strategies(n_games: int = 200_000, seed: int = 42) -> Dict:
    """
    Simulate n_games identical random tomb/torch/jar-order/escape/mummy draws
    (Common Random Numbers for variance-reduced strategy comparison!).
    """
    rng = random.Random(seed)
    t_star = MUMMY_MEAN_MIN * math.log(2.0)

    # Same strategies as analytical model
    specs = [
        ("Optimal (F:2, S:1, t < 6.93)", 2, 1, t_star),
        ("Trust Torch (F:4, S:1, t < 6.93)", 4, 1, t_star),
        ("Naive (F:3, S:1, t < 6.00)", 3, 1, 6.0),
        ("Optimal Jars + Always Double", 2, 1, 12.0),
        ("Always 1 Jar + Opt Escape", 1, 1, t_star),
        ("Always 2 Jars + Opt Escape", 2, 2, t_star),
        ("Optimal Jars + Always Keep", 2, 1, 0.0),
        ("Ultra Safe (Always 1 + Keep)", 1, 1, 0.0),
        ("Ignore Torch (Always 2 + Keep)", 2, 2, 0.0),
        ("Max Greedy (Always 4 + Double)", 4, 4, 12.0),
    ]
    m_strats = len(specs)
    sums = [0.0] * m_strats
    sum_sq = [0.0] * m_strats
    jackpots_opt = 0
    opt_payout_counts = Counter()
    opt_flicker_payout_sum = 0.0
    opt_flicker_count = 0
    opt_steady_count = 0
    convergence_checkpoints = []

    # Precompute cumulative hypergeometric thresholds for k=1..4 in Royal (9/12) & Decoy (4/12)
    # Using prefix-gold check equivalent to sampling without replacement:
    # Draw U in [0,1) once per game as the "deepest gold prefix probability"? Better:
    # For Common Random Numbers, draw a single uniform u_jar in [0,1) and compare to P(win|k, tomb)
    # because all-gold for k is a nested event {first k jars are all gold}!
    # Checking exact equivalence: P(first k jars gold) = C(M,k)/C(N,k), strictly decreasing in k!
    win_thresh_r = [float(hypergeom_pmf(k, k, 12, 9)) for k in range(1, 5)]
    win_thresh_d = [float(hypergeom_pmf(k, k, 12, 4)) for k in range(1, 5)]

    t0 = time.perf_counter()
    rand = rng.random
    log = math.log
    check_interval = max(1, n_games // 25)

    for i in range(1, n_games + 1):
        royal = rand() < 0.3
        flicker = rand() < (0.8 if royal else 0.2)
        u_jar = rand()
        thresh = win_thresh_r if royal else win_thresh_d
        t_esc = rand() * 12.0
        u_mummy = rand()
        w_mummy = -10.0 * log(1.0 - u_mummy if u_mummy < 1.0 else 1e-16)
        survives = w_mummy > t_esc

        for s_idx, (_, kf, ks, tc) in enumerate(specs):
            k = kf if flicker else ks
            if u_jar < thresh[k - 1]:
                base = 100.0 * k
                if t_esc < tc:
                    pay = base * 2.0 if survives else 0.0
                else:
                    pay = base
            else:
                pay = 0.0
            sums[s_idx] += pay
            sum_sq[s_idx] += pay * pay

            if s_idx == 0:
                if pay == 400.0:
                    jackpots_opt += 1
                opt_payout_counts[int(pay)] += 1
                if flicker:
                    opt_flicker_payout_sum += pay
                    opt_flicker_count += 1
                else:
                    opt_steady_count += 1

        if i % check_interval == 0 or i == n_games:
            convergence_checkpoints.append({"games": i, "mean_opt": sums[0] / i})

    elapsed = time.perf_counter() - t0
    results = []
    for s_idx, (name, kf, ks, tc) in enumerate(specs):
        mean = sums[s_idx] / n_games
        var = max(0.0, (sum_sq[s_idx] / n_games) - mean * mean)
        sd = math.sqrt(var)
        se = sd / math.sqrt(n_games)
        results.append({
            "name": name,
            "sim_mean": mean,
            "sim_sd": sd,
            "sim_se": se,
            "ci95_low": mean - 1.96 * se,
            "ci95_high": mean + 1.96 * se,
        })

    return {
        "n_games": n_games,
        "seed": seed,
        "elapsed_sec": elapsed,
        "strategies": results,
        "opt_jackpot_rate": jackpots_opt / n_games,
        "opt_payout_dist": {str(k): v / n_games for k, v in sorted(opt_payout_counts.items())},
        "opt_flicker_rate": opt_flicker_count / n_games,
        "opt_mean_given_flicker": opt_flicker_payout_sum / max(1, opt_flicker_count),
        "convergence": convergence_checkpoints,
    }


# ---------------------------------------------------------------------------
# Student's t Critical Value & Two-Sided p-value (Pure Stdlib, Exact!)
# ---------------------------------------------------------------------------
def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for regularized incomplete beta function I_x(a, b)."""
    fpmin = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, 200):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-12:
            break
    return h


def betai(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def t_pvalue_two_sided(t_stat: float, df: float) -> float:
    if df <= 0:
        return 1.0
    x = df / (df + t_stat * t_stat)
    return betai(0.5 * df, 0.5, x)


def t_crit_95(df: float) -> float:
    """Two-sided 95% CI critical value t_{0.975, df} via bisection."""
    lo, hi = 1.95, 13.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if t_pvalue_two_sided(mid, df) > 0.05:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# ---------------------------------------------------------------------------
# Empirical Player CSV Analyzer
# ---------------------------------------------------------------------------
def analyze_csv(csv_path: Path) -> None:
    model = compute_exact_model()
    mu0 = model["optimal_summary"]["e_total"]
    t_star = model["escape"]["t_star"]
    e_mult_opt = model["escape"]["e_mult_opt"]

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        print(f"No data rows found in {csv_path}")
        return

    payouts: List[float] = []
    ev_losses: List[float] = []
    ev_chosen_list: List[float] = []
    clues_c: List[float] = []

    jar_opt_flicker = [0, 0]  # [optimal, total]
    jar_opt_steady = [0, 0]
    esc_opt = [0, 0]
    esc_double_when_should = [0, 0]
    esc_double_when_should_not = [0, 0]
    guess_royal_on_flicker = [0, 0]
    guess_royal_on_steady = [0, 0]
    jar_counts_flicker = Counter()
    jar_counts_steady = Counter()
    players = set()

    for r in rows:
        pid = r.get("player_id") or r.get("participant_id") or "anonymous"
        players.add(pid)
        torch = (r.get("torch") or "").strip()
        is_flicker = torch.lower().startswith("f")
        clues_c.append(1.0 if is_flicker else 0.0)
        guess = (r.get("guess") or "").strip()
        k = int(float(r.get("jar_count") or 0))
        payout = float(r.get("payout") or 0)
        payouts.append(payout)

        if is_flicker:
            jar_counts_flicker[k] += 1
            jar_opt_flicker[1] += 1
            if k == 2:
                jar_opt_flicker[0] += 1
            if guess:
                guess_royal_on_flicker[1] += 1
                if guess.lower().startswith("r"):
                    guess_royal_on_flicker[0] += 1
        else:
            jar_counts_steady[k] += 1
            jar_opt_steady[1] += 1
            if k == 1:
                jar_opt_steady[0] += 1
            if guess:
                guess_royal_on_steady[1] += 1
                if guess.lower().startswith("r"):
                    guess_royal_on_steady[0] += 1

        # Noise-free Rao-Blackwellized EV calculation for this round
        eb_opt = model["jars"][1 if is_flicker else 0]["eb_flicker" if is_flicker else "eb_steady"]
        eb_chosen = model["jars"][k - 1]["eb_flicker" if is_flicker else "eb_steady"] if 1 <= k <= 4 else 0.0

        decision = (r.get("decision") or "").strip()
        esc_str = str(r.get("escape_minutes") or "").strip()
        if decision in ("Keep", "Double") and esc_str != "":
            t_val = float(esc_str)
            should_double = t_val < t_star
            chose_double = decision == "Double"
            esc_opt[1] += 1
            if chose_double == should_double:
                esc_opt[0] += 1
            if should_double:
                esc_double_when_should[1] += 1
                if chose_double:
                    esc_double_when_should[0] += 1
            else:
                esc_double_when_should_not[1] += 1
                if chose_double:
                    esc_double_when_should_not[0] += 1

            base_coins = float(r.get("base_coins") or (100 * k))
            em_opt = max(1.0, 2.0 * math.exp(-t_val / 10.0))
            em_chosen = 2.0 * math.exp(-t_val / 10.0) if chose_double else 1.0
            ev_loss_jar = (eb_opt - eb_chosen) * e_mult_opt
            ev_loss_esc = base_coins * (em_opt - em_chosen)
            ev_losses.append(ev_loss_jar + ev_loss_esc)
            ev_chosen_list.append(eb_chosen * em_chosen)
        else:
            ev_loss_jar = (eb_opt - eb_chosen) * e_mult_opt
            ev_losses.append(ev_loss_jar)
            ev_chosen_list.append(eb_chosen * e_mult_opt)

    n = len(payouts)
    mean_p = statistics.fmean(payouts)
    sd_p = statistics.stdev(payouts) if n > 1 else 0.0
    se_p = sd_p / math.sqrt(n) if n > 1 else 0.0
    df = n - 1
    tc = t_crit_95(df) if n > 1 else 0.0
    t_stat = (mean_p - mu0) / se_p if se_p > 0 else 0.0
    p_val = t_pvalue_two_sided(t_stat, df) if n > 1 else 1.0

    # Low-variance EV loss t-test vs 0
    mean_loss = statistics.fmean(ev_losses)
    sd_loss = statistics.stdev(ev_losses) if n > 1 else 0.0
    se_loss = sd_loss / math.sqrt(n) if n > 1 else 0.0
    t_loss = mean_loss / se_loss if se_loss > 0 else 0.0
    p_loss = t_pvalue_two_sided(t_loss, df) if n > 1 else 1.0

    # Empirical Covariance & Correlation between Torch (C) and Payout (X)
    mc = statistics.fmean(clues_c)
    if n > 1 and sd_p > 0:
        vc = statistics.variance(clues_c)
        cov_emp = sum((c - mc) * (x - mean_p) for c, x in zip(clues_c, payouts)) / (n - 1)
        corr_emp = cov_emp / (math.sqrt(vc) * sd_p) if vc > 0 else 0.0
    else:
        cov_emp = corr_emp = 0.0

    print("=" * 72)
    print(f"EMPIRICAL ANALYSIS: {csv_path.name}")
    print(f"Total rounds: n = {n}  |  Unique participants: {len(players)}")
    print("=" * 72)
    print(f"Realized payout mean (x̄) : {mean_p:8.2f} coins  (SD = {sd_p:.2f}, SE = {se_p:.2f})")
    print(f"95% CI for μ             : [{mean_p - tc*se_p:.2f}, {mean_p + tc*se_p:.2f}] coins  (t_crit = {tc:.3f})")
    print(f"One-sample t-test vs μ₀={mu0:.2f}: t = {t_stat:+.3f}, df = {df}, p = {p_val:.4f}")
    print()
    print(f"Noise-free EV Loss mean  : {mean_loss:8.2f} coins/round (SD = {sd_loss:.2f}, SE = {se_loss:.2f})")
    print(f"95% CI for EV Loss       : [{mean_loss - tc*se_loss:.2f}, {mean_loss + tc*se_loss:.2f}] coins/round")
    print(f"t-test EV Loss vs 0      : t = {t_loss:+.3f}, df = {df}, p = {p_loss:.4g}")
    print()
    print("Decision Optimality Rates:")
    if jar_opt_flicker[1]:
        print(f"  • Flicker — chose optimal k=2  : {jar_opt_flicker[0]}/{jar_opt_flicker[1]} ({100*jar_opt_flicker[0]/jar_opt_flicker[1]:.1f}%) | dist: {dict(sorted(jar_counts_flicker.items()))}")
    if jar_opt_steady[1]:
        print(f"  • Steady  — chose optimal k=1  : {jar_opt_steady[0]}/{jar_opt_steady[1]} ({100*jar_opt_steady[0]/jar_opt_steady[1]:.1f}%) | dist: {dict(sorted(jar_counts_steady.items()))}")
    if esc_opt[1]:
        print(f"  • Escape  — optimal choice     : {esc_opt[0]}/{esc_opt[1]} ({100*esc_opt[0]/esc_opt[1]:.1f}%)")
    if esc_double_when_should[1]:
        print(f"    - Doubled when t < 6.93 min  : {esc_double_when_should[0]}/{esc_double_when_should[1]} ({100*esc_double_when_should[0]/esc_double_when_should[1]:.1f}%)")
    if esc_double_when_should_not[1]:
        print(f"    - Doubled when t ≥ 6.93 min  : {esc_double_when_should_not[0]}/{esc_double_when_should_not[1]} ({100*esc_double_when_should_not[0]/esc_double_when_should_not[1]:.1f}%)")
    print("Bayesian Belief Calibration (Stage 2 Guesses):")
    if guess_royal_on_flicker[1]:
        print(f"  • Guessed Royal on Flicker     : {100*guess_royal_on_flicker[0]/guess_royal_on_flicker[1]:.1f}%  (True P(R|F) = 63.2%)")
    if guess_royal_on_steady[1]:
        print(f"  • Guessed Royal on Steady      : {100*guess_royal_on_steady[0]/guess_royal_on_steady[1]:.1f}%  (True P(R|S) =  9.7%)")
    print(f"\nEmpirical Torch–Payout Relationship:")
    print(f"  • Sample Cov(C, X) = {cov_emp:+.2f}  (Theoretical = +{model['joint_cx']['cov_cx']:.2f})")
    print(f"  • Sample r(C, X)   = {corr_emp:+.4f} (Theoretical = +{model['joint_cx']['corr_cx']:.4f})")


# ---------------------------------------------------------------------------
# Playable CLI Version
# ---------------------------------------------------------------------------
def play_cli() -> None:
    print("=" * 60)
    print("  THE PHARAOH'S GAMBLE — Interactive CLI Edition")
    print("=" * 60)
    pid = input("Participant ID (blank for 'CLI-1'): ").strip() or "CLI-1"
    log_path = Path("pharaoh-cli-data.csv")
    rounds = 0
    total_coins = 0

    while True:
        rounds += 1
        print(f"\n--- Round {rounds} ---")
        input("Press Enter to choose a tomb door (West / Central / East)...")
        royal = random.random() < 0.3
        flicker = random.random() < (0.8 if royal else 0.2)
        jars = ["gold"] * (9 if royal else 4) + ["snake"] * (3 if royal else 8)
        random.shuffle(jars)

        print(f"TORCH CLUE: The torch is {'FLICKERING' if flicker else 'STEADY'}.")
        guess = input("Guess tomb type [R]oyal / [D]ecoy: ").strip().lower()
        guess_str = "Royal" if guess.startswith("r") else "Decoy"

        while True:
            try:
                k = int(input("How many jars to open (1–4)? ").strip())
                if 1 <= k <= 4:
                    break
            except ValueError:
                pass
            print("Enter an integer from 1 to 4.")

        chosen = random.sample(range(12), k)
        win_jars = all(jars[i] == "gold" for i in chosen)
        base = 100 * k if win_jars else 0
        decision = "Not reached"
        t_esc = ""
        w_wake = ""
        payout = 0
        outcome = "loss"

        if not win_jars:
            print(f"SNAKE! A serpent struck among jars {[c+1 for c in chosen]}. Payout: 0 coins.")
        else:
            print(f"ALL GOLD! You secured {base} coins.")
            t_esc = random.random() * 12.0
            print(f"ESCAPE SPINNER: {t_esc:.2f} minutes (uniform 0–12 min).")
            ans = input("Leave safely [K]eep or return to [D]ouble (mummy mean = 10 min)? ").strip().lower()
            decision = "Double" if ans.startswith("d") else "Keep"
            if decision == "Keep":
                payout = base
                outcome = "kept"
                print(f"You escaped safely with {payout} coins!")
            else:
                w_wake = -10.0 * math.log(max(1e-16, 1.0 - random.random()))
                if w_wake > t_esc:
                    payout = 2 * base
                    outcome = "jackpot" if payout == 400 else "doubled"
                    print(f"ESCAPED! Mummy woke at {w_wake:.2f} min (> {t_esc:.2f}). You won {payout} coins!")
                else:
                    payout = 0
                    outcome = "curse"
                    print(f"CURSED! Mummy woke at {w_wake:.2f} min (≤ {t_esc:.2f}). Payout: 0 coins.")

        total_coins += payout
        print(f"Revealed: Tomb was {'ROYAL' if royal else 'DECOY'} | Cumulative: {total_coins} coins (avg {total_coins/rounds:.1f}/round)")

        write_header = not log_path.exists()
        with log_path.open("a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if write_header:
                w.writerow(["player_id", "round", "type", "torch", "guess", "jar_count", "base_coins", "escape_minutes", "decision", "mummy_wake_minutes", "outcome", "payout"])
            w.writerow([pid, rounds, "Royal" if royal else "Decoy", "Flicker" if flicker else "Steady", guess_str, k, base, t_esc, decision, w_wake, outcome, payout])

        again = input("\nPlay another round? [Y/n]: ").strip().lower()
        if again == "n":
            print(f"Saved {rounds} round(s) to {log_path}. Run: python3 pharaohs_gamble.py --analyze {log_path}")
            break


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------
def print_report(exact: Dict, sim: Dict) -> None:
    print("=" * 78)
    print("THE PHARAOH'S GAMBLE — EXACT PROBABILITY MODEL & MONTE CARLO VERIFICATION")
    print("=" * 78)
    tp = exact["total_probability"]
    by = exact["bayes"]
    print("\n[Ch 2] Total Probability & Bayes' Theorem:")
    print(f"  P(Flicker) = {tp['P_F_frac']} = {tp['P_F']:.4f}   |   P(Steady) = {tp['P_S_frac']} = {tp['P_S']:.4f}")
    print(f"  P(Royal | Flicker) = {by['P_R_given_F_frac']} = {by['P_R_given_F']:.4%}  (up from 30.0%)")
    print(f"  P(Royal | Steady)  = {by['P_R_given_S_frac']} = {by['P_R_given_S']:.4%}  (down from 30.0%)")

    print("\n[Ch 3–4] Stage 3 Hypergeometric — Expected Base Winnings E[B | clue, k]:")
    print(f"  {'k':>2} | {'P(win|F)':>9} | {'E[B|F]':>8} | {'SD[B|F]':>8} | {'P(win|S)':>9} | {'E[B|S]':>8} | {'SD[B|S]':>8}")
    for r in exact["jars"]:
        mark_f = "*" if r["k"] == 2 else " "
        mark_s = "*" if r["k"] == 1 else " "
        print(f"  {r['k']:>2} | {r['p_win_flicker']:>9.4f} | {r['eb_flicker']:>7.2f}{mark_f}| {r['sd_flicker']:>8.2f} | {r['p_win_steady']:>9.4f} | {r['eb_steady']:>7.2f}{mark_s}| {r['sd_steady']:>8.2f}")

    esc = exact["escape"]
    print("\n[Ch 4–5] Stage 4 Escape — U(0,12) & EXP(θ=10):")
    print(f"  Optimal threshold t* = 10 ln 2 = {esc['t_star']:.4f} min  (double if T < t*)")
    print(f"  P(Double region) = {esc['p_double_region']:.4%} | P(Double win) = 5/12 = {esc['p_double_win_opt']:.4%} | P(Curse) = {esc['p_curse_opt']:.4%}")
    print(f"  E[M*] = (22 - 10 ln 2)/12 = {esc['e_mult_opt']:.6f}  |  E[M | always double] = {2*esc['p_surv_always_double']:.6f}")

    opt = exact["optimal_summary"]
    print("\n[Combined Optimal Strategy (Before Entry Fee)]:")
    print(f"  E[B*] = {opt['e_base_exact_frac']} = {opt['e_base']:.4f} coins  (SD = {opt['sd_base']:.2f})")
    print(f"  E[X*] = {opt['e_total']:.4f} coins  (Var = {opt['var_total']:.2f}, SD = {opt['sd_total']:.2f})")
    print(f"  Value of Torch Clue = +{opt['voi_torch']:.2f} coins/game ({opt['voi_capture_pct']:.1f}% of perfect oracle VOI +{opt['voi_perfect']:.2f})")

    jc = exact["joint_cx"]
    print("\n[Ch 5] Joint PMF h(C, X), Covariance & Correlation (Optimal Play):")
    print(f"  Cov(C, X) = +{jc['cov_cx']:.4f}   |   Corr ρ(C, X) = +{jc['corr_cx']:.4f}")

    jk = exact["jackpots_100"]
    print("\n[Ch 4] Jackpots (X=400) in n=100 Games — Binomial vs Poisson:")
    print(f"  p = {jk['p_jackpot_frac']} = {jk['p_jackpot']:.6f} | λ = np = {jk['lambda_100']:.4f} < 10 | Max |diff| = {jk['max_abs_diff']:.5f}")

    print(f"\n[Monte Carlo Verification] n = {sim['n_games']:,} games (seed={sim['seed']}, {sim['elapsed_sec']:.2f}s):")
    print(f"  {'Strategy':34s} | {'Exact E[X]':>10} | {'Sim Mean':>10} | {'Sim SD':>8} | {'Loss/Game':>9}")
    for ex_r, si_r in zip(exact["strategies"], sim["strategies"]):
        print(f"  {ex_r['name']:34s} | {ex_r['e_total']:10.3f} | {si_r['sim_mean']:10.3f} | {si_r['sim_sd']:8.2f} | {ex_r['ev_loss_vs_opt']:9.2f}")


def main() -> None:
    parser = argparse.ArgumentParser(description="The Pharaoh's Gamble probability toolkit")
    parser.add_argument("--n", type=int, default=200_000, help="Number of Monte Carlo games (default: 200000)")
    parser.add_argument("--seed", type=int, default=42, help="RNG seed for reproducibility")
    parser.add_argument("--summary-json", type=Path, help="Optional path to write full JSON summary")
    parser.add_argument("--analyze", type=Path, help="Analyze exported player CSV file")
    parser.add_argument("--play", action="store_true", help="Launch interactive CLI game")
    args = parser.parse_args()

    if args.play:
        play_cli()
        return
    if args.analyze:
        analyze_csv(args.analyze)
        return

    exact = compute_exact_model()
    sim = simulate_strategies(n_games=args.n, seed=args.seed)
    print_report(exact, sim)
    if args.summary_json:
        args.summary_json.write_text(json.dumps({"exact": exact, "simulation": sim}, indent=2), encoding="utf-8")
        print(f"\nWrote JSON summary to {args.summary_json}")


if __name__ == "__main__":
    main()
