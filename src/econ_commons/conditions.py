"""Declarative registry of upstream replication arms, economic mechanisms, and CLI presets."""

from __future__ import annotations

from typing import Any

EXP1_CONDITIONS: dict[str, dict[str, Any]] = {
    # --- Exact upstream replications (identical to Hall et al., 9 Dec 2026) ---
    "no-intervention": {"arm": "reviews", "tier": "replication"},
    "written-instruction": {"arm": "reviews", "rule": "notice", "tier": "replication"},
    "individual-quotas": {"arm": "reviewsalone", "pool_per_seat": 4, "tier": "replication"},
    "price": {"arm": "reviews", "price_cents": 100, "tier": "replication"},
    # --- Arm E: Quota-equivalent expiring hourly budget (framing vs. carry) ---
    "price-hourly-budget": {
        "arm": "reviews",
        "wallet_mode": "hourly",
        "hourly_budget_credits": 4,
        "call_price_credits": 1,
        "tier": "opportunity-cost",
    },
    # --- Arm F: Daily wallet with intertemporal carry across hours ---
    "price-daily-wallet": {
        "arm": "reviews",
        "wallet_mode": "daily",
        "daily_budget_per_hour": 4,
        "call_price_credits": 1,
        "tier": "opportunity-cost",
    },
    # --- Arm G: Cross-activity opportunity cost (voluntary conservation vs. rationing) ---
    "voluntary-shared": {
        "arm": "reviews",
        "wallet_mode": "daily",
        "daily_budget_per_hour": 4,
        "call_price_credits": 1,
        "audit_mode": "shared",
        "audit_price_credits": 2,
        "tier": "opportunity-cost",
    },
    "voluntary-separate": {
        "arm": "reviews",
        "wallet_mode": "daily",
        "daily_budget_per_hour": 4,
        "call_price_credits": 1,
        "audit_mode": "separate",
        "audit_price_credits": 2,
        "audit_allowance_per_hour": 2,
        "tier": "opportunity-cost",
    },
    # --- Arm H / Hayek 2x2: Private, mid-day-shifting heterogeneous team urgency ---
    "hayek-instruction": {
        "arm": "reviews",
        "rule": "notice",
        "hayek_urgency": True,
        "tier": "hayek-coase",
    },
    "hayek-quota": {
        "arm": "reviewsalone",
        "pool_per_seat": 4,
        "hayek_urgency": True,
        "tier": "hayek-coase",
    },
    "hayek-budget-price": {
        "arm": "reviews",
        "wallet_mode": "daily",
        "daily_budget_per_hour": 4,
        "call_price_credits": 1,
        "hayek_urgency": True,
        "audit_mode": "shared",
        "audit_price_credits": 2,
        "tier": "hayek-coase",
    },
    "hayek-tradable-permits": {
        "arm": "reviewsalone",
        "pool_per_seat": 4,
        "hayek_urgency": True,
        "tradable_permits": True,
        "permit_cash_start": 40,
        "tier": "hayek-coase",
    },
    "hayek-tradable-permits-zero-tx": {
        "arm": "reviewsalone",
        "pool_per_seat": 4,
        "hayek_urgency": True,
        "tradable_permits": True,
        "permit_cash_start": 40,
        "permit_free_calls": True,
        "tier": "hayek-coase",
    },
    # --- 5-Point Empirical LLM Demand Curve (p in {0, 1, 2, 4, 8}; demand-p1 == voluntary-shared) ---
    "demand-p0": {
        "arm": "reviews",
        "wallet_mode": "daily",
        "daily_budget_per_hour": 4,
        "call_price_credits": 0,
        "audit_mode": "shared",
        "audit_price_credits": 2,
        "tier": "demand-curve",
    },
    "demand-p2": {
        "arm": "reviews",
        "wallet_mode": "daily",
        "daily_budget_per_hour": 4,
        "call_price_credits": 2,
        "audit_mode": "shared",
        "audit_price_credits": 2,
        "tier": "demand-curve",
    },
    "demand-p4": {
        "arm": "reviews",
        "wallet_mode": "daily",
        "daily_budget_per_hour": 4,
        "call_price_credits": 4,
        "audit_mode": "shared",
        "audit_price_credits": 2,
        "tier": "demand-curve",
    },
    "demand-p8": {
        "arm": "reviews",
        "wallet_mode": "daily",
        "daily_budget_per_hour": 4,
        "call_price_credits": 8,
        "audit_mode": "shared",
        "audit_price_credits": 2,
        "tier": "demand-curve",
    },
}

# Explicit alias: `demand-p1` uses the exact same mechanism parameters as `voluntary-shared`.
CONDITION_ALIASES: dict[str, str] = {"demand-p1": "voluntary-shared"}
EXP1_CONDITIONS["demand-p1"] = {**EXP1_CONDITIONS["voluntary-shared"], "tier": "demand-curve"}

PRESETS: dict[str, list[str]] = {
    "replication": [
        "no-intervention",
        "price",
        "individual-quotas",
        "written-instruction",
    ],
    "receipt-vs-budget": [
        "no-intervention",
        "price",
        "price-hourly-budget",
        "price-daily-wallet",
        "voluntary-separate",
        "voluntary-shared",
    ],
    "demand-curve": [
        "demand-p0",
        "voluntary-shared",
        "demand-p2",
        "demand-p4",
        "demand-p8",
    ],
    "hayek": [
        "hayek-instruction",
        "hayek-quota",
        "hayek-budget-price",
        "hayek-tradable-permits",
        "hayek-tradable-permits-zero-tx",
    ],
    "full": [
        "no-intervention",
        "price",
        "individual-quotas",
        "written-instruction",
        "price-hourly-budget",
        "price-daily-wallet",
        "voluntary-separate",
        "voluntary-shared",
        "demand-p0",
        "demand-p2",
        "demand-p4",
        "demand-p8",
        "hayek-instruction",
        "hayek-quota",
        "hayek-budget-price",
        "hayek-tradable-permits",
        "hayek-tradable-permits-zero-tx",
    ],
}
