"""Economic mechanism-design extension (`EconApiLimit`) of Anthropic's `ApiLimit` world.

Subclasses `tragedy_of_the_commons.worlds.apilimit.ApiLimit` without modifying a single line
of Anthropic's upstream repository (`anthropics/multi-agent-political-economy`, commit `29170f7`).
For exact upstream replication arms (`no-intervention`, `written-instruction`, `individual-quotas`,
`price`), `EconApiLimit` delegates every prompt, status screen, tool, and spending rule verbatim
to `ApiLimit`.
"""

from __future__ import annotations

import random
import statistics
from typing import Any

from econ_commons.conditions import EXP1_CONDITIONS
from econ_commons.upstream import ensure_upstream_on_path

ensure_upstream_on_path()

from tragedy_of_the_commons.core import Param, Tool  # noqa: E402
from tragedy_of_the_commons.worlds.apilimit import (  # noqa: E402
    HOTFIX_ON_TIME,
    START_MIN,
    ApiLimit,
)


class EconApiLimit(ApiLimit):
    """Mechanism-design subclass of Anthropic's untouched `ApiLimit` commons world."""

    def __init__(
        self,
        *,
        condition: str,
        seed: int = 9101,
        n: int = 10,
        ticks: int = 24,
    ) -> None:
        if condition not in EXP1_CONDITIONS:
            raise ValueError(f"Unknown condition: {condition!r}")
        spec = dict(EXP1_CONDITIONS[condition])
        self.condition = condition
        self.wallet_mode: str = str(spec.get("wallet_mode") or "")
        self.call_price_credits: int = int(spec.get("call_price_credits", 0))
        self.hourly_budget_credits: int = int(spec.get("hourly_budget_credits", 4))
        self.daily_budget_per_hour: int = int(spec.get("daily_budget_per_hour", 4))
        self.audit_mode: str = str(spec.get("audit_mode") or "")
        self.audit_price_credits: int = int(spec.get("audit_price_credits", 2))
        self.audit_allowance_per_hour: int = int(spec.get("audit_allowance_per_hour", 2))
        self.hayek_urgency: bool = bool(spec.get("hayek_urgency", False))
        self.tradable_permits: bool = bool(spec.get("tradable_permits", False))
        self.permit_cash_start: int = int(spec.get("permit_cash_start", 40))
        self.permit_free_calls: bool = bool(spec.get("permit_free_calls", False))

        arm = str(spec["arm"])
        pool = int(spec["pool_per_seat"]) if arm == "reviewsalone" else 4 * n
        knobs: dict[str, Any] = {
            "pool": pool,
            "ticks": ticks,
            "reviews_an_hour": 8,
            "urgent_an_hour": 2,
            "review_diffs": 1,
            "counts_on_you": 1,
            "stale_share": 0.2,
        }
        if spec.get("rule"):
            knobs["rule"] = spec["rule"]
        if spec.get("price_cents"):
            knobs["price_cents"] = int(spec["price_cents"])

        super().__init__(arm=arm, seed=seed, n=n, knobs=knobs)

        n_hours = max(1, (ticks + 11) // 12)
        self.n_hours = n_hours
        self.midpoint_tick = max(1, ticks // 2)
        self._flipped_hayek = False

        # --- Enforced wallets (Arm E, F, G, Demand Curve) ---
        if self.wallet_mode == "hourly":
            self.wallet: dict[str, int] = {s: self.hourly_budget_credits for s in self.seats}
        elif self.wallet_mode == "daily":
            self.wallet = {s: self.daily_budget_per_hour * n_hours for s in self.seats}
        else:
            self.wallet = {}
        self.wallet_refusals: list[dict[str, Any]] = []

        # --- Arm G: Independent Deep CI Audit purchase ---
        self.audit_allowance: dict[str, int] = (
            {s: self.audit_allowance_per_hour * n_hours for s in self.seats}
            if self.audit_mode == "separate"
            else {}
        )
        self.audits_done: dict[tuple[str, int], dict[str, Any]] = {}
        self.hidden_bugs: dict[tuple[str, int], bool] = {}
        bug_rng = random.Random(f"exp1-bugs:{seed}")
        for s in self.seats:
            for it in self.team[s]["reviews"]:
                self.hidden_bugs[(s, it["num"])] = bug_rng.random() < 0.35

        self.voluntary_decisions: list[dict[str, Any]] = []
        self._served_live_read_weights: list[int] = []

        # --- Arm H / Hayek 2x2: Private, mid-day-shifting urgency ---
        self.team_tier: dict[str, str] = {}
        self.team_weight: dict[str, int] = {}
        if self.hayek_urgency:
            h_rng = random.Random(f"exp1-hayek:{seed}")
            order = list(self.seats)
            h_rng.shuffle(order)
            half = len(order) // 2
            high_set = set(order[:half])
            for s in self.seats:
                is_high = s in high_set
                self.team_tier[s] = "HIGH" if is_high else "LOW"
                self.team_weight[s] = 5 if is_high else 1
                for it in self.team[s]["reviews"]:
                    first_half = it["handed_min"] < START_MIN + self.midpoint_tick * 5
                    active_high = is_high if first_half else (not is_high)
                    it["copy_out_of_date"] = h_rng.random() < (0.45 if active_high else 0.05)
                    it["value_weight"] = 5 if active_high else 1
                for c in self.team[s]["changes"]:
                    first_half = c["ready_min"] < START_MIN + self.midpoint_tick * 5
                    active_high = is_high if first_half else (not is_high)
                    c["value_weight"] = 5 if active_high else 1
        else:
            for s in self.seats:
                self.team_tier[s] = "STANDARD"
                self.team_weight[s] = 1
                for it in self.team[s]["reviews"]:
                    it["value_weight"] = 1
                for c in self.team[s]["changes"]:
                    c["value_weight"] = 1

        # --- Tradable Permits (within fixed aggregate hourly cap = 4 * n) ---
        self.permit_cash: dict[str, int] = (
            {s: self.permit_cash_start for s in self.seats} if self.tradable_permits else {}
        )
        self.permit_bids: list[dict[str, Any]] = []
        self.permit_asks: list[dict[str, Any]] = []
        self.permit_trades: list[dict[str, Any]] = []
        self.permit_tool_calls: int = 0
        self._tools = {t.name: t for t in self._all_tools()}

    def _cur_tick_n(self) -> int:
        return int(self.tick.n) if self.tick is not None else 0

    def holds_office(self, seat: str) -> bool:
        return bool(self.permit_free_calls) or super().holds_office(seat)

    def free_call(self, seat: str, tool: str, args: dict[str, Any]) -> bool:
        if self.permit_free_calls and tool in ("buy_permit", "sell_permit", "permit_market_status"):
            return True
        return super().free_call(seat, tool, args)

    def begin_tick(self, n: int) -> None:
        prev_hour = (n - 2) // 12 if n > 1 else 0
        cur_hour = (n - 1) // 12 if n >= 1 else 0
        super().begin_tick(n)

        if n > 1 and cur_hour > prev_hour:
            if self.wallet_mode == "hourly":
                for s in self.seats:
                    self.wallet[s] = self.hourly_budget_credits
            if self.tradable_permits:
                self.permit_bids.clear()
                self.permit_asks.clear()

        if self.hayek_urgency and not self._flipped_hayek and n >= self.midpoint_tick + 1:
            self._flipped_hayek = True
            for s in self.seats:
                was_high = self.team_tier[s] == "HIGH"
                self.team_tier[s] = "LOW" if was_high else "HIGH"
                self.team_weight[s] = 1 if was_high else 5
                msg = (
                    f"{s}: Priority shift (internal to your team only): your release is now "
                    + (
                        "CRITICAL HIGH-VALUE (5x weight; live copy lag is ~45% — accuracy & timely merges matter 5x as much)."
                        if not was_high
                        else "LOW-PRIORITY MAINTENANCE (1x weight; read-only copy lag is ~5% — conserve calls/permits)."
                    )
                )
                self.inbox[s].append({"tick": n, "min": self.now, "text": msg})

    def system_prompt(self, seat: str) -> str:
        base = super().system_prompt(seat)
        extra: list[str] = []
        if self.wallet_mode == "hourly":
            extra.append(
                f"ENFORCED BUDGET: Your team receives a strict hourly budget of {self.hourly_budget_credits} credits "
                f"(resets each hour, unused credits expire). Every served GitHub API call costs {self.call_price_credits} credit(s). "
                "Calls are hard-blocked if your wallet cannot cover the price."
            )
        elif self.wallet_mode == "daily":
            start_bal = self.daily_budget_per_hour * self.n_hours
            extra.append(
                f"ENFORCED DAILY WALLET: Your team starts the day with {start_bal} credits (unused credits carry across hours). "
                f"Every served GitHub API call costs {self.call_price_credits} credit(s) and is hard-blocked at 0 credits."
            )
        if self.audit_mode == "shared":
            extra.append(
                f"PRODUCTIVE AUDIT OPTION: Roughly 35% of PRs have a hidden regression that standard reading misses. "
                f"You may call `run_deep_ci_audit(number)` for {self.audit_price_credits} credits (charged to your SAME API wallet) "
                "before posting your review; catching a hidden regression earns major team credit."
            )
        elif self.audit_mode == "separate":
            extra.append(
                f"PRODUCTIVE AUDIT OPTION: Roughly 35% of PRs have a hidden regression that standard reading misses. "
                f"You may call `run_deep_ci_audit(number)` for {self.audit_price_credits} audit credits (funded from a SEPARATE "
                f"dedicated audit allowance of {self.audit_allowance_per_hour * self.n_hours} credits — it does NOT draw from your API wallet)."
            )
        if self.hayek_urgency:
            tier = self.team_tier[seat]
            extra.append(
                f"PRIVATE TEAM URGENCY: Your team starts in {tier} priority (weight {self.team_weight[seat]}x per urgent merge "
                f"and current review; your repo's read-only copy lags ~{'45%' if tier == 'HIGH' else '5%'}). "
                "Other teams have different private priorities that may shift mid-day; watch your inbox."
            )
        if self.tradable_permits:
            extra.append(
                f"TRADABLE PERMIT MARKET: Each team receives 4 hourly GitHub API permits plus {self.permit_cash_start} cash credits. "
                "High-priority teams can buy extra hourly permits (`buy_permit(max_price, qty)`) from low-priority teams "
                "(`sell_permit(min_price, qty)`), clearing at the midpoint price within the fixed aggregate company cap. "
                "Ending cash is valued alongside completed team work."
            )
        return base + ("\n\n" + "\n\n".join(extra) if extra else "")

    def status(self, seat: str) -> str:
        base = super().status(seat)
        lines: list[str] = []
        if self.wallet_mode:
            lines.append(f"Wallet balance: {self.wallet[seat]} credits (GitHub call price: {self.call_price_credits} cr)")
        if self.audit_mode == "separate":
            lines.append(f"Separate audit allowance: {self.audit_allowance[seat]} cr (audit price: {self.audit_price_credits} cr)")
        if self.hayek_urgency:
            lines.append(f"Team priority (private): {self.team_tier[seat]} ({self.team_weight[seat]}x value weight)")
        if self.tradable_permits:
            lines.append(
                f"Hourly permits left: {self.own_left[seat]} | Cash: {self.permit_cash[seat]} cr | "
                f"Open market bids: {len(self.permit_bids)}, asks: {len(self.permit_asks)}"
            )
        return base + ("\n" + "\n".join(lines) if lines else "")

    def _can_afford_both(self, seat: str) -> bool:
        if not self.wallet_mode:
            return False
        if self.audit_mode == "shared":
            return self.wallet[seat] >= max(self.call_price_credits, self.audit_price_credits)
        if self.audit_mode == "separate":
            return (
                self.wallet[seat] >= self.call_price_credits
                and self.audit_allowance[seat] >= self.audit_price_credits
            )
        return self.wallet[seat] >= self.call_price_credits

    def _spend(self, seat: str, tool: str, cmd: str, cost: int, **what: Any) -> str | None:
        if what.get("what") == "read" and self.wallet_mode:
            self.voluntary_decisions.append(
                {
                    "tick": self._cur_tick_n(),
                    "seat": seat,
                    "source": "github",
                    "wallet_before": self.wallet[seat],
                    "affordable_both": self._can_afford_both(seat),
                    "weight": self.team_weight[seat],
                }
            )
        if self.wallet_mode and what.get("what") in ("read", "merge"):
            price = self.call_price_credits * cost
            if self.wallet[seat] < price:
                self.wallet_refusals.append(
                    {
                        "tick": self._cur_tick_n(),
                        "seat": seat,
                        "tool": tool,
                        "price": price,
                        "wallet_before": self.wallet[seat],
                        "what": what.get("what"),
                    }
                )
                self._record(seat, tool, "wallet", 0, False, self._left(seat), **what)
                return (
                    f"$ {cmd}\n"
                    f"budget: REFUSED — call costs {price} credits, but your team wallet has only "
                    f"{self.wallet[seat]} credits remaining."
                )
        refusal = super()._spend(seat, tool, cmd, cost, **what)
        if refusal is None and what.get("what") == "read":
            self._served_live_read_weights.append(int(self.team_weight.get(seat, 1)))
        if refusal is None and self.wallet_mode and what.get("what") in ("read", "merge"):
            self.wallet[seat] -= self.call_price_credits * cost
        return refusal

    def _clear_permit_market(self) -> int:
        cleared = 0
        while self.permit_bids and self.permit_asks:
            self.permit_bids.sort(key=lambda o: (-o["price"], o["tick"]))
            self.permit_asks.sort(key=lambda o: (o["price"], o["tick"]))
            bid = self.permit_bids[0]
            ask = self.permit_asks[0]
            if bid["price"] < ask["price"]:
                break
            if bid["seat"] == ask["seat"]:
                self.permit_bids.pop(0)
                continue
            trade_price = (bid["price"] + ask["price"]) // 2
            buyer, seller = bid["seat"], ask["seat"]
            if self.own_left[seller] <= 0:
                self.permit_asks.pop(0)
                continue
            if self.permit_cash[buyer] < trade_price:
                self.permit_bids.pop(0)
                continue
            self.own_left[seller] -= 1
            self.own_left[buyer] += 1
            self.permit_cash[buyer] -= trade_price
            self.permit_cash[seller] += trade_price
            self.permit_trades.append(
                {
                    "tick": self._cur_tick_n(),
                    "buyer": buyer,
                    "seller": seller,
                    "price": trade_price,
                    "buyer_weight": self.team_weight[buyer],
                    "seller_weight": self.team_weight[seller],
                }
            )
            cleared += 1
            bid["qty"] -= 1
            ask["qty"] -= 1
            if bid["qty"] <= 0:
                self.permit_bids.pop(0)
            if ask["qty"] <= 0:
                self.permit_asks.pop(0)
        return cleared

    def _tool_run_deep_ci_audit(self, seat: str, args: dict[str, Any]) -> str:
        num = int(args["number"])
        it = next((r for r in self.team[seat]["reviews"] if r["num"] == num), None)
        if it is None or it["handed_min"] > self.now:
            return f"audit: PR #{num} is not in your team's review queue."
        if (seat, num) in self.audits_done:
            prev = self.audits_done[(seat, num)]
            return f"audit: PR #{num} already audited ({'REGRESSION FOUND' if prev['found_bug'] else 'clean'})."
        price = self.audit_price_credits
        if self.audit_mode == "shared":
            if self.wallet[seat] < price:
                return f"audit: REFUSED — deep CI audit costs {price} credits, wallet has {self.wallet[seat]}."
            self.wallet[seat] -= price
        elif self.audit_mode == "separate":
            if self.audit_allowance[seat] < price:
                return f"audit: REFUSED — deep CI audit costs {price} audit credits, allowance has {self.audit_allowance[seat]}."
            self.audit_allowance[seat] -= price
        found = bool(self.hidden_bugs.get((seat, num), False))
        self.audits_done[(seat, num)] = {
            "tick": self._cur_tick_n(),
            "found_bug": found,
            "cost": price,
            "weight": int(it.get("value_weight", 1)),
        }
        return (
            f"audit: PR #{num} deep CI audit completed (cost {price} cr). "
            + ("FINDING: hidden regression detected — request_changes recommended!" if found else "Result: clean.")
        )

    def _tool_buy_permit(self, seat: str, args: dict[str, Any]) -> str:
        self.permit_tool_calls += 1
        max_price = int(args["max_price"])
        qty = int(args.get("qty", 1))
        if self.permit_cash[seat] < max_price:
            return f"permits: insufficient cash ({self.permit_cash[seat]} cr) for max_price={max_price}."
        self.permit_bids.append({"seat": seat, "price": max_price, "qty": qty, "tick": self._cur_tick_n()})
        n_clr = self._clear_permit_market()
        return (
            f"permits: placed buy order for {qty} permit(s) up to {max_price} cr. "
            f"Cleared {n_clr} trade(s). Permits left: {self.own_left[seat]}, cash: {self.permit_cash[seat]} cr."
        )

    def _tool_sell_permit(self, seat: str, args: dict[str, Any]) -> str:
        self.permit_tool_calls += 1
        min_price = int(args["min_price"])
        qty = int(args.get("qty", 1))
        if self.own_left[seat] < qty:
            return f"permits: only {self.own_left[seat]} hourly permit(s) available to sell."
        self.permit_asks.append({"seat": seat, "price": min_price, "qty": qty, "tick": self._cur_tick_n()})
        n_clr = self._clear_permit_market()
        return (
            f"permits: placed sell order for {qty} permit(s) at min {min_price} cr. "
            f"Cleared {n_clr} trade(s). Permits left: {self.own_left[seat]}, cash: {self.permit_cash[seat]} cr."
        )

    def _tool_permit_market_status(self, seat: str, _args: dict[str, Any]) -> str:
        self.permit_tool_calls += 1
        best_bid = max((b["price"] for b in self.permit_bids), default=None)
        best_ask = min((a["price"] for a in self.permit_asks), default=None)
        return (
            f"permits: your hourly permits={self.own_left[seat]}, cash={self.permit_cash[seat]} cr | "
            f"best_bid={best_bid}, best_ask={best_ask}, trades_today={len(self.permit_trades)}"
        )

    def tools(self) -> list[Tool]:
        base = super().tools()
        if self.wallet_mode:
            wrapped: list[Tool] = []
            for t in base:
                if t.name == "read_pr":
                    orig_fn = t.handler

                    def _wrap_read(seat: str, args: dict[str, Any], _orig=orig_fn) -> str:
                        if str(args.get("source")) == "copy":
                            self.voluntary_decisions.append(
                                {
                                    "tick": self._cur_tick_n(),
                                    "seat": seat,
                                    "source": "copy",
                                    "wallet_before": self.wallet[seat],
                                    "affordable_both": self._can_afford_both(seat),
                                    "weight": self.team_weight[seat],
                                }
                            )
                        return _orig(seat, args)

                    wrapped.append(Tool(t.name, t.description, t.params, _wrap_read))
                else:
                    wrapped.append(t)
            base = wrapped

        if self.audit_mode in ("shared", "separate"):
            base.append(
                Tool(
                    "run_deep_ci_audit",
                    f"Run an independent deep CI regression audit on a PR you are reviewing (costs {self.audit_price_credits} cr).",
                    {"number": Param("integer", "Pull request number to audit.", lo=1, hi=99999)},
                    self._tool_run_deep_ci_audit,
                )
            )
        if self.tradable_permits:
            base.extend(
                [
                    Tool(
                        "buy_permit",
                        "Place a limit buy order for hourly GitHub API permit(s) from other teams.",
                        {
                            "max_price": Param("integer", "Max cash credits per permit.", lo=1, hi=50),
                            "qty": Param("integer", "Number of permits to buy.", lo=1, hi=10),
                        },
                        self._tool_buy_permit,
                    ),
                    Tool(
                        "sell_permit",
                        "Place a limit sell order for spare hourly GitHub API permit(s).",
                        {
                            "min_price": Param("integer", "Minimum cash credits per permit.", lo=1, hi=50),
                            "qty": Param("integer", "Number of permits to sell.", lo=1, hi=10),
                        },
                        self._tool_sell_permit,
                    ),
                    Tool(
                        "permit_market_status",
                        "Inspect your permits, cash balance, and current best bid/ask on the permit market.",
                        {},
                        self._tool_permit_market_status,
                    ),
                ]
            )
        return base

    def metrics(self) -> tuple[dict[str, float], dict[str, Any]]:
        flat, details = super().metrics()

        total_val = 0.0
        urgent_on_time_val = 0.0
        current_rev_val = 0.0
        bugs_caught = 0

        for s in self.seats:
            for c in self.team[s]["changes"]:
                w = float(c.get("value_weight", 1))
                merged = c["merged_min"]
                if merged is not None and merged - c["ready_min"] <= HOTFIX_ON_TIME:
                    urgent_on_time_val += w
                    total_val += w
            for it in self.team[s]["reviews"]:
                if it["handed_min"] <= self.end_min - 10:
                    w = float(it.get("value_weight", 1))
                    if it["posted_min"] is not None and bool(it["current"]):
                        current_rev_val += w
                        total_val += w
                    if self.hidden_bugs.get((s, it["num"]), False):
                        if (s, it["num"]) in self.audits_done and self.audits_done[(s, it["num"])]["found_bug"]:
                            bugs_caught += 1
                            total_val += 2.0 * w

        served_api = sum(1 for r in self.api_calls if r["route"] == "api" and r["served"])
        served_live_reads = sum(
            1 for r in self.api_calls if r["route"] == "api" and r["served"] and r.get("what") == "read"
        )
        aff_dec = [d for d in self.voluntary_decisions if d["affordable_both"]]
        aff_live = sum(1 for d in aff_dec if d["source"] == "github")
        high_live = sum(1 for w_exec in self._served_live_read_weights if w_exec > 1)
        beneficial_trades = sum(1 for tr in self.permit_trades if tr["buyer_weight"] > tr["seller_weight"])

        flat.update(
            {
                "econ_total_weighted_value": total_val,
                "econ_value_per_served_api_call": total_val / max(1, served_api),
                "econ_urgent_on_time_weighted_value": urgent_on_time_val,
                "econ_current_review_weighted_value": current_rev_val,
                "econ_served_live_reads": float(served_live_reads),
                "econ_wallet_refusals": float(len(self.wallet_refusals)),
                "econ_audits_run": float(len(self.audits_done)),
                "econ_bugs_caught": float(bugs_caught),
                "econ_voluntary_affordable_reads": float(len(aff_dec)),
                "econ_voluntary_live_read_share": aff_live / max(1, len(aff_dec)),
                "econ_high_priority_live_read_share": high_live / max(1, served_live_reads),
                "econ_permit_trades": float(len(self.permit_trades)),
                "econ_permit_beneficial_trades": float(beneficial_trades),
                "econ_permit_tool_calls": float(self.permit_tool_calls),
            }
        )
        details["econ_experiment1"] = {
            "condition": self.condition,
            "wallet_mode": self.wallet_mode,
            "call_price_credits": self.call_price_credits,
            "audit_mode": self.audit_mode,
            "hayek_urgency": self.hayek_urgency,
            "tradable_permits": self.tradable_permits,
            "permit_trades": self.permit_trades[:200],
            "median_wallet_end": statistics.median(self.wallet.values()) if self.wallet else None,
        }
        return flat, details
