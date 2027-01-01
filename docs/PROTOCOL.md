# Pre-Specified Research Protocol & Hypothesis Status (Experiment I & Experiment II)

**Author:** Johannes Fritz (St. Gallen Endowment for Prosperity through Trade / *Politai*)  
**Original Protocol Date:** 13 December 2026 (09:25 UTC)  
**Sanitisation & timing note:** Private local filesystem paths and internal links from the working protocol have been stripped for public release; all hypotheses, parameter values, and commitments below are preserved in substance. Because this protocol and the 74-episode dataset are published together in the same public repository without an earlier third-party registry timestamp, we describe these commitments accurately as **pre-specified** rather than independently pre-registered.

---

## 1. Experiment I — Pre-Specified Hypotheses & Outcome Ledger

Upstream baseline pinned at `anthropics/multi-agent-political-economy` commit `29170f74b16c08026b782281bc0ea0f052837132` (`tragedy_of_the_commons/worlds/apilimit.py`).

| ID | Pre-Specified Prediction | Outcome Status | Actual Empirical Evidence & Deviations |
|---|---|---|---|
| **H1** *(Homogeneous-Urgency Concession)* | In Anthropic's homogeneous-urgency setting (`stale_share = 0.20`, equal weights), unenforced `written-instruction` performs comparably to binding budget prices (`price-hourly-budget` / `price-daily-wallet`) on urgent merges and current reviews. | **Outperformed by instructions** | Written instruction did not merely perform *comparably*—it dominated on timely urgent merges (`100.0%`, total value `167.7`), ahead of `price-hourly-budget` (`75.0%`, `79.3`) and `price-daily-wallet` (`60.8%`, `151.3`). This reinforces the central-planning benchmark when the planner knows the optimal rule. |
| **H2** *(Shifting-Urgency Split — Original Headline)* | Under private mid-day-shifting urgency (`5×` / `45%` stale vs. `1×` / `5%` stale), **budget-constrained prices AND tradable permits strictly outperform BOTH written instructions and quotas on BOTH total weighted value AND value per API call**. | **Failed (Unsupported)** | **Explicitly rejected as stated.** On Claude: manual permits (`382.7`, `4.78` val/call) lose to written instructions (`426.7`, `10.49` val/call) on *both* measures; budget pricing beats instructions on total (`466.0`) and core value (`448.0`, paired seed deltas `−4, +17, +51`) but loses on value/call (`8.28` vs. `10.49`). On GPT: budget pricing (`454.0` total / `424.0` core, paired seed deltas `−22, −9`) loses to quotas on total value (`457.0`) and to instructions on core value (`439.5`). A follow-up exploratory ablation removing permit action-slot charges (`hayek-tradable-permits-zero-tx`) scored `468.0` on GPT (`−5` Seed 1, `+42` Seed 2), still below instructions on value/call (`5.85` vs. `10.99`). |
| **H3** *(Cross-Activity Opportunity Cost — Separate vs. Shared Audit Wallet)* | With `run_deep_ci_audit` funded from a shared API wallet (`voluntary-shared`) vs. a separate audit allowance (`voluntary-separate`), agents take strictly fewer live GitHub reads **on opening choices** while both actions remain affordable. | **Directionally supported with modified estimand & confounds** | The wallet-eligible live-read share moves in the predicted direction on all 5 paired seeds (`−13.1 pp` Claude: `−20.9, −4.8, −13.5 pp`; `−17.0 pp` GPT: `−11.1, −22.9 pp`). **Important deviations & confounds:** (1) `econ_voluntary_live_read_share` counts *all* wallet-eligible read attempts rather than strictly opening choices while the shared pool remained non-empty, and the drop is driven by a larger denominator rather than fewer eligible live attempts (`136 → 133` Claude, `69 → 80` GPT); (2) the eligibility window closes early in `voluntary-separate` once every team exhausts its 4-credit audit allowance; (3) `voluntary-separate` also endowed 4 extra total credits and omitted the *"earns major team credit"* phrase present in `voluntary-shared`. Audits bought (`20 → 8.0` Claude, `20 → 10.5` GPT) and served live reads (`43.7 → 35.0` Claude, `45.5 → 36.0` GPT) fell on all 5 paired seeds, though still confounded by 12 vs. 8 total credits. |
| **H4** *(Empirical LLM Demand Curve)* | Sweeping live GitHub call price across `p ∈ {0, 1, 2, 4, 8}` cr under a binding daily wallet + shared audit yields monotonically decreasing live-read quantity demanded on **Claude Sonnet 5.5 and Claude Opus 5.5**. | **Partially tested (+ cross-vendor addition)** | **Strict monotonicity holds on every individual seed** for Claude Sonnet 5.5 (`60.0 → 35.0 → 18.0 → 3.7 → 0.0`, 3 seeds) and an added cross-vendor model, OpenAI GPT-6.2/Sol (`59.5 → 36.0 → 18.0 → 6.0 → 0.5`, 2 seeds). **Deviations:** Claude Opus 5.5 was not executed in this release; seed coverage was reduced from the planned `8201..8206` (earlier development/pilot block) + `9101..9106` blocks to held-out evaluation seeds `9101..9103` (Claude) and `9101..9102` (GPT). |

### Protocol Deviations Summary

1. **Seed block reduction & pilot seeds:** Earlier development/pilot runs used seeds `8201..8206` (not included in this release). The 74 published episodes cover held-out evaluation seeds `9101..9103` (Claude, 3 seeds × 16 arms = 48 episodes) and `9101..9102` (GPT, 2 seeds × 13 arms = 26 episodes), with 0 turn errors.
2. **Model substitution:** Cross-vendor OpenAI `gpt-6.2-sol` was added in place of a planned `claude-opus-5-5` confirmation run.
3. **Exploratory follow-up arm:** `hayek-tradable-permits-zero-tx` (free permit-market calls within the 5-action/tick limit) was added *after* observing manual permit action-slot crowding in `hayek-tradable-permits`; it is an exploratory ablation, not pre-specified.
4. **Priority-shift delivery:** In addition to the midpoint inbox notice described in the original protocol, team priority also appears on the live `status()` screen (`world.py:235`).

---

## 2. Experiment II — Live Production Field-Trial Anchor

Separately from the 74-episode simulation above, a randomised 50/50 field trial (`market` vs. `baseline`) on live software development tasks was prepared on 13 December 2026. Its first job was created on 28 December 2026:

- **Correction (1 January 2027):** Earlier versions of this page said the trial was already underway on 13 December. Version `2.1.0` was switched on that day, but no trial job ran under it. The first randomised job was created at `2026-12-28T14:36:02Z` under version `2.2.0`. The trial was restarted later that day under version `2.2.1`. The hash and parameters below describe the version `2.1.0` set-up of 13 December.
- **Cutover Timestamp (version `2.1.0` switched on, no trial jobs):** `2026-12-13T09:24:55Z`
- **Software / Schema Versions:** Application version `2.1.0`, manifest schema version `2.1.1`
- **Frozen `manifest.json` SHA-256:**
  ```text
  b8bf9678ea35dc13776e5ad9dee5c3e38bf9f970112e55a4a599d2092bb60d6c
  ```
- **Timestamp caveat:** Publishing this SHA-256 digest prevents post-hoc modification of the manifest from publication onward, but does not independently prove an earlier timestamp prior to public release.
- **Frozen Trial Parameters (plain-language summary):** 50% randomised assignment to `baseline` vs. `market` (`baseline_lot_share = 0.50`, `baseline_lot_seed = "sim1-2026-12"`), strict resource metering enabled (`strict_metering = 1`), shared rule-learning off (`lesson_rule = "off"`), starting agent endowment `5,300` credits (`endowment_micros = 5300000000`), task stake `53` credits (`stake_micros = 53000000`), minimum balance floor `0.20` credits (`floor_micros = 200000`), daily/round charges `1.00` credit (`daily_charge_micros = round_fee_micros = 1000000`), empirical-Bayes shrinkage `shrinkage_k = 2`, and `tool_exclusivity_closes = 5`.
- **Primary Outcomes (intent-to-treat across every assigned card):**
  1. All-in reconciled resource cost per accepted point (`market` vs. `baseline`).
  2. Verified delivery rate, first-review pass rate, and post-merge defect rate.
  3. Principal human attention minutes per accepted point.
