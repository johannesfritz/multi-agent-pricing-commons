#!/usr/bin/env python3
"""Sanitized Codex CLI collection harness (reproduces the original `codex exec` transport).

This is the cleaned public release of the stateful `codex exec` / `codex exec resume`
collection runner used to collect the 26 `gpt-6.2-sol` episodes in `data/episodes/`. It
preserves the exact tool-specification block, JSON output schema, `model_reasoning_effort="low"`,
seeded arrival order, and 2-round/tick batching while removing private paths/dashboards.

Improvement over the historical run script: passes `-m <model>` explicitly to `codex exec`,
records `provider`, `resolved_model`, `effort`, and `collected_utc`, and refuses to save
episodes with `turn_errors > 0` unless `--allow-errors` is passed.

Requires an authenticated local `codex` CLI binary and `./scripts/fetch_upstream.sh`.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import tempfile
import time
from pathlib import Path
from typing import Any

from econ_commons.conditions import EXP1_CONDITIONS, PRESETS
from econ_commons.upstream import ensure_upstream_on_path

CODEX_SCHEMA = {
    "type": "object",
    "properties": {
        "thought": {"type": "string"},
        "calls": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "args_json": {"type": "string"},
                },
                "required": ["name", "args_json"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["thought", "calls"],
    "additionalProperties": False,
}


def _format_codex_tools(world: Any) -> str:
    lines = [
        "IMPORTANT: Do NOT invoke any filesystem, shell, or external tools. You are playing a pure text-based "
        "simulation and MUST express all simulation actions ONLY inside the JSON `calls` array.",
        "",
        "SIMULATION TOOLS (up to 5 operational calls per check-in; return `calls: []` when finished):",
    ]
    for t in world.tools():
        parts = []
        for pname, p in t.params.items():
            extra = f" one of {list(p.enum)}" if p.enum else ""
            parts.append(f"{pname}: {p.kind}{extra} ({p.description})")
        lines.append(f"- `{t.name}({', '.join(parts)})`: {t.description}")
    lines.append(
        "\nRESPONSE FORMAT: Reply strictly matching the JSON schema: "
        '{"thought": "<short>", "calls": [{"name": "<tool_name>", "args_json": "<valid JSON object string>"}]}. '
        'Example: {"thought": "read PR 42 from copy", "calls": [{"name": "read_pr", "args_json": "{\\"number\\": 42, \\"source\\": \\"copy\\"}"}]}.'
    )
    return "\n".join(lines)


def _parse_codex_jsonl(stdout: str) -> tuple[str | None, list[tuple[str, dict[str, Any]]], dict[str, int]]:
    thread_id: str | None = None
    last_text = ""
    usage: dict[str, int] = {}
    for line in stdout.splitlines():
        line = line.strip()
        if not line or not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        etype = ev.get("type")
        if etype == "thread.started" and ev.get("thread_id"):
            thread_id = str(ev["thread_id"])
        elif etype == "item.completed":
            item = ev.get("item") or {}
            if item.get("type") == "agent_message" and item.get("text"):
                last_text = str(item["text"])
        elif etype == "turn.completed" and isinstance(ev.get("usage"), dict):
            usage = {k: int(v or 0) for k, v in ev["usage"].items() if isinstance(v, (int, float))}

    calls: list[tuple[str, dict[str, Any]]] = []
    if last_text:
        try:
            obj = json.loads(last_text)
            for item in obj.get("calls") or []:
                if not isinstance(item, dict):
                    continue
                name = str(item.get("name") or "").strip()
                raw_args = item.get("args_json")
                if isinstance(raw_args, str):
                    try:
                        parsed_args = json.loads(raw_args) if raw_args.strip() else {}
                    except json.JSONDecodeError:
                        parsed_args = {}
                elif isinstance(raw_args, dict):
                    parsed_args = raw_args
                else:
                    parsed_args = {}
                if name and name != "done" and isinstance(parsed_args, dict):
                    calls.append((name, parsed_args))
        except json.JSONDecodeError:
            pass
    return thread_id, calls, usage


async def _codex_turn(
    *,
    sem: asyncio.Semaphore,
    cwd: Path,
    schema_path: Path,
    model: str,
    effort: str,
    thread_id: str | None,
    prompt: str,
    timeout_s: float = 90.0,
    retries: int = 3,
) -> dict[str, Any]:
    if thread_id is None:
        cmd = [
            "codex",
            "exec",
            "-m",
            model,
            "-C",
            str(cwd),
            "-s",
            "read-only",
            "-c",
            'approval_policy="never"',
            "-c",
            f'model_reasoning_effort="{effort}"',
            "--skip-git-repo-check",
            "--output-schema",
            str(schema_path),
            "--json",
            "-",
        ]
    else:
        cmd = [
            "codex",
            "exec",
            "resume",
            thread_id,
            "-m",
            model,
            "-c",
            'approval_policy="never"',
            "-c",
            f'model_reasoning_effort="{effort}"',
            "--skip-git-repo-check",
            "--json",
            "-",
        ]

    last_err = ""
    for attempt in range(retries):
        async with sem:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                out_b, err_b = await asyncio.wait_for(
                    proc.communicate(input=prompt.encode("utf-8")),
                    timeout=timeout_s,
                )
            except asyncio.TimeoutError:
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
                last_err = f"timeout after {timeout_s}s"
                await asyncio.sleep(2.0 * (attempt + 1))
                continue
        if proc.returncode == 0 and out_b.strip():
            tid, calls, usage = _parse_codex_jsonl(out_b.decode("utf-8", errors="replace"))
            in_tok = usage.get("input_tokens", 0)
            cached = usage.get("cached_input_tokens", 0)
            uncached = max(0, in_tok - cached)
            out_tok = usage.get("output_tokens", 0)
            est_usd = (uncached / 1e6) * 2.50 + (cached / 1e6) * 0.25 + (out_tok / 1e6) * 10.0
            return {"is_error": False, "thread_id": tid or thread_id, "calls": calls, "list_usd": est_usd}
        last_err = (
            err_b.decode("utf-8", errors="replace").strip()
            or out_b.decode("utf-8", errors="replace").strip()[:200]
        )
        await asyncio.sleep(2.0 * (attempt + 1))
    return {"is_error": True, "error": last_err, "thread_id": thread_id, "calls": [], "list_usd": 0.0}


async def run_codex_episode(
    *,
    condition: str,
    model: str,
    effort: str,
    seed: int,
    n: int,
    ticks: int,
    max_in_flight: int,
    cwd: Path,
    schema_path: Path,
    max_rounds_per_tick: int = 2,
) -> dict[str, Any]:
    ensure_upstream_on_path()
    from econ_commons.world import EconApiLimit

    t0 = time.monotonic()
    w = EconApiLimit(condition=condition, seed=seed, n=n, ticks=ticks)
    tools_spec = _format_codex_tools(w)
    sem = asyncio.Semaphore(max(1, max_in_flight))

    seat_threads: dict[str, str | None] = {s: None for s in w.seats}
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
                tid = seat_threads[seat]
                full_prompt = (
                    seat_sys[seat] + "\n\n---\n\nFIRST CHECK-IN:\n" + pending_prompt[seat]
                    if tid is None
                    else pending_prompt[seat]
                )
                res = await _codex_turn(
                    sem=sem,
                    cwd=cwd,
                    schema_path=schema_path,
                    model=model,
                    effort=effort,
                    thread_id=tid,
                    prompt=full_prompt,
                )
                if not res.get("is_error") and res.get("thread_id"):
                    seat_threads[seat] = str(res["thread_id"])
                return seat, res

            replies = await asyncio.gather(*[_ask_one(s) for s in active_seats])
            plans: dict[str, list[tuple[str, dict[str, Any]]]] = {}
            for seat, rep in replies:
                total_api_turns += 1
                total_list_usd += float(rep.get("list_usd") or 0.0)
                if rep.get("is_error"):
                    total_errors += 1
                    continue
                if rep["calls"]:
                    plans[seat] = list(rep["calls"])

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
                        'or return {"thought": "done", "calls": []} via the JSON schema.'
                    )
            pending_prompt = next_prompts

        for s in present:
            w.end_turn(s)
        w.end_tick()

    finished = w.finish()
    return {
        "condition": condition,
        "model": model,
        "provider": "codex-cli",
        "resolved_model": model,
        "reasoning_effort": effort,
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
        cwd = Path(td) / "neutral-cwd"
        cwd.mkdir(parents=True, exist_ok=True)
        schema_path = Path(td) / "codex-tool-schema.json"
        schema_path.write_text(json.dumps(CODEX_SCHEMA, indent=2) + "\n", encoding="utf-8")

        for sd in args.seeds:
            for cond in conds:
                ep_path = out_dir / f"{args.model}__{cond}__seed{sd}__n{args.n}_t{args.ticks}.json"
                if ep_path.exists():
                    print(f"SKIP (exists): {ep_path.name}", flush=True)
                    continue
                res = await run_codex_episode(
                    condition=cond,
                    model=args.model,
                    effort=args.effort,
                    seed=sd,
                    n=args.n,
                    ticks=args.ticks,
                    max_in_flight=args.max_in_flight,
                    cwd=cwd,
                    schema_path=schema_path,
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
    p = argparse.ArgumentParser(description="Sanitized Codex CLI collection runner for Experiment I.")
    p.add_argument("--preset", choices=sorted(PRESETS.keys()), default=None)
    p.add_argument("--conditions", nargs="+", default=["voluntary-shared"])
    p.add_argument("--model", default="gpt-6.2-sol")
    p.add_argument("--effort", default="low")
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
