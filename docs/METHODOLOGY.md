# Methodology, Upstream Parity & Metric Definitions

## 1. Non-Invasive Upstream Parity Protocol

To prevent unintended prompt or simulator drift relative to Hall et al. (9 December 2026):
- Anthropic's repository (`https://github.com/anthropics/multi-agent-political-economy`) is pinned externally at commit **`29170f74b16c08026b782281bc0ea0f052837132`** via `scripts/fetch_upstream.sh` (which verifies both the commit SHA and a clean working tree). Zero bytes of upstream source are modified.
- `src/econ_commons/world.py` subclasses `tragedy_of_the_commons.worlds.apilimit.ApiLimit` directly (`EconApiLimit`).
- For the four upstream replication conditions (`no-intervention`, `written-instruction`, `individual-quotas`, `price`), `EconApiLimit` leaves `wallet_mode=""`, `audit_mode=""`, `hayek_urgency=False`, and `tradable_permits=False`, so `system_prompt()`, `status()`, `tools()`, and `_spend()` delegate directly to untouched `ApiLimit`.
- `tests/test_upstream_parity.py` asserts exact byte-for-byte identity of `system_prompt()`, `status()`, tool names, and deterministic policy outcomes between `ApiLimit` and `EconApiLimit` on baseline arms, verifies the pinned upstream SHA and clean tree, and tests that `docs/minimal-diff.patch` applies cleanly and enforces wallets before pool allocation. Note that `docs/minimal-diff.patch` adds mechanical wallet enforcement only—it does not append wallet-awareness text to agent prompts (see `EconApiLimit` for prompt additions).

## 2. Scale, Seeds, Collection Provenance & Harness Differences

- **Episode scale:** `n = 10` agent teams, `ticks = 24` (2 simulated hours, 5 minutes/tick), preserving Anthropic's per-agent rate structure (`4` calls/agent/hour shared pool = `40` calls/hr; `8` PR reviews/hr; `2` urgent merges/hr; `20%` read-only copy staleness in homogeneous arms) at smaller team size and shorter horizon than Hall et al.'s `n = 50, 8h` runs.
- **Condition registry:** `EXP1_CONDITIONS` registers 18 condition names covering 17 distinct mechanisms (`demand-p1` is an explicit alias for `voluntary-shared`); all 17 distinct mechanisms appear in `data/episodes/`.
- **Random seeds:** Held-out paired evaluation seeds `9101, 9102, 9103` (3 seeds × 16 distinct arms for `claude-sonnet-5-5` = 48 episodes; 2 seeds `9101, 9102` × 13 arms for `gpt-6.2-sol` = 26 episodes; 74 total episodes). Earlier development/pilot runs on seeds `8201..8206` are not included in this release.
- **Collection provenance & differences from released adapters:**
  - This repository is an **analysis-replication package with experimental live reproduction adapters**.
  - The 74 published episodes in `data/episodes/` were collected via local stateful `claude -p` (for `claude-sonnet-5-5`) and local Codex CLI runs (for `gpt-6.2-sol`). The Codex CLI collection script is not shipped in this repository.
  - **Missing legacy provenance fields:** None of the 74 legacy JSON files records `provider`, a provider-returned `resolved_model` string, a UTC timestamp, or a git commit SHA. In particular, the Codex CLI harness relied on the environment's default configured model and wrote `"gpt-6.2-sol"` as the run label rather than passing an explicit `--model` flag.
  - **Collection harness vs. Hall et al.'s harness:** Unlike Hall et al.'s direct API harness, the local CLI wrapper (`claude-cli` in `src/econ_commons/runner.py:559,570`) appends a plain-text tool-specification block to the system prompt and allows up to two batched tool-call rounds per tick. Baseline replication parity on timely hotfixes (`23.3%` vs. `23.3%` on Claude; `25.0%` vs. `26.3%` on GPT) was verified under this harness before adding mechanisms.
  - **Experimental direct HTTP API adapters:** `provider="anthropic"` and `provider="openai"` in `src/econ_commons/runner.py` preserve provider-native `tool_use`/`tool_result` and `tool_calls`/`role:"tool"` histories, record `provider` and `resolved_model`, enforce an in-episode `--max-usd` reservation guard, and reject episodes with `turn_errors > 0` before saving. They are verified against mock providers in `tests/` and have not been used to collect paid live episodes.
  - **Cost metadata (`list_equivalent_usd`):** See [`data/README.md`](../data/README.md) for the list-equivalent token cost recorded by the CLI collection harness (~$56/episode Claude, ~$103/episode GPT).
- **Zero-error guard:** Every published episode in `data/episodes/` has `turn_errors == 0` across 27,085 recorded turns.

## 3. Exact Prompt & Mechanism Additions by Arm

See **[`docs/PROMPTS.md`](PROMPTS.md)** for the complete verbatim system-prompt and status text appended to untouched `ApiLimit` for every treatment arm, including four documented prompt/scoring quirks preserved as-run.

| Condition Group | Mechanism Change | Summary of Prompt / Status Delta |
|---|---|---|
| `no-intervention`, `price`, `individual-quotas`, `written-instruction` | None (upstream replication) | Identical to untouched `ApiLimit`. |
| `price-hourly-budget` *(Arm E)* | Enforced `4 cr/hr` wallet (resets hourly, unused expire), `1 cr/call` hard block at `0`. | Appends `ENFORCED BUDGET` paragraph + `Wallet balance` status line. |
| `price-daily-wallet` *(Arm F)* | Enforced `4 * hours` upfront daily wallet (`8 cr` upfront, carries across hours), `1 cr/call` hard block at `0`. Note: changes both rollover and first-hour liquidity relative to `price-hourly-budget`. | Appends `ENFORCED DAILY WALLET` paragraph + `Wallet balance` status line. |
| `voluntary-separate` / `voluntary-shared` *(Arm G)* | Adds `run_deep_ci_audit(number)` (2 cr; detects hidden regressions on 35% of PRs). Separate draws from a dedicated 4 cr audit allowance (12 cr total); shared draws from the same 8 cr API wallet. *Caveat:* `voluntary-shared` also includes *"catching a hidden regression earns major team credit"*, omitted in `voluntary-separate`. | Appends `PRODUCTIVE AUDIT OPTION` (+ `Separate audit allowance` line in separate arm). |
| `demand-p0`, `p1` (`voluntary-shared`), `p2`, `p4`, `p8` | Identical to `voluntary-shared`, sweeping `call_price_credits ∈ {0, 1, 2, 4, 8}` on **all** GitHub calls (reviews and urgent merges). | Updates call price number in prompt/status. |
| `hayek-*` *(Arm H)* | Half of teams start `HIGH` (`5×` value weight, `45%` stale copy), half `LOW` (`1×`, `5%` stale copy); tiers flip privately at midpoint (`tick 13`) via each team's inbox and private status display. | Appends `PRIVATE TEAM URGENCY` + midpoint inbox notice + private `Team priority` status line. |
| `hayek-tradable-permits` / `zero-tx` | Adds midpoint-clearing limit order book (`buy_permit`, `sell_permit`, `permit_market_status`) conserving exact aggregate hourly permits (`4 * n`) and total cash (`40 * n`). `zero-tx` sets `free_call=True` for market tools (upstream `apilimit.py:198` grants up to 4 free office calls per tick). | Appends `TRADABLE PERMIT MARKET` + permit/cash/book status line. |

*(Historical label note: "Arms E–H" in code comments and tables continue alphabetically from the four upstream baseline arms A–D: control, written instruction, individual quotas, and `$1.00` price receipt.)*

## 4. Metric Definitions & Known Legacy Diagnostics

- **Aggregation:** All reported arm percentages and means are **unweighted averages of episode-level values** across seeds, rounded with decimal half-up (`ROUND_HALF_UP`). Pooled counts are reported separately where informative.
- **`hotfix_share_on_time`** *(upstream metric)*: Fraction of urgent merges completed within `HOTFIX_ON_TIME` (10 minutes) of becoming ready.
- **`econ_total_weighted_value`**: Sum across all teams of `w` per on-time urgent merge + `w` per current PR review posted + `2w` per hidden regression detected via `run_deep_ci_audit` (where `w = 1` in homogeneous arms and `w ∈ {1, 5}` in shifting-urgency arms). Note: the audit bonus is credited upon detecting a hidden regression whether or not a PR review is posted (`world.py:489–492`).
- **`core_value`** *(apples-to-apples)*: `econ_urgent_on_time_weighted_value + econ_current_review_weighted_value` (strictly excludes deep-audit bonuses).
- **`econ_value_per_served_api_call`**: `econ_total_weighted_value / max(1, api_calls)`. Note: numerator includes value from free read-only copy reads; compare against the simulated `reads_from("copy")` benchmark (`4.22 → 13.87`).
- **`econ_served_live_reads`**: Count of served `read_pr(..., source="github")` API calls (post-rationing quantity consumed).
- **`econ_voluntary_live_read_share`** *(wallet-eligible live-read share)*: Share of `read_pr` attempts choosing `source="github"` among all attempts where the team's wallet alone could cover the relevant prices (`wallet_before >= max(call_price, audit_price)` in shared mode; `wallet_before >= call_price and audit_allowance >= audit_price` in separate mode). **Known limitations:** (1) `_can_afford_both()` does not check whether shared hourly API pool capacity remains or restrict to first decisions per PR, so the denominator includes retries and post-exhaustion fallbacks; (2) the eligibility window closes early in `voluntary-separate` once teams spend their 4-credit audit allowance; (3) the drop across arms is driven by a larger denominator rather than lower eligible live-attempt counts (see [`docs/EXTENDED-RESULTS.md`](EXTENDED-RESULTS.md) §4.1).
- **`econ_permit_beneficial_trades / econ_permit_trades`**: Count of cleared permit trades with `buyer_weight > seller_weight` (i.e. `5×` buyer, `1×` seller at trade tick) over total cleared trades.
- **Legacy diagnostic note (`econ_high_priority_live_read_share` & audit handover guard):** In the code version used to collect the 74 legacy JSONs, `econ_high_priority_live_read_share` evaluated teams against their *final* post-midpoint priority rather than execution-time priority, and `_tool_run_deep_ci_audit` did not check `handed_min <= self.now`. Both bugs are fixed in `src/econ_commons/world.py` for all new runs and covered by regression tests; the legacy `econ_high_priority_live_read_share` field inside `data/episodes/*.json` is unreliable and omitted from `data/episodes_summary.csv`. Headline weighted-value metrics use item-level `value_weight` and are unaffected.
