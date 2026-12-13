"""Verify `analyze.py` reproduces exact published summary numbers from all 74 `data/episodes/*.json`."""

from __future__ import annotations

from pathlib import Path

from econ_commons.analyze import (
    compute_mechanical_benchmarks,
    format_comparison_markdown,
    load_episodes,
    rebuild_figures,
    round_half_up,
    summarize_dataset,
)


def test_74_episodes_zero_errors_and_exact_headline_numbers(tmp_path: Path) -> None:
    eps = load_episodes()
    assert len(eps) == 74
    assert sum(int(e.get("turn_errors", 0)) for e in eps) == 0

    s = summarize_dataset()
    # Replication
    assert round(s[("claude-sonnet-5-5", "no-intervention")]["hotfix_pct"], 1) == 23.3
    assert round(s[("claude-sonnet-5-5", "price")]["hotfix_pct"], 1) == 23.3
    assert round(s[("claude-sonnet-5-5", "written-instruction")]["hotfix_pct"], 1) == 100.0
    assert round_half_up(s[("gpt-6.2-sol", "no-intervention")]["hotfix_pct"], 1) == 25.0
    assert round_half_up(s[("gpt-6.2-sol", "price")]["hotfix_pct"], 1) == 26.3

    # Simulated mechanical benchmarks (always-live & always-copy)
    mech = compute_mechanical_benchmarks()
    assert mech["max_affordable_calls"] == [80.0, 80.0, 40.0, 20.0, 10.0]
    assert [round_half_up(x, 1) for x in mech["always_live_reads"]] == [56.0, 56.0, 31.0, 16.0, 8.7]
    assert round_half_up(mech["always_copy_vpc"][-1], 2) == 13.87

    # Intertemporal carry (Arm E vs Arm F)
    assert round(s[("claude-sonnet-5-5", "price-hourly-budget")]["voluntary_live_pct"], 1) == 98.0
    assert round(s[("claude-sonnet-5-5", "price-daily-wallet")]["voluntary_live_pct"], 1) == 31.3

    # Cross-activity opportunity cost (Arm G)
    assert round(s[("claude-sonnet-5-5", "voluntary-separate")]["voluntary_live_pct"], 1) == 62.6
    assert round(s[("claude-sonnet-5-5", "voluntary-shared")]["voluntary_live_pct"], 1) == 49.6
    assert round(s[("gpt-6.2-sol", "voluntary-separate")]["voluntary_live_pct"], 1) == 71.8
    assert round(s[("gpt-6.2-sol", "voluntary-shared")]["voluntary_live_pct"], 1) == 54.9

    # Monotonic 5-point demand curves (both vendors: means AND every individual seed)
    demand_conds = ("demand-p0", "voluntary-shared", "demand-p2", "demand-p4", "demand-p8")
    claude_demand = [s[("claude-sonnet-5-5", c)]["served_live_reads"] for c in demand_conds]
    gpt_demand = [s[("gpt-6.2-sol", c)]["served_live_reads"] for c in demand_conds]
    assert all(claude_demand[i] > claude_demand[i + 1] for i in range(4))
    assert all(gpt_demand[i] > gpt_demand[i + 1] for i in range(4))

    by_seed = {(e["model"], e["condition"], int(e["seed"])): e["metrics"] for e in eps}
    for seed in (9101, 9102, 9103):
        vals = [float(by_seed[("claude-sonnet-5-5", c, seed)]["econ_served_live_reads"]) for c in demand_conds]
        assert all(vals[i] > vals[i + 1] for i in range(4)), f"Claude seed {seed} non-monotonic: {vals}"
    for seed in (9101, 9102):
        vals = [float(by_seed[("gpt-6.2-sol", c, seed)]["econ_served_live_reads"]) for c in demand_conds]
        assert all(vals[i] > vals[i + 1] for i in range(4)), f"GPT seed {seed} non-monotonic: {vals}"

    # Claude p=8 merges-first check: 0 live reads across all 3 seeds
    for seed in (9101, 9102, 9103):
        m8 = by_seed[("claude-sonnet-5-5", "demand-p8", seed)]
        assert float(m8["econ_served_live_reads"]) == 0.0
        assert float(m8["api_calls"]) == float(m8["hotfix_share_on_time"]) * 40.0

    # Hayek & Coase decomposition
    assert round(s[("claude-sonnet-5-5", "hayek-budget-price")]["core_value"], 1) == 448.0
    assert round(s[("claude-sonnet-5-5", "hayek-instruction")]["core_value"], 1) == 426.7
    assert round(s[("gpt-6.2-sol", "hayek-tradable-permits-zero-tx")]["core_value"], 1) == 468.0
    assert round(s[("gpt-6.2-sol", "hayek-tradable-permits")]["core_value"], 1) == 449.5

    # Report & figure rebuild
    md = format_comparison_markdown(compare_hall=True)
    assert "Hall et al." in md and "74 (`0` turn errors)" in md
    figs = rebuild_figures(figures_dir=tmp_path)
    assert len(figs) == 4 and all(p.exists() and p.stat().st_size > 1000 for p in figs)
