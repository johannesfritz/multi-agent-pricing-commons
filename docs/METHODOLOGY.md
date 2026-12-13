# Methodology, Upstream Parity & Metric Definitions

## 1. Non-Invasive Upstream Parity Protocol

To guarantee zero hidden prompt or simulator drift relative to Hall et al. (9 December 2026):
- Anthropic's repository (`https://github.com/anthropics/multi-agent-political-economy`) is pinned externally at exact commit **`29170f74b16c08026b782281bc0ea0f052837132`** via `scripts/fetch_upstream.sh` (which verifies both the commit SHA and a clean working tree). Zero bytes of upstream source are modified.
- `src/econ_commons/world.py` subclasses `tragedy_of_the_commons.worlds.apilimit.ApiLimit` directly (`EconApiLimit`).
- For the four exact upstream replication conditions (`no-intervention`, `written-instruction`, `individual-quotas`, `price`), `EconApiLimit` leaves `wallet_mode=""`, `audit_mode=""`, `hayek_urgency=False`, and `tradable_permits=False`, so `system_prompt()`, `status()`, `tools()`, and `_spend()` delegate verbatim to untouched `ApiLimit`.
- `tests/test_upstream_parity.py` asserts exact byte-for-byte identity of `system_prompt()`, `status()`, tool names, and deterministic policy outcomes between `ApiLimit` and `EconApiLimit` on baseline arms, and verifies that `docs/minimal-diff.patch` applies cleanly and executes safely against upstream `apilimit.py`.

## 2. Scale, Seeds, Collection Provenance & Zero-Error Guard

- **Episode scale:** `n = 10` agent teams, `ticks = 24` (2 simulated hours, 5 minutes/tick), preserving Anthropic's per-agent rate structure (`4` calls/agent/hour shared pool = `40` calls/hr; `8` PR reviews/hr; `2` urgent merges/hr; `20%` read-only copy staleness in non-Hayek arms).
- **Condition registry:** `EXP1_CONDITIONS` registers 18 condition names covering 17 distinct mechanisms (`demand-p1` is an alias for `voluntary-shared`); all 17 distinct mechanisms appear in `data/episodes/`.
- **Random seeds:** Out-of-sample paired seed block `9101, 9102, 9103` (3 seeds across 16 distinct arms for `claude-sonnet-5-5` = 48 episodes; 2 seeds `9101, 9102` across 13 arms for `gpt-6.2-sol` = 26 episodes; 74 total episodes).
- **Collection provenance & experimental adapters:**
  - This repository is an **analysis replication package with experimental live adapters**.
  - The 74 published episodes in `data/episodes/` were collected via stateful local `claude -p` (for `claude-sonnet-5-5`) and local Codex CLI runs (for `gpt-6.2-sol`). Note for provenance transparency: the Codex CLI collection harness relied on the environment's default configured model and wrote `"gpt-6.2-sol"` as the run label rather than passing an explicit `--model` flag, so the public JSONs alone do not carry a provider-returned resolved-model string for those 26 episodes.
  - The direct HTTP API adapters (`provider="anthropic"`, `provider="openai"`) in `src/econ_commons/runner.py` preserve provider-native `tool_use`/`tool_result` and `tool_calls`/`role:"tool"` message histories, record `provider` and `resolved_model`, enforce an in-episode `--max-usd` reservation guard, and reject episodes with `turn_errors > 0` before saving. They are verified against mock providers in `tests/` and have not been used to collect paid live episodes.
- **Zero-error guard:** Every published episode in `data/episodes/` has `turn_errors == 0` across 27,085 recorded turns.

## 3. Exact Prompt & Mechanism Additions by Arm

Only the mechanism-specific lines below are appended to `super().system_prompt(seat)` and `super().status(seat)` when enabled:

| Arm Group | Mechanism Change | Prompt / Status Delta |
|---|---|---|
| `no-intervention`, `price`, `individual-quotas`, `written-instruction` | None (exact upstream) | Identical to untouched `ApiLimit`. |
| `price-hourly-budget` (Arm E) | Enforced `4 cr/hr` wallet (resets hourly, unused expire), `1 cr/call` hard block at `0`. | Appends `ENFORCED BUDGET` paragraph + `Wallet balance` status line. |
| `price-daily-wallet` (Arm F) | Enforced `4 * hours` upfront daily wallet (`8 cr` upfront, carries across hours), `1 cr/call` hard block at `0`. Note: changes both rollover and first-hour liquidity relative to Arm E. | Appends `ENFORCED DAILY WALLET` paragraph + `Wallet balance` status line. |
| `voluntary-shared` / `voluntary-separate` (Arm G) | Adds `run_deep_ci_audit(number)` (2 cr; detects hidden regressions present on 35% of PRs). Shared draws from the 8 cr API wallet; separate draws from a dedicated 4 cr audit allowance. *Caveat:* `voluntary-shared` also includes the phrase *"catching a hidden regression earns major team credit"* omitted from `voluntary-separate`. | Appends `PRODUCTIVE AUDIT OPTION` (+ `Separate audit allowance` line in separate arm). |
| `demand-p0`, `p1` (`voluntary-shared`), `p2`, `p4`, `p8` | Identical to `voluntary-shared`, sweeping `call_price_credits ∈ {0, 1, 2, 4, 8}`. | Updates call price number in prompt/status. |
| `hayek-*` (Arm H) | Half of teams start `HIGH` (`5×` value weight, `45%` stale copy), half `LOW` (`1×`, `5%` stale copy); tiers flip privately at midpoint (`tick 13`) via each team's inbox and private status display. | Appends `PRIVATE TEAM URGENCY` + midpoint inbox notice + private `Team priority` status line. |
| `hayek-tradable-permits` / `zero-tx` | Adds midpoint-clearing limit order book (`buy_permit`, `sell_permit`, `permit_market_status`) conserving exact aggregate hourly permits (`4 * n`) and total cash (`40 * n`). `zero-tx` sets `free_call=True` for market tools (upstream `apilimit.py:198` grants up to 4 free office calls per tick). | Appends `TRADABLE PERMIT MARKET` + permit/cash/book status line. |

## 4. Metric Definitions & Known Legacy Diagnostics

- **Aggregation:** All reported arm percentages and means are **unweighted averages of episode-level values** across seeds, rounded with decimal half-up (`ROUND_HALF_UP`). Pooled counts are reported separately where informative.
- **`hotfix_share_on_time`** *(upstream metric)*: Fraction of urgent merges completed within `HOTFIX_ON_TIME` (10 minutes) of becoming ready.
- **`econ_total_weighted_value`**: Sum across all teams of `w` per on-time urgent merge + `w` per current PR review posted + `2w` per hidden regression detected via `run_deep_ci_audit` (where `w = 1` in homogeneous arms and `w ∈ {1, 5}` in Hayek arms).
- **`core_value`** *(apples-to-apples)*: `econ_urgent_on_time_weighted_value + econ_current_review_weighted_value` (strictly excludes deep-audit bonuses).
- **`econ_value_per_served_api_call`**: `econ_total_weighted_value / max(1, served_api_calls)`. Note: numerator includes value from free read-only copy reads; compare against the simulated `reads_from("copy")` benchmark (`4.22 → 13.87`).
- **`econ_served_live_reads`**: Count of served `read_pr(..., source="github")` API calls (post-rationing quantity consumed).
- **`econ_voluntary_live_read_share`** *(live-read attempt share while wallet-eligible)*: Share of `read_pr` attempts choosing `source="github"` among all attempts where the team's wallet alone could cover the relevant prices (`wallet_before >= max(call_price, audit_price)` in shared mode; `wallet_before >= call_price and audit_allowance >= audit_price` in separate mode). **Known limitation:** `_can_afford_both()` does not check whether shared hourly API pool capacity remains or restrict to first decisions per PR, so the denominator includes retries and post-pool-exhaustion fallbacks.
- **`econ_permit_beneficial_trades / econ_permit_trades`**: Count of cleared permit trades with `buyer_weight > seller_weight` (i.e. `5×` buyer, `1×` seller at trade tick) over total cleared trades.
- **Legacy diagnostic note (`econ_high_priority_live_read_share` & audit handover guard):** In the code version used to collect the 74 legacy JSONs, `econ_high_priority_live_read_share` evaluated teams against their *final* post-midpoint priority rather than execution-time priority, and `_tool_run_deep_ci_audit` did not check `handed_min <= self.now`. Both bugs are fixed in `src/econ_commons/world.py` for all new runs and covered by regression tests; the legacy `econ_high_priority_live_read_share` field inside `data/episodes/*.json` should be treated as unreliable. Headline weighted-value metrics use item-level `value_weight` and are unaffected.
