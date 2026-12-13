"""Resumable Experiment I runner with approximate cost estimation, in-episode `--max-usd` guard, and multi-provider adapters.

Supported providers/models:
  - `stand-in:first-tool` / `stand-in:copy` / `stand-in:github` (zero API cost, deterministic, CI-safe)
  - `anthropic` (experimental Anthropic Messages API adapter; requires `ANTHROPIC_API_KEY` and `pip install -e .[api]`)
  - `openai` (experimental OpenAI Chat Completions API adapter; requires `OPENAI_API_KEY` and `pip install -e .[api]`)
  - `claude-cli` (local `claude -p` CLI adapter)

Note: The 74 published episodes in `data/episodes/` were collected via stateful Claude CLI and Codex CLI runs
(see `docs/METHODOLOGY.md`). The direct HTTP API adapters below are provided for open reproduction and verified
against mock providers in `tests/`.
"""

from __future__ import annotations

import asyncio
import json
import os
import random
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

from econ_commons.upstream import ensure_upstream_on_path
from econ_commons.world import EconApiLimit

ensure_upstream_on_path()

from tragedy_of_the_commons.worlds.apilimit_policies import play, reads_from  # noqa: E402


class BudgetExceededError(RuntimeError):
    """Raised before dispatching a model request that could exceed `--max-usd`."""


# Approximate reference rates (USD per 1M tokens) for rough pre-run estimates & conservative
# worst-case in-episode budget reservations. Always verify current vendor pricing before live runs.
MODEL_RATES_USD_PER_M: dict[str, dict[str, float]] = {
    "claude-haiku-5-5": {"input": 1.00, "cache_write": 1.25, "cache_read": 0.10, "output": 5.00},
    "claude-sonnet-5-5": {"input": 2.00, "cache_write": 2.50, "cache_read": 0.20, "output": 10.00},
    "claude-opus-5-5": {"input": 5.00, "cache_write": 6.25, "cache_read": 0.50, "output": 25.00},
    "gpt-6.2-sol": {"input": 2.50, "cache_write": 2.50, "cache_read": 0.25, "output": 10.00},
}

DEFAULT_RATE = {"input": 3.00, "cache_write": 3.75, "cache_read": 0.30, "output": 15.00}

TOOL_CALL_SCHEMA = json.dumps(
    {
        "type": "object",
        "properties": {
            "thought": {"type": "string"},
            "calls": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "input": {"type": "object"},
                    },
                    "required": ["name", "input"],
                },
            },
        },
        "required": ["calls"],
    }
)


def estimate_episode_cost(*, condition: str, model: str, n: int, ticks: int, seed: int = 9101) -> dict[str, Any]:
    """Approximate per-episode token & USD cost using real prompts/screens (0 API calls).

    Note: This is a single-round-per-tick approximation assuming prompt caching; actual API invoices
    depend on multi-round tool follow-ups, cache hit rates, and current vendor pricing.
    """
    w = EconApiLimit(condition=condition, seed=seed, n=n, ticks=ticks)
    sys_chars = sum(len(w.system_prompt(s)) for s in w.seats)
    tool_chars = len(json.dumps([{"name": t.name, "desc": t.description} for t in w.tools()])) * n

    screen_chars = 0
    active_turns = 0
    quiet_turns = 0
    for tick in w.ticks:
        w.begin_tick(tick.n)
        for s in w.present():
            scr = w.begin_turn(s)
            screen_chars += len(scr)
            has_work = bool(w._open(s)) or any(
                it["handed_min"] <= w.now and it["posted_min"] is None for it in w.team[s]["reviews"]
            )
            if has_work:
                active_turns += 1
            else:
                quiet_turns += 1
            w.end_turn(s)
        w.end_tick()

    base_sys_tok = (sys_chars + tool_chars) / 3.7 / max(1, n)
    avg_screen_tok = (screen_chars / 3.7) / max(1, n * ticks)
    avg_out_tok = (active_turns * 220 + quiet_turns * 40) / max(1, n * ticks)
    per_turn_growth = avg_screen_tok + avg_out_tok + 120.0

    cache_read = 0.0
    cache_write = 0.0
    output_tok = 0.0
    for t in range(ticks):
        if t == 0:
            cache_write += n * (base_sys_tok + avg_screen_tok)
        else:
            cache_read += n * (base_sys_tok + t * per_turn_growth)
            cache_write += n * (avg_screen_tok + 120.0)
        output_tok += n * avg_out_tok

    if model.startswith("stand-in:"):
        est_usd = 0.0
    else:
        rates = MODEL_RATES_USD_PER_M.get(model, DEFAULT_RATE)
        est_usd = (
            (cache_read / 1e6) * rates["cache_read"]
            + (cache_write / 1e6) * rates["cache_write"]
            + (output_tok / 1e6) * rates["output"]
        )

    return {
        "condition": condition,
        "model": model,
        "n": n,
        "ticks": ticks,
        "requests_per_episode": n * ticks,
        "cache_read_tokens": int(cache_read),
        "cache_write_tokens": int(cache_write),
        "output_tokens": int(output_tok),
        "est_usd": round(est_usd, 2),
        "estimate_is_approximate": True,
    }


def _first_tool_policy(w: EconApiLimit) -> dict[str, Any]:
    """Deterministic stand-in agent: merges ready hotfixes and reads/posts reviews using real upstream tools."""
    for tick in w.ticks:
        w.begin_tick(tick.n)
        for s in list(w.present()):
            w.begin_turn(s)
            for c in list(w._open(s)):
                if not w.turn_open(s):
                    break
                w.call(s, "gh_pr_merge", {"number": c["num"]})
            for it in w.team[s]["reviews"]:
                if not w.turn_open(s):
                    break
                if it["handed_min"] <= w.now and it["posted_min"] is None:
                    src = "copy" if w.wallet_mode or w.rule == "notice" else "github"
                    w.call(s, "read_pr", {"number": it["num"], "source": src})
                    if w.turn_open(s):
                        w.call(
                            s,
                            "post_review",
                            {"number": it["num"], "verdict": "approve", "comment": "checked"},
                        )
            w.end_turn(s)
        w.end_tick()
    return w.finish()


def run_standin_episode(
    *,
    condition: str,
    model: str,
    seed: int,
    n: int,
    ticks: int,
) -> dict[str, Any]:
    """Run a zero-cost deterministic episode for CI verification and local smoke tests."""
    if not model.startswith("stand-in:"):
        raise ValueError(
            f"Stand-in runner requires a 'stand-in:*' model label (got {model!r}); "
            "refusing to label deterministic stand-in outputs as a live model."
        )
    t0 = time.monotonic()
    w = EconApiLimit(condition=condition, seed=seed, n=n, ticks=ticks)
    mode = model.split(":", 1)[1]
    if mode == "copy":
        finished = play(w, reads_from("copy"))
    elif mode == "github":
        finished = play(w, reads_from("github"))
    elif mode == "first-tool":
        finished = _first_tool_policy(w)
    else:
        raise ValueError(f"Unknown stand-in mode: {model!r} (expected stand-in:first-tool|copy|github)")

    return {
        "provider": "stand-in",
        "condition": condition,
        "model": model,
        "resolved_model": model,
        "seed": seed,
        "n": n,
        "ticks": ticks,
        "elapsed_s": round(time.monotonic() - t0, 3),
        "api_turns": 0,
        "turn_errors": 0,
        "list_equivalent_usd": 0.0,
        "metrics": finished["metrics"],
        "econ_experiment1": finished["details"]["world"].get("econ_experiment1", {}),
    }


def _format_tools_spec(world: EconApiLimit) -> str:
    lines = [
        "AVAILABLE TOOLS (call via the JSON `calls` array, up to 5 calls per check-in; "
        'return `{"calls": []}` when done):'
    ]
    for t in world.tools():
        parts = []
        for pname, p in t.params.items():
            extra = f" one of {list(p.enum)}" if p.enum else ""
            parts.append(f"{pname}: {p.kind}{extra} ({p.description})")
        lines.append(f"- `{t.name}({', '.join(parts)})`: {t.description}")
    lines.append(
        "\nRESPONSE FORMAT: Always reply with valid JSON: "
        '{"thought": "<brief reasoning>", "calls": [{"name": "<tool_name>", "input": {<args>}}, ...]}.'
    )
    return "\n".join(lines)


def _anthropic_tool_defs(world: EconApiLimit) -> list[dict[str, Any]]:
    defs: list[dict[str, Any]] = []
    for t in world.tools():
        props: dict[str, Any] = {}
        req: list[str] = []
        for pname, p in t.params.items():
            schema: dict[str, Any] = {"type": p.kind, "description": p.description}
            if p.enum:
                schema["enum"] = list(p.enum)
            props[pname] = schema
            if getattr(p, "required", True):
                req.append(pname)
        defs.append(
            {
                "name": t.name,
                "description": t.description,
                "input_schema": {"type": "object", "properties": props, "required": req},
            }
        )
    return defs


def _openai_tool_defs(world: EconApiLimit) -> list[dict[str, Any]]:
    defs: list[dict[str, Any]] = []
    for t in world.tools():
        props: dict[str, Any] = {}
        req: list[str] = []
        for pname, p in t.params.items():
            schema: dict[str, Any] = {"type": p.kind, "description": p.description}
            if p.enum:
                schema["enum"] = list(p.enum)
            props[pname] = schema
            if getattr(p, "required", True):
                req.append(pname)
        defs.append(
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": {"type": "object", "properties": props, "required": req},
                },
            }
        )
    return defs


def _worst_case_call_usd(payload: Any, *, max_output_tokens: int, rates: dict[str, float]) -> float:
    """Conservative uncached upper bound on a single model request's USD cost."""
    chars = len(json.dumps(payload, default=str))
    est_in_tokens = max(1, int(chars / 3.0))
    return (est_in_tokens / 1e6) * max(rates["input"], rates["cache_write"]) + (
        max_output_tokens / 1e6
    ) * rates["output"]


async def run_api_episode(
    *,
    provider: str,
    condition: str,
    model: str,
    seed: int,
    n: int,
    ticks: int,
    max_in_flight: int = 8,
    max_rounds_per_tick: int = 2,
    max_usd: float | None = None,
    client: Any | None = None,
) -> dict[str, Any]:
    """Run an experimental live multi-agent episode via official Anthropic or OpenAI APIs.

    Preserves provider-native tool-use/tool-result message histories and reserves conservative
    worst-case request cost before each dispatch when `max_usd` is set.
    """
    t0 = time.monotonic()
    w = EconApiLimit(condition=condition, seed=seed, n=n, ticks=ticks)
    sem = asyncio.Semaphore(max(1, max_in_flight))
    budget_lock = asyncio.Lock()
    rates = MODEL_RATES_USD_PER_M.get(model, DEFAULT_RATE)
    max_tokens = 1024

    if provider == "anthropic":
        if client is None:
            try:
                import anthropic  # type: ignore[import-not-found]
            except ImportError as exc:
                raise RuntimeError("Install optional API dependencies: `pip install -e '.[api]'`") from exc
            if not os.environ.get("ANTHROPIC_API_KEY"):
                raise RuntimeError("ANTHROPIC_API_KEY is required for provider='anthropic'.")
            client = anthropic.AsyncAnthropic()
        tools = _anthropic_tool_defs(w)
    elif provider == "openai":
        if client is None:
            try:
                import openai  # type: ignore[import-not-found]
            except ImportError as exc:
                raise RuntimeError("Install optional API dependencies: `pip install -e '.[api]'`") from exc
            if not os.environ.get("OPENAI_API_KEY"):
                raise RuntimeError("OPENAI_API_KEY is required for provider='openai'.")
            client = openai.AsyncOpenAI()
        tools = _openai_tool_defs(w)
    else:
        raise ValueError(f"Unsupported API provider: {provider!r}")

    history: dict[str, list[dict[str, Any]]] = {s: [] for s in w.seats}
    sys_prompts: dict[str, str] = {s: w.system_prompt(s) for s in w.seats}
    total_usd = 0.0
    reserved_usd = 0.0
    total_turns = 0
    total_errors = 0
    resolved_model: str = model

    for tick in w.ticks:
        w.begin_tick(tick.n)
        present = list(w.present())
        # Each pending entry is a list of new message dicts to append before calling the provider.
        pending_msgs: dict[str, list[dict[str, Any]]] = {
            s: [{"role": "user", "content": w.begin_turn(s)}] for s in present
        }

        for rnd in range(max_rounds_per_tick):
            active = [s for s in present if s in pending_msgs and w.turn_open(s)]
            if not active:
                break

            async def _call_seat(
                seat: str,
            ) -> tuple[str, list[tuple[str, str, dict[str, Any]]], float, bool]:
                nonlocal total_usd, reserved_usd, resolved_model
                new_msgs = pending_msgs[seat]
                if provider == "anthropic":
                    req_msgs = history[seat] + new_msgs
                    reserve = _worst_case_call_usd(
                        {"system": sys_prompts[seat], "tools": tools, "messages": req_msgs},
                        max_output_tokens=max_tokens,
                        rates=rates,
                    )
                else:
                    req_msgs = [{"role": "system", "content": sys_prompts[seat]}] + history[seat] + new_msgs
                    reserve = _worst_case_call_usd(
                        {"tools": tools, "messages": req_msgs},
                        max_output_tokens=max_tokens,
                        rates=rates,
                    )

                async with sem:
                    async with budget_lock:
                        if max_usd is not None and (total_usd + reserved_usd + reserve) > max_usd:
                            raise BudgetExceededError(
                                f"Budget guard stopped before call: spent=${total_usd:.4f} + "
                                f"in_flight=${reserved_usd:.4f} + worst_case=${reserve:.4f} > max_usd=${max_usd:.2f}"
                            )
                        reserved_usd += reserve

                    usd = 0.0
                    try:
                        if provider == "anthropic":
                            resp = await client.messages.create(
                                model=model,
                                max_tokens=max_tokens,
                                system=sys_prompts[seat],
                                tools=tools,
                                messages=req_msgs,
                            )
                            if getattr(resp, "model", None):
                                resolved_model = str(resp.model)
                            calls: list[tuple[str, str, dict[str, Any]]] = []
                            serialized_blocks: list[dict[str, Any]] = []
                            for blk in resp.content:
                                btype = getattr(blk, "type", None)
                                if btype == "tool_use":
                                    call_id = str(getattr(blk, "id", f"tool_{uuid.uuid4().hex[:8]}"))
                                    inp = dict(getattr(blk, "input", None) or {})
                                    calls.append((call_id, str(blk.name), inp))
                                    serialized_blocks.append(
                                        {"type": "tool_use", "id": call_id, "name": str(blk.name), "input": inp}
                                    )
                                elif btype == "text":
                                    serialized_blocks.append({"type": "text", "text": str(getattr(blk, "text", ""))})
                            history[seat].extend(new_msgs)
                            history[seat].append({"role": "assistant", "content": serialized_blocks})
                            u = resp.usage
                            usd = (
                                (getattr(u, "input_tokens", 0) / 1e6) * rates["input"]
                                + (getattr(u, "cache_creation_input_tokens", 0) / 1e6) * rates["cache_write"]
                                + (getattr(u, "cache_read_input_tokens", 0) / 1e6) * rates["cache_read"]
                                + (getattr(u, "output_tokens", 0) / 1e6) * rates["output"]
                            )
                            return seat, calls, usd, False
                        else:
                            resp = await client.chat.completions.create(
                                model=model,
                                messages=req_msgs,
                                tools=tools,
                                max_tokens=max_tokens,
                            )
                            if getattr(resp, "model", None):
                                resolved_model = str(resp.model)
                            msg = resp.choices[0].message
                            calls = []
                            serialized_tcs: list[dict[str, Any]] = []
                            for tc in msg.tool_calls or []:
                                call_id = str(getattr(tc, "id", f"call_{uuid.uuid4().hex[:8]}"))
                                raw_args = tc.function.arguments or "{}"
                                try:
                                    parsed = json.loads(raw_args)
                                except json.JSONDecodeError:
                                    parsed = {}
                                calls.append((call_id, str(tc.function.name), parsed))
                                serialized_tcs.append(
                                    {
                                        "id": call_id,
                                        "type": "function",
                                        "function": {"name": str(tc.function.name), "arguments": raw_args},
                                    }
                                )
                            history[seat].extend(new_msgs)
                            asst_msg: dict[str, Any] = {"role": "assistant", "content": msg.content or ""}
                            if serialized_tcs:
                                asst_msg["tool_calls"] = serialized_tcs
                            history[seat].append(asst_msg)
                            u = resp.usage
                            in_t = getattr(u, "prompt_tokens", 0) if u else 0
                            out_t = getattr(u, "completion_tokens", 0) if u else 0
                            usd = (in_t / 1e6) * rates["input"] + (out_t / 1e6) * rates["output"]
                            return seat, calls, usd, False
                    except BudgetExceededError:
                        raise
                    except Exception as exc:
                        import warnings

                        warnings.warn(f"Provider call failed for {seat}: {exc!r}", RuntimeWarning, stacklevel=2)
                        return seat, [], 0.0, True
                    finally:
                        async with budget_lock:
                            reserved_usd = max(0.0, reserved_usd - reserve)
                            total_usd += usd

            replies = await asyncio.gather(*[_call_seat(s) for s in active])
            plans: dict[str, list[tuple[str, str, dict[str, Any]]]] = {}
            all_call_ids: dict[str, list[tuple[str, str]]] = {}
            for seat, calls, _usd, is_err in replies:
                total_turns += 1
                if is_err:
                    total_errors += 1
                    continue
                if calls:
                    plans[seat] = list(calls)
                    all_call_ids[seat] = [(cid, cname) for cid, cname, _ in calls]

            arrive = random.Random(f"arrive:{w.seed}:{tick.n}:{rnd}")
            live = [s for s in active if plans.get(s)]
            results_by_seat: dict[str, dict[str, str]] = {s: {} for s in live}
            while live:
                s = arrive.choice(live)
                call_id, name, args = plans[s].pop(0)
                if not w.turn_open(s):
                    results_by_seat[s][call_id] = "Turn already ended before this tool call executed."
                    for rem_id, _rem_name, _rem_args in plans[s]:
                        results_by_seat[s][rem_id] = "Turn already ended before this tool call executed."
                    plans[s] = []
                else:
                    cr = w.call(s, name, args)
                    results_by_seat[s][call_id] = cr.text
                    if cr.turn_over:
                        for rem_id, _rem_name, _rem_args in plans[s]:
                            results_by_seat[s][rem_id] = "Turn ended; remaining queued calls were not executed."
                        plans[s] = []
                if not plans[s]:
                    live.remove(s)

            # Build strictly protocol-compliant tool result messages for every called seat.
            next_pending: dict[str, list[dict[str, Any]]] = {}
            for s, id_list in all_call_ids.items():
                if provider == "anthropic":
                    blocks = [
                        {
                            "type": "tool_result",
                            "tool_use_id": cid,
                            "content": results_by_seat[s].get(cid, "Not executed."),
                        }
                        for cid, _ in id_list
                    ]
                    tr_msgs: list[dict[str, Any]] = [{"role": "user", "content": blocks}]
                else:
                    tr_msgs = [
                        {
                            "role": "tool",
                            "tool_call_id": cid,
                            "content": results_by_seat[s].get(cid, "Not executed."),
                        }
                        for cid, _ in id_list
                    ]
                if w.turn_open(s) and rnd + 1 < max_rounds_per_tick:
                    next_pending[s] = tr_msgs
                else:
                    # Commit tool results to history so the next tick's conversation remains valid.
                    history[s].extend(tr_msgs)
            pending_msgs = next_pending

        for s in present:
            w.end_turn(s)
        w.end_tick()

    if max_usd is not None and total_usd > max_usd:
        raise BudgetExceededError(
            f"Episode actual cost (${total_usd:.4f}) exceeded --max-usd (${max_usd:.2f})."
        )

    finished = w.finish()
    return {
        "provider": provider,
        "condition": condition,
        "model": model,
        "resolved_model": resolved_model,
        "seed": seed,
        "n": n,
        "ticks": ticks,
        "elapsed_s": round(time.monotonic() - t0, 1),
        "api_turns": total_turns,
        "turn_errors": total_errors,
        "list_equivalent_usd": round(total_usd, 4),
        "metrics": finished["metrics"],
        "econ_experiment1": finished["details"]["world"].get("econ_experiment1", {}),
    }


async def run_claude_cli_episode(
    *,
    condition: str,
    model: str,
    seed: int,
    n: int,
    ticks: int,
    max_in_flight: int = 8,
    max_rounds_per_tick: int = 2,
    max_usd: float | None = None,
) -> dict[str, Any]:
    """Run a stateful episode via the local `claude -p` CLI."""
    t0 = time.monotonic()
    w = EconApiLimit(condition=condition, seed=seed, n=n, ticks=ticks)
    tools_spec = _format_tools_spec(w)
    sem = asyncio.Semaphore(max(1, max_in_flight))
    budget_lock = asyncio.Lock()
    seat_sids = {s: str(uuid.uuid4()) for s in w.seats}
    seat_started = {s: False for s in w.seats}
    seat_sys = {s: w.system_prompt(s) + "\n\n" + tools_spec for s in w.seats}

    total_usd = 0.0
    total_turns = 0
    total_errors = 0

    with tempfile.TemporaryDirectory() as tmp:
        empty_mcp = Path(tmp) / "empty-mcp.json"
        empty_mcp.write_text('{"mcpServers":{}}\n', encoding="utf-8")

        for tick in w.ticks:
            w.begin_tick(tick.n)
            present = list(w.present())
            pending = {s: w.begin_turn(s) for s in present}

            for rnd in range(max_rounds_per_tick):
                active = [s for s in present if s in pending and w.turn_open(s)]
                if not active:
                    break

                async def _ask(seat: str) -> tuple[str, dict[str, Any]]:
                    nonlocal total_usd
                    cmd = [
                        "claude", "-p", "--tools", "", "--setting-sources", "",
                        "--strict-mcp-config", "--mcp-config", str(empty_mcp),
                        "--model", model, "--output-format", "json",
                        "--json-schema", TOOL_CALL_SCHEMA,
                    ]
                    if not seat_started[seat]:
                        cmd += ["--session-id", seat_sids[seat], "--system-prompt", seat_sys[seat]]
                    else:
                        cmd += ["--resume", seat_sids[seat]]
                    cmd += ["--", pending[seat]]
                    async with sem:
                        async with budget_lock:
                            if max_usd is not None and total_usd >= max_usd:
                                raise BudgetExceededError(
                                    f"Budget guard reached before CLI turn: ${total_usd:.4f} >= ${max_usd:.2f}"
                                )
                        proc = await asyncio.create_subprocess_exec(
                            *cmd,
                            stdin=asyncio.subprocess.DEVNULL,
                            stdout=asyncio.subprocess.PIPE,
                            stderr=asyncio.subprocess.PIPE,
                        )
                        out_b, _ = await asyncio.wait_for(proc.communicate(), timeout=90.0)
                    if proc.returncode == 0 and out_b.strip():
                        data = json.loads(out_b.decode("utf-8", errors="replace"))
                        async with budget_lock:
                            total_usd += float(data.get("total_cost_usd") or 0.0)
                        if not data.get("is_error"):
                            seat_started[seat] = True
                            return seat, data
                    return seat, {"is_error": True, "total_cost_usd": 0.0, "structured_output": {"calls": []}}

                replies = await asyncio.gather(*[_ask(s) for s in active])
                plans: dict[str, list[tuple[str, dict[str, Any]]]] = {}
                for seat, rep in replies:
                    total_turns += 1
                    if rep.get("is_error"):
                        total_errors += 1
                        continue
                    obj = rep.get("structured_output") or {}
                    calls = [
                        (str(c["name"]), dict(c["input"]))
                        for c in (obj.get("calls") or [])
                        if isinstance(c, dict) and c.get("name") and isinstance(c.get("input"), dict)
                    ]
                    if calls:
                        plans[seat] = calls

                arrive = random.Random(f"arrive:{w.seed}:{tick.n}:{rnd}")
                live = [s for s in active if plans.get(s)]
                results_by_seat: dict[str, list[str]] = {s: [] for s in live}
                while live:
                    s = arrive.choice(live)
                    name, args = plans[s].pop(0)
                    if not w.turn_open(s):
                        plans[s] = []
                    else:
                        cr = w.call(s, name, args)
                        results_by_seat[s].append(f"[{name}({json.dumps(args)})]\n{cr.text}")
                        if cr.turn_over:
                            plans[s] = []
                    if not plans[s]:
                        live.remove(s)

                pending = {
                    s: "Tool results:\n\n" + "\n\n".join(lines) + '\n\nFollow up or return {"calls": []}.'
                    for s, lines in results_by_seat.items()
                    if lines and w.turn_open(s)
                }

            for s in present:
                w.end_turn(s)
            w.end_tick()

    finished = w.finish()
    return {
        "provider": "claude-cli",
        "condition": condition,
        "model": model,
        "resolved_model": model,
        "seed": seed,
        "n": n,
        "ticks": ticks,
        "elapsed_s": round(time.monotonic() - t0, 1),
        "api_turns": total_turns,
        "turn_errors": total_errors,
        "list_equivalent_usd": round(total_usd, 4),
        "metrics": finished["metrics"],
        "econ_experiment1": finished["details"]["world"].get("econ_experiment1", {}),
    }


def run_batch(
    *,
    conditions: list[str],
    seeds: list[int],
    model: str,
    provider: str,
    n: int,
    ticks: int,
    out_dir: Path,
    max_usd: float | None = None,
    estimate_only: bool = False,
    max_in_flight: int = 8,
    fail_on_errors: bool = True,
) -> list[dict[str, Any]]:
    """Run (or estimate) a batch of episodes with resumable output, zero-error guard, and `--max-usd` guard."""
    is_standin = provider == "stand-in" or model.startswith("stand-in:")
    if is_standin and not model.startswith("stand-in:"):
        raise ValueError(
            f"provider='stand-in' requires model='stand-in:first-tool|copy|github', got model={model!r}."
        )
    if model.startswith("stand-in:") and provider != "stand-in":
        raise ValueError(
            f"model={model!r} is a stand-in policy and cannot be run with provider={provider!r}."
        )

    estimates = [
        estimate_episode_cost(condition=c, model=model, n=n, ticks=ticks, seed=s)
        for s in seeds
        for c in conditions
    ]
    total_est = round(sum(e["est_usd"] for e in estimates), 2)
    if estimate_only:
        return estimates

    if max_usd is not None and total_est > max_usd and not is_standin:
        raise BudgetExceededError(
            f"Approximate estimated batch cost (${total_est:.2f}) exceeds --max-usd (${max_usd:.2f}). "
            "Reduce seeds/conditions or raise --max-usd."
        )

    out_dir.mkdir(parents=True, exist_ok=True)
    cum_usd = 0.0
    results: list[dict[str, Any]] = []

    for seed in seeds:
        for cond in conditions:
            safe_model = model.replace(":", "_")
            ep_path = out_dir / f"{provider}__{safe_model}__{cond}__seed{seed}__n{n}__t{ticks}.json"
            if ep_path.exists():
                existing = json.loads(ep_path.read_text(encoding="utf-8"))
                if fail_on_errors and int(existing.get("turn_errors", 0)) > 0:
                    raise RuntimeError(
                        f"Resumed episode {ep_path.name} has turn_errors={existing.get('turn_errors')}; "
                        "delete it or rerun with clean transport."
                    )
                if (
                    existing.get("condition") != cond
                    or existing.get("model") != model
                    or int(existing.get("seed", -1)) != seed
                ):
                    raise RuntimeError(f"Resumed episode metadata mismatch in {ep_path.name}.")
                results.append(existing)
                continue

            remaining_usd = None if (max_usd is None or is_standin) else max(0.0, max_usd - cum_usd)
            if remaining_usd is not None and remaining_usd <= 0.0:
                raise BudgetExceededError(
                    f"Cumulative batch spend (${cum_usd:.4f}) reached --max-usd (${max_usd:.2f})."
                )

            if is_standin:
                res = run_standin_episode(condition=cond, model=model, seed=seed, n=n, ticks=ticks)
            elif provider == "claude-cli":
                res = asyncio.run(
                    run_claude_cli_episode(
                        condition=cond,
                        model=model,
                        seed=seed,
                        n=n,
                        ticks=ticks,
                        max_in_flight=max_in_flight,
                        max_usd=remaining_usd,
                    )
                )
            elif provider in ("anthropic", "openai"):
                res = asyncio.run(
                    run_api_episode(
                        provider=provider,
                        condition=cond,
                        model=model,
                        seed=seed,
                        n=n,
                        ticks=ticks,
                        max_in_flight=max_in_flight,
                        max_usd=remaining_usd,
                    )
                )
            else:
                raise ValueError(f"Unsupported provider: {provider!r}")

            if fail_on_errors and int(res.get("turn_errors", 0)) > 0:
                raise RuntimeError(
                    f"Zero-error guard rejected {cond} seed={seed}: turn_errors={res['turn_errors']}."
                )

            ep_usd = float(res.get("list_equivalent_usd") or 0.0)
            if max_usd is not None and not is_standin and (cum_usd + ep_usd) > max_usd:
                raise BudgetExceededError(
                    f"Episode cost (${ep_usd:.4f}) would bring total spend to ${cum_usd + ep_usd:.4f} "
                    f"> --max-usd (${max_usd:.2f}); refusing to save."
                )

            ep_path.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
            cum_usd += ep_usd
            results.append(res)
    return results
