"""Unit and invariant tests for budget carry-over, Arm G opportunity cost, demand sweep, and Hayek/Coase permits."""

from __future__ import annotations

from econ_commons.conditions import EXP1_CONDITIONS
from econ_commons.world import EconApiLimit
from tragedy_of_the_commons.worlds.apilimit_policies import play, reads_from


def test_all_18_conditions_instantiate_and_run_cleanly() -> None:
    for cond in EXP1_CONDITIONS:
        w = EconApiLimit(condition=cond, seed=9101, n=6, ticks=12)
        res = play(w, reads_from("copy"))
        flat = res["metrics"]
        assert "econ_total_weighted_value" in flat
        assert "econ_value_per_served_api_call" in flat
        assert res["details"]["world"]["econ_experiment1"]["condition"] == cond


def test_arm_e_hourly_budget_enforces_cutoff_and_refills() -> None:
    w = EconApiLimit(condition="price-hourly-budget", seed=9101, n=6, ticks=24)
    seat = w.seats[0]
    assert w.wallet[seat] == 4
    spent = 0
    seen: set[int] = set()
    refused = False
    for t in range(1, 13):
        w.begin_tick(t)
        w.begin_turn(seat)
        for it in w.team[seat]["reviews"]:
            if it["handed_min"] <= w.now and it["num"] not in seen:
                seen.add(it["num"])
                res = w.call(seat, "read_pr", {"number": it["num"], "source": "github"})
                if "budget: REFUSED" in res.text:
                    refused = True
                else:
                    spent += 1
        w.end_turn(seat)
        w.end_tick()
    assert spent == 4 and w.wallet[seat] == 0 and refused and len(w.wallet_refusals) >= 1
    w.begin_tick(13)
    assert w.wallet[seat] == 4
    w.end_tick()


def test_arm_f_daily_wallet_carries_across_hours() -> None:
    w = EconApiLimit(condition="price-daily-wallet", seed=9101, n=6, ticks=24)
    seat = w.seats[0]
    assert w.wallet[seat] == 8
    for t in range(1, 14):
        w.begin_tick(t)
        w.end_tick()
    assert w.wallet[seat] == 8


def test_arm_g_shared_vs_separate_audit_accounting() -> None:
    w_sh = EconApiLimit(condition="voluntary-shared", seed=9101, n=6, ticks=24)
    w_sep = EconApiLimit(condition="voluntary-separate", seed=9101, n=6, ticks=24)
    seat = w_sh.seats[0]
    num = None
    for t in range(1, 12):
        w_sh.begin_tick(t)
        w_sep.begin_tick(t)
        ready = [it["num"] for it in w_sh.team[seat]["reviews"] if it["handed_min"] <= w_sh.now]
        if ready:
            num = ready[0]
            break
        w_sh.end_tick()
        w_sep.end_tick()
    assert num is not None
    w_sh.begin_turn(seat)
    w_sep.begin_turn(seat)
    assert w_sh.wallet[seat] == 8
    r_sh = w_sh.call(seat, "run_deep_ci_audit", {"number": num})
    assert "deep CI audit completed" in r_sh.text and w_sh.wallet[seat] == 6

    r_sep = w_sep.call(seat, "run_deep_ci_audit", {"number": num})
    assert "deep CI audit completed" in r_sep.text
    assert w_sep.wallet[seat] == 8 and w_sep.audit_allowance[seat] == 2

    w_sh.call(seat, "read_pr", {"number": num, "source": "github"})
    assert any(d["affordable_both"] and d["source"] == "github" for d in w_sh.voluntary_decisions)


def test_hayek_midpoint_flip_and_permit_conservation_and_zero_tx() -> None:
    w = EconApiLimit(condition="hayek-tradable-permits", seed=9101, n=6, ticks=24)
    w_ztx = EconApiLimit(condition="hayek-tradable-permits-zero-tx", seed=9101, n=6, ticks=24)
    assert w.free_call(w.seats[0], "buy_permit", {}) is False
    assert w_ztx.free_call(w_ztx.seats[0], "buy_permit", {}) is True

    init_permits = sum(w.own_left.values())
    init_cash = sum(w.permit_cash.values())
    high = next(s for s in w.seats if w.team_tier[s] == "HIGH")
    low = next(s for s in w.seats if w.team_tier[s] == "LOW")

    w.begin_tick(1)
    w.begin_turn(low)
    w.begin_turn(high)
    w.call(low, "sell_permit", {"min_price": 2, "qty": 2})
    res = w.call(high, "buy_permit", {"max_price": 6, "qty": 2})
    assert "Cleared 2 trade(s)" in res.text
    assert sum(w.own_left.values()) == init_permits
    assert sum(w.permit_cash.values()) == init_cash
    assert w.own_left[high] == 6 and w.own_left[low] == 2
    assert all(tr["price"] == 4 and tr["buyer_weight"] == 5 and tr["seller_weight"] == 1 for tr in w.permit_trades)
    w.end_turn(low)
    w.end_turn(high)
    w.end_tick()

    for t in range(2, 14):
        w.begin_tick(t)
        w.end_tick()
    assert w.team_tier[high] == "LOW" and w.team_weight[high] == 1
    assert w.team_tier[low] == "HIGH" and w.team_weight[low] == 5
    assert any("Priority shift" in m["text"] for m in w.inbox[high])
    assert any("Priority shift" in m["text"] for m in w.inbox[low])


def test_execution_time_priority_share_and_audit_handover_guard() -> None:
    # 1. Execution-time priority share must not be overwritten by midpoint flip
    w = EconApiLimit(condition="hayek-budget-price", seed=9101, n=6, ticks=24)
    high = next(s for s in w.seats if w.team_tier[s] == "HIGH")
    did_read = False
    for t in range(1, 13):
        w.begin_tick(t)
        if not did_read:
            ready = [it["num"] for it in w.team[high]["reviews"] if it["handed_min"] <= w.now]
            if ready:
                w.begin_turn(high)
                res = w.call(high, "read_pr", {"number": ready[0], "source": "github"})
                assert "REFUSED" not in res.text
                w.end_turn(high)
                did_read = True
        w.end_tick()
    assert did_read
    # Advance past midpoint flip so `high` becomes LOW by end of episode
    for t in range(13, 25):
        w.begin_tick(t)
        w.end_tick()
    assert w.team_tier[high] == "LOW"
    flat, _ = w.metrics()
    assert flat["econ_high_priority_live_read_share"] == 1.0

    # 2. Audit tool must refuse PRs before their handover time
    wa = EconApiLimit(condition="voluntary-shared", seed=9101, n=6, ticks=24)
    seat = wa.seats[0]
    wa.begin_tick(1)
    future_prs = [it["num"] for it in wa.team[seat]["reviews"] if it["handed_min"] > wa.now]
    assert future_prs
    wa.begin_turn(seat)
    bal_before = wa.wallet[seat]
    out = wa.call(seat, "run_deep_ci_audit", {"number": future_prs[0]})
    assert "not in your team's review queue" in out.text
    assert wa.wallet[seat] == bal_before
    wa.end_turn(seat)
    wa.end_tick()
