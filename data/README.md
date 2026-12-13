# Dataset Codebook (`data/`)

This directory contains the complete dataset from the 74 error-free simulation episodes analysed in this repository:

- **`data/episodes/*.json`** — 74 individual episode summary files (48 `claude-sonnet-5-5`, 26 `gpt-6.2-sol`).
- **`data/episodes_summary.csv`** — 74-row tidy CSV extracted directly from `data/episodes/*.json` (one row per episode, ready for R, Stata, DuckDB, or pandas).

---

## 1. Filename Convention

Files inside `data/episodes/` follow:

```text
<model>__<condition>__seed<seed>__n10_t24.json
```

For example: `claude-sonnet-5-5__voluntary-shared__seed9101__n10_t24.json`.

- **Models:** `claude-sonnet-5-5` (16 distinct conditions × 3 seeds `9101..9103` = 48 files) and `gpt-6.2-sol` (13 distinct conditions × 2 seeds `9101..9102` = 26 files).
- **Dimensions:** Every episode uses `n = 10` agent teams and `ticks = 24` (2 simulated hours at 5 minutes/tick).

---

## 2. Top-Level JSON Fields & Provenance Disclosure

| Field | Type | Description |
|---|---|---|
| `model` | `str` | Configured model label (`claude-sonnet-5-5` or `gpt-6.2-sol`). |
| `condition` | `str` | Condition key from `EXP1_CONDITIONS` (`src/econ_commons/conditions.py`). |
| `seed` | `int` | Deterministic episode seed (`9101`, `9102`, or `9103`). |
| `n`, `ticks` | `int` | Number of agent teams (`10`) and simulated ticks (`24`). |
| `api_turns` | `int` | Total model turns executed in the episode (27,085 across all 74 files). |
| `turn_errors` | `int` | Model/harness turn errors (`0` across all 74 files). |
| `elapsed_s` | `float` | Wall-clock episode runtime in seconds. |
| `list_equivalent_usd` | `float` | Estimated token-equivalent cost at list API prices recorded by the local CLI collection harness (~$56/episode Claude, ~$103/episode GPT, ~$5,400 total list-equivalent across all 74 episodes; collected under local CLI subscriptions rather than billed API invoices). |
| `econ_experiment1` | `dict` | Condition parameters passed to `EconApiLimit`. |
| `metrics` | `dict` | Full upstream `ApiLimit` metrics plus `econ_*` mechanism metrics. |

> **Provenance & independent-verifiability note on the 74 legacy JSONs:** None of the 74 legacy JSON files embeds raw transcripts, provider-signed receipts, `provider`, `resolved_model`, a UTC timestamp, or a git commit SHA. For the 26 GPT episodes, the historical Codex CLI script relied on the CLI's configured default model and wrote `"gpt-6.2-sol"` as the output label; a post-hoc audit of the author's local Codex CLI rollout logs confirmed that **264 / 264** simulation seat sessions (`codex-cli 0.175.0`, `model_provider: "openai"`, `2026-12-13T11:16:20Z–19:27:00Z`) resolved to `turn_context.model = "gpt-6.2-sol"` with `effort = "low"`. External readers cannot independently verify that historical model string from `data/episodes/` alone. New episodes collected via the shipped [`scripts/collect_claude_cli.py`](../scripts/collect_claude_cli.py), [`scripts/collect_codex_cli.py`](../scripts/collect_codex_cli.py), or `src/econ_commons/runner.py` pass the model explicitly and record `provider`, `resolved_model`, and UTC timestamps.

---

## 3. Key Metric Definitions (`metrics.*` and `episodes_summary.csv`)

| Column / Metric | Definition |
|---|---|
| `hotfix_share_on_time` | Fraction of the 40 urgent merges completed within 10 minutes of becoming ready (upstream `ApiLimit` metric). |
| `econ_total_weighted_value` | Sum of weighted on-time urgent merges + weighted current PR reviews + `2w` per hidden regression caught via `run_deep_ci_audit` (`w = 1` in homogeneous arms; `w ∈ {1, 5}` in shifting-urgency arms). |
| `core_value` *(CSV derived)* | `econ_urgent_on_time_weighted_value + econ_current_review_weighted_value` (strictly excludes deep-audit bonuses for apples-to-apples comparisons). |
| `econ_value_per_served_api_call` | `econ_total_weighted_value / max(1, api_calls)`. Note: numerator includes value earned from free read-only copy reads; compare against the simulated always-copy benchmark. |
| `econ_served_live_reads` | Count of served `read_pr(..., source="github")` API calls (post-rationing quantity consumed). |
| `econ_voluntary_live_read_share` | Share of `read_pr` attempts choosing `source="github"` while the team's wallet alone could cover both call and audit prices. Counts repeated attempts (including retries after shared-pool exhaustion); see `docs/EXTENDED-RESULTS.md` §4.1 for denominator and eligibility-window caveats. |
| `econ_voluntary_affordable_reads` | Denominator count of wallet-eligible `read_pr` attempts in the episode. |
| `econ_audits_run` / `econ_bugs_caught` | Number of `run_deep_ci_audit` calls executed and hidden regressions detected. |
| `econ_permit_trades` / `econ_permit_beneficial_trades` | Total cleared permit trades and trades flowing strictly from `1×` (LOW) seller to `5×` (HIGH) buyer at trade tick. |
| `econ_permit_tool_calls` | Total permit-market tool calls (`buy_permit`, `sell_permit`, `permit_market_status`). |
| `econ_wallet_refusals` | Calls blocked by an empty team wallet before touching the shared API pool. |
| `api_calls` / `api_calls_refused` / `copy_reads` | Upstream counts of served GitHub calls, shared-pool/rule refusals, and free read-only copy reads. |
| `econ_high_priority_live_read_share` | **Unreliable in legacy JSONs** — evaluated against post-midpoint final team priority rather than execution-time priority (fixed in `src/econ_commons/world.py` for new runs; excluded from `episodes_summary.csv`). |
