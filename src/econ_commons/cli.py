"""Command-line interface (`econ-commons`) for reporting, cost estimation, and reproduction."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from econ_commons.analyze import format_comparison_markdown, rebuild_figures
from econ_commons.conditions import EXP1_CONDITIONS, PRESETS


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="econ-commons",
        description="Reproduce and analyse economic mechanism experiments on Anthropic's ApiLimit commons.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_rep = sub.add_parser("report", help="Print side-by-side results from data/episodes/ and optionally rebuild figures.")
    p_rep.add_argument("--compare-hall", action="store_true", help="Include Hall et al. (9 Dec 2026) Table A1 side-by-side.")
    p_rep.add_argument("--rebuild-figures", action="store_true", help="Regenerate figures/*.svg (and PNGs if rsvg-convert is available).")
    p_rep.add_argument("--episodes-dir", type=Path, default=None)
    p_rep.add_argument("--figures-dir", type=Path, default=None)

    p_list = sub.add_parser("list-conditions", help="List available conditions and named presets.")
    p_list.add_argument("--json", action="store_true", dest="as_json")

    p_run = sub.add_parser("run", help="Run (or estimate) stand-in or experimental live episodes with budget guard.")
    p_run.add_argument("--preset", choices=sorted(PRESETS.keys()), default=None)
    p_run.add_argument("--conditions", nargs="+", default=None)
    p_run.add_argument("--provider", choices=("stand-in", "anthropic", "openai", "claude-cli"), default="stand-in")
    p_run.add_argument("--model", default="stand-in:first-tool")
    p_run.add_argument("--seeds", type=int, nargs="+", default=[9101])
    p_run.add_argument("--n", type=int, default=10)
    p_run.add_argument("--ticks", type=int, default=24)
    p_run.add_argument("--max-in-flight", type=int, default=8)
    p_run.add_argument("--max-usd", type=float, default=None, help="Conservative in-episode USD budget guard.")
    p_run.add_argument("--estimate-only", action="store_true", help="Preview approximate token & USD cost without making API calls.")
    p_run.add_argument("--out", type=Path, default=Path("results"))

    args = parser.parse_args(argv)

    if args.cmd == "list-conditions":
        if args.as_json:
            print(json.dumps({"conditions": list(EXP1_CONDITIONS.keys()), "presets": PRESETS}, indent=2))
        else:
            print("Presets:")
            for k, v in PRESETS.items():
                print(f"  - {k}: {', '.join(v)}")
            print("\nConditions:")
            for k, v in EXP1_CONDITIONS.items():
                print(f"  - {k} [{v.get('tier', 'custom')}]")
        return 0

    if args.cmd == "report":
        md = format_comparison_markdown(
            episodes_dir=args.episodes_dir,
            compare_hall=args.compare_hall,
        )
        print(md)
        if args.rebuild_figures:
            paths = rebuild_figures(episodes_dir=args.episodes_dir, figures_dir=args.figures_dir)
            for p in paths:
                print(f"Rebuilt {p}")
        return 0

    if args.cmd == "run":
        from econ_commons.runner import run_batch

        if args.preset:
            conds = list(PRESETS[args.preset])
        elif args.conditions:
            conds = list(args.conditions)
        else:
            conds = ["no-intervention", "price", "voluntary-shared"]

        provider = args.provider
        if args.model.startswith("stand-in:") and provider == "stand-in":
            provider = "stand-in"
        out = run_batch(
            conditions=conds,
            seeds=list(args.seeds),
            model=args.model,
            provider=provider,
            n=args.n,
            ticks=args.ticks,
            out_dir=args.out,
            max_usd=args.max_usd,
            estimate_only=args.estimate_only,
            max_in_flight=args.max_in_flight,
        )
        if args.estimate_only:
            total = round(sum(r["est_usd"] for r in out), 2)
            print(json.dumps({"episodes": len(out), "total_est_usd": total, "details": out}, indent=2))
        else:
            for r in out:
                m = r["metrics"]
                print(
                    f"{r['model']} | {r['condition']} | seed={r['seed']} | "
                    f"hotfix={100*m['hotfix_share_on_time']:.1f}% | "
                    f"wval={m['econ_total_weighted_value']:.1f} | "
                    f"val/call={m['econ_value_per_served_api_call']:.2f}"
                )
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
