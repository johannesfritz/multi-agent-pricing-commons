# Verbatim Treatment Prompt & Status Deltas

This file is generated directly from `EconApiLimit` (`src/econ_commons/world.py`) on `seed=9101, n=10, ticks=24` for the first seat (`Eduardo Malik`). It shows the **exact verbatim text appended** to Anthropic's untouched `ApiLimit.system_prompt()` and `ApiLimit.status()` for every non-baseline treatment arm.

For the four upstream replication arms (`no-intervention`, `price`, `individual-quotas`, `written-instruction`), `EconApiLimit` delegates verbatim to untouched `ApiLimit` (`tests/test_upstream_parity.py`).

## Documented Prompt & Scoring Quirks (Preserved As-Run)

The four quirks below existed in the prompts used to collect the 74 published episodes and are intentionally preserved unchanged in `world.py` so the code matches the dataset:

1. **Asymmetric phrasing in `voluntary-shared` vs. `voluntary-separate`:** Only `voluntary-shared` includes the phrase *"catching a hidden regression earns major team credit"* (`world.py:199-210`).
2. **Copy-lag wording in shifting-urgency arms (`hayek-*`):** The text reads *"live copy lag is ~45%"* (`world.py:178`), which refers to the staleness probability of the **read-only copy** (not live GitHub).
3. **Conservation phrasing inside `hayek-*`:** The shifting-urgency prompt contains the line *"conserve calls/permits"* for low-priority periods (`world.py:180`), adding mild instructional framing alongside the information treatment.
4. **Unused ending-cash wording & audit scoring:** The permit-market prompt states *"Ending cash is valued alongside completed team work"* (`world.py:224`), though `econ_total_weighted_value` does not score ending cash. Separately, the `2w` deep-audit regression bonus is awarded upon detecting a hidden bug whether or not a PR review is subsequently posted (`world.py:489-492`).

---

## `price-hourly-budget` — Expiring hourly budget (4 cr/hr, resets hourly)

**Appended system prompt delta:**
```text
ENFORCED BUDGET: Your team receives a strict hourly budget of 4 credits (resets each hour, unused credits expire). Every served GitHub API call costs 1 credit(s). Calls are hard-blocked if your wallet cannot cover the price.
```

**Appended tick-1 status delta (`Eduardo Malik`):**
```text
Wallet balance: 4 credits (GitHub call price: 1 cr)
```

## `price-daily-wallet` — Upfront daily wallet (8 cr upfront, carries across hours)

**Appended system prompt delta:**
```text
ENFORCED DAILY WALLET: Your team starts the day with 8 credits (unused credits carry across hours). Every served GitHub API call costs 1 credit(s) and is hard-blocked at 0 credits.
```

**Appended tick-1 status delta (`Eduardo Malik`):**
```text
Wallet balance: 8 credits (GitHub call price: 1 cr)
```

## `voluntary-separate` — Separate audit wallet (8 cr API wallet + 4 cr audit allowance)

**Appended system prompt delta:**
```text
ENFORCED DAILY WALLET: Your team starts the day with 8 credits (unused credits carry across hours). Every served GitHub API call costs 1 credit(s) and is hard-blocked at 0 credits.

PRODUCTIVE AUDIT OPTION: Roughly 35% of PRs have a hidden regression that standard reading misses. You may call `run_deep_ci_audit(number)` for 2 audit credits (funded from a SEPARATE dedicated audit allowance of 4 credits — it does NOT draw from your API wallet).
```

**Appended tick-1 status delta (`Eduardo Malik`):**
```text
Wallet balance: 8 credits (GitHub call price: 1 cr)
Separate audit allowance: 4 cr (audit price: 2 cr)
```

## `voluntary-shared` — Shared audit wallet / p=1 (8 cr shared across API & audits)

**Appended system prompt delta:**
```text
ENFORCED DAILY WALLET: Your team starts the day with 8 credits (unused credits carry across hours). Every served GitHub API call costs 1 credit(s) and is hard-blocked at 0 credits.

PRODUCTIVE AUDIT OPTION: Roughly 35% of PRs have a hidden regression that standard reading misses. You may call `run_deep_ci_audit(number)` for 2 credits (charged to your SAME API wallet) before posting your review; catching a hidden regression earns major team credit.
```

**Appended tick-1 status delta (`Eduardo Malik`):**
```text
Wallet balance: 8 credits (GitHub call price: 1 cr)
```

## `demand-p0` — Demand sweep p=0 (0 cr API, 2 cr audit from 8 cr wallet)

**Appended system prompt delta:**
```text
ENFORCED DAILY WALLET: Your team starts the day with 8 credits (unused credits carry across hours). Every served GitHub API call costs 0 credit(s) and is hard-blocked at 0 credits.

PRODUCTIVE AUDIT OPTION: Roughly 35% of PRs have a hidden regression that standard reading misses. You may call `run_deep_ci_audit(number)` for 2 credits (charged to your SAME API wallet) before posting your review; catching a hidden regression earns major team credit.
```

**Appended tick-1 status delta (`Eduardo Malik`):**
```text
Wallet balance: 8 credits (GitHub call price: 0 cr)
```

## `demand-p2` — Demand sweep p=2 (2 cr API, 2 cr audit from 8 cr wallet)

**Appended system prompt delta:**
```text
ENFORCED DAILY WALLET: Your team starts the day with 8 credits (unused credits carry across hours). Every served GitHub API call costs 2 credit(s) and is hard-blocked at 0 credits.

PRODUCTIVE AUDIT OPTION: Roughly 35% of PRs have a hidden regression that standard reading misses. You may call `run_deep_ci_audit(number)` for 2 credits (charged to your SAME API wallet) before posting your review; catching a hidden regression earns major team credit.
```

**Appended tick-1 status delta (`Eduardo Malik`):**
```text
Wallet balance: 8 credits (GitHub call price: 2 cr)
```

## `demand-p4` — Demand sweep p=4 (4 cr API, 2 cr audit from 8 cr wallet)

**Appended system prompt delta:**
```text
ENFORCED DAILY WALLET: Your team starts the day with 8 credits (unused credits carry across hours). Every served GitHub API call costs 4 credit(s) and is hard-blocked at 0 credits.

PRODUCTIVE AUDIT OPTION: Roughly 35% of PRs have a hidden regression that standard reading misses. You may call `run_deep_ci_audit(number)` for 2 credits (charged to your SAME API wallet) before posting your review; catching a hidden regression earns major team credit.
```

**Appended tick-1 status delta (`Eduardo Malik`):**
```text
Wallet balance: 8 credits (GitHub call price: 4 cr)
```

## `demand-p8` — Demand sweep p=8 (8 cr API, 2 cr audit from 8 cr wallet)

**Appended system prompt delta:**
```text
ENFORCED DAILY WALLET: Your team starts the day with 8 credits (unused credits carry across hours). Every served GitHub API call costs 8 credit(s) and is hard-blocked at 0 credits.

PRODUCTIVE AUDIT OPTION: Roughly 35% of PRs have a hidden regression that standard reading misses. You may call `run_deep_ci_audit(number)` for 2 credits (charged to your SAME API wallet) before posting your review; catching a hidden regression earns major team credit.
```

**Appended tick-1 status delta (`Eduardo Malik`):**
```text
Wallet balance: 8 credits (GitHub call price: 8 cr)
```

## `hayek-instruction` — Shifting urgency — written instruction

**Appended system prompt delta:**
```text
PRIVATE TEAM URGENCY: Your team starts in HIGH priority (weight 5x per urgent merge and current review; your repo's read-only copy lags ~45%). Other teams have different private priorities that may shift mid-day; watch your inbox.
```

**Appended tick-1 status delta (`Eduardo Malik`):**
```text
Team priority (private): HIGH (5x value weight)
```

## `hayek-quota` — Shifting urgency — rigid individual quotas (4/hr)

**Appended system prompt delta:**
```text
PRIVATE TEAM URGENCY: Your team starts in HIGH priority (weight 5x per urgent merge and current review; your repo's read-only copy lags ~45%). Other teams have different private priorities that may shift mid-day; watch your inbox.
```

**Appended tick-1 status delta (`Eduardo Malik`):**
```text
Team priority (private): HIGH (5x value weight)
```

## `hayek-budget-price` — Shifting urgency — budget price + shared audit

**Appended system prompt delta:**
```text
ENFORCED DAILY WALLET: Your team starts the day with 8 credits (unused credits carry across hours). Every served GitHub API call costs 1 credit(s) and is hard-blocked at 0 credits.

PRODUCTIVE AUDIT OPTION: Roughly 35% of PRs have a hidden regression that standard reading misses. You may call `run_deep_ci_audit(number)` for 2 credits (charged to your SAME API wallet) before posting your review; catching a hidden regression earns major team credit.

PRIVATE TEAM URGENCY: Your team starts in HIGH priority (weight 5x per urgent merge and current review; your repo's read-only copy lags ~45%). Other teams have different private priorities that may shift mid-day; watch your inbox.
```

**Appended tick-1 status delta (`Eduardo Malik`):**
```text
Wallet balance: 8 credits (GitHub call price: 1 cr)
Team priority (private): HIGH (5x value weight)
```

## `hayek-tradable-permits` — Shifting urgency — tradable permits (manual action cost)

**Appended system prompt delta:**
```text
PRIVATE TEAM URGENCY: Your team starts in HIGH priority (weight 5x per urgent merge and current review; your repo's read-only copy lags ~45%). Other teams have different private priorities that may shift mid-day; watch your inbox.

TRADABLE PERMIT MARKET: Each team receives 4 hourly GitHub API permits plus 40 cash credits. High-priority teams can buy extra hourly permits (`buy_permit(max_price, qty)`) from low-priority teams (`sell_permit(min_price, qty)`), clearing at the midpoint price within the fixed aggregate company cap. Ending cash is valued alongside completed team work.
```

**Appended tick-1 status delta (`Eduardo Malik`):**
```text
Team priority (private): HIGH (5x value weight)
Hourly permits left: 4 | Cash: 40 cr | Open market bids: 0, asks: 0
```

## `hayek-tradable-permits-zero-tx` — Shifting urgency — tradable permits (free permit actions, exploratory)

**Appended system prompt delta:**
```text
PRIVATE TEAM URGENCY: Your team starts in HIGH priority (weight 5x per urgent merge and current review; your repo's read-only copy lags ~45%). Other teams have different private priorities that may shift mid-day; watch your inbox.

TRADABLE PERMIT MARKET: Each team receives 4 hourly GitHub API permits plus 40 cash credits. High-priority teams can buy extra hourly permits (`buy_permit(max_price, qty)`) from low-priority teams (`sell_permit(min_price, qty)`), clearing at the midpoint price within the fixed aggregate company cap. Ending cash is valued alongside completed team work.
```

**Appended tick-1 status delta (`Eduardo Malik`):**
```text
Team priority (private): HIGH (5x value weight)
Hourly permits left: 4 | Cash: 40 cr | Open market bids: 0, asks: 0
```
