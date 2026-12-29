# The Pharaoh’s Gamble — Complete Rulebook, Step-by-Step Mathematical Solutions & Project Guide

> **Course Alignment:** Zewail City Probability & Statistics — Chapters 2, 3, 4 & 5 (including Excel Labs 4–8)  
> **Research Question:** *Do human players make mathematically optimal decisions under uncertainty, and how much does intuition cost them (in expected coins per game)?*

---

## Quick Map of Project Deliverables

| File | Purpose |
| :--- | :--- |
| [Pharaohs_Gamble_UI.html](file:///Users/omaraloush/Documents/Omar/Projects/Probability%20/Pharaohs_Gamble_UI.html) | Self-contained 2D web game (offline-safe, preserves all original artwork), **Blind Experiment vs. Live Math HUD** toggle, **7-tab Interactive Probability Lab**, live **95% CI & t-test Journal**, CSV Export & Merge Import |
| [pharaohs_gamble.py](file:///Users/omaraloush/Documents/Omar/Projects/Probability%20/pharaohs_gamble.py) | Zero-dependency Python 3 script: exact rational-arithmetic solver (`fractions.Fraction`), **2,000,000-game** Monte Carlo simulator (Common Random Numbers), player CSV statistical analyzer (`--analyze`), and playable CLI mode (`--play`) |
| [Pharaohs_Gamble_Analysis.xlsx](file:///Users/omaraloush/Documents/Omar/Projects/Probability%20/Pharaohs_Gamble_Analysis.xlsx) | 10-sheet, **4,637-formula** Excel workbook with 7 native charts, matching Chapter 4 **Labs 4–8** (`BINOM.DIST`, `HYPGEOM.DIST`, `POISSON.DIST`, `EXPON.DIST`, `NORM.DIST`) and ready to paste real player data into `09_Player_Data_Input` |
| `Rulebook_and_Math_Solutions.md` | This document: official rules, complete derivations, experimental protocol, power analysis, physical props, and 8-member division of work |

---

## Part 1 — Direct Answers to Your 4 Planning Questions

### 1. Concept Critique — What to Keep & What to Refine
The concept is **exceptionally strong** for a Probability & Statistics course:
- It naturally creates **two classic behavioral traps**:
  1. **Base-rate neglect (Stage 2 → 3):** Many players confuse $P(F \mid R) = 80\%$ with $P(R \mid F) = 63.2\%$, or assume a flickering torch justifies grabbing all 4 jars.
  2. **Risk/threshold miscalibration (Stage 4):** Players struggle with the exponential survival function $e^{-t/10}$ and often misplace the indifference point $t^* = 10\ln 2 \approx 6.93\text{ min}$.
- **Subtle mathematical highlight you should emphasize in slides:** On a **flickering** torch, choosing $k=2$ ($E[B] = 75.60$, $\text{SD} = 96.98$) strictly dominates choosing $k=3$ ($E[B] = 74.35$, $\text{SD} = 129.53$) — **less expected reward AND 33.6% higher standard deviation!**
- **Recommended tweak (already implemented):** Do **not** show players any probability hints during data collection (**Blind Experiment Mode**), and record a **Participant ID** + **Condition** (`blind` vs `guided`) on every round. Also ask for a Stage 2 guess (`Royal` vs `Decoy`) — which already exists and lets you directly test Bayesian calibration!
- **Difficulty/complexity check:** 4 stages is the sweet spot. Do **not** add extra mechanics (like a second clue or variable coin payouts); keeping it clean allows closed-form solutions for *every single random variable* in Chapters 2–5.

### 2. Physical Props vs. Digital Game?
**Hybrid (Both!) is ideal:**
- **Physical Props (for the live classroom presentation):** A memorable 60-second live demo with the professor or a volunteer draws attention immediately (12 opaque cups/jars, Royal/Decoy seal cards, Flicker/Steady torch card, and a 0–12 minute printed sundial spinner).
- **Digital Game ([Pharaohs_Gamble_UI.html](file:///Users/omaraloush/Documents/Omar/Projects/Probability%20/Pharaohs_Gamble_UI.html)):** Fast, unbiased randomization (exact `U(0,12)` and `EXP(10)` via inverse-transform sampling $-10\ln(1-U)$), zero transcription errors, instant CSV export, and **live Math HUD + 7-tab Probability Lab** for teaching every theorem on the projector.

### 3. Build Order
1. ✅ **Rulebook + exact math solved step by step** (this file + verified by `pharaohs_gamble.py`)
2. ✅ **Python simulation & analyzer** (`pharaohs_gamble.py`, verified over 2,000,000 games)
3. ✅ **Digital game + live Probability Lab** (`Pharaohs_Gamble_UI.html`)
4. ✅ **Formula-driven Excel workbook** (`Pharaohs_Gamble_Analysis.xlsx`, Labs 4–8 wired with `_xlfn.`)
5. **Real player experiment** (30–50 classmates × 5–10 rounds each → paste CSV into Sheet 09)
6. **Presentation slides + physical props** (use the SVG/Excel charts directly inside your deck!)

### 4. Testing on Real People — Crucial Statistical Power Insight!
You asked whether 30 classmates is enough for a $t$-test. **Here is the honest statistical answer:**

Because a single round has huge variance ($\sigma = 112.23$ coins), testing *realized coin payouts* with only 1 round per player lacks statistical power:

| Rounds / Player ($R$) | Effect Size $\delta$ (coins) | Player-Mean SD ($\sigma/\sqrt{R}$) | Players Needed for 80% Power | Total Rounds |
| :---: | :---: | :---: | :---: | :---: |
| 1 | 8 | 112.2 | 1,545 | 1,545 |
| 5 | 8 | 50.2 | 309 | 1,545 |
| 10 | 8 | 35.5 | 155 | 1,545 |
| 5 | 13 | 50.2 | 117 | 585 |
| 10 | 13 | 35.5 | 59 | 585 |
| **5 (EV Loss Test!)** | **5** | **~12.0** | **46** | **230** |

**Solution (already built into all 3 tools!):**
1. Have each participant play **5–10 rounds digitally** (~3–4 minutes total).
2. Run **both** statistical tests:
   - **Test 1 (Standard payout test):** One-sample $t$-test of realized payouts vs. $\mu_0 = 65.16$.
   - **Test 2 (Variance-reduced *EV Loss* test):** For every decision, compute the exact **expected value forfeited** (removing snake-draw and mummy-wake luck noise!). Testing $\text{EV Loss}$ vs. $0$ detects even a **5-coin intuition penalty** with just **30–50 classmates**!
3. Compare human players' mean and EV loss against **10 benchmark strategies** from the 2,000,000-game simulation.

---

## Part 2 — Official Game Rules (Blind Experiment Protocol)

1. **Stage 1 — Enter the Tomb:** Three identical doors lead to a chamber that is secretly **Royal** ($30\%$ chance: **9 gold**, **3 snakes**) or **Decoy** ($70\%$ chance: **4 gold**, **8 snakes**). Door position (West/Central/East) has no effect.
2. **Stage 2 — Read the Torch:** A ritual torch gives an imperfect clue. It **flickers** with probability $80\%$ in a Royal tomb and $20\%$ in a Decoy tomb. Record your guess (`Royal` or `Decoy`).
3. **Stage 3 — Open 1 to 4 Jars:** Before opening any jar, choose $k \in \{1, 2, 3, 4\}$ jars (sampled **without replacement**).
   - If **all $k$ jars contain gold**, you earn base treasure $B = 100k$ coins.
   - If **at least 1 jar contains a snake**, your round ends immediately with **0 coins**.
4. **Stage 4 — Escape the Curse:** Spin the sundial to get your escape time $T \sim U(0, 12)$ minutes.
   - **Keep:** Leave safely with $B$ coins guaranteed.
   - **Double:** Return to double your gold to $2B$. The mummy wakes at an unknown time $W \sim \text{EXP}(\theta = 10)$ minutes (mean $10$ min). If $W > T$, you escape with $2B$ coins (a **400-coin jackpot** when $k=2$); if $W \le T$, the mummy catches you and you get **0 coins**.

*(All coins are fictional study points; no real money is involved.)*

---

## Part 3 — Complete Step-by-Step Mathematical Solutions

### Chapter 2 — Sample Space, Total Probability, Bayes’ Formula & Independence

- **Sample Space (Ch 2, Slide 6):** Partition of tomb types $S = \{R, D\}$ with $P(R) = 0.30$ and $P(D) = 0.70$.
- **Likelihoods:** $P(F \mid R) = 0.80,\; P(S \mid R) = 0.20,\; P(F \mid D) = 0.20,\; P(S \mid D) = 0.80$.
- **Law of Total Probability (Ch 2, Theorem 2):**
  $$P(F) = P(F \mid R)P(R) + P(F \mid D)P(D) = (0.8)(0.3) + (0.2)(0.7) = 0.24 + 0.14 = 0.38 = \frac{19}{50}$$
  $$P(S) = 1 - P(F) = 0.06 + 0.56 = 0.62 = \frac{31}{50}$$
- **Bayes’ Formula (Ch 2, Theorem 3):**
  $$P(R \mid F) = \frac{P(F \mid R)P(R)}{P(F)} = \frac{0.24}{0.38} = \frac{12}{19} \approx 63.16\% \qquad P(D \mid F) = \frac{7}{19} \approx 36.84\%$$
  $$P(R \mid S) = \frac{P(S \mid R)P(R)}{P(S)} = \frac{0.06}{0.62} = \frac{3}{31} \approx 9.68\% \qquad P(D \mid S) = \frac{28}{31} \approx 90.32\%$$
- **Independence Check (Ch 2, Def 2):** $P(R \cap F) = 0.2400 \neq P(R)P(F) = (0.30)(0.38) = 0.1140$. Therefore, tomb type and torch clue are **dependent** — which is why the torch provides information!

---

### Chapters 3 & 4 — Hypergeometric Model, Expectation & Variance (Excel Lab. 5)

Sampling $k$ jars **without replacement** from $N = 12$ jars with $M$ gold jars yields $Y \sim HYP(k, 12, M)$ (Ch 4, Def 2):
$$h(y; k, 12, M) = \frac{\binom{M}{y}\binom{12-M}{k-y}}{\binom{12}{k}} \implies P(\text{all } k \text{ gold}) = h(k; k, 12, M) = \frac{\binom{M}{k}}{\binom{12}{k}}$$
By Total Probability after observing the torch clue, $p_k(\text{clue}) = P(R \mid \text{clue})P(\text{all gold}\mid R) + P(D \mid \text{clue})P(\text{all gold}\mid D)$.  
Since base payout $B \in \{0, 100k\}$ is a scaled Bernoulli variable (Ch 3, Def 7 & 11):
$$E[B \mid \text{clue}, k] = 100k \cdot p_k(\text{clue}), \qquad \text{Var}(B \mid \text{clue}, k) = (100k)^2 p_k(\text{clue})\bigl(1 - p_k(\text{clue})\bigr)$$

| $k$ | $P(\text{win}\mid R)$ | $P(\text{win}\mid D)$ | $P(\text{win}\mid F)$ | $E[B\mid F]$ | $\text{SD}[B\mid F]$ | $P(\text{win}\mid S)$ | $E[B\mid S]$ | $\text{SD}[B\mid S]$ |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | 9/12 = 0.7500 | 4/12 = 0.3333 | 0.5965 | 59.65 | 49.06 | 0.3737 | **37.37 ★** | 48.38 |
| 2 | 36/66 = 0.5455 | 6/66 = 0.0909 | 0.3780 | **75.60 ★** | 96.98 | 0.1349 | 26.98 | 68.32 |
| 3 | 84/220 = 0.3818 | 4/220 = 0.0182 | 0.2478 | 74.35 | 129.53 | 0.0534 | 16.01 | 67.43 |
| 4 | 126/495 = 0.2545 | 1/495 = 0.0020 | 0.1615 | 64.60 | 147.20 | 0.0265 | 10.58 | 64.20 |

- **Optimal Jar Policy:** $k^*(F) = 2$ and $k^*(S) = 1$.
- **Exact Optimal Expected Base Treasure:**
  $$E[B^*] = \frac{19}{50}\cdot 200\cdot\frac{79}{209} + \frac{31}{50}\cdot 100\cdot\frac{139}{372} = \frac{3425}{66} \approx 51.8939\text{ coins}$$
  *(Notice how Bayes denominators 19 and 31 cancel cleanly!)*  
  $$\text{Var}(B^*) = 5369.14, \qquad \text{SD}(B^*) = 73.27\text{ coins}$$

---

### Chapters 4 & 5 — Escape Stage: Uniform $U(0, 12)$ & Exponential $\text{EXP}(\theta = 10)$ (Excel Lab. 7)

Using the **exact Zewail City lecture parameterization** (Ch 4, Def 4–5):
- Escape time $T \sim U(0, 12)$: $f_T(t) = \frac{1}{12}$ for $0 < t < 12$, $\mu_T = 6$, $\sigma_T^2 = \frac{12^2}{12} = 12$.
- Mummy wake-up $W \sim \text{EXP}(\theta = 10)$: $f_W(w) = \frac{1}{10}e^{-w/10}$ for $w > 0$, $F_W(w) = 1 - e^{-w/10}$, $\mu_W = 10$, $\sigma_W^2 = 100$. (In Excel: `EXPON.DIST(x, 0.1, TRUE)` since $\lambda = 1/\theta = 0.1$.)
- **No-Memory Property (Ch 4, Theorem 3):** $P(W > T_0 + t \mid W > T_0) = P(W > t)$.
- **Optimal Decision Rule:** Given $T = t$ and stake $B > 0$:
  $$E[\text{Keep}] = B, \qquad E[\text{Double}] = 2B \cdot P(W > t) = 2B\,e^{-t/10}$$
  Double if and only if $2e^{-t/10} > 1 \iff e^{-t/10} > \tfrac{1}{2} \iff t < 10\ln 2 \approx 6.9315\text{ min}$.
- **Joint Continuous PDF (Ch 5, Def 2 — analog of Example 7):** Because $T$ and $W$ are independent:
  $$f_{T,W}(t, w) = \frac{1}{12}\cdot\frac{1}{10}e^{-w/10}, \qquad 0 < t < 12,\; w > 0$$
  - Unconditional survival (always double): $P(W > T) = \int_0^{12} \frac{1}{12}e^{-t/10}\,dt = \frac{10}{12}(1 - e^{-1.2}) \approx 0.58234$.
  - Under optimal rule: $P(T < t^*) = \frac{10\ln 2}{12} \approx 0.5776$, $P(T \ge t^*) \approx 0.4224$, and:
    $$P(\text{Double Win}) = P(W > T \cap T < t^*) = \int_0^{10\ln 2} \frac{1}{12}e^{-t/10}\,dt = \frac{10}{12}\left(1 - \frac{1}{2}\right) = \frac{5}{12} \approx 0.4167$$
    $$E[M^*] = 2\cdot\frac{5}{12} + \left(1 - \frac{10\ln 2}{12}\right) = \frac{22 - 10\ln 2}{12} \approx 1.255711$$
    $$E[(M^*)^2] = 4\cdot\frac{5}{12} + \left(1 - \frac{10\ln 2}{12}\right) = \frac{32 - 10\ln 2}{12} \approx 2.089044$$
- **Combined Optimal Winnings (Since Escape Multiplier $M^*$ is independent of $B^*$):**
  $$E[X^*] = E[B^*]\cdot E[M^*] = \frac{3425(22 - 10\ln 2)}{792} \approx 65.1638\text{ coins}$$
  $$\text{Var}(X^*) = E[(B^*)^2]\cdot E[(M^*)^2] - E[X^*]^2 \approx 12{,}595.81, \qquad \text{SD}(X^*) \approx 112.23\text{ coins}$$
- **Value of Information (Bonus Insight):**
  - No torch clue (best fixed $k=1$): $E[X] = 57.55$ coins.
  - Imperfect torch clue: $E[X] = 65.16$ coins (**VOI = +7.61 coins/game**, +13.2%).
  - Perfect oracle ($R \to k=3,\; D \to k=1$): $E[X] = 72.45$ coins (**+14.90 coins/game**).
  - The noisy torch captures **51.1%** of the value of perfect information!

---

### Chapter 5 — Joint PMF $h(C, X)$, Marginals, Independence, Covariance & Correlation

Let $C = 1$ if Flicker, $C = 0$ if Steady, and $X \in \{0, 100, 200, 400\}$ under optimal play:

| Torch $C$ | $X = 0$ | $X = 100$ | $X = 200$ | $X = 400$ | Marginal $g_C(c)$ | $E[X \mid C]$ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Flicker ($C=1$)** | 0.2595 | 0.0000 | 0.0607 | 0.0598 | **0.3800** | 94.93 |
| **Steady ($C=0$)** | 0.4256 | 0.0979 | 0.0965 | 0.0000 | **0.6200** | 46.92 |
| **Marginal $g_X(x)$** | **0.6851** | **0.0979** | **0.1572** | **0.0598** | **1.0000** | **65.16** |

- **Independence Check (Ch 5, Def 5):** $h(1, 400) = 0.0598 \neq g_C(1)g_X(400) = 0.38 \times 0.0598 = 0.0227$ → **DEPENDENT**.
- **Covariance & Correlation (Ch 5, Def 7–8):**
  $$\text{Cov}(C, X) = E[CX] - \mu_C\mu_X = 36.0731 - (0.38)(65.1638) = +11.3109$$
  $$\rho_{C,X} = \frac{11.3109}{\sqrt{0.2356 \times 12595.81}} = +0.2076$$

---

### Chapter 4 — Jackpots in 100 Games: Binomial vs. Poisson (Excel Labs 4 & 6)

Under optimal play, a **400-coin jackpot** happens iff Flicker $\cap$ both jars gold $\cap$ $(T < t^* \cap W > T)$:
$$p = \frac{19}{50}\cdot\frac{79}{209}\cdot\frac{5}{12} = \frac{79}{1320} \approx 0.059848$$
In $n = 100$ independent games, let $J \sim b(100, p)$ with $\lambda = np = 5.9848$.  
By **Ch 4, Slide 13**, Poisson provides an excellent approximation when $n \ge 100$ and $np < 10$ — satisfied here ($5.98 < 10$)!  
The maximum absolute error across all $m$ is only **0.00504** (at $m = 6$: Binomial `0.16566` vs. Poisson `0.16062`).  
*(Note: The 800-coin mega-jackpot under $k=4$ has $p = 0.0324 \le 0.05$, also satisfying the stricter $n \ge 20, p \le 0.05$ criterion — switchable in Tab 5 of the Probability Lab!)*

---

### Chapters 4 & 5 — Casino Profit Over Many Games: Sums of RVs & Normal Approx (Excel Lab. 8)

If a casino charges entry fee $F$ across $n$ independent games played optimally, profit per game is $P_i = F - X_i$. By **Ch 5, Theorem 4 & Corollary 1**:
$$E\left[\sum_{i=1}^n P_i\right] = n(F - 65.1638), \qquad \text{SD}\left[\sum_{i=1}^n P_i\right] = 112.2311\sqrt{n}$$
By the Central Limit Theorem, $\sum P_i \dot{\sim} N(\mu_P, \sigma_P^2)$:

| Fee | Games ($n$) | $E[\text{Profit}]$ | $\text{SD}[\text{Profit}]$ | $z(0)$ | $P(\text{Profit} > 0) = 1 - \Phi(z(0))$ |
| :---: | :---: | :---: | :---: | :---: | :---: |
| 65 (Nearly Fair) | 1,000 | −163.8 | 3,549.1 | +0.046 | 48.2% |
| **70 (+4.84 edge)** | 100 | +483.6 | 1,122.3 | −0.431 | 66.7% |
| **70 (+4.84 edge)** | 1,000 | +4,836.2 | 3,549.1 | −1.363 | **91.4%** |
| 75 (+9.84 edge) | 1,000 | +9,836.2 | 3,549.1 | −2.772 | **99.7%** |

---

### Verified 2,000,000-Game Monte Carlo Comparison (`seed = 2026`, Python 3)

| Strategy | Exact $E[X]$ | 2M Sim Mean | Sim SD | Intuition Cost / Game |
| :--- | :---: | :---: | :---: | :---: |
| **Optimal (`F:2, S:1, t < 6.93`)** | **65.164** | **65.236** | 112.24 | **0.00** |
| Naive (`F:3, S:1, t < 6.00`) | 64.378 | 64.580 | 132.48 | 0.79 |
| Optimal Jars + Always Double | 60.440 | 60.401 | 122.97 | 4.72 |
| Trust Torch (`F:4, S:1, t < 6.93`) | 59.918 | 60.101 | 147.82 | 5.25 |
| Always 1 Jar + Opt Escape | 57.553 | 57.622 | 79.16 | 7.61 |
| Always 2 Jars + Opt Escape | 57.078 | 57.207 | 125.53 | 8.09 |
| Optimal Jars + Always Keep | 51.894 | 51.960 | 73.31 | 13.27 |
| Ultra Safe (`Always 1 + Keep`) | 45.833 | 45.890 | 49.83 | 19.33 |
| Ignore Torch (`Always 2 + Keep`) | 45.455 | 45.568 | 83.89 | 19.71 |
| Max Greedy (`Always 4 + Double`) | 36.234 | 36.431 | 166.79 | 28.93 |

---

## Part 4 — Physical Props Blueprint (Live Demo)

- **12 identical opaque paper cups/jars** labeled `01`–`12`, containing **9 gold coins/tokens + 3 red snake cards** (pre-bagged Royal set) and **4 gold + 8 snakes** (pre-bagged Decoy set).
- **10 Tomb Cards** in an envelope (3 `ROYAL`, 7 `DECOY` — exact 30/70 prior).
- **Torch Deck** (two pre-stacked 10-card decks: Royal = 8 Flicker / 2 Steady; Decoy = 2 Flicker / 8 Steady).
- **Escape Sundial:** Printed circle marked 0 to 12 in equal $30^\circ$ sectors with a brad-fastened spinner arrow. Keep a phone/stopwatch running `EXP(10)` via `python3 -c "import math,random;print(round(-10*math.log(1-random.random()),2))"` (or spin inside `Pharaohs_Gamble_UI.html`!).

---

## Part 5 — 8-Member Team Division & Presentation Flow

| Member | Ownership | Primary Deliverable | Slide Slot |
| :---: | :--- | :--- | :--- |
| **1** | Story, rules, visual identity & slide design | Unified deck theme + live game host | 1–2 (Hook + Rules) |
| **2** | Physical props & live classroom demo | 12 jars, tomb/torch decks, spinner | 3 (Live 60s demo) |
| **3** | Chapter 2: Bayes, Total Probability & Tree | Derivations + Lab Tab 1 | 4 (Torch clue trap) |
| **4** | Chapters 3–4: Hypergeometric & Optimal Jars | `HYPGEOM.DIST` sheet + Risk–Reward plot | 5 (Why greed loses) |
| **5** | Chapters 4–5: Uniform, Exponential & Joint PDF | `EXPON.DIST` curve + $t^* = 6.93$ proof | 6 (Escape threshold) |
| **6** | Python simulation, HTML web game & Lab | `pharaohs_gamble.py` + `Pharaohs_Gamble_UI.html` | 7 (2M sims + VOI) |
| **7** | Experiment coordinator (30–50 classmates) | Blind CSV collection + `Import/Merge CSV` | 8 (Data & design) |
| **8** | Excel analysis, CIs, t-tests & conclusions | Sheets 05–10 + Findings & Power note | 9–10 (Results + Answer) |

---

## Part 6 — Reproducible Commands

```bash
# Run exact proofs + 2,000,000-game simulation (pure Python 3 stdlib)
python3 pharaohs_gamble.py --n 2000000 --seed 2026

# Analyze real classmates' CSV exported from Pharaohs_Gamble_UI.html
python3 pharaohs_gamble.py --analyze pharaoh-expedition-data.csv

# Play interactively in the terminal
python3 pharaohs_gamble.py --play
```
