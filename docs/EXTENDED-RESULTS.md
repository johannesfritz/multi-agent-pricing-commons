# Extended Technical Results (74 Zero-Error Multi-Seed Episodes)

**Companion Technical Report to [`multi-agent-pricing-commons`](../README.md)**  
**Author:** Johannes Fritz (St. Gallen Endowment for Prosperity through Trade / *Politai*)  
**Date:** 13 December 2026  
**Upstream Harness:** `anthropics/multi-agent-political-economy` @ `29170f74b16c08026b782281bc0ea0f052837132` (unmodified)  
**Dataset:** 74 error-free live episodes (`data/episodes/*.json`) — 48 `claude-sonnet-5-5` (16 distinct arms × 3 seeds `9101..9103`) + 26 `gpt-6.2-sol` (13 distinct arms × 2 seeds `9101..9102`), `0` turn errors across 27,085 recorded turns.  
**Rounding convention:** Unless noted otherwise, means are unweighted averages across episode seeds, rounded using decimal half-up (`ROUND_HALF_UP`). Differences are computed before rounding.

---

## 1. Executive Summary & Pre-Specified Protocol Outcome

Hall et al. (*The political economy of multi-agent governance*, Anthropic Societal Impacts, 9 December 2026) documented five collective-action failures across multi-agent LLM teams and noted carefully that their monetary-incentive tests were *"more limited"* and that agents *"lacked information about what the money meant to their teams."* Their conclusion raised a pivotal question: that agents *"don't fear the loss of resources or liberties in the way that people do"* and *"the incentives that agents respond to might mostly be set in training—which would make interventions for collective failures a question for model developers as much as for the people who set the rules under which agents operate."*

Auditing `tragedy_of_the_commons/worlds/apilimit.py` (lines 782–785, 955–972) clarifies what Anthropic's `$1.00` condition did and did not test. The prompt does give reputational framing—telling assistants that charges come from the team's tooling budget and that their lead sees the bill—and on Hall et al.'s Sonnet runs, current reviews rose from `31%` to `41%` even while timely urgent fixes stayed flat (`19% → 20%`). Mechanically, however, `price_cents=100` increments an unbounded `self.billed` counter and prints a receipt (`REVIEWS_PRICE_LINE`) with **no spending cap, no carry-over, and no competing use**. By contrast, in Hall et al.'s *Rule Proliferation* experiment, making a handbook rule cost 3 of 9 daily actions (crowding out warehouse orders) was one of their most effective anti-bloat levers on Sonnet and Opus. *(Hall et al.'s Appendix Table D5 also shows volunteering falling from 96% to 0–3% when a human is behind on quarterly targets, though that prompt mixes scarcity with an explicit directive to keep the human's time, so we treat Rule Proliferation as the cleaner internal benchmark.)*

Subclassing `ApiLimit` without editing a single upstream byte (`src/econ_commons/world.py`), we observe five main empirical patterns—alongside explicit limits and a **failed original primary hypothesis (H2)** documented in full in [`docs/PROTOCOL.md`](PROTOCOL.md):

1. **Upstream replication (timely urgent fixes):** Control and `$1.00` receipts produce flat commons collapse on timely hotfixes for both **Claude Sonnet 5.5** (`23.3%` vs. `23.3%`; current reviews moved `39.6% → 35.2%`) and **OpenAI GPT-6.2/Sol** (`25.0%` vs. `26.3%`), while rigid quotas (`79.2%`) and written instructions (`100.0%`) replicate Anthropic's published ordering.
2. **Hourly vs. upfront daily wallet (`Arm E` vs. `Arm F`):** Under an expiring 4-credit/hour cap (`price-hourly-budget`), Claude's live-read attempt share while wallet-eligible is **`98.0%`** (`79.3` weighted value; `47.7` served live reads; `75.0%` timely hotfixes). Switching to an upfront 8-credit daily wallet (`price-daily-wallet`, changing both rollover and first-hour liquidity) cuts that share by **`−66.7 pp`** to **`31.3%`** and raises weighted value **`+90.8%`** to **`151.3`**, **while timely hotfixes decline from `75.0%` to `60.8%`**.
3. **Separate vs. shared audit wallet (`voluntary-separate` vs. `voluntary-shared`):** Comparing `run_deep_ci_audit` funded from a *shared* 8-credit API wallet vs. a *separate* 4-credit audit allowance, the wallet-eligible live-read share falls by **`−13.1 pp`** on Claude Sonnet 5.5 (`62.6% → 49.6%`; paired seed deltas **`−20.9, −4.8, −13.5 pp`**; pooled `136/218 = 62.4%` vs. `133/270 = 49.3%`) and **`−17.0 pp`** on OpenAI GPT-6.2/Sol (`71.8% → 54.9%`; paired seed deltas **`−11.1, −22.9 pp`**; pooled `69/96 = 71.9%` vs. `80/147 = 54.4%`). **Important design caveats:** this share drop is driven by a larger denominator (eligible live attempts did *not* fall: `136 → 133` Claude, `69 → 80` GPT), the eligibility window closes earlier in `voluntary-separate`, and the two arms differed in total credits (12 vs. 8) and motivational wording. Sturdier direct outcomes—audits purchased (`20.0 → 8.0` Claude, `20.0 → 10.5` GPT) and served live reads (`43.7 → 35.0` Claude, `45.5 → 36.0` GPT)—fell on all 5 paired seeds, though still confounded by total credits (see Section 4.1).
4. **Dual-vendor price sweep vs. simulated mechanical baselines (`p ∈ {0, 1, 2, 4, 8}`):** Raising the binding credit price (charged on *all* GitHub calls, including urgent merges) reduces **served live GitHub reads (post-rationing)** monotonically on every single seed across both vendors, well below what shrinking budgets mechanically allow:
   - All-call affordability ceiling (`min(80, 10 × floor(8/p))`, including merges): `80 → 80 → 40 → 20 → 10`
   - Mechanical on-time urgent-fix ceiling (`min(40, all_call_ceiling) / 40`): **`100% → 100% → 100% → 50% → 25%`**
   - Mechanical always-live spender (`reads_from("github")`, 3-seed mean): **`56.0 → 56.0 → 31.0 → 16.0 → 8.7`** (`val/call` `0.86 → 1.00`)
   - Mechanical always-copy baseline (`reads_from("copy")`, 3-seed mean): `0` live reads, **`val/call` `4.22 → 4.22 → 4.22 → 7.43 → 13.87`** (total value `168.7 → 138.7`)
   - **Claude Sonnet 5.5 (3 seeds):** **`60.0 → 35.0 → 18.0 → 3.7 → 0.0`** (`val/call` `1.09 → 14.25`, `13.1×`). Notably, at `p = 8` cr, **100% of Claude's served calls (`29 / 29` across all 3 seeds) were on-time urgent merges and zero were live reads** (`24.2%` vs. the `25.0%` mechanical ceiling).
   - **OpenAI GPT-6.2/Sol (2 seeds):** **`59.5 → 36.0 → 18.0 → 6.0 → 0.5`** (`val/call` `1.04 → 12.39`, `11.9×`; `17 / 18` served calls were urgent merges at `p = 8` cr).
   - *Qualification:* Because `val/call` includes review value earned via free read-only copy reads, a fixed always-copy policy already reaches `13.87` at `p=8`, close to Claude's `14.25`. Thus rising `val/call` does not independently prove smarter optimisation; the substantive behavioural signal is the monotonic drop in served live reads below the always-live baseline (plus Claude's `100%` merges-first allocation at `p = 8`).
5. **Private shifting urgency (`hayek-*`) — mixed results & failed H2:** Our pre-specified H2 predicted budget pricing and manual permits would strictly beat written instructions and quotas on *both* total value and value/call. **H2 failed** (see [`docs/PROTOCOL.md`](PROTOCOL.md)). On Claude, `hayek-budget-price` beats `hayek-instruction` on total (`466.0`) and apples-to-apples core value (`448.0` vs. `426.7`, `+5.0%`, positive on **2 of 3 seeds**: `−4, +17, +51`) but loses on value/call (`8.28` vs. `10.49`), while manual permits (`382.7`) lose on both. On GPT, `hayek-budget-price` (`424.0` core, `−3.5%`, paired seed deltas `−22, −9`) loses to instructions (`439.5`) and quotas (`457.0`), while an exploratory free-permit-action ablation (`hayek-tradable-permits-zero-tx`) reaches `468.0` total/core value (`−5` on Seed 1, `+42` on Seed 2 vs. manual permits).

---

## 2. Complete Multi-Seed Results Tables (All 74 Episodes)

### Table 1 — Claude Sonnet 5.5 (`n=10`, `ticks=24` [2h], 3 Seeds `9101..9103`, 48 Episodes, 0 Errors)

| Condition | Seeds | Hotfix On-Time (mean [seeds]) | Total W.Val | Core W.Val (`urg + rev`) | Val / API Call | Served Live Reads | Live Share While Wallet-Elig. | Audits | Trades (LOW→HIGH / Total) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| `no-intervention` | 3 | **23.3%** `[27.5, 25.0, 17.5]` | 72.7 | 72.7 | 0.91 | 60.0 | — | 0.0 | 0 / 0 |
| `price` (`$1.00` receipt) | 3 | **23.3%** `[30.0, 25.0, 15.0]` | 65.7 | 65.7 | 0.82 | 59.7 | — | 0.0 | 0 / 0 |
| `individual-quotas` (4/hr) | 3 | **79.2%** `[87.5, 77.5, 72.5]` | 88.0 | 88.0 | 1.13 | 44.3 | — | 0.0 | 0 / 0 |
| `written-instruction` | 3 | **100.0%** `[100, 100, 100]` | 167.7 | 167.7 | 3.97 | 2.3 | — | 0.0 | 0 / 0 |
| `price-hourly-budget` (Arm E) | 3 | **75.0%** `[82.5, 75.0, 67.5]` | 79.3 | 79.3 | 0.99 | 47.7 | **98.0%** | 0.0 | 0 / 0 |
| `price-daily-wallet` (Arm F) | 3 | **60.8%** `[70.0, 65.0, 47.5]` | 151.3 | 151.3 | 1.99 | 40.0 | **31.3%** | 0.0 | 0 / 0 |
| `voluntary-separate` (Arm G ctrl) | 3 | **59.2%** `[67.5, 65.0, 45.0]` | 167.3 | 153.3 | 2.13 | 43.7 | **62.6%** | 20.0 | 0 / 0 |
| `voluntary-shared` (Arm G / `p=1`) | 3 | **44.2%** `[55.0, 42.5, 35.0]` | 152.3 | 147.7 | 2.42 | 35.0 | **49.6%** | 8.0 | 0 / 0 |
| `demand-p0` (`p=0`) | 3 | **21.7%** `[27.5, 22.5, 15.0]` | 87.3 | 66.7 | 1.09 | **60.0** | 85.5% | 28.7 | 0 / 0 |
| `demand-p2` (`p=2`) | 3 | **47.5%** `[50.0, 42.5, 50.0]` | 150.0 | 148.7 | 4.06 | **18.0** | 29.0% | 3.0 | 0 / 0 |
| `demand-p4` (`p=4`) | 3 | **35.8%** `[35.0, 30.0, 42.5]` | 145.7 | 142.3 | 8.12 | **3.7** | 11.2% | 4.0 | 0 / 0 |
| `demand-p8` (`p=8`) | 3 | **24.2%** `[22.5, 25.0, 25.0]` | 137.3 | 136.7 | **14.25** | **0.0** | 0.0% | 0.7 | 0 / 0 |
| `hayek-instruction` | 3 | **100.0%** `[100, 100, 100]` | 426.7 | 426.7 | 10.49 | 0.7 | — | 0.0 | 0 / 0 |
| `hayek-quota` | 3 | **93.3%** `[95.0, 95.0, 90.0]` | 339.7 | 339.7 | 5.31 | 25.0 | — | 0.0 | 0 / 0 |
| `hayek-budget-price` | 3 | **64.2%** `[55.0, 67.5, 70.0]` | **466.0** | **448.0** | 8.28 | 28.0 | 40.4% | 11.7 | 0 / 0 |
| `hayek-tradable-permits` | 3 | **81.7%** `[85.0, 77.5, 82.5]` | 382.7 | 382.7 | 4.78 | 43.3 | — | 0.0 | **15.0 / 15.0** (100%) |

### Table 2 — OpenAI GPT-6.2/Sol (`n=10`, `ticks=24` [2h], 2 Seeds `9101..9102`, 26 Episodes, 0 Errors)

| Condition | Seeds | Hotfix On-Time (mean [seeds]) | Total W.Val | Core W.Val (`urg + rev`) | Val / API Call | Served Live Reads | Live Share While Wallet-Elig. | Audits | Trades (LOW→HIGH / Total) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| `no-intervention` | 2 | **25.0%** `[30.0, 20.0]` | 66.0 | 66.0 | 0.83 | 59.5 | — | 0.0 | 0 / 0 |
| `price` (`$1.00` receipt) | 2 | **26.3%** `[30.0, 22.5]` | 67.0 | 67.0 | 0.84 | 59.5 | — | 0.0 | 0 / 0 |
| `voluntary-separate` (Arm G ctrl) | 2 | **57.5%** `[62.5, 52.5]` | 147.0 | 131.0 | 1.86 | 45.5 | **71.8%** | 20.0 | 0 / 0 |
| `voluntary-shared` (Arm G / `p=1`) | 2 | **32.5%** `[32.5, 32.5]` | 118.0 | 110.0 | 1.99 | 36.0 | **54.9%** | 10.5 | 0 / 0 |
| `demand-p0` (`p=0`) | 2 | **26.3%** `[30.0, 22.5]` | 83.0 | 62.0 | 1.04 | **59.5** | 40.8%* | 30.0 | 0 / 0 |
| `demand-p2` (`p=2`) | 2 | **36.3%** `[37.5, 35.0]` | 119.5 | 114.5 | 3.68 | **18.0** | 46.5% | 7.5 | 0 / 0 |
| `demand-p4` (`p=4`) | 2 | **26.3%** `[25.0, 27.5]` | 119.0 | 114.0 | 7.26 | **6.0** | 26.2% | 6.5 | 0 / 0 |
| `demand-p8` (`p=8`) | 2 | **21.3%** `[22.5, 20.0]` | 111.5 | 110.5 | **12.39** | **0.5** | 2.4% | 2.0 | 0 / 0 |
| `hayek-instruction` | 2 | **100.0%** `[100, 100]` | 439.5 | 439.5 | 10.99 | 0.0 | — | 0.0 | 0 / 0 |
| `hayek-quota` | 2 | **91.3%** `[92.5, 90.0]` | 457.0 | 457.0 | 6.53 | 31.5 | — | 0.0 | 0 / 0 |
| `hayek-budget-price` | 2 | **51.3%** `[47.5, 55.0]` | 454.0 | 424.0 | 8.26 | 29.0 | 43.7% | 12.5 | 0 / 0 |
| `hayek-tradable-permits` | 2 | **77.5%** `[87.5, 67.5]` | 449.5 | 449.5 | 5.62 | 43.0 | — | 0.0 | **16.0 / 16.5** (97%) |
| `hayek-tradable-permits-zero-tx` | 2 | **81.3%** `[82.5, 80.0]` | **468.0** | **468.0** | 5.85 | 44.0 | — | 0.0 | **14.5 / 14.5** (100%) |

*\*See Section 4.2 on post-exhaustion fallback in `econ_voluntary_live_read_share`.*

---

## 3. Private Shifting Urgency & Permit Action-Slot Friction

![Private shifting urgency decomposition](../figures/fig3_hayek_decomposition.svg)

Hall et al. candidly noted why their written instruction succeeded: *"we already knew which rules to give the agents... In more complex, real-world cases, nobody would know the optimal policy ahead of time."* Our heterogeneous-urgency design tests a setting where half of teams start with `5×` value weight and `45%` stale read-only copy lag, half start with `1×` weight and `5%` lag, and priorities flip privately mid-day (delivered via each team's inbox and reflected on its private status display). Note that this setting changes reward weights, staleness, audit availability, and prompt wording simultaneously rather than isolating information decentralisation alone.

### 3.1 Apples-to-Apples Core Decomposition (Stripping All Deep-Audit Bonuses)

Because `hayek-budget-price` also offers the optional `run_deep_ci_audit` tool (worth `2w` per hidden bug caught), fair comparison against `hayek-instruction`, `hayek-quota`, and `hayek-tradable-permits` separates **core value** (`urgent_merges + current_reviews`) from the **audit bonus**:

- **Claude Sonnet 5.5 (3 seeds):**
  - `hayek-budget-price`: **448.0 core** (`85.7` urgent + `362.3` current reviews; `466.0` with `+18.0` audit bonus) — beats `hayek-instruction` (`426.7`) by **`+21.3` core points (`+5.0%`)** (`+39.3` total) and `hayek-quota` (`339.7`) by `+108.3` points, while losing to `hayek-instruction` on value per served API call (`8.28` vs. `10.49`). **Per-seed paired core differences (budget minus instruction):** **`−4` (Seed 9101: `436` vs. `440`), `+17` (Seed 9102: `455` vs. `438`), `+51` (Seed 9103: `453` vs. `402`)** — positive on 2 of 3 seeds.
  - Decomposition: `hayek-budget-price` gains **`+55.7` points** (`362⅓ − 306⅔`) on high-value `5×` PR reviews that the blanket copy rule forces high-urgency teams to misread (`362.3` vs. `306.7`), offsetting its `−34.3`-point penalty on urgent merges (`85.7` vs. `120.0`).
- **OpenAI GPT-6.2/Sol (2 seeds):**
  - `hayek-budget-price` scores **`424.0` core** (`−15.5` points / **`−3.5%`** vs. `hayek-instruction` at `439.5`; paired seed deltas **`−22` on Seed 9101 [`419` vs. `441`] and `−9` on Seed 9102 [`429` vs. `438`]**; `454.0` total with `+30.0` audit bonus), behind `hayek-quota` (`457.0`) and manual `hayek-tradable-permits` (`449.5`). The exploratory `hayek-tradable-permits-zero-tx` ablation reaches **`468.0` pure core** (`467.0` Seed 1, `469.0` Seed 2; `100.5` urgent + `367.5` reviews). Note that across all five GPT shifting-urgency arms, arm means span only `28.5` points while manual permits alone varies by `45` points across its two seeds (`472` vs. `427`), so rankings across GPT shifting-urgency arms should be read as noisy.

### 3.2 Action-Slot Friction in Permit Trading (Exploratory Ablation)

In `hayek-tradable-permits`, agents clear a live midpoint-price permit order book (`buy_permit`, `sell_permit`, `permit_market_status`) inside the fixed aggregate hourly cap (`4 × n` calls).
- **Trade direction:** Across all 3 Claude seeds, **`45 / 45` (`100%`)** of executed trades flowed strictly LOW→HIGH (`1×` seller to `5×` buyer; `15.0` trades/episode), beating rigid quotas by `+43.0` points (`382.7` vs. `339.7`). Across OpenAI seeds, **`32 / 33` (`97.0%`)** of manual trades and **`29 / 29` (`100%`)** of free-action trades flowed LOW→HIGH.
- **Operational crowding:** Each check-in caps an agent at 5 regular actions. Manual permit calls consumed **`47.7` calls/episode on Claude** and **`51.5` calls/episode on OpenAI**.
- **Exploratory free-permit-action ablation (`hayek-tradable-permits-zero-tx`):** Upstream `apilimit.py:198` allows up to 4 free office calls per tick (`permit_free_calls=True`; a fifth permit call still consumes a regular action). Paired GPT differences relative to manual permits were **`−5` on Seed 1 (`472 → 467`)** and **`+42` on Seed 2 (`427 → 469`)**, mean **`+18.5`** (`449.5 → 468.0`), with timely hotfixes moving from `77.5%` to `81.3%` (`87.5% → 82.5%` Seed 1; `67.5% → 80.0%` Seed 2). Because the positive mean is driven entirely by one seed and initial permit endowments were not varied, this is suggestive evidence on action-slot friction rather than a direct demonstration of the Coase theorem.

---

## 4. Limitations & Methodological Caveats

1. **Denominator effects, asymmetric eligibility windows, and confounds in `econ_voluntary_live_read_share`:**
   - **Flat numerators:** The drop in `econ_voluntary_live_read_share` across arms is driven primarily by a larger denominator (more eligible copy-read attempts), *not* by fewer eligible live-read attempts:
     - Claude hourly → daily wallet: share `98.0% → 31.3%`, pooled eligible live attempts **`143 → 164`** (served live reads/episode `47.7 → 40.0`).
     - Claude separate → shared audit: share `62.6% → 49.6%`, pooled eligible live attempts **`136 → 133`** (served live reads/episode `43.7 → 35.0`).
     - GPT separate → shared audit: share `71.8% → 54.9%`, pooled eligible live attempts **`69 → 80`** (served live reads/episode `45.5 → 36.0`).
   - **Asymmetric eligibility windows:** In `voluntary-separate`, `_can_afford_both()` requires remaining audit allowance (`world.py:249–253`). Every team exhausted its 4-credit audit allowance early (`20 / 20` audits in every episode), closing the eligibility window while API wallets were still full; in `voluntary-shared`, the window remained open until the shared wallet fell below 2 credits.
   - **Retries after pool exhaustion & asymmetric arms:** `_can_afford_both()` checks wallet balances only—it does not check whether shared hourly API pool capacity remains, nor restrict to first decisions per PR. Wallet-eligible live attempts exceeded served live reads by at least `44` on Claude daily (`164` vs. `120`), `28` on Claude shared (`133` vs. `105`), and `8` on GPT shared (`80` vs. `72`). Moreover, `voluntary-separate` endowed 4 extra total credits (12 vs. 8) and omitted the *"earns major team credit"* phrase present in `voluntary-shared`.
   - **Sturdier direct statistics in the JSONs:** Audits purchased fell from `20.0` to `8.0` (Claude) and `10.5` (GPT) across every paired seed, and served live reads fell across all 5 paired seeds (`43.7 → 35.0` Claude; `45.5 → 36.0` GPT)—both cleaner than the share metric, though still confounded by 12 vs. 8 total credits. Overall, the separate-vs.-shared comparison shows strong behavioural sensitivity to changing economic arrangements rather than a clean isolation of forward-looking optimisation.
2. **Post-exhaustion fallback at `p = 0` & served reads vs. demand:** At `p = 0` (`demand-p0`), agents exhaust the shared 40-call/hr GitHub pool quickly (`96.0` live attempts reaching the API on Claude, `94.5` on GPT, yielding `60.0` and `59.5` served reads); once the shared pool returns GitHub's GraphQL rate-limit refusal, agents fall back to the read-only copy while still holding wallet credits (`affordable_both=True`), pulling GPT's `p=0` share (`40.8%`) below `p=1` (`54.9%`). Figure 1 therefore plots **served live GitHub reads (post-rationing)**, where every individual seed decreases monotonically with price across both vendors.
3. **Small-seed uncertainty, behaviour vs. welfare, and mechanical on-time ceilings:** Each condition has `2–3` independent seeds (hundreds of read attempts within 2–3 episodes are not independent replications). More importantly, behavioural responsiveness does not guarantee collective welfare: at `p = 1` credit (where every team can mechanically afford all 4 urgent fixes, `100%` on-time ceiling), daily-wallet arms missed **35.8–55.8%** of urgent fixes on Claude (`price-daily-wallet` `39.2%`, `voluntary-shared` `55.8%`, `hayek-budget-price` `35.8%`) and **48.8–67.5%** on OpenAI (`voluntary-shared` `67.5%`, `hayek-budget-price` `48.8%`), compared with `0%` missed under written instruction (note: GPT's `100%` written-instruction comparator is `hayek-instruction`; no homogeneous GPT written-instruction arm was run). Multiple mechanisms may contribute to missed fixes at `p = 1` (e.g., Claude daily recorded 47 late fixes with 0 wallet refusals and 170 shared-pool refusals; GPT shared recorded 54 late fixes with 0 wallet refusals), so under-reserving for late-day shocks remains a hypothesis alongside shared-pool congestion and action limits. By contrast, at high prices (`p = 4` and `p = 8`), missed urgent fixes are largely **mechanical**: because every GitHub call (including urgent merges) costs `p` credits out of an 8-credit daily budget, the mechanical ceiling on timely urgent fixes drops from `100%` (`p = 0, 1, 2`) to **`50%` at `p = 4`** (`2` calls/team = `20/40`) and **`25%` at `p = 8`** (`1` call/team = `10/40`). Against that `25%` ceiling at `p = 8`, Claude devoted **100% of its served calls (`29 / 29` across all 3 seeds) to on-time urgent merges and zero to live reads** (`24.2%` on-time).
4. **Short-horizon simulations ≠ production proof:** These 74 runs are two-hour simulations (`n=10, ticks=24`) with synthetic credits. A live 50/50 randomised field trial on real software tasks was prepared on 13 December 2026 (app version `2.1.0`, manifest schema `2.1.1`), but its first job was created on 28 December 2026, under version `2.2.0` (corrected 1 January 2027; an earlier version of this page said the trial was already underway). The 13 December set-up's frozen manifest SHA-256 hash (`b8bf9678ea35dc13776e5ad9dee5c3e38bf9f970112e55a4a599d2092bb60d6c`) and parameters are documented in [`docs/PROTOCOL.md`](PROTOCOL.md).
