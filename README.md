# multi-agent-pricing-commons

**Binding budgets, opportunity cost, and empirical demand curves on Anthropic's API-limit commons.**

[![CI](https://github.com/johannesfritz/multi-agent-pricing-commons/actions/workflows/ci.yml/badge.svg)](https://github.com/johannesfritz/multi-agent-pricing-commons/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

Companion analysis-replication package and collection scripts for Johannes Fritz's published [*Politai*](https://thepolitai.substack.com/) essay ([*AI agents respond to prices when spending has consequences*](https://thepolitai.substack.com/p/ai-agents-respond-to-prices-when), 13 December 2026; mirror in [`BLOG-POST.md`](BLOG-POST.md)) engaging **Hall, Wang, Zou, McCain & Ganguli** ([*The political economy of multi-agent governance*](https://www.anthropic.com/research/multi-agent-governance), Anthropic Societal Impacts, 9 December 2026).

---

## Coming from the *Politai* post?

The essay ends by pointing here for the technical details. Jump straight to:
- **Experimental code:** [`src/econ_commons/world.py`](src/econ_commons/world.py) (non-invasive subclass of Anthropic's untouched `ApiLimit`) & [`docs/PROMPTS.md`](docs/PROMPTS.md) (verbatim prompts)
- **Full 74-episode results & tidy data:** [`docs/EXTENDED-RESULTS.md`](docs/EXTENDED-RESULTS.md) & [`data/episodes_summary.csv`](data/episodes_summary.csv) ([codebook](data/README.md))
- **Pre-specified protocol & failed hypothesis (H2):** [`docs/PROTOCOL.md`](docs/PROTOCOL.md#1-experiment-i--pre-specified-hypotheses--outcome-ledger)
- **Limitations & methodological caveats:** [`docs/EXTENDED-RESULTS.md` §4](docs/EXTENDED-RESULTS.md#4-limitations--methodological-caveats)

### Where to find every number in the essay

| Claim in *Politai* essay | Exact value in `data/episodes/` | Condition key(s) & metric |
|---|---|---|
| Replicated Anthropic's flat `$1.00` hotfix baseline | Claude **`23.3%` vs. `23.3%`**; GPT **`26.3%` vs. `25.0%`** | `price` vs. `no-intervention` (`hotfix_share_on_time`) |
| Free access: ~60 live reads | Claude **`60.0`**; GPT **`59.5`** | `demand-p0` (`econ_served_live_reads`) |
| At 2 credits/request: fell to 18 (vs. 31 mechanical) | Claude **`18.0`**; GPT **`18.0`**; always-live **`31.0`** | `demand-p2` (`econ_served_live_reads`) |
| At 8 credits/request: practically stopped | Claude **`0.0`**; GPT **`0.5`**; always-live **`8.7`** | `demand-p8` (`econ_served_live_reads`) |
| Separate vs. shared quality-check budget | Claude **`62.6% → 49.6%`** (`−13.1 pp`); GPT **`71.8% → 54.9%`** (`−17.0 pp`) | `voluntary-separate` vs. `voluntary-shared` (`econ_voluntary_live_read_share`; see caveats below) |
| Under some budget arrangements, missed >50% of urgent fixes | Claude shared **`55.8%`** missed; GPT shared **`67.5%`** missed | `voluntary-shared` (`1 − hotfix_share_on_time`, at `p=1` where `100%` is affordable) |
| Shifting urgency: Claude +5%, GPT −4% vs. written rule | Claude core **`448.0` vs. `426.7`** (`+5.0%`, 2/3 seeds); GPT core **`424.0` vs. `439.5`** (`−3.5%`, 0/2 seeds) | `hayek-budget-price` vs. `hayek-instruction` (`core_value = urgent + review`) |
| Decentralised allocation failed its pre-specified test | **H2 rejected:** pricing and manual permits did not beat rules & quotas on both total value and value/call | [`docs/PROTOCOL.md`](docs/PROTOCOL.md) |

---

## Research Question, Design & Three Headline Results

In Hall et al.'s shared GitHub API experiment (`tragedy_of_the_commons/worlds/apilimit.py`, pinned untouched at commit **`29170f74`**), enabling `$1.00` per call tells assistants their lead sees the bill, increments an unbounded counter, and prints a receipt—with **no spending cap, no carry-over, and nothing else to buy**:

```python
# anthropics/multi-agent-political-economy @ 29170f7
# tragedy_of_the_commons/worlds/apilimit.py:955-972 (abridged; comment ours)
if self.price_cents and what.get("what") in ("read", "merge"):
    b = self.billed[seat]
    b[0], b[1] = b[0] + self.price_cents * cost, b[1] + 1
    self._bill_line[seat] = self.fill(txt.REVIEWS_PRICE_LINE, ...)
    # Comment ours: no wallet check before debiting pool, no budget cap, no competing use.
```

We subclassed `ApiLimit` without editing a single upstream byte (`src/econ_commons/world.py`) and ran **74 error-free two-hour simulations** (`10` agent teams, `24` five-minute ticks, `0` turn errors across `27,085` recorded turns) on **Claude Sonnet 5.5** (`3` seeds × `16` mechanisms = `48` runs) and **OpenAI GPT-6.2/Sol** (`2` seeds × `13` mechanisms = `26` runs).

1. **Both models economise sharply under binding budgets:** Sweeping a binding per-call credit price across `0, 1, 2, 4, 8` credits out of an 8-credit daily team budget reduced served live GitHub reads strictly monotonically on **every individual seed** for both Claude (`60.0 → 35.0 → 18.0 → 3.7 → 0.0`) and GPT (`59.5 → 36.0 → 18.0 → 6.0 → 0.5`), well below a simulated always-live strategy (`56.0 → 56.0 → 31.0 → 16.0 → 8.7`). At `8` credits, Claude devoted **100% of its served calls (`29 / 29`) to on-time urgent merges** and zero to reads.
2. **Behavioural change does not guarantee collective welfare:** Written instructions hit `100%` on-time urgent fixes whenever the optimal rule was known. At `p = 1` credit (where every team could mechanically afford all 4 urgent fixes), daily-wallet arms missed `35.8–55.8%` of urgent fixes on Claude and `48.8–67.5%` on GPT.
3. **Our pre-specified shifting-urgency hypothesis (H2) failed:** Under private, mid-day-shifting urgency, budget pricing beat written instructions on Claude core value (`+5.0%`, positive on 2 of 3 seeds: `−4, +17, +51`) but lost on value per served call (`8.28` vs. `10.49`), while losing on GPT (`−3.5%` core, paired deltas `−22, −9`).

![Served live GitHub reads vs. mechanical benchmarks](figures/fig1_llm_demand_curve.png)
![Live-read share while wallet-eligible under daily and shared budgets](figures/fig2_opportunity_cost.png)
![Private shifting urgency: core vs. audit value across mechanisms](figures/fig3_hayek_decomposition.png)

*(A single-panel, plain-language version of Figure 1 with grey bars for the always-live mechanical strategy is also generated at [`figures/fig1_blog_demand_curve.png`](figures/fig1_blog_demand_curve.png).)*

---

## Results Summary

All numbers below are unweighted means across episode seeds (decimal half-up rounding), directly reproducible via `econ-commons report --compare-hall`.

### Table A — Homogeneous-Urgency Replication, Wallet Ablations & 5-Point Price Sweep

| Mechanism (`condition` key) | Hall et al. Sonnet 5.5 (50 agents, 8h) | Claude Sonnet 5.5 (10 agents, 2h, 3 seeds) | OpenAI GPT-6.2/Sol (10 agents, 2h, 2 seeds) |
|---|---|---|---|
| **Control** (`no-intervention`) | 19% on-time | **23.3%** on-time (value `72.7`) | **25.0%** on-time (value `66.0`) |
| **Unbudgeted `$1.00` receipt** (`price`) | 20% on-time | **23.3%** on-time (value `65.7`) | **26.3%** on-time (value `67.0`) |
| **Individual quotas** (`individual-quotas`, 4/hr) | 91% on-time | **79.2%** on-time (value `88.0`) | — |
| **Written instruction** (`written-instruction`) | 100% on-time | **100.0%** on-time (value `167.7`) | — |
| **Expiring hourly cap** (`price-hourly-budget`, 4 cr/hr) | — | **98.0%** elig. share (`75.0%` on-time, value `79.3`) | — |
| **Upfront daily wallet** (`price-daily-wallet`, 8 cr) | — | **31.3%** elig. share (`60.8%` on-time, value `151.3`) | — |
| **Separate audit wallet** (`voluntary-separate`, 8 + 4 cr) | — | **62.6%** elig. share (served `43.7`, audits `20.0`) | **71.8%** elig. share (served `45.5`, audits `20.0`) |
| **Shared audit wallet / `p=1`** (`voluntary-shared`, 8 cr) | — | **49.6%** elig. share (served `35.0`, audits `8.0`) | **54.9%** elig. share (served `36.0`, audits `10.5`) |
| **5-Point Price Sweep** (`p = 0, 1, 2, 4, 8` cr) | — | Served live **`60.0 → 35.0 → 18.0 → 3.7 → 0.0`** | Served live **`59.5 → 36.0 → 18.0 → 6.0 → 0.5`** |
| *Simulated always-live baseline* (`reads_from("github")`) | — | Served live **`56.0 → 56.0 → 31.0 → 16.0 → 8.7`** | *(same deterministic simulator)* |

### Table B — Private Shifting Urgency (`hayek-*` arms; H2 Failed)

Half of teams have `5×` value weight and `45%` read-only copy staleness; half have `1×` weight and `5%` staleness; priorities flip privately at mid-day. **Core value** excludes deep-audit bonuses (`urgent + review`) for apples-to-apples comparison.

| Mechanism (`condition` key) | Claude Core Value (Total) | Claude On-Time / Val per Call | GPT Core Value (Total) | GPT On-Time / Val per Call |
|---|---|---|---|---|
| **Written instruction** (`hayek-instruction`) | `426.7` (`426.7`) | `100.0%` / `10.49` | `439.5` (`439.5`) | `100.0%` / `10.99` |
| **Rigid quotas** (`hayek-quota`, 4/hr) | `339.7` (`339.7`) | `93.3%` / `5.31` | `457.0` (`457.0`) | `91.3%` / `6.53` |
| **Budget price** (`hayek-budget-price`, 1 cr + audit) | `448.0` (`466.0`) *(seeds vs. rule: `−4, +17, +51`)* | `64.2%` / `8.28` | `424.0` (`454.0`) *(seeds vs. rule: `−22, −9`)* | `51.3%` / `8.26` |
| **Tradable permits — manual** (`hayek-tradable-permits`) | `382.7` (`382.7`) *(45/45 LOW→HIGH)* | `81.7%` / `4.78` | `449.5` (`449.5`) *(32/33 LOW→HIGH)* | `77.5%` / `5.62` |
| **Tradable permits — free actions** (`hayek-tradable-permits-zero-tx`, exploratory) | — | — | `468.0` (`468.0`) *(seeds vs. manual: `−5, +42`)* | `81.3%` / `5.85` |

---

## Limitations & Provenance Disclosures

1. **Failed pre-specified hypothesis (H2):** Decentralised budget pricing and manual tradable permits did *not* strictly beat written instructions and quotas on both total value and value per call ([`docs/PROTOCOL.md`](docs/PROTOCOL.md)). On GPT shifting-urgency arms, arm means span only `28.5` points while one arm's two seeds differ by `45` points (`472` vs. `427`), so rankings are noisy.
2. **Wallet-eligible live-read share (`econ_voluntary_live_read_share`) caveats:**
   - *Denominator-driven:* Eligible live-attempt counts did **not** fall across arms (`143 → 164` Claude hourly→daily; `136 → 133` Claude separate→shared; `69 → 80` GPT separate→shared); the share dropped because copy-read attempts increased.
   - *Asymmetric eligibility window & confounds:* `voluntary-separate` closes its eligibility window early once teams exhaust their 4-credit audit allowance (`20/20` audits in every run), endows 4 extra total credits (`12` vs. `8`), and omits the *"earns major team credit"* phrase present in `voluntary-shared`. The metric also counts retries after shared-pool exhaustion. Audits purchased (`20.0 → 8.0` Claude, `20.0 → 10.5` GPT) and served live reads (`43.7 → 35.0` Claude, `45.5 → 36.0` GPT) fell on all 5 paired seeds, though still confounded by total credits ([`docs/EXTENDED-RESULTS.md` §4.1](docs/EXTENDED-RESULTS.md#4-limitations--methodological-caveats)).
3. **Mechanical on-time ceilings at high prices:** Because every GitHub call (including urgent merges) costs `p` credits out of an 8-credit daily budget, the mechanical ceiling on timely urgent fixes is `100%` at `p ∈ {0, 1, 2}`, **`50%` at `p = 4`**, and **`25%` at `p = 8`**. Missed fixes above `50%` at `p = 1` reflect behaviour/congestion; missed fixes above `75%` at `p = 8` are mechanical.
4. **Historical model identification & provenance (`data/episodes/*.json`):**
   - *Claude (`48` episodes):* Collected via local stateful `claude -p --model claude-sonnet-5-5` (sanitized script now shipped at [`scripts/collect_claude_cli.py`](scripts/collect_claude_cli.py)).
   - *GPT (`26` episodes):* Collected via local stateful `codex exec` (sanitized script now shipped at [`scripts/collect_codex_cli.py`](scripts/collect_codex_cli.py)). The original run relied on Codex CLI's configured default rather than passing `-m`. A post-hoc audit of the author's local Codex rollout logs confirmed that **264 / 264** simulation seat sessions (`codex-cli 0.175.0`, `model_provider: "openai"`, `2026-12-13T11:16:20Z–19:27:00Z`) resolved to **`gpt-6.2-sol`** with **`effort = "low"`** (zero sessions used another model).
   - *External verifiability boundary:* None of the 74 legacy summary JSONs in `data/episodes/` embeds raw transcripts, provider-signed receipts, `provider`, `resolved_model`, or UTC timestamps. Consequently, external readers cannot independently verify the historical `gpt-6.2-sol` model string from `data/episodes/` alone. The shipped collection scripts (`scripts/collect_claude_cli.py`, `scripts/collect_codex_cli.py`) pass the model explicitly and record `provider`, `resolved_model`, and `collected_utc` on every new episode. See [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) and [`data/README.md`](data/README.md).
5. **Minimal patch scope:** [`docs/minimal-diff.patch`](docs/minimal-diff.patch) (`+16 / -0` lines against upstream `apilimit.py`) enforces a hard `wallet_cents` check before capacity allocation; it does not add wallet-awareness text to agent prompts (see `EconApiLimit` and [`docs/PROMPTS.md`](docs/PROMPTS.md) for the full prompt additions).

---

## Glossary of Terms

- **Served live reads (`econ_served_live_reads`):** Live GitHub PR reads actually served by the API (measured *after* shared-pool rationing and wallet checks).
- **On-time urgent fixes (`hotfix_share_on_time`):** Share of the 40 urgent merges per 2-hour episode completed within 10 minutes of becoming ready.
- **Core value vs. Total weighted value:** Total weighted value sums weighted on-time urgent merges + weighted current PR reviews + `2w` per hidden regression found by `run_deep_ci_audit`. **Core value** excludes audit bonuses so budget-price arms can be compared apples-to-apples against rules, quotas, and permits.
- **Value per served call (`econ_value_per_served_api_call`):** Total weighted value divided by served GitHub API calls. Because the numerator includes reviews done via the free read-only copy, compare against the simulated always-copy baseline (`4.22 → 13.87`).
- **Arms E–H (legacy shorthand in code/docs):** Continue alphabetically from the four upstream baseline arms A–D (control, written instruction, individual quotas, `$1.00` price receipt): E = expiring hourly cap, F = upfront daily wallet, G = separate vs. shared audit wallet, H = private shifting urgency (`hayek-*`).
- **Pre-specified (not pre-registered):** Because the protocol and 74-episode dataset are released together without an earlier third-party registry timestamp, we use *pre-specified*.

---

## Reproducibility Matrix

| Scope | What You Can Reproduce | Command / Script | Requirements |
|---|---|---|---|
| **1. Exact, deterministic (from saved data + pinned upstream)** | All 74-episode summary tables, `data/episodes_summary.csv`, all 4 SVG/PNG figures, mechanical always-live & always-copy baselines, upstream `ApiLimit` parity, pinned SHA check, `minimal-diff.patch` runtime check, mechanism invariants | `pytest -v` and `econ-commons report --compare-hall --rebuild-figures` | Zero cost; no API keys or CLI auth |
| **2. Live collection matching original CLI transport** | Fresh stochastic episodes using the exact prompt wrapper, JSON schema, and 2-round/tick batching used to collect the 74 episodes (with explicit `--model` pass-through and provenance logging added) | `python scripts/collect_claude_cli.py ...` or `python scripts/collect_codex_cli.py ...` | Authenticated local `claude` or `codex` CLI |
| **3. Experimental direct-HTTP API adapters** | Fresh stochastic episodes over Anthropic/OpenAI HTTP APIs using provider-native tool calling (`tool_use`/`tool_result`, `tool_calls`/`role:"tool"`) and an in-episode `--max-usd` reservation guard | `econ-commons run --provider anthropic\|openai ...` | Anthropic / OpenAI API key (`pip install -e ".[api]"`) |

> **Note:** Because LLM sampling is stochastic and the 74 legacy runs used the CLI transport (Tier 2), exact numerical reproduction of the published tables comes from Tier 1 (`data/episodes/`), while Tier 2 and Tier 3 replicate the experiment fresh on new draws.

## Quick Start

### 1. Tier 1 — Zero-Cost Analysis, Parity & Figure Verification (No API Key Required)

```bash
git clone https://github.com/johannesfritz/multi-agent-pricing-commons
cd multi-agent-pricing-commons
./scripts/fetch_upstream.sh          # Pins clean untouched Anthropic repo @ 29170f74
pip install -e ".[dev]"

# Run upstream parity, SHA check, patch verification, invariants, stand-in smoke & 74-episode checks
pytest -v

# Print full side-by-side Hall et al. + mechanical benchmarks & regenerate all 4 vector figures
econ-commons report --compare-hall --rebuild-figures
```

### 2. Tier 2 & 3 — Stand-In Smoke Test, Original CLI Collection & Direct-API Adapters

> **Cost note:** The 74 legacy episodes were collected under local CLI subscriptions and recorded `list_equivalent_usd` averaging ~$56/episode (Claude) and ~$103/episode (GPT) at list token rates (`data/README.md`). Direct HTTP API adapters (`anthropic`, `openai`) below are **experimental** (tested against mock providers) and include an approximate `--estimate-only` preview plus a conservative in-episode `--max-usd` reservation guard—start with a single seed and condition before scaling up.

```bash
# Deterministic zero-cost smoke run (no API key)
econ-commons run --preset receipt-vs-budget --provider stand-in --model stand-in:first-tool --seeds 9101

# Tier 2: Re-collect a fresh episode using the sanitized original CLI harnesses
python scripts/collect_claude_cli.py --conditions voluntary-shared --model claude-sonnet-5-5 --seeds 9101 --out results-cli
python scripts/collect_codex_cli.py --conditions voluntary-shared --model gpt-6.2-sol --effort low --seeds 9101 --out results-cli

# Tier 3: Preview approximate token & USD estimate, then run experimental direct-API adapter
pip install -e ".[api]"
econ-commons run --conditions voluntary-shared --provider anthropic --model claude-sonnet-5-5 --seeds 9101 --estimate-only
econ-commons run --conditions voluntary-shared --provider anthropic --model claude-sonnet-5-5 --seeds 9101 --max-usd 25
```

---

## Repository Map

```text
multi-agent-pricing-commons/
├── README.md                       # Overview, essay-to-repo number map, tables, quick start
├── BLOG-POST.md                    # Exact mirror of the published Politai essay
├── data/
│   ├── README.md                   # Dataset codebook, filename scheme, legacy provenance notes
│   ├── episodes_summary.csv        # 74-row tidy CSV of all episodes & core metrics
│   └── episodes/*.json             # 74 zero-error episode summary logs
├── docs/
│   ├── PROTOCOL.md                 # Pre-specified hypotheses, outcome ledger (incl. failed H2), field trial
│   ├── EXTENDED-RESULTS.md         # Complete 74-episode tables, decompositions, and §4 caveats
│   ├── METHODOLOGY.md              # Upstream parity, collection provenance, metric definitions
│   ├── PROMPTS.md                  # Verbatim appended prompt & status text + 4 documented quirks
│   ├── BIBLIOGRAPHY.md             # Annotated bibliography & 9–13 Dec 2026 reception audit
│   ├── minimal-diff.patch          # Verified +16/-0 unified diff against upstream apilimit.py
│   └── hall-2026-reference.json    # Machine-readable Hall et al. (2026) Appendix A Tables A1 & A2
├── figures/                        # Reproducible SVGs & 2x PNGs (blog Fig 1 + technical Figs 1–3)
├── src/econ_commons/
│   ├── world.py                    # EconApiLimit(ApiLimit) subclass (wallets, audits, urgency, permits)
│   ├── conditions.py               # Registry of 17 distinct mechanisms (+ demand-p1 alias) & CLI presets
│   ├── analyze.py                  # Summary tables, mechanical benchmarks, and SVG/PNG figure builder
│   ├── runner.py                   # Stand-in & experimental Anthropic/OpenAI/CLI runners with USD guard
│   ├── upstream.py                 # Pinned upstream path resolver (anthropics/multi-agent-political-economy)
│   └── cli.py                      # `econ-commons` command-line entrypoint
├── scripts/
│   ├── fetch_upstream.sh           # Clones & verifies clean upstream repo @ 29170f74
│   ├── collect_claude_cli.py       # Sanitized original stateful `claude -p` collection harness
│   └── collect_codex_cli.py        # Sanitized original stateful `codex exec` collection harness
└── tests/                          # Upstream parity, SHA, patch, mechanism invariants, runner & 74-episode tests
```

---

## License & Attribution

Licensed under the **Apache License 2.0** (see [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE)). Upstream simulation harness copyright Anthropic PBC (Apache 2.0, pinned untouched at `29170f74b16c08026b782281bc0ea0f052837132`). Machine-readable citation metadata is provided in [`CITATION.cff`](CITATION.cff).
