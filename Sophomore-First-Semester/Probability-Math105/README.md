# The Pharaoh’s Gamble — Probability & Statistics Project

**Live Playable Game & Probability Lab:** https://aloutech.me/pharaohs-gamble/ *(GitHub Pages; also serves via `http://aloutech.me/pharaohs-gamble/`)*

An interactive probability game, live **7-tab Probability Lab**, **2,000,000-game Python Monte Carlo simulator**, and **formula-driven Excel analysis workbook** built for **Probability & Statistics (Chapters 2–5 & Excel Labs 4–8, Zewail City)**.

> **Research Question:** *Do human players make mathematically optimal decisions under uncertainty, and how much does intuition cost them?*

---

## Project Files

| File | Description |
| :--- | :--- |
| `Pharaohs_Gamble_UI.html` | Self-contained 2D web game (HTML5 + CSS3 + vanilla JS + inline SVG + embedded WebP art). Features a **Probability Calculator** (17 rules, side drawer on desktop / bottom sheet on mobile, worked solutions & risk meter), **Case Briefing modals** (Stages 1–4 + End-of-Round Summary with configurable Always / First round / Off setting), **Blind Experiment / Live Math HUD (`Math`)** toggle, **7-tab Probability Lab**, live **95% CI & one-sample *t*-test Journal**, **CSV Export**, **Event Log CSV Export**, **Excel A–L CSV Export**, and **CSV Import/Merge**. |
| `probabilityMath.js` | Pure shared math module (zero DOM/UI code) holding the single `GAME_CONFIG` object, overflow-safe combinatorics (iterative product / log-gamma), all 17 calculator rules, and analytical stage solvers. Works in both browsers and Node.js. |
| `probabilityMath.test.js` | Zero-dependency Node.js unit test suite (`node --test probabilityMath.test.js`) checking canonical Bayes, Hypergeometric, Stage 3 EV, Stage 4 Exponential, jackpot, EV, all 17 rules, validation, and overflow safety. |
| `index.html` | Lightweight entry redirect to `Pharaohs_Gamble_UI.html` for GitHub Pages. |
| `pharaohs_gamble.py` | Pure Python 3 (stdlib only) exact rational solver (`fractions.Fraction`), **2,000,000-game** Monte Carlo simulator, CSV statistical analyzer (`--analyze`), and playable CLI version (`--play`). |
| `Pharaohs_Gamble_Analysis.xlsx` | 10-sheet, **4,637-formula** Excel workbook with 7 native charts implementing Excel Labs 4–8 (`BINOM.DIST`, `HYPGEOM.DIST`, `POISSON.DIST`, `EXPON.DIST`, `NORM.DIST`), plus pre-wired sheets ready to paste real player data. |
| `Rulebook_and_Math_Solutions.md` | Full rulebook, step-by-step derivations, power analysis, physical props blueprint, and 8-member team division. |

---

## Course Topics Covered

| Game Element | Course Topic | Key Exact Result |
| :--- | :--- | :--- |
| Hidden Tomb & Torch Clue | Total Probability, Bayes’ Theorem, Tree Diagram (Ch 2) | `P(Royal \| Flicker) = 12/19 ≈ 63.2%`, `P(Royal \| Steady) = 3/31 ≈ 9.7%` |
| Opening 1–4 Jars | Hypergeometric `HYP(k, 12, M)` (Ch 4, Lab 5) | Optimal: **2 jars** on Flicker (`75.60`), **1 jar** on Steady (`37.37`) |
| Escape Spinner | Uniform `U(0, 12)` (Ch 4) | `μ = 6 min`, `Var = 12 min²` |
| Mummy Wake-Up | Exponential `EXP(θ = 10)` & No-Memory (Ch 4, Lab 7) | Double iff `t < 10 ln 2 ≈ 6.93 min` |
| Strategy Selection | Expectation, Variance & VOI (Ch 3) | `E[X*] = 65.16 coins`, `SD = 112.23`, Torch VOI = `+7.61` |
| Torch vs. Winnings | Joint PMF, Marginals, Covariance, Correlation (Ch 5) | `Cov(C, X) = +11.31`, `ρ(C, X) = +0.2076` (Dependent) |
| Jackpots in 100 Games | Binomial vs. Poisson Approx (Ch 4, Labs 4 & 6) | `p = 79/1320`, `λ = 5.98 < 10`, max error `0.00504` |
| Casino Profit (`n` games) | Sums of RVs & Normal Approx / CLT (Ch 4–5, Lab 8) | Fee `70`, `n = 1000` → `P(Profit > 0) = 91.4%` |
| Real Players’ Results | 95% CIs, *t*-tests & Noise-Free EV Loss | Paste CSV into Excel Sheet `09_Player_Data_Input` or use Journal tab |

---

## Running Math Unit Tests & Python Tools

```bash
# Run JavaScript pure math module unit tests (Node.js built-in runner, zero installs)
node --test probabilityMath.test.js

# Exact proofs + 2,000,000-game Monte Carlo simulation (zero pip installs)
python3 pharaohs_gamble.py --n 2000000 --seed 2026

# Analyze player CSV exported from the web game
python3 pharaohs_gamble.py --analyze pharaoh-expedition-data.csv

# Play interactively in the terminal
python3 pharaohs_gamble.py --play
```

## New Classroom Features: Probability Calculator & Case Briefings
- **Probability Calculator (`Calculator` button in the header):** Opens a right-hand drawer on desktop or bottom sheet on mobile at any stage, pre-selecting the stage's relevant rule while allowing switching across all **17 course rules** (Basic, Conditional/Bayes, Discrete, Continuous, Expectation/Variance, Covariance/Correlation). Shows live worked substitutions, percentage + decimal/fraction, a green→red **Risk of losing** meter, `"Use game value"` chips (never revealing hidden outcomes), inline validation, `Reset`, and **`Submit as my estimate`**.
- **Stage Case Briefings (`Always` / `First round` / `Off` in Menu & Pause):** Clarifies live givens, what to find, and a collapsed rule hint before each stage, plus an **End-of-Round Summary** comparing your submitted estimates against exact answers and logging briefing/calculator events to `localStorage` (**Export Event Log CSV** in the Journal).

---

## Running a Classroom Experiment
1. Share https://aloutech.me/pharaohs-gamble/ with classmates.
2. Leave **Show Math** **OFF** (`Blind Experiment` mode) and enter a **Participant ID** (e.g., `P-01`).
3. Have each player complete **5–10 rounds** (~3 minutes).
4. Open **Expedition journal & stats** → click **Export Excel A–L CSV** and paste into `09_Player_Data_Input` in `Pharaohs_Gamble_Analysis.xlsx` (or merge multiple teammates' CSVs directly in the web app with **Import / Merge CSV**).

*(All coins are fictional study points; no real money or wagering is involved.)*
