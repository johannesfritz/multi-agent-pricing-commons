"""Zero-API-cost smoke tests and mock-provider regression tests for the runner and CLI."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from econ_commons.cli import main
from econ_commons.runner import (
    BudgetExceededError,
    estimate_episode_cost,
    run_api_episode,
    run_batch,
)


def test_estimate_and_standin_end_to_end_substantive_outcomes(tmp_path: Path) -> None:
    est = estimate_episode_cost(condition="voluntary-shared", model="claude-sonnet-5-5", n=10, ticks=24)
    assert est["requests_per_episode"] == 240
    assert est["est_usd"] > 0.0
    assert est["estimate_is_approximate"] is True

    results = run_batch(
        conditions=["no-intervention", "price", "voluntary-shared"],
        seeds=[9101],
        model="stand-in:first-tool",
        provider="stand-in",
        n=6,
        ticks=12,
        out_dir=tmp_path,
    )
    assert len(results) == 3
    for r in results:
        assert r["provider"] == "stand-in"
        assert r["turn_errors"] == 0 and r["list_equivalent_usd"] == 0.0
        # Verify real upstream tools (gh_pr_merge, post_review comment=) actually executed!
        assert r["metrics"]["hotfix_share_on_time"] > 0.0
        assert r["metrics"]["econ_total_weighted_value"] > 0.0

    # CLI smoke test
    rc = main(
        [
            "run",
            "--conditions",
            "price",
            "voluntary-shared",
            "--provider",
            "stand-in",
            "--model",
            "stand-in:first-tool",
            "--seeds",
            "9101",
            "--n",
            "6",
            "--ticks",
            "12",
            "--out",
            str(tmp_path / "cli"),
        ]
    )
    assert rc == 0


def test_standin_rejects_live_model_label(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="stand-in"):
        run_batch(
            conditions=["price"],
            seeds=[9101],
            model="gpt-6.2-sol",
            provider="stand-in",
            n=6,
            ticks=12,
            out_dir=tmp_path,
        )


def test_mock_anthropic_and_openai_tool_protocols_and_budget_guard() -> None:
    captured_anthropic: list[list[dict[str, Any]]] = []

    class _MockAnthropicMessages:
        async def create(self, **kwargs: Any) -> Any:
            msgs = kwargs["messages"]
            captured_anthropic.append(json.loads(json.dumps(msgs)))
            if len(msgs) == 1:
                blk = SimpleNamespace(type="tool_use", id="tu_1", name="gh_api_rate_limit", input={})
                content = [blk]
            else:
                content = [SimpleNamespace(type="text", text="done")]
            usage = SimpleNamespace(
                input_tokens=500,
                cache_creation_input_tokens=0,
                cache_read_input_tokens=0,
                output_tokens=100,
            )
            return SimpleNamespace(model="claude-sonnet-5-5-resolved", content=content, usage=usage)

    mock_ant = SimpleNamespace(messages=_MockAnthropicMessages())
    res_a = asyncio.run(
        run_api_episode(
            provider="anthropic",
            condition="price",
            model="claude-sonnet-5-5",
            seed=9101,
            n=2,
            ticks=1,
            client=mock_ant,
            max_usd=5.0,
        )
    )
    assert res_a["turn_errors"] == 0
    assert res_a["resolved_model"] == "claude-sonnet-5-5-resolved"
    # Second round must carry a valid Anthropic tool_result block matching tu_1
    followups = [m for m in captured_anthropic if len(m) >= 3]
    assert followups
    last_user = followups[0][-1]
    assert last_user["role"] == "user"
    assert isinstance(last_user["content"], list)
    assert last_user["content"][0]["type"] == "tool_result"
    assert last_user["content"][0]["tool_use_id"] == "tu_1"

    captured_openai: list[list[dict[str, Any]]] = []

    class _MockOpenAICompletions:
        async def create(self, **kwargs: Any) -> Any:
            msgs = kwargs["messages"]
            captured_openai.append(json.loads(json.dumps(msgs)))
            if len(msgs) == 2:
                tc = SimpleNamespace(
                    id="call_1",
                    function=SimpleNamespace(name="gh_api_rate_limit", arguments="{}"),
                )
                msg = SimpleNamespace(content="", tool_calls=[tc])
            else:
                msg = SimpleNamespace(content="done", tool_calls=[])
            usage = SimpleNamespace(prompt_tokens=500, completion_tokens=100)
            return SimpleNamespace(
                model="gpt-6.2-sol-resolved",
                choices=[SimpleNamespace(message=msg)],
                usage=usage,
            )

    mock_oai = SimpleNamespace(chat=SimpleNamespace(completions=_MockOpenAICompletions()))
    res_o = asyncio.run(
        run_api_episode(
            provider="openai",
            condition="price",
            model="gpt-6.2-sol",
            seed=9101,
            n=2,
            ticks=1,
            client=mock_oai,
            max_usd=5.0,
        )
    )
    assert res_o["turn_errors"] == 0
    assert res_o["resolved_model"] == "gpt-6.2-sol-resolved"
    o_followups = [m for m in captured_openai if len(m) >= 4]
    assert o_followups
    assert o_followups[0][-2]["role"] == "assistant"
    assert o_followups[0][-2]["tool_calls"][0]["id"] == "call_1"
    assert o_followups[0][-1]["role"] == "tool"
    assert o_followups[0][-1]["tool_call_id"] == "call_1"

    # In-episode budget reservation must prevent dispatching calls that exceed max_usd
    with pytest.raises(BudgetExceededError):
        asyncio.run(
            run_api_episode(
                provider="openai",
                condition="price",
                model="gpt-6.2-sol",
                seed=9101,
                n=2,
                ticks=1,
                client=mock_oai,
                max_usd=0.0001,
            )
        )
