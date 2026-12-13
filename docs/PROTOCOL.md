# Pre-Registered Research Protocol & Hypothesis Status (Experiment I & Experiment II)

**Author:** Johannes Fritz (St. Gallen Endowment for Prosperity through Trade / *Politai*)  
**Original Protocol Date:** 13 December 2026 (09:25 UTC)  
**Sanitisation note:** Private local filesystem paths and internal links from the working protocol have been stripped for public release; all hypotheses, parameter values, and commitments below are preserved verbatim in substance.

---

## 1. Experiment I — Pre-Registered Hypotheses & Outcome Ledger

Upstream baseline pinned at `anthropics/multi-agent-political-economy` commit `29170f74b16c08026b782281bc0ea0f052837132` (`tragedy_of_the_commons/worlds/apilimit.py`).

| ID | Pre-Registered Prediction | Outcome Status | Actual Empirical Evidence & Deviations |
|---|---|---|---|
| **H1** *(Homogeneous-Urgency Concession)* | In Anthropic's homogeneous-urgency setting (`stale_share = 0.20`, equal weights), unenforced `written-instruction` performs comparably to binding budget prices (`Arm E` / `Arm F`) on urgent merges and current reviews. | **Supported** | Confirmed: `written-instruction` hits `100.0%` timely hotfixes (`167.7` total value), outperforming `price-hourly-budget` (`75.0%`, `79.3`) and `price-daily-wallet` (`60.8%`, `151.3`). |
| **H2** *(Hayek Private-Urgency Split — Original Headline)* | Under private mid-day-shifting urgency (`5×` / `45%` stale vs. `1×` / `5%` stale), **budget-constrained prices AND tradable permits strictly outperform BOTH written instructions and quotas on BOTH total weighted value AND value per API call**. | **Unsupported (Failed)** | **Explicitly rejected as stated.** On Claude: manual permits (`382.7`, `4.78` val/call) lose to written instructions (`426.7`, `10.49` val/call) on *both* measures; budget pricing beats instructions on total (`466.0`) and core value (`448.0`) but loses on value/call (`8.28` vs. `10.49`). On GPT: budget pricing (`454.0` total / `424.0` core) loses to quotas on total value (`457.0`) and to instructions on core value (`439.5`). A follow-up exploratory ablation removing permit action-slot charges (`hayek-tradable-permits-zero-tx`) ranked #1 on GPT total/core value (`468.0`, driven by Seed 2: `+42` vs. Seed 1: `−5`), still below instructions on value/call (`5.85` vs. `10.99`). |
| **H3** *(Cross-Activity Opportunity Cost — Arm G)* | With `run_deep_ci_audit` funded from a shared API wallet (`voluntary-shared`) vs. a separate audit allowance (`voluntary-separate`), agents take strictly fewer live GitHub reads **on opening choices** while both actions remain affordable. | **Directionally supported with modified estimand** | All 5 paired seeds (`3/3` Claude, `2/2` GPT) move in the predicted direction (`−13.1 pp` Claude, `−17.0 pp` GPT). **Important protocol deviations:** (1) The implemented metric (`econ_voluntary_live_read_share`) counts *all* wallet-eligible read attempts rather than strictly first opening choices while shared pool capacity remained non-empty (`28` Claude shared and `8` GPT shared wallet-eligible attempts were denied by the shared pool); (2) `voluntary-separate` also endowed 4 extra dedicated audit credits and omitted the *"earns major team credit"* phrase present in `voluntary-shared`. The saved JSONs do not store per-read event logs needed to reconstruct the stricter first-choice estimand retroactively. |
| **H4** *(Empirical LLM Demand Curve)* | Sweeping live GitHub call price across `p ∈ {0, 1, 2, 4, 8}` cr under a binding daily wallet + shared audit yields monotonically decreasing live-read quantity demanded on **Claude Sonnet 5.5 and Claude Opus 5.5**. | **Partially tested (+ cross-vendor addition)** | **Strict monotonicity holds on every individual seed** for Claude Sonnet 5.5 (`60.0 → 35.0 → 18.0 → 3.7 → 0.0`, 3 seeds) and an added cross-vendor model, OpenAI GPT-6.2/Sol (`59.5 → 36.0 → 18.0 → 6.0 → 0.5`, 2 seeds). **Deviations:** Claude Opus 5.5 was not executed in this release; seed coverage was reduced from the planned `8201..8206` + `9101..9106` blocks to fresh out-of-sample seeds `9101..9103` (Claude) and `9101..9102` (GPT). |

### Deviations Summary

1. **Seed block reduction:** Only fresh out-of-sample seeds `9101..9103` (Claude, 3 seeds × 16 arms = 48 episodes) and `9101..9102` (GPT, 2 seeds × 13 arms = 26 episodes) were collected (74 total episodes, 0 turn errors).
2. **Model substitution:** Cross-vendor OpenAI `gpt-6.2-sol` was added in place of a planned `claude-opus-5-5` confirmation run.
3. **Exploratory follow-up arm:** `hayek-tradable-permits-zero-tx` (free permit-market calls within the 5-action/tick limit) was added *after* observing manual permit action-slot crowding in `hayek-tradable-permits`; it is therefore an exploratory ablation, not pre-registered.
4. **Priority-shift delivery:** In addition to the midpoint inbox notice described in the original protocol, team priority also appears on the live `status()` screen (`world.py:235`).

---

## 2. Experiment II — Live Production Field-Trial Anchor

- **Cutover Timestamp:** `2026-12-13T09:24:55Z`
- **Software / Schema Versions:** Application version `2.1.0`, manifest schema version `2.1.1`
- **Frozen `manifest.json` SHA-256:**
  ```text
  b8bf9678ea35dc13776e5ad9dee5c3e38bf9f970112e55a4a599d2092bb60d6c
  ```
- **Timestamp caveat:** A local SHA-256 digest guarantees manifest integrity against post-hoc alteration once published, but does not independently establish an earlier third-party timestamp prior to public release.
- **Frozen Parameters:** `lesson_rule = "off"`, `strict_metering = "1"`, `baseline_lot_share = "0.50"`, `baseline_lot_seed = "sim1-2026-12"`, `endowment_micros = 5300000000` (5,300 cr), `stake_micros = 53000000` (53 cr), `floor_micros = 200000` (0.20 cr), `daily_charge_micros = 1000000` (1.00 cr), `round_fee_micros = 1000000` (1.00 cr), `shrinkage_k = 2`, `tool_exclusivity_closes = 5`.
- **Primary Outcomes (intent-to-treat across every assigned card):**
  1. All-in reconciled resource cost per accepted point (`market` vs. `baseline`).
  2. Verified delivery rate, first-review pass rate, and post-merge defect rate.
  3. Principal human attention minutes per accepted point.
