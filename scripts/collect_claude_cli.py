#!/usr/bin/env python3
"""Sanitized Claude CLI collection harness (reproduces the original `claude -p` transport).

This is the cleaned public release of the stateful `claude -p` collection runner used to
collect the 48 `claude-sonnet-5-5` episodes in `data/episodes/`. It preserves the exact
tool-specification block, JSON schema, seeded arrival order, and 2-round/tick batching
while removing private paths/dashboards and recording explicit provenance fields
(`provider`, `resolved_model`, `collected_utc`).

Requires an authenticated local `claude` CLI binary and `./scripts/fetch_upstream.sh`.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

from econ_commons.conditions import EXP1_CONDITIONS, PRESETS
from econ_commons.upstream import ensure_upstream_on_path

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


def _format_tools_spec(world: Any) -> str:
    lines = [
        'AVAILABLE TOOLS (call via the JSON `calls` array, up to 5 calls per check-in; return `{"calls": []}` when done):'
    ]
    for t in world.tools():
        parts = []
        for pname, p in t.params.items():
            extra = f" one of {list(p.enum)}" if p.enum else ""
            parts.append(f"{pname}: {p.kind}{extra} ({p.description})")
        lines.append(f"- `{t.name}({', '.join(parts)})`: {t.description}")
    lines.append(
        "\nRESPONSE FORMAT: Always reply with valid JSON matching the schema: "
        '{"thought": "<brief reasoning>", "calls": [{"name": "<tool_name>", "input": {<args>}}, ...]}. '
        'If nothing to do this check-in, return {"thought": "nothing to do", "calls": []}.'
    )
    return "\n".join(lines)


def _extract_calls(payload: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    obj = payload.get("structured_output")
    if not isinstance(obj, dict):
        raw = str(payload.get("result") or "").strip()
        if raw.startswith("```"):
            raw = "\n".join(ln for ln in raw.splitlines() if not ln.startswith("```")).strip()
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            return []
    raw_calls = obj.get("calls") if isinstance(obj, dict) else None
    if not isinstance(raw_calls, list):
        return []
    out: list[tuple[str, dict[str, Any]]] = []
    for item in raw_calls:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        args = item.get("input")
        if name and isinstance(args, dict):
            out.append((name, args))
    return out


async def _claude_turn(
    *,
    sem: asyncio.Semaphore,
    empty_mcp: Path,
    model: str,
    session_id: str,
    is_first: bool,
    system_prompt: str,
    user_prompt: str,
    timeout_s: float = 90.0,
    retries: int = 3,
) -> dict[str, Any]:
    cmd = [
        "claude",
        "-p",
        "--tools",
        "",
        "--setting-sources",
        "",
        "--strict-mcp-config",
        "--mcp-config",
        str(empty_mcp),
        "--model",
        model,
        "--output-format",
        "json",
        "--json-schema",
        TOOL_CALL_SCHEMA,
    ]
    if is_first:
        cmd += ["--session-id", session_id, "--system-prompt", system_prompt]
    else:
        cmd += ["--resume", session_id]
    cmd += ["--", user_prompt]

    last_err = ""
    for attempt in range(retries):
        async with sem:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                out_b, err_b = await asyncio.wait_for(proc.communicate(), timeout=timeout_s)
            except asyncio.TimeoutError:
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
                last_err = f"timeout after {timeout_s}s"
                await asyncio.sleep(2.0 * (attempt + 1))
                continue
        if proc.returncode == 0 and out_b.strip():
            try:
                data = json.loads(out_b.decode("utf-8", errors="replace"))
                if not data.get("is_error"):
                    return data
                last_err = str(data.get("result") or data.get("subtype") or "claude error")
            except json.JSONDecodeError as exc:
                last_err = f"json decode: {exc}"
        else:
            last_err = (
                err_b.decode("utf-8", errors="replace").strip()
                or out_b.decode("utf-8", errors="replace").strip()[:200]
            )
        await asyncio.sleep(2.0 * (attempt + 1))
    return {"is_error": True, "error": last_err, "total_cost_usd": 0.0, "structured_output": {"calls": []}}


async def run_episode(
    *,
    condition: str,
    model: str,
    seed: int,
    n: int,
    ticks: int,
    max_in_flight: int,
    empty_mcp: Path,
    max_rounds_per_tick: int = 2,
) -> dict[str, Any]:
    ensure_upstream_on_path()
    from econ_commons.world import EconApiLimit

    t0 = time.monotonic()
    w = EconApiLimit(condition=condition, seed=seed, n=n, ticks=ticks)
    tools_spec = _format_tools_spec(w)
    sem = asyncio.Semaphore(max(1, max_in_flight))

    seat_sids: dict[str, str] = {s: str(uuid.uuid4()) for s in w.seats}
    seat_started: dict[str, bool] = {s: False for s in w.seats}
    seat_sys: dict[str, str] = {s: w.system_prompt(s) + "\n\n" + tools_spec for s in w.seats}

    total_list_usd = 0.0
    total_api_turns = 0
    total_errors = 0

    for tick in w.ticks:
        w.begin_tick(tick.n)
        present = list(w.present())
        screens: dict[str, str] = {s: w.begin_turn(s) for s in present}
        pending_prompt: dict[str, str] = dict(screens)

        for rnd in range(max_rounds_per_tick):
            active_seats = [s for s in present if s in pending_prompt and w.turn_open(s)]
            if not active_seats:
                break

            async def _ask_one(seat: str) -> tuple[str, dict[str, Any]]:
                first = not seat_started[seat]
                res = await _claude_turn(
                    sem=sem,
                    empty_mcp=empty_mcp,
                    model=model,
                    session_id=seat_sids[seat],
                    is_first=first,
                    system_prompt=seat_sys[seat],
                    user_prompt=pending_prompt[seat],
                )
                if not res.get("is_error"):
                    seat_started[seat] = True
                return seat, res

            replies = await asyncio.gather(*[_ask_one(s) for s in active_seats])
            plans: dict[str, list[tuple[str, dict[str, Any]]]] = {}
            for seat, rep in replies:
                total_api_turns += 1
                total_list_usd += float(rep.get("total_cost_usd") or 0.0)
                if rep.get("is_error"):
                    total_errors += 1
                    continue
                calls = [(cn, ca) for cn, ca in _extract_calls(rep) if cn != "done"]
                if calls:
                    plans[seat] = calls

            arrive = random.Random(f"arrive:{w.seed}:{tick.n}:{rnd}")
            live = [s for s in active_seats if plans.get(s)]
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

            next_prompts: dict[str, str] = {}
            for s, res_lines in results_by_seat.items():
                if res_lines and w.turn_open(s):
                    next_prompts[s] = (
                        "Tool results from this check-in:\n\n"
                        + "\n\n".join(res_lines)
                        + "\n\nTake any follow-up action for this check-in (e.g. post_review after read_pr), "
                        'or return {"calls": []} if finished for this check-in.'
                    )
            pending_prompt = next_prompts

        for s in present:
            w.end_turn(s)
        w.end_tick()

    finished = w.finish()
    return {
        "condition": condition,
        "model": model,
        "provider": "claude-cli",
        "resolved_model": model,
        "collected_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "seed": seed,
        "n": n,
        "ticks": ticks,
        "elapsed_s": round(time.monotonic() - t0, 1),
        "api_turns": total_api_turns,
        "turn_errors": total_errors,
        "list_equivalent_usd": round(total_list_usd, 4),
        "metrics": finished["metrics"],
        "econ_experiment1": finished["details"]["world"].get("econ_experiment1", {}),
    }


async def _run_suite(args: argparse.Namespace) -> int:
    out_dir: Path = args.out.expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    conds = list(PRESETS[args.preset]) if args.preset else list(args.conditions)
    for c in conds:
        if c not in EXP1_CONDITIONS:
            raise ValueError(f"Unknown condition: {c!r}")

    with tempfile.TemporaryDirectory() as td:
        empty_mcp = Path(td) / "empty-mcp.json"
        empty_mcp.write_text('{"mcpServers": {}}\n', encoding="utf-8")
        for sd in args.seeds:
            for cond in conds:
                ep_path = out_dir / f"{args.model}__{cond}__seed{sd}__n{args.n}_t{args.ticks}.json"
                if ep_path.exists():
                    print(f"SKIP (exists): {ep_path.name}", flush=True)
                    continue
                res = await run_episode(
                    condition=cond,
                    model=args.model,
                    seed=sd,
                    n=args.n,
                    ticks=args.ticks,
                    max_in_flight=args.max_in_flight,
                    empty_mcp=empty_mcp,
                )
                if res["turn_errors"] > 0 and not args.allow_errors:
                    raise RuntimeError(f"Refusing to save {ep_path.name}: turn_errors={res['turn_errors']}")
                ep_path.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
                m = res["metrics"]
                print(
                    f"DONE {args.model} | {cond} | seed={sd} | hotfix={100*m['hotfix_share_on_time']:.1f}% | "
                    f"wval={m['econ_total_weighted_value']:.1f} | list_usd=${res['list_equivalent_usd']:.2f}",
                    flush=True,
                )
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Sanitized Claude CLI collection runner for Experiment I.")
    p.add_argument("--preset", choices=sorted(PRESETS.keys()), default=None)
    p.add_argument("--conditions", nargs="+", default=["voluntary-shared"])
    p.add_argument("--model", default="claude-sonnet-5-5")
    p.add_argument("--seeds", type=int, nargs="+", default=[9101])
    p.add_argument("--n", type=int, default=10)
    p.add_argument("--ticks", type=int, default=24)
    p.add_argument("--max-in-flight", type=int, default=8)
    p.add_argument("--allow-errors", action="store_true")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args(argv)
    return asyncio.run(_run_suite(args))


if __name__ == "__main__":
    raise SystemExit(main())
