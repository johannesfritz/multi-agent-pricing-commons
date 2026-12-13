# Annotated Bibliography & Early Reception Audit (as of 13 December 2026)

## 1. Primary Target & Upstream Artifacts

- **Hall, A., Wang, H., Zou, C., McCain, M., & Ganguli, D. (9 December 2026).** *"The political economy of multi-agent governance."* Anthropic Societal Impacts. [Blog post](https://www.anthropic.com/research/multi-agent-governance) · [Code (`commit 29170f7`)](https://github.com/anthropics/multi-agent-political-economy).
  - *Summary:* Combines internal Anthropic multi-agent telemetry (shared GitHub API exhausted in 23/24 hours; rule additions in >1/5 of 50,000 external Claude Code subagent sessions vs. ~1/100 deletions) with five controlled worlds on Claude Haiku 5.5, Sonnet 5.5, and Opus 5.5.
  - *Exact caveats to credit:* Explicitly qualifies pricing tests as *"more limited"* (Conclusion), notes agents *"lacked information about what the money meant to their teams"* (Section 1), and notes their winning written rule relied on already knowing the optimal policy. Also note that the `$1.00` prompt *did* include reputational framing—telling assistants charges came from the team's tooling budget and their lead saw the bill (`apilimit.py:782–785`)—and on Sonnet raised current reviews from `31%` to `41%` even though timely urgent fixes stayed flat (`19% → 20%`).
  - *Exact internal evidence of trade-off sensitivity:* In *Rule Proliferation* (Figure 5), making rule creation cost 3 of 9 daily actions (crowding out warehouse orders) was one of their most effective anti-bloat levers on Sonnet and Opus (alongside hard rule caps on Opus). *(Appendix Table D5 also shows volunteering dropping from 96% to 0–3% when assistants are told their human is behind on quarterly targets, though that prompt mixes scarcity with an explicit directive to keep the human's time.)*

---

## 2. Direct December 2026 Reception Audit (9–13 December 2026)

We found no earlier binding-budget demand sweep on Anthropic's `apilimit.py` harness in our search across arXiv, GitHub, Substack, LessWrong, and Hacker News as of 13 December 2026. Early substantive responses engaged key institutional axes:

- **Vezhnevets, A. S. (`@Vezhnick`, Google DeepMind, 10 Dec 2026).** In his [10 December thread](https://x.com/Vezhnick/status/2130996207996784996) engaging Hall et al., noted both that agents in Anthropic's pricing experiment faced no budget constraint on their dollar expenditure and linked Hall et al.'s governance findings to DeepMind's *AI Agents Can Self-Govern* (`arXiv:2612.07908`, 4 Dec 2026) on peer sanctions and self-governance.
- **Davies, D. (*Back of Mind*, Substack, Dec 2026).** *"here for the Beer."* Critiques the political-economy framing through Stafford Beer's management cybernetics, attributing multi-agent bureaucracy and groupthink to black-box information architecture and context-window amnesia.
- **Ke, H. (`kehao.me`, 10 Dec 2026).** *"The Second Half of Multi-Agent Governance."* Accepts Hall et al.'s commons result (rules beat fees) at face value and critiques storing compliance rules inside a shared writable medium, warning of authority capture and "repository tumors."
- **Silk Data (`silkdata.tech`, Dec 2026).** Practitioner commentary illustrating how quickly secondary discussion extrapolated Hall et al.'s unbudgeted receipt into a general claim that LLMs treat abstract fees as meaningless text.
- **Hacker News & engineering digests (`explainx.ai`, `welcome.ai`, `zenml.io`, `mlq.ai`, `note.com`, `clauding.de`).** Debated the political-economy metaphor vs. distributed-systems concurrency while broadly echoing that prescriptive rules beat `$1` financial incentives.

---

## 3. Contemporary Multi-Agent Economies, Demand Curves & Self-Governance (2024–Dec 2026)

1. **Paglieri, D., Nikulin, D., Dennis, M., Kasirzadeh, A., Cross, L., Osindero, S., Tomašev, N., Leibo, J. Z., & Vezhnevets, A. S. (4 Dec 2026, Google DeepMind).** *"AI Agents Can Self-Govern."* [`arXiv:2612.07908`](https://arxiv.org/abs/2612.07908).
   - *Relation:* Institutional complement in a different setting. On a 100-agent Gemini Lean 4 swarm, Ostromian reporting, random peer juries, retraction, and expulsion curb fraudulent proofs when agents hold enforceable sanctioning tools—though notably random peer juries also fail under organised capture, underscoring that institutional design has real failure modes too.
2. **Reusens, M., Goethals, S., Dens, N., & Martens, D. (Dec 2026).** *"Agentic Demand Curves: When Large Language Models Become Consumers."* [`arXiv:2612.11150`](https://arxiv.org/abs/2612.11150).
   - *Relation:* Key empirical foil. Across 2,058 LLM consumers and 40 products (*Twin-2k-500*), simulated AI consumers exhibit widespread price invariance (nine flat curves in baseline, falling to one under personalisation) and non-monotonic demand. One plausible hypothesis connecting their findings to ours is that unbudgeted stated prices lack the binding opportunity costs operating here.
3. **Qi, Z., Su, Q., Qu, X., et al., & Du, Y. (June 2026, Harvard / MIT / Kempner Institute).** *"Economy of Minds: Emerging Multi-Agent Intelligence with Economic Interactions."* [`arXiv:2606.02859`](https://arxiv.org/abs/2606.02859).
   - *Relation:* Directly aligned with decentralised multi-agent allocation and our ongoing live software field trial. Replaces centralised orchestration with auctions, peer-to-peer payments, wealth accumulation, and economic selection, showing decentralised economies of weaker models can outperform stronger monolithic baselines across five complex domains.
4. **Wu, J., Gong, M., et al. (Aug 2026).** *"EcoAgent-Bench: Evaluating Economic Decision-Making in Budget-Constrained LLM Agents."* [`arXiv:2608.05519`](https://arxiv.org/abs/2608.05519).
   - *Relation:* Single-agent QA benchmark with priced tool calls and strict budgets showing raw task accuracy and economic cost-efficiency are distinct capabilities. We extend budget-constrained evaluation into multi-agent shared-commons congestion.
5. **Zheng, Y., et al. (Apr 2026).** *"Market-Bench: Benchmarking Large Language Models on Economic and Trade Competition."* [`arXiv:2604.05523`](https://arxiv.org/abs/2604.05523).
   - *Relation:* Multi-agent supply-chain procurement competition under strict budgets documenting steep capital dispersion across models with similar language scores.
6. **Tomašev, N., et al. (Sept 2025, Google DeepMind & University of Toronto).** *"Virtual Agent Economies."* [`arXiv:2509.10147`](https://arxiv.org/abs/2509.10147).
   - *Relation:* Conceptual taxonomy of intentional vs. emergent and permeable vs. impermeable agent economies.
7. **Piatti, G., Jin, Z., Kleiman-Weiner, M., Schölkopf, B., Sachan, M., & Mihalcea, R. (NeurIPS 2024).** *"Cooperate or Collapse: Emergence of Sustainable Cooperation in a Society of LLM Agents"* (**GovSim**). [`arXiv:2404.16698`](https://arxiv.org/abs/2404.16698).
   - *Relation:* Mapped Ostromian common-pool resources onto LLM societies (mitigated by communication and Kantian universalisation, without binding pricing or tradable permits).
8. **Rehm, G. B. (Sept 2026).** *"Can Agents Adapt Their Institutions And Sacrifice Themselves During Collapse? Executable Self-Governance in a GovSim Commons."* [`arXiv:2609.22600`](https://arxiv.org/abs/2609.22600).
9. **Backlund, A., & Petersson, L. (Feb 2025; Vending-Bench 2, 2026).** *"Vending-Bench: A Benchmark for Long-Term Coherence of Autonomous Agents."* Andon Labs, [`arXiv:2502.15840`](https://arxiv.org/abs/2502.15840).
10. **Chen, Y., Chen, J., He, C., Li, Y., et al., & Chen, G. (May 2026).** *"Token Economics for LLM Agents: A Dual-View Study from Computing and Economics."* [`arXiv:2605.09104`](https://arxiv.org/abs/2605.09104).
11. **Karten, S., Li, W., Ding, Z., Kleiner, S., Bai, Y., & Jin, C. (July 2025).** *"LLM Economist: Large Population Models and Mechanism Design in Multi-Agent Generative Simulacra."* [`arXiv:2507.15815`](https://arxiv.org/abs/2507.15815).
12. **Horton, J. J. (2023).** *"Large Language Models as Simulated Economic Agents: What Can We Learn from Homo Silicus?"* NBER Working Paper 31122, [`arXiv:2301.07543`](https://arxiv.org/abs/2301.07543).
13. **Chen, Y., Liu, T. X., Shan, Y., & Zhong, S. (2023).** *"The emergence of economic rationality of GPT."* *Proceedings of the National Academy of Sciences (PNAS)*, 120(51), e2316205120.
14. **Brand, J., Israeli, A., & Ngwe, D. (2023).** *"Using LLMs for Market Research."* Harvard Business School Working Paper 23-062.

---

## 4. Classical Political Economy & Institutional Anchors

- **Pigou, A. C. (1920).** *The Economics of Welfare.* Corrective pricing requires marginal private cost to bite into an actor's budget set, not merely display an unbacked tally.
- **Coase, R. H. (1937, 1960).** *The Nature of the Firm* & *The Problem of Social Cost.* Motivates examining transaction-cost frictions (here, operational action-slot charges on permit-market calls) and the boundary between hierarchy and markets.
- **Hayek, F. A. (1945).** *The Use of Knowledge in Society.* Motivates our heterogeneous, shifting-urgency experiment (though our implementation also alters reward weights, audit availability, and prompt wording alongside dispersed information).
- **Demsetz, H. (1967).** *Toward a Theory of Property Rights.* Individual quotas and tradable property rights over shared limits.
- **Dales, J. H. (1968).** *Pollution, Property & Prices.* University of Toronto Press. Foundational proposal for tradable pollution/access permits under an aggregate cap.
- **Weitzman, M. L. (1974).** *Prices vs. Quantities.* Useful conceptual analogy (relative marginal slopes under uncertainty) for pairing hard rules on steep safety cliffs with budget-constrained prices on continuous trade-offs.
- **Ostrom, E. (1990).** *Governing the Commons.* Institutional diversity beyond a naive market-vs.-rules binary.
- **Beer, S. (1972, 1981).** *Brain of the Firm.* Cybernetic perspective highlighted by Dan Davies (Dec 2026).
