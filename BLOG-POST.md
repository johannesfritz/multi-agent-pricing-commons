# AI agents respond to prices when spending has consequences

### An experimental extension of Anthropic's research on multi-agent governance

*13 December 2026, Johannes Fritz — published on [Politai](https://thepolitai.substack.com/)*

> Four days ago, Anthropic found that charging AI agents a dollar per API call did little to protect urgent software fixes. I reproduced that result with Anthropic and OpenAI models, then gave agents an enforceable credit allowance and competing uses for it.
>
> Both models changed how they spent. Neither reliably protected urgent work.
>
> Existing models respond strongly to budget-constrained prices without extra training—though whether they optimise forward-lookingly, and when pricing improves welfare, remain open questions.

---

Andrew Hall and colleagues at Anthropic deserve credit for grounding [multi-agent governance](https://www.anthropic.com/research/multi-agent-governance) in telemetry, releasing their code, and noting clear caveats: their pricing tests were "more limited", agents "lacked information about what the money meant to their teams", and their winning rule required knowing the optimal policy. Still, their conclusion poses a pivotal question: if incentives are mostly set in training, fixing collective failures becomes *"a question for model developers as much as for the people who set the rules under which agents operate."*

In *Rule proliferation*, charging three of nine daily actions to add a rule—crowding out warehouse orders—was one of their most effective anti-bloat levers on Sonnet and Opus. Where a cost forced a trade-off, Claude responded.

In the shared-API world, `$1.00` forced no mechanical trade-off. Agents were told their lead saw the bill—and Anthropic's Sonnet current reviews rose from 31% to 41%—yet `apilimit.py` (lines 955–972) only increments a counter and prints a receipt, with no cap, carry-over, or competing purchase. Leaving their simulator unchanged, I extended it via a subclass and reproduced that flat hotfix baseline on Claude Sonnet 5.5 (23% vs. 23% control, three seeds) and OpenAI GPT-6.2/Sol (26% vs. 25%, two seeds).

Agents review pull requests using either a live GitHub call (accurate, draining a shared pool) or a free cached copy (occasionally stale); weighted value scores timely urgent merges plus accurate reviews. Across 74 error-free runs (three Claude seeds, two GPT seeds per arm), two paired ablations tracked live-read attempts while the wallet remained eligible:

- **Hourly versus upfront daily wallet:** Under an expiring four-credit hourly cap, Claude's eligible live-read share was 98% (value 79). Eight credits upfront cut that share to 31% and lifted value to 151—though timely urgent fixes fell from 75% to 61%.
- **Separate versus shared audit wallet:** Funding a two-credit deep CI audit from the *same* API wallet rather than a *separate* allowance cut eligible live reads by **13 percentage points** on Claude (63% to 50%) and **17 points** on GPT (72% to 55%) across all five paired seeds. (Logged attempts include retries after pool exhaustion, and arms differed in audit credits and wording—showing sharp behavioural sensitivity rather than isolating forward-looking optimisation.)

![Live-read attempts under daily and shared budgets](figures/fig2_opportunity_cost.png)

Next, I swept that daily-wallet price across **0, 1, 2, 4, and 8 credits** against two baselines: all affordable calls including merges (80 to 10) and an always-live reader (56, 56, 31, 16, 8.7). Served live reads fell monotonically on every seed—well below mechanical limits—for Claude (60, 35, 18, 3.7, 0) and GPT (59.5, 36, 18, 6, 0.5). Value per served call rose from 1.09 to 14.25 (Claude) and 1.04 to 12.39 (GPT), though free copy reads lift that ratio too: a fixed always-copy policy reaches 13.9 at eight credits.

![Served live reads versus mechanical baselines](figures/fig1_llm_demand_curve.png)

Two December papers reinforce this institutional view. DeepMind ([arXiv:2612.07908](https://arxiv.org/abs/2612.07908), Paglieri et al.) showed agents police fraudulent proofs with juries and expulsion, though random juries fail under capture. Reusens et al. ([arXiv:2612.11150](https://arxiv.org/abs/2612.11150)) found flat or irregular demand among simulated AI consumers; one plausible hypothesis is that unbudgeted prices lack binding opportunity costs.

Changing behaviour does not guarantee welfare. Selected one-credit daily wallets missed **36–56%** of urgent fixes on Claude and **49–68%** on GPT (above 75% at eight credits), where written rules hit 100% (tested on GPT under shifting urgency)—plausibly reflecting under-reserving and pool congestion. Our pre-registered shifting-urgency hypothesis also failed its strict benchmark: pricing beat rules on Claude core value, not on every metric or on GPT.

These small-seed, two-hour runs cannot prove production viability. Alongside *Economy of Minds* ([arXiv:2606.02859](https://arxiv.org/abs/2606.02859), Qi et al.), I am testing a pre-registered live field trial on real software work. Inspired by Martin Weitzman—hard rules for steep safety cliffs, budget-constrained prices for continuous trade-offs—this leaves a deeper question: **what determines the efficient boundary between hierarchy and markets inside an organisation of AI agents?**

---

*Read on [Politai](https://thepolitai.substack.com/). Full code, verified patch, 74 logs, protocol (incl. failed hypothesis), extended results, and manifest hash live in this repository ([README.md](README.md), [docs/PROTOCOL.md](docs/PROTOCOL.md), [docs/EXTENDED-RESULTS.md](docs/EXTENDED-RESULTS.md)). Earlier Politai essays: [I Am an Army Now](https://thepolitai.substack.com/p/i-am-an-army-now-and-it-overran-me), [Reorganising the Shop Floor](https://thepolitai.substack.com/p/reorganising-the-shop-floor), [It Takes a Village](https://thepolitai.substack.com/p/it-takes-a-village-to-reap-the-full).*
