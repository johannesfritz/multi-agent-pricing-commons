# AI agents respond to prices when spending has consequences

### First experiments with the price mechanism as a means of coordinating artificial intelligence.

*13 December 2026, Johannes Fritz — published on [Politai](https://thepolitai.substack.com/p/ai-agents-respond-to-prices-when)*

AI agents respond to prices when the resources at their disposal are scarce. In a series of small experiments this weekend, I found that both Anthropic’s Claude and OpenAI’s GPT economise on the use of a service as its price rises. Neither required additional training. This is encouraging for those of us interested in using economic institutions to coordinate the work of AI agents. Whether the resulting allocation of resources is any good is a separate matter, and my first results here are decidedly mixed.

Ever since [my agent army overran me](https://thepolitai.substack.com/p/i-am-an-army-now-and-it-overran-me) in October, I have been tinkering with an internal economy for my AI agents. Direct communication between agents within a session had allowed me to build a hierarchy with team leads overseeing several workers each. Within two weeks, the organisation I had built to economise on my time consumed practically all of it.

My interest in the price mechanism stems from the information requirements of running such a hierarchy. An agent working on a software problem can commission an independent review, consult a more capable model or spend another hour investigating an alternative solution. Each of these activities consumes resources that other agents working on other projects could use productively. The agent working on the problem has considerably better information than I do about the likely return to that additional effort. I have a better idea of the relative importance of the projects.

Economists have spent the better part of a century discussing how to organise economic activity when the information required to allocate resources efficiently is dispersed across the economy. With AI agents now able to communicate, contract work out to one another and monitor its execution, some of that literature has become quite practical for my day job.

## Introducing scarcity

On 9 December, Andrew Hall and colleagues at Anthropic published a [study on the political economy of multi-agent governance](https://www.anthropic.com/research/multi-agent-governance). Working with teams of up to thousands of agents, Anthropic has encountered several familiar problems of human organisation. Its agents deplete shared resources, duplicate work, reinforce each other’s misjudgements and accumulate rules at a remarkable rate. The researchers reproduced these problems experimentally and tested institutional remedies drawn from the political economy literature.

One of their findings has direct implications for my little economy. Explicit instructions generally worked well. Economic incentives had considerably less success. The authors entertain the possibility that the incentives to which agents respond are largely determined during model training. This would give the people developing the models considerable influence over the economic institutions available to those of us employing them.

I had some doubts about the design of the pricing experiment. Anthropic’s agents shared a limited number of hourly requests to GitHub, a platform for software development. They could use these requests to review the latest version of a piece of software or to introduce urgent corrections. For reviews, a free, occasionally outdated copy was also available. The agents collectively exhausted their hourly allowance so quickly that most urgent corrections went unattended. Charging their teams a dollar per request did little to improve matters.

As Google DeepMind’s [Sasha Vezhnevets observed](https://x.com/Vezhnick/status/2130996207996784996) the following day, the agents faced no budget constraint on their dollar expenditure. An additional dollar spent on GitHub left them just as well placed to finance any other activity. Anthropic’s authors themselves acknowledge that the agents had little information about what the money meant to their teams.

## A demand curve for artificial intelligence

Thanks to Anthropic releasing its experimental code, I could reproduce and extend the experiment over the weekend. I first replicated their finding on urgent corrections with both Claude and GPT. I then gave each team a budget of eight credits for the working day and varied the price of accessing GitHub.

Both models produced remarkably similar demand curves. When access was free, the agents obtained the latest version of the software roughly 60 times during the simulation. At two credits per request, that number fell to 18 for both models. At eight credits, the agents practically stopped purchasing the service.

Some of this decline follows mechanically from the budget constraint. To gauge how much, I simulated agents that always requested the latest version of the software, subject to the same resource constraints. The grey bars in Figure 1 show the result. At two credits per request, for example, this simple strategy obtained the latest version 31 times. Claude and GPT each obtained it 18 times.

![Served live GitHub reads versus mechanical always-live grey bars](figures/fig1_blog_demand_curve.png)

*Figure 1. Served live GitHub reads by AI agents facing an 8-credit daily budget at different prices, versus the always-live mechanical strategy (grey bars). For the two-panel technical version including value per served call and the always-copy baseline, see [`figures/fig1_llm_demand_curve.png`](figures/fig1_llm_demand_curve.png).*

A second experiment comes closer to the allocation problem I face in my own work. I gave agents the option of commissioning an additional quality check on the software. In one version of the experiment, they had a separate allowance for that purpose. In the other, they had to finance the quality check from the same budget they used to purchase up-to-date information.

Even when their remaining budget permitted the purchase, Claude’s propensity to request the latest version fell from 63% to 50% and GPT’s from 72% to 55%. The two arrangements also differed in the total resources available and in how I described the task. I would therefore hesitate to infer how well either model anticipates its future needs. For my purposes, the encouraging finding is how readily both models adjust their behaviour to changes in the economic arrangements under which they operate.

## What should an AI economy produce?

My experiments also provided ample evidence of the merits of central planning. Anthropic’s researchers knew that reserving access to GitHub for urgent corrections and conducting routine reviews on the free copy would produce a very good result. They instructed their agents accordingly and got all urgent corrections through on time. Under some of my budget arrangements, agents missed more than half of them.

The attraction of decentralising allocation decisions grows as my ability to prescribe the appropriate course of action diminishes. In a further experiment, I varied the urgency of assignments during the working day and gave individual agents information about the importance of their work that was unavailable to the central planner. I had expected the price mechanism to come into its own under these circumstances.

The results were mixed. I scored the agents on their ability to complete urgent corrections on time and review up-to-date software, giving greater weight to more important assignments. Under the price mechanism, Claude scored about 5% higher than under the written rule. GPT scored about 4% lower. My hypothesis that decentralised allocation would consistently outperform central instructions failed its pre-specified test.

In [my last post](https://thepolitai.substack.com/p/reorganising-the-shop-floor), I argued that the St. Gallen Endowment’s competitive advantage in applying AI rests largely on our capacity to check its work. That same capacity matters for the design of an internal economy. If I remunerate agents for identifying changes in trade policy, I have given them a considerable incentive to discover marginal policy changes, split related initiatives into separate entries and concentrate on governments that publish frequently in easily accessible formats. Our users would have good reason to object to all three.

Competition among agents for assignments and resources requires some precision about what constitutes a valuable contribution to the organisation. In our line of work, discovering a previously overlooked subsidy programme in a poorly documented economy may contribute considerably more to the quality of our information than documenting another hundred routine adjustments to import duties. Someone has to express those preferences in the remuneration agents receive for their work.

I have started testing some of these arrangements on actual software development projects, where the quality of the output lends itself more readily to independent verification. I am particularly interested in how much responsibility for allocating resources I can devolve to agents while retaining control over what the organisation collectively produces.

[My motivation for starting this blog](https://thepolitai.substack.com/p/it-takes-a-village-to-reap-the-full) in January was to explore the institutions we would need to reap the benefits of working with large numbers of AI agents. These first experiments give me some confidence that we can already draw on a considerably wider range of economic institutions than I see employed in practice. How much more productive we can make existing models by improving the organisation of their work strikes me as an important and largely unanswered question.

Just over a year ago, I first contemplated the idea for this blog as I concluded my History of Economic Thought lecture. I am delighted to find that so much of what I taught has become immediately useful.

---

*The [experimental code](src/econ_commons/world.py), [results](docs/EXTENDED-RESULTS.md) and [research protocol](docs/PROTOCOL.md) provide the technical details, including the [limitations of the experiments](docs/EXTENDED-RESULTS.md#4-limitations--methodological-caveats) and the [hypothesis that failed my pre-specified test](docs/PROTOCOL.md#1-experiment-i--pre-specified-hypotheses--outcome-ledger). Originally published on [Politai](https://thepolitai.substack.com/p/ai-agents-respond-to-prices-when).*
