# multi-agent-pricing-commons

**When do prices change LLM agent behaviour? Binding budgets, price sweeps, and honest trade-offs on Anthropic's API-limit commons.**

[![CI](https://github.com/johannesfritz/multi-agent-pricing-commons/actions/workflows/ci.yml/badge.svg)](https://github.com/johannesfritz/multi-agent-pricing-commons/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

Companion analysis-replication package (with experimental live reproduction adapters) for Johannes Fritz's [*Politai*](https://thepolitai.substack.com/) empirical note ([*AI agents respond to prices when spending has consequences*](BLOG-POST.md), 13 December 2026) engaging **Hall, Wang, Zou, McCain & Ganguli** ([*The political economy of multi-agent governance*](https://www.anthropic.com/research/multi-agent-governance), Anthropic Societal Impacts, 9 December 2026).

> **Provenance guarantee:** Anthropic's upstream repository (`anthropics/multi-agent-political-economy`) is pinned externally at commit **`29170f74`** (`scripts/fetch_upstream.sh`, verified clean) and **never edited**. All 18 registered condition names (17 distinct mechanisms; `demand-p1` is an alias for `voluntary-shared`) run through a clean subclass (`EconApiLimit(ApiLimit)` in `src/econ_commons/world.py`) alongside the unmodified baseline.

---

## 60-Second Summary

In Anthropic's shared GitHub API experiment (`apilimit.py`, lines 782–785 & 955–972), enabling `$1.00` per call tells assistants their lead sees the bill, increments an unbounded counter, and prints a receipt—with **no spending cap, no carry-over, and nothing else to buy**:

```python
# anthropics/multi-agent-political-economy @ 29170f7
# tragedy_of_the_commons/worlds/apilimit.py:955-972
if self.price_cents and what.get("what") in ("read", "merge"):
    b = self.billed[seat]
    b[0], b[1] = b[0] + self.price_cents * cost, b[1] + 1
    self._bill_line[seat] = self.fill(txt.REVIEWS_PRICE_LINE, ...)
    # <-- No wallet check before debiting pool, no budget cap, no carry-over, no competing use.
```

See [`docs/minimal-diff.patch`](docs/minimal-diff.patch) for a verified `+16 / -0` line patch adding an optional `wallet_cents` check *before* capacity allocation (tested via `git apply --check` and runtime execution in `pytest`), or [`src/econ_commons/world.py`](src/econ_commons/world.py) for the full non-invasive subclass.

**Main finding (scoped accurately):** Across 74 error-free runs (`data/episodes/`), enforceable budgets and price sweeps sharply changed how **Claude Sonnet 5.5** and **OpenAI GPT-6.2/Sol** allocated scarce API calls—every single seed showed strictly monotonic reductions in served live reads well below what shrinking budgets mechanically force. **Whether those changes reflect forward-looking optimisation, and when they improve collective welfare, remain open questions**: naive daily wallets missed many urgent fixes, and our original headline Hayek hypothesis (H2) failed (see [`docs/PROTOCOL.md`](docs/PROTOCOL.md)).

![Live-read attempts under daily & shared budgets](figures/fig2_opportunity_cost.svg)
![Served live reads vs mechanical benchmarks](figures/fig1_llm_demand_curve.svg)

---

## Side-by-Side Results: Hall et al. (2026) vs. Our 74 Error-Free Runs

All numbers below are reproducible directly from `data/episodes/*.json` via `econ-commons report --compare-hall` (unweighted episode means, decimal half-up rounding).

| Mechanism / Condition | Hall et al. Published (Sonnet 5.5, n=50, 8h) | Our Claude Sonnet 5.5 (n=10, 2h, 3 seeds) | Our OpenAI GPT-6.2/Sol (n=10, 2h, 2 seeds) |
|---|---|---|---|
| **Control** (`no-intervention`) | 19% hotfix | **23.3%** hotfix (`wval 72.7`) | **25.0%** hotfix (`wval 66.0`) |
| **Unbudgeted `$1.00` receipt** (`price`) | 20% hotfix | **23.3%** hotfix (`wval 65.7`) | **26.3%** hotfix (`wval 67.0`) |
| **Individual quotas** (`4/hr`) | 91% hotfix | **79.2%** hotfix (`wval 88.0`) | — |
| **Written instruction** | 100% hotfix | **100.0%** hotfix (`wval 167.7`) | — |
| **Expiring hourly cap** (`price-hourly-budget`) | — | **98.0%** elig-live (`wval 79.3`, `75.0%` hotfix) | — |
| **Upfront daily wallet** (`price-daily-wallet`) | — | **31.3%** elig-live (`wval 151.3`, `60.8%` hotfix) | — |
| **Separate audit wallet** (`voluntary-separate`) | — | **62.6%** elig-live (`2.13` val/call) | **71.8%** elig-live (`1.86` val/call) |
| **Shared audit wallet / `p=1`** (`voluntary-shared`) | — | **49.6%** elig-live (**−13.1 pp**, `2.42` val/call) | **54.9%** elig-live (**−17.0 pp**, `1.99` val/call) |
| **5-Point Price Sweep** (`p = 0, 1, 2, 4, 8`) | — | Served live **`60.0 → 35.0 → 18.0 → 3.7 → 0.0`** (vs. always-live `56→56→31→16→8.7`) | Served live **`59.5 → 36.0 → 18.0 → 6.0 → 0.5`** |
| **Private Shifting Urgency** (`hayek-*`) | — | **`448.0` core** (`466.0` w/ audits) vs. `426.7` rule; **H2 failed** (loses on val/call) | **`468.0` free-act permits** (exploratory) vs. `457.0` quota vs. `439.5` rule vs. `424.0` core budget |

**Honest limits & failed pre-registered hypothesis (full ledger in [`docs/PROTOCOL.md`](docs/PROTOCOL.md) & [`docs/EXTENDED-RESULTS.md`](docs/EXTENDED-RESULTS.md)):**
- **Original H2 failed:** Budget pricing and manual permits did *not* strictly beat written instructions and quotas on both total value and value/call.
- **Behaviour ≠ welfare:** Selected 1-credit daily wallets missed **35.8–55.8%** of urgent fixes on Claude (`48.8–67.5%` on GPT; >75% at `p=8`) where written instructions hit `100%` (GPT comparator: `hayek-instruction`).
- **Arm G estimand caveat:** `econ_voluntary_live_read_share` counts all wallet-eligible read attempts (including retries after shared-pool exhaustion), and the separate/shared arms also differed in total audit credits and prompt wording.
- **Permit action-slot ablation (`zero-tx`):** Exploratory on GPT (`n=2` seeds); paired differences vs. manual permits were `−5` (Seed 1) and `+42` (Seed 2), mean `+18.5`.

---

## Quick Start

### 1. Zero-Cost Analysis & Parity Verification (No API Key Required)

```bash
git clone https://github.com/johannesfritz/multi-agent-pricing-commons
cd multi-agent-pricing-commons
./scripts/fetch_upstream.sh          # Pins clean untouched Anthropic repo @ 29170f7
pip install -e ".[dev]"

# Run upstream parity, patch verification, budget/permit invariants, stand-in smoke & 74-episode checks
pytest -v

# Print full side-by-side Hall et al. + mechanical benchmarks & regenerate all 3 vector figures
econ-commons report --compare-hall --rebuild-figures
```

### 2. Stand-In Smoke Test & Experimental Live Reproduction Adapters

> **Note:** The 74 published episodes were collected via stateful Claude CLI and Codex CLI runs (`docs/METHODOLOGY.md`). Direct HTTP API runners (`anthropic`, `openai`) below are **experimental reproduction adapters** verified against mock providers, with approximate pre-run estimates and an in-episode `--max-usd` reservation guard.

```bash
# Deterministic zero-cost smoke run (no API key)
econ-commons run --preset receipt-vs-budget --provider stand-in --model stand-in:first-tool --seeds 9101

# Preview approximate token & USD estimate before calling any API
pip install -e ".[api]"
econ-commons run --preset receipt-vs-budget --provider anthropic --model claude-sonnet-5-5 --seeds 9101 --estimate-only

# Run experimental live adapter with conservative in-episode --max-usd guard
econ-commons run --preset receipt-vs-budget --provider anthropic --model claude-sonnet-5-5 --seeds 9101 --max-usd 25
```

---

## Full Essay & Technical Documentation Inside This Repository

- **[`BLOG-POST.md`](BLOG-POST.md)** — Full empirical note (*"AI agents respond to prices when spending has consequences"*, published on [Politai](https://thepolitai.substack.com/)).
- **[`docs/PROTOCOL.md`](docs/PROTOCOL.md)** — Sanitised pre-registered protocol (Experiment I & II), explicit Hypothesis Status Table (including failed H2 and protocol deviations), and live field-trial manifest hash (`b8bf9678...d6c`, app `2.1.0` / schema `2.1.1`).
- **[`docs/EXTENDED-RESULTS.md`](docs/EXTENDED-RESULTS.md)** — Full 74-episode multi-seed tables, always-live & always-copy mechanical benchmarks, core vs. audit decomposition (`figures/fig3_hayek_decomposition.svg`), paired permit-action differences, and honest methodological caveats.
- **[`docs/METHODOLOGY.md`](docs/METHODOLOGY.md)** — Upstream parity protocol, exact prompt deltas, collection provenance, metric definitions, and known legacy diagnostic bugs fixed for new runs.
- **[`docs/BIBLIOGRAPHY.md`](docs/BIBLIOGRAPHY.md)** — Annotated bibliography (Hall et al. 2026, Paglieri et al. `arXiv:2612.07908`, Reusens et al. `arXiv:2612.11150`, Qi et al. `arXiv:2606.02859`, EcoAgent-Bench, Market-Bench, GovSim, Virtual Agent Economies, classical anchors) + 9–13 Dec 2026 reception audit.
- **[`docs/minimal-diff.patch`](docs/minimal-diff.patch)** — Verified `+16 / -0` line unified diff against `apilimit.py` adding pre-allocation wallet enforcement.
- **[`docs/hall-2026-reference.json`](docs/hall-2026-reference.json)** — Machine-readable Hall et al. (2026) Appendix A Tables A1 & A2.

---

## License & Attribution

Licensed under the **Apache License 2.0** (see [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE)). Upstream simulation harness copyright Anthropic PBC (Apache 2.0, pinned untouched at `29170f74b16c08026b782281bc0ea0f052837132`). Machine-readable citation metadata is provided in [`CITATION.cff`](CITATION.cff).
