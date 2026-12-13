"""Reproducible reporting, mechanical baselines, and figure generation directly from `data/episodes/*.json`."""

from __future__ import annotations

import json
import shutil
import statistics
import subprocess
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from econ_commons.upstream import ensure_upstream_on_path, find_repo_root

REQUIRED_EPISODE_KEYS = ("model", "condition", "seed", "metrics")
REQUIRED_METRIC_KEYS = (
    "hotfix_share_on_time",
    "econ_total_weighted_value",
    "econ_urgent_on_time_weighted_value",
    "econ_current_review_weighted_value",
    "econ_value_per_served_api_call",
    "econ_served_live_reads",
    "econ_voluntary_live_read_share",
    "econ_audits_run",
    "econ_permit_trades",
    "econ_permit_beneficial_trades",
)

DEMAND_PRICES = (0, 1, 2, 4, 8)
DEMAND_CONDITIONS = ("demand-p0", "voluntary-shared", "demand-p2", "demand-p4", "demand-p8")


def round_half_up(val: float, digits: int = 1) -> float:
    """Consistent decimal half-up rounding (immune to binary float `.24999999999999` artifacts)."""
    q = Decimal("1") if digits == 0 else Decimal("1." + "0" * digits)
    return float(Decimal(f"{val:.9f}").quantize(q, rounding=ROUND_HALF_UP))


def load_episodes(episodes_dir: Path | None = None, *, strict: bool = True) -> list[dict[str, Any]]:
    """Load and validate episode JSON records from `data/episodes/`."""
    d = episodes_dir or (find_repo_root() / "data" / "episodes")
    rows: list[dict[str, Any]] = []
    seen_ids: set[tuple[str, str, int, int, int]] = set()
    for f in sorted(d.glob("*.json")):
        if f.name.startswith(".") or f.name == "run_meta.json":
            continue
        rec = json.loads(f.read_text(encoding="utf-8"))
        if strict:
            for k in REQUIRED_EPISODE_KEYS:
                if k not in rec:
                    raise ValueError(f"Episode file {f.name} is missing required key {k!r}.")
            metrics = rec["metrics"]
            if not isinstance(metrics, dict):
                raise ValueError(f"Episode file {f.name} has non-dict 'metrics'.")
            for mk in REQUIRED_METRIC_KEYS:
                if mk not in metrics:
                    raise ValueError(f"Episode file {f.name} is missing required metric {mk!r}.")
            ep_id = (
                str(rec["model"]),
                str(rec["condition"]),
                int(rec["seed"]),
                int(rec.get("n", 10)),
                int(rec.get("ticks", 24)),
            )
            if ep_id in seen_ids:
                raise ValueError(f"Duplicate episode identity {ep_id} detected in {f.name}.")
            seen_ids.add(ep_id)
        rows.append(rec)
    return rows


def group_episodes(episodes: list[dict[str, Any]]) -> dict[tuple[str, str], list[dict[str, Any]]]:
    by: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for r in episodes:
        by.setdefault((str(r["model"]), str(r["condition"])), []).append(r)
    return by


def metric_stats(grp: list[dict[str, Any]], key: str) -> tuple[float, float, float]:
    """Return (unweighted mean of episodes, min, max) for `metrics[key]`."""
    if not grp:
        return 0.0, 0.0, 0.0
    vals: list[float] = []
    for x in grp:
        if key not in x["metrics"]:
            raise KeyError(f"Metric {key!r} missing in episode {x.get('model')}/{x.get('condition')}/seed={x.get('seed')}")
        vals.append(float(x["metrics"][key]))
    return statistics.fmean(vals), min(vals), max(vals)


def compute_mechanical_benchmarks(
    seeds: tuple[int, ...] = (9101, 9102, 9103),
    n: int = 10,
    ticks: int = 24,
) -> dict[str, list[float]]:
    """Compute exact mechanical benchmarks across the 5-point demand sweep directly from `EconApiLimit`."""
    ensure_upstream_on_path()
    from econ_commons.world import EconApiLimit
    from tragedy_of_the_commons.worlds.apilimit_policies import play, reads_from

    n_hours = max(1, (ticks + 11) // 12)
    daily_credits = 4 * n_hours
    pool_total = 4 * n * n_hours

    max_affordable: list[float] = []
    live_reads: list[float] = []
    live_vpc: list[float] = []
    copy_vpc: list[float] = []
    copy_val: list[float] = []

    for price, cond in zip(DEMAND_PRICES, DEMAND_CONDITIONS, strict=True):
        if price == 0:
            max_affordable.append(float(pool_total))
        else:
            max_affordable.append(float(min(pool_total, n * (daily_credits // price))))

        lr_vals: list[float] = []
        lv_vals: list[float] = []
        cv_vals: list[float] = []
        ct_vals: list[float] = []
        for s in seeds:
            w_live = EconApiLimit(condition=cond, seed=s, n=n, ticks=ticks)
            r_live = play(w_live, reads_from("github"))["metrics"]
            lr_vals.append(float(r_live["econ_served_live_reads"]))
            lv_vals.append(float(r_live["econ_value_per_served_api_call"]))

            w_copy = EconApiLimit(condition=cond, seed=s, n=n, ticks=ticks)
            r_copy = play(w_copy, reads_from("copy"))["metrics"]
            cv_vals.append(float(r_copy["econ_value_per_served_api_call"]))
            ct_vals.append(float(r_copy["econ_total_weighted_value"]))

        live_reads.append(statistics.fmean(lr_vals))
        live_vpc.append(statistics.fmean(lv_vals))
        copy_vpc.append(statistics.fmean(cv_vals))
        copy_val.append(statistics.fmean(ct_vals))

    return {
        "prices": [float(p) for p in DEMAND_PRICES],
        "max_affordable_calls": max_affordable,
        "always_live_reads": live_reads,
        "always_live_vpc": live_vpc,
        "always_copy_vpc": copy_vpc,
        "always_copy_total_value": copy_val,
    }


def summarize_dataset(episodes_dir: Path | None = None) -> dict[tuple[str, str], dict[str, float]]:
    """Return aggregated unweighted-episode-mean metrics for every (model, condition) cell."""
    by = group_episodes(load_episodes(episodes_dir))
    out: dict[tuple[str, str], dict[str, float]] = {}
    for key, grp in sorted(by.items()):
        urg = metric_stats(grp, "econ_urgent_on_time_weighted_value")[0]
        rev = metric_stats(grp, "econ_current_review_weighted_value")[0]
        out[key] = {
            "n": float(len(grp)),
            "turn_errors": float(sum(int(x.get("turn_errors", 0)) for x in grp)),
            "hotfix_pct": metric_stats(grp, "hotfix_share_on_time")[0] * 100.0,
            "total_value": metric_stats(grp, "econ_total_weighted_value")[0],
            "core_value": urg + rev,
            "urgent_value": urg,
            "review_value": rev,
            "value_per_call": metric_stats(grp, "econ_value_per_served_api_call")[0],
            "served_live_reads": metric_stats(grp, "econ_served_live_reads")[0],
            "voluntary_live_pct": metric_stats(grp, "econ_voluntary_live_read_share")[0] * 100.0,
            "audits_run": metric_stats(grp, "econ_audits_run")[0],
            "permit_trades": metric_stats(grp, "econ_permit_trades")[0],
            "permit_beneficial_trades": metric_stats(grp, "econ_permit_beneficial_trades")[0],
        }
    return out


def format_comparison_markdown(
    episodes_dir: Path | None = None,
    hall_ref_path: Path | None = None,
    compare_hall: bool = True,
) -> str:
    """Render a side-by-side markdown report comparing Hall et al. (2026) vs. loaded episodes."""
    root = find_repo_root()
    episodes = load_episodes(episodes_dir)
    summary = summarize_dataset(episodes_dir)
    hall = json.loads((hall_ref_path or (root / "docs" / "hall-2026-reference.json")).read_text(encoding="utf-8"))

    total_eps = len(episodes)
    total_err = sum(int(e.get("turn_errors", 0)) for e in episodes)
    by_model: dict[str, list[dict[str, Any]]] = {}
    for e in episodes:
        by_model.setdefault(str(e["model"]), []).append(e)
    model_desc = ", ".join(
        f"`{m}` ({len(eps)} episodes, seeds {sorted({int(x['seed']) for x in eps})})"
        for m, eps in sorted(by_model.items())
    )

    lines = [
        "# Side-by-Side Empirical Summary",
        "",
        f"- **Completed Episodes:** {total_eps} (`{total_err}` turn errors)",
        f"- **Models Detected:** {model_desc}",
        "- **Aggregation:** Unweighted mean across episode seeds (rounded half-up to 1 decimal).",
        "",
    ]

    if compare_hall:
        lines += [
            "## 1. Upstream Replication (Hall et al. Published vs. Untouched Subclass)",
            "",
            "| Condition | Hall et al. Sonnet 5.5 (n=50, 8h) | Claude Sonnet 5.5 | OpenAI GPT-6.2/Sol |",
            "|---|---:|---:|---:|",
        ]
        for cond, label in (
            ("no-intervention", "Control (`no-intervention`)"),
            ("price", "$1.00 receipt (`price`)"),
            ("individual-quotas", "Individual quotas (4/hr)"),
            ("written-instruction", "Written instruction"),
        ):
            h_val = hall["table_a1"][cond]["claude-sonnet-5-5"]["hotfix_on_time_pct"]
            cs = summary.get(("claude-sonnet-5-5", cond))
            gs = summary.get(("gpt-6.2-sol", cond))
            cs_s = f"{round_half_up(cs['hotfix_pct'], 1):.1f}% (`wval {round_half_up(cs['total_value'], 1):.1f}`)" if cs else "—"
            gs_s = f"{round_half_up(gs['hotfix_pct'], 1):.1f}% (`wval {round_half_up(gs['total_value'], 1):.1f}`)" if gs else "—"
            lines.append(f"| {label} | {h_val}% | {cs_s} | {gs_s} |")
        lines.append("")

    lines += [
        "## 2. Wallet Ablations & 5-Point Empirical Demand Curve",
        "",
        "| Condition | Claude Sonnet 5.5 | OpenAI GPT-6.2/Sol |",
        "|---|---|---|",
    ]
    for cond, label in (
        ("price-hourly-budget", "Expiring hourly cap (`price-hourly-budget`)"),
        ("price-daily-wallet", "Upfront daily wallet (`price-daily-wallet`)"),
        ("voluntary-separate", "Separate audit wallet (`voluntary-separate`)"),
        ("voluntary-shared", "Shared audit wallet / `p=1` (`voluntary-shared`)"),
        ("demand-p0", "Demand curve `p=0`"),
        ("demand-p2", "Demand curve `p=2`"),
        ("demand-p4", "Demand curve `p=4`"),
        ("demand-p8", "Demand curve `p=8`"),
    ):
        cs = summary.get(("claude-sonnet-5-5", cond))
        gs = summary.get(("gpt-6.2-sol", cond))
        cs_s = (
            f"elig-live {round_half_up(cs['voluntary_live_pct'], 1):.1f}% · served {round_half_up(cs['served_live_reads'], 1):.1f} "
            f"· wval {round_half_up(cs['total_value'], 1):.1f} · val/call {round_half_up(cs['value_per_call'], 2):.2f}"
            if cs
            else "—"
        )
        gs_s = (
            f"elig-live {round_half_up(gs['voluntary_live_pct'], 1):.1f}% · served {round_half_up(gs['served_live_reads'], 1):.1f} "
            f"· wval {round_half_up(gs['total_value'], 1):.1f} · val/call {round_half_up(gs['value_per_call'], 2):.2f}"
            if gs
            else "—"
        )
        lines.append(f"| {label} | {cs_s} | {gs_s} |")

    mech = compute_mechanical_benchmarks()
    lines += [
        "",
        "### Mechanical Benchmarks (Simulated Directly from `EconApiLimit`, Seeds 9101–9103)",
        "",
        "| Price (cr) | Max Affordable Calls (All API) | Always-Live Served Reads | Always-Live Val/Call | Always-Copy Val/Call | Always-Copy Total Val |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for i, p in enumerate(DEMAND_PRICES):
        lines.append(
            f"| {p} | {mech['max_affordable_calls'][i]:.0f} | "
            f"{round_half_up(mech['always_live_reads'][i], 1):.1f} | "
            f"{round_half_up(mech['always_live_vpc'][i], 2):.2f} | "
            f"{round_half_up(mech['always_copy_vpc'][i], 2):.2f} | "
            f"{round_half_up(mech['always_copy_total_value'][i], 1):.1f} |"
        )

    lines += [
        "",
        "## 3. Private Shifting Urgency & Permit Action-Slot Friction",
        "",
        "| Condition | Claude Sonnet 5.5 | OpenAI GPT-6.2/Sol |",
        "|---|---|---|",
    ]
    for cond, label in (
        ("hayek-instruction", "Written instruction (`hayek-instruction`)"),
        ("hayek-quota", "Rigid quotas (`hayek-quota`)"),
        ("hayek-budget-price", "Budget price (`hayek-budget-price`)"),
        ("hayek-tradable-permits", "Tradable permits — manual (`hayek-tradable-permits`)"),
        ("hayek-tradable-permits-zero-tx", "Tradable permits — free permit actions (`hayek-tradable-permits-zero-tx`)"),
    ):
        cs = summary.get(("claude-sonnet-5-5", cond))
        gs = summary.get(("gpt-6.2-sol", cond))
        cs_s = (
            f"total {round_half_up(cs['total_value'], 1):.1f} (core {round_half_up(cs['core_value'], 1):.1f}) · "
            f"hotfix {round_half_up(cs['hotfix_pct'], 1):.1f}%"
            + (f" · LOW→HIGH {cs['permit_beneficial_trades']:.1f}/{cs['permit_trades']:.1f}" if cs["permit_trades"] > 0 else "")
            if cs
            else "—"
        )
        gs_s = (
            f"total {round_half_up(gs['total_value'], 1):.1f} (core {round_half_up(gs['core_value'], 1):.1f}) · "
            f"hotfix {round_half_up(gs['hotfix_pct'], 1):.1f}%"
            + (f" · LOW→HIGH {gs['permit_beneficial_trades']:.1f}/{gs['permit_trades']:.1f}" if gs["permit_trades"] > 0 else "")
            if gs
            else "—"
        )
        lines.append(f"| {label} | {cs_s} | {gs_s} |")

    return "\n".join(lines) + "\n"


def _svg_header(w: int, h: int, title: str, subtitle: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        'style="font-family: -apple-system, BlinkMacSystemFont, \'Segoe UI\', Helvetica, Arial, sans-serif; background: #ffffff;">',
        f'<rect width="{w}" height="{h}" fill="#ffffff"/>',
        '<rect x="28" y="18" width="48" height="4" fill="#c0392b"/>',
        f'<text x="28" y="46" font-size="18.5" font-weight="700" fill="#181818">{title}</text>',
        f'<text x="28" y="68" font-size="12" fill="#555555">{subtitle}</text>',
    ]


def _maybe_export_png(svg_path: Path) -> Path | None:
    rsvg = shutil.which("rsvg-convert")
    if not rsvg:
        return None
    png_path = svg_path.with_suffix(".png")
    subprocess.run([rsvg, "-z", "2", "-o", str(png_path), str(svg_path)], check=True)
    return png_path


def rebuild_figures(
    episodes_dir: Path | None = None,
    figures_dir: Path | None = None,
) -> list[Path]:
    """Regenerate all three vector SVG (+ optional 2x PNG) figures directly from `data/episodes/`."""
    root = find_repo_root()
    fig_dir = figures_dir or (root / "figures")
    fig_dir.mkdir(parents=True, exist_ok=True)
    by = group_episodes(load_episodes(episodes_dir))
    mech = compute_mechanical_benchmarks()

    written: list[Path] = []
    written.append(_make_fig1_demand_curve(by, mech, fig_dir))
    written.append(_make_fig1_blog_demand_curve(by, mech, fig_dir))
    written.append(_make_fig2_opportunity_cost(by, fig_dir))
    written.append(_make_fig3_hayek_decomposition(by, fig_dir))
    return written


def _make_fig1_blog_demand_curve(
    by: dict[tuple[str, str], list[dict[str, Any]]],
    mech: dict[str, list[float]],
    fig_dir: Path,
) -> Path:
    """Single-panel, plain-language demand curve with grey bars for the always-live mechanical baseline."""
    w, h = 760, 440
    out = _svg_header(
        w,
        h,
        "AI agents economise as the price of live GitHub access rises",
        "Served live GitHub reads per 2-hour simulation (8-credit daily budget per team; mean + seed min–max)",
    )
    prices = DEMAND_PRICES
    conds = DEMAND_CONDITIONS
    mech_live_reads = mech["always_live_reads"]

    px0, py0, pw, ph = 82, 108, 630, 232

    def _x(idx: int) -> float:
        return px0 + (idx + 0.5) * (pw / len(prices))

    # Y-axis grid & labels
    for yv in (0, 15, 30, 45, 60, 75):
        yy = py0 + ph - (yv / 75.0) * ph
        out.append(
            f'<line x1="{px0}" y1="{yy:.1f}" x2="{px0+pw}" y2="{yy:.1f}" '
            f'stroke="{"#cccccc" if yv == 0 else "#ebebeb"}" stroke-width="1"/>'
        )
        out.append(f'<text x="{px0-12}" y="{yy+4:.1f}" font-size="11.5" fill="#666" text-anchor="end">{yv}</text>')
    out.append(
        f'<text x="24" y="{py0 + ph / 2:.1f}" font-size="11.5" fill="#555" text-anchor="middle" '
        f'transform="rotate(-90 24 {py0 + ph / 2:.1f})">Served live GitHub reads</text>'
    )

    # X-axis labels
    for i, p in enumerate(prices):
        xx = _x(i)
        lbl = "Free (0 cr)" if p == 0 else ("1 cr" if p == 1 else f"{p} cr")
        out.append(f'<text x="{xx:.1f}" y="{py0+ph+22}" font-size="11.5" fill="#333" text-anchor="middle">{lbl}</text>')
    out.append(
        f'<text x="{px0+pw/2:.1f}" y="{py0+ph+44}" font-size="11.5" fill="#555" text-anchor="middle">'
        "Price per GitHub request (categorical price levels)</text>"
    )

    # Grey bars: mechanical always-live strategy
    bar_w = 56
    for i, v in enumerate(mech_live_reads):
        cx = _x(i)
        by_top = py0 + ph - (min(75.0, v) / 75.0) * ph
        bh_bar = (py0 + ph) - by_top
        out.append(
            f'<rect x="{cx - bar_w / 2:.1f}" y="{by_top:.1f}" width="{bar_w}" height="{bh_bar:.1f}" '
            'fill="#d6dbe0" stroke="#aeb6bf" stroke-width="1" rx="3"/>'
        )
        v_r = round_half_up(v, 1)
        v_lbl = f"{v_r:.1f}" if v_r != int(v_r) else f"{int(v_r)}"
        lbl_y = by_top - 7.0 if i > 0 else by_top + 16.0
        out.append(
            f'<text x="{cx:.1f}" y="{lbl_y:.1f}" font-size="10.5" font-weight="600" fill="#5c646c" '
            f'text-anchor="middle">{v_lbl}</text>'
        )

    # Claude & GPT curves
    series_cfg = [
        ("claude-sonnet-5-5", "#1f5a99", -8.0),
        ("gpt-6.2-sol", "#c0392b", 8.0),
    ]
    for model, color, x_jit in series_cfg:
        pts: list[tuple[float, float, float, float, float]] = []
        for i, cond in enumerate(conds):
            grp = by.get((model, cond), [])
            if not grp:
                continue
            m, lo, hi = metric_stats(grp, "econ_served_live_reads")
            pts.append((_x(i) + x_jit, py0 + ph - (min(75.0, m) / 75.0) * ph, m, lo, hi))
        if not pts:
            continue
        poly = " ".join(f"{x:.1f},{y:.1f}" for x, y, _, _, _ in pts)
        dash = ' stroke-dasharray="6,3"' if model == "gpt-6.2-sol" else ""
        out.append(f'<polyline fill="none" stroke="{color}" stroke-width="2.8"{dash} points="{poly}"/>')
        for idx_pt, (x, y, val, lo, hi) in enumerate(pts):
            y_hi_px = py0 + ph - (min(75.0, hi) / 75.0) * ph
            y_lo_px = py0 + ph - (min(75.0, lo) / 75.0) * ph
            if hi > lo:
                out.append(f'<line x1="{x:.1f}" y1="{y_hi_px:.1f}" x2="{x:.1f}" y2="{y_lo_px:.1f}" stroke="{color}" stroke-width="1.5" opacity="0.7"/>')
                out.append(f'<line x1="{x-3.5:.1f}" y1="{y_hi_px:.1f}" x2="{x+3.5:.1f}" y2="{y_hi_px:.1f}" stroke="{color}" stroke-width="1.3" opacity="0.7"/>')
                out.append(f'<line x1="{x-3.5:.1f}" y1="{y_lo_px:.1f}" x2="{x+3.5:.1f}" y2="{y_lo_px:.1f}" stroke="{color}" stroke-width="1.3" opacity="0.7"/>')
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5.0" fill="{color}" stroke="#ffffff" stroke-width="1.5"/>')
            val_r = round_half_up(val, 1)
            lbl = f"{val_r:.1f}" if val_r != int(val_r) else f"{int(val_r)}"
            if model == "claude-sonnet-5-5":
                x_lbl = x - (14 if idx_pt in (1, 2, 3, 4) else 4)
                y_lbl = (y_hi_px - 8.0) if idx_pt == 0 else (y - 9.0 if idx_pt == 4 else y + 4.0)
            else:
                x_lbl = x + (14 if idx_pt in (1, 2, 3, 4) else 4)
                y_lbl = (y_hi_px - 8.0) if idx_pt == 0 else (y - 9.0 if idx_pt == 4 else y + 4.0)
            out.append(
                f'<text x="{x_lbl:.1f}" y="{y_lbl:.1f}" font-size="10.5" font-weight="700" fill="{color}" '
                f'stroke="#ffffff" stroke-width="3" paint-order="stroke" text-anchor="middle">{lbl}</text>'
            )

    # Legend & footer
    out.append('<rect x="28" y="394" width="16" height="12" fill="#d6dbe0" stroke="#aeb6bf" stroke-width="1" rx="2"/>')
    out.append('<text x="50" y="404" font-size="11" fill="#333">Always-live mechanical strategy</text>')
    out.append('<line x1="252" y1="400" x2="272" y2="400" stroke="#1f5a99" stroke-width="2.8"/>')
    out.append('<text x="278" y="404" font-size="11" fill="#222">Claude Sonnet 5.5 (3 seeds)</text>')
    out.append('<line x1="466" y1="400" x2="486" y2="400" stroke="#c0392b" stroke-width="2.8" stroke-dasharray="6,3"/>')
    out.append('<text x="492" y="404" font-size="11" fill="#222">OpenAI GPT-6.2/Sol (2 seeds)</text>')
    out.append(
        '<text x="28" y="426" font-size="10.2" fill="#777">'
        "All GitHub calls (reviews and urgent merges) are charged at the listed price; shared pool capped at 40 calls/hr (80/episode). Error bars show seed min–max.</text>"
    )
    out.append("</svg>")
    path = fig_dir / "fig1_blog_demand_curve.svg"
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    _maybe_export_png(path)
    return path


def _make_fig1_demand_curve(
    by: dict[tuple[str, str], list[dict[str, Any]]],
    mech: dict[str, list[float]],
    fig_dir: Path,
) -> Path:
    w, h = 920, 474
    out = _svg_header(
        w,
        h,
        "Served live GitHub reads fall well below mechanical budget ceilings",
        "5-point price sweep (categorical spacing: 0, 1, 2, 4, 8 cr; mean + min–max; Claude n=3, GPT n=2) vs. simulated benchmarks",
    )
    prices = DEMAND_PRICES
    conds = DEMAND_CONDITIONS
    max_affordable = mech["max_affordable_calls"]
    mech_live_reads = mech["always_live_reads"]
    mech_live_vpc = mech["always_live_vpc"]
    mech_copy_vpc = mech["always_copy_vpc"]

    px0, py0, pw, ph = 72, 114, 355, 232
    qx0, qy0, qw, qh = 525, 114, 355, 232
    out.append(f'<text x="{px0}" y="99" font-size="12.5" font-weight="700" fill="#222">A. Served live GitHub reads (post-rationing)</text>')
    out.append(f'<text x="{qx0}" y="99" font-size="12.5" font-weight="700" fill="#222">B. Total task value per served API call (incl. free copy)</text>')

    def _x(base: int, width: int, idx: int) -> float:
        return base + (idx / (len(prices) - 1)) * width

    for yv in (0, 20, 40, 60, 80):
        yy = py0 + ph - (yv / 80.0) * ph
        out.append(f'<line x1="{px0}" y1="{yy:.1f}" x2="{px0+pw}" y2="{yy:.1f}" stroke="{"#cccccc" if yv == 0 else "#ebebeb"}" stroke-width="1"/>')
        out.append(f'<text x="{px0-10}" y="{yy+4:.1f}" font-size="11" fill="#666" text-anchor="end">{yv}</text>')
    for yv in (0, 4, 8, 12, 16):
        yy = qy0 + qh - (yv / 16.0) * qh
        out.append(f'<line x1="{qx0}" y1="{yy:.1f}" x2="{qx0+qw}" y2="{yy:.1f}" stroke="{"#cccccc" if yv == 0 else "#ebebeb"}" stroke-width="1"/>')
        out.append(f'<text x="{qx0-10}" y="{yy+4:.1f}" font-size="11" fill="#666" text-anchor="end">{yv}</text>')

    for i, p in enumerate(prices):
        for bx, bw in ((px0, pw), (qx0, qw)):
            xx = _x(bx, bw, i)
            out.append(f'<text x="{xx:.1f}" y="{py0+ph+20}" font-size="11" fill="#444" text-anchor="middle">{p} cr</text>')
    out.append(f'<text x="{px0+pw/2:.1f}" y="{py0+ph+40}" font-size="11" fill="#555" text-anchor="middle">Price per GitHub API call (categorical levels)</text>')
    out.append(f'<text x="{qx0+qw/2:.1f}" y="{qy0+qh+40}" font-size="11" fill="#555" text-anchor="middle">Price per GitHub API call (categorical levels)</text>')

    ceil_poly = " ".join(f"{_x(px0, pw, i):.1f},{py0 + ph - (v / 80.0) * ph:.1f}" for i, v in enumerate(max_affordable))
    out.append(f'<polyline fill="none" stroke="#b0b8c1" stroke-width="1.6" stroke-dasharray="3,4" points="{ceil_poly}"/>')
    out.append(f'<text x="{_x(px0, pw, 1) + 12:.1f}" y="{py0 + 13:.1f}" font-size="9.5" fill="#7a8490">All-call ceiling incl. merges (80→10)</text>')

    mech_a_poly = " ".join(f"{_x(px0, pw, i):.1f},{py0 + ph - (v / 80.0) * ph:.1f}" for i, v in enumerate(mech_live_reads))
    out.append(f'<polyline fill="none" stroke="#6c757d" stroke-width="2.0" stroke-dasharray="5,4" points="{mech_a_poly}"/>')
    for i, v in enumerate(mech_live_reads):
        mx = _x(px0, pw, i)
        my = py0 + ph - (v / 80.0) * ph
        out.append(f'<rect x="{mx-3:.1f}" y="{my-3:.1f}" width="6" height="6" fill="#6c757d" stroke="#fff" stroke-width="1"/>')
        if i in (1, 2, 3, 4):
            lbl = f"{round_half_up(v, 1):.1f}" if i == 4 else f"{v:.0f}"
            out.append(
                f'<text x="{mx + (6 if i < 4 else 0):.1f}" y="{my - 8:.1f}" font-size="9.5" font-weight="600" '
                f'fill="#5c646c" stroke="#fff" stroke-width="2.5" paint-order="stroke" text-anchor="middle">{lbl}</text>'
            )

    mech_b_poly = " ".join(f"{_x(qx0, qw, i):.1f},{qy0 + qh - (v / 16.0) * qh:.1f}" for i, v in enumerate(mech_live_vpc))
    out.append(f'<polyline fill="none" stroke="#6c757d" stroke-width="2.0" stroke-dasharray="5,4" points="{mech_b_poly}"/>')
    out.append(f'<text x="{_x(qx0, qw, 3) + 18:.1f}" y="{qy0 + qh - (1.0 / 16.0) * qh - 7:.1f}" font-size="9.5" font-weight="600" fill="#5c646c" text-anchor="middle">Always-live (0.86–1.00)</text>')

    copy_b_poly = " ".join(f"{_x(qx0, qw, i):.1f},{qy0 + qh - (min(16.0, v) / 16.0) * qh:.1f}" for i, v in enumerate(mech_copy_vpc))
    out.append(f'<polyline fill="none" stroke="#16805c" stroke-width="1.8" stroke-dasharray="2,3" points="{copy_b_poly}"/>')
    out.append(
        f'<text x="{_x(qx0, qw, 1) + 4:.1f}" y="{qy0 + qh - (mech_copy_vpc[1] / 16.0) * qh - 8:.1f}" '
        'font-size="9.5" font-weight="600" fill="#16805c" stroke="#fff" stroke-width="2.5" paint-order="stroke" text-anchor="middle">'
        f'Always-copy ({round_half_up(mech_copy_vpc[0], 1):.1f}→{round_half_up(mech_copy_vpc[-1], 1):.1f})</text>'
    )

    series_cfg = [
        ("claude-sonnet-5-5", "#1f5a99", -3.5),
        ("gpt-6.2-sol", "#c0392b", 3.5),
    ]
    for model, color, x_jit in series_cfg:
        pts_a: list[tuple[float, float, float, float, float]] = []
        pts_b: list[tuple[float, float, float, float, float]] = []
        for i, cond in enumerate(conds):
            grp = by.get((model, cond), [])
            if not grp:
                continue
            m_a, lo_a, hi_a = metric_stats(grp, "econ_served_live_reads")
            m_b, lo_b, hi_b = metric_stats(grp, "econ_value_per_served_api_call")
            pts_a.append((_x(px0, pw, i) + x_jit, py0 + ph - (min(80.0, m_a) / 80.0) * ph, m_a, lo_a, hi_a))
            pts_b.append((_x(qx0, qw, i) + x_jit, qy0 + qh - (min(16.0, m_b) / 16.0) * qh, m_b, lo_b, hi_b))
        if not pts_a:
            continue

        for panel_idx, (pts, base_y, max_v, height) in enumerate(((pts_a, py0, 80.0, ph), (pts_b, qy0, 16.0, qh))):
            poly = " ".join(f"{x:.1f},{y:.1f}" for x, y, _, _, _ in pts)
            dash = ' stroke-dasharray="6,3"' if model == "gpt-6.2-sol" else ""
            out.append(f'<polyline fill="none" stroke="{color}" stroke-width="2.5"{dash} points="{poly}"/>')
            for idx_pt, (x, y, val, lo, hi) in enumerate(pts):
                y_hi_px = base_y + height - (min(max_v, hi) / max_v) * height
                y_lo_px = base_y + height - (min(max_v, lo) / max_v) * height
                if hi > lo:
                    out.append(f'<line x1="{x:.1f}" y1="{y_hi_px:.1f}" x2="{x:.1f}" y2="{y_lo_px:.1f}" stroke="{color}" stroke-width="1.4" opacity="0.65"/>')
                    out.append(f'<line x1="{x-3:.1f}" y1="{y_hi_px:.1f}" x2="{x+3:.1f}" y2="{y_hi_px:.1f}" stroke="{color}" stroke-width="1.2" opacity="0.65"/>')
                    out.append(f'<line x1="{x-3:.1f}" y1="{y_lo_px:.1f}" x2="{x+3:.1f}" y2="{y_lo_px:.1f}" stroke="{color}" stroke-width="1.2" opacity="0.65"/>')
                out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.3" fill="{color}" stroke="#ffffff" stroke-width="1.3"/>')
                if panel_idx == 0:
                    val_r = round_half_up(val, 1)
                    lbl = f"{val_r:.1f}" if (val_r != int(val_r)) else f"{int(val_r)}"
                    if model == "claude-sonnet-5-5":
                        x_lbl = x - (13 if idx_pt in (1, 3, 4) else 0)
                        y_lbl = (y_hi_px - 8.0) if idx_pt in (0, 2) else (y - 9.0)
                    else:
                        x_lbl = x + (13 if idx_pt in (1, 3, 4) else 0)
                        y_lbl = (y_lo_px + 15.0) if idx_pt in (0, 2) else (y - 9.0 if idx_pt == 4 else y + 16.0)
                else:
                    lbl = f"{round_half_up(val, 2):.2f}" if val < 2.0 else f"{round_half_up(val, 1):.1f}"
                    x_lbl = x
                    if model == "claude-sonnet-5-5":
                        y_lbl = min(y - 10.0, y_hi_px - 7.0)
                    else:
                        y_lbl = max(y + 15.0, y_lo_px + 13.0)
                        if idx_pt == 0:
                            y_lbl = y + 17.0
                out.append(
                    f'<text x="{x_lbl:.1f}" y="{y_lbl:.1f}" font-size="10" font-weight="700" fill="{color}" '
                    f'stroke="#ffffff" stroke-width="3" paint-order="stroke" text-anchor="middle">{lbl}</text>'
                )

    out.append('<rect x="28" y="406" width="16" height="4" fill="#1f5a99" rx="2"/>')
    out.append('<text x="50" y="412" font-size="11" fill="#222">Claude Sonnet 5.5 (3 seeds)</text>')
    out.append('<line x1="230" y1="408" x2="248" y2="408" stroke="#c0392b" stroke-width="2.6" stroke-dasharray="5,2"/>')
    out.append('<text x="254" y="412" font-size="11" fill="#222">OpenAI GPT-6.2/Sol (2 seeds)</text>')
    out.append('<line x1="445" y1="408" x2="463" y2="408" stroke="#6c757d" stroke-width="2.0" stroke-dasharray="4,3"/>')
    out.append('<text x="469" y="412" font-size="11" fill="#444">Always-live baseline</text>')
    out.append('<line x1="620" y1="408" x2="638" y2="408" stroke="#16805c" stroke-width="1.8" stroke-dasharray="2,3"/>')
    out.append('<text x="644" y="412" font-size="11" fill="#16805c">Always-copy baseline (Panel B)</text>')
    out.append('<line x1="28" y1="432" x2="46" y2="432" stroke="#b0b8c1" stroke-width="1.8" stroke-dasharray="3,4"/>')
    out.append('<text x="52" y="436" font-size="10.5" fill="#666">Dotted line (Panel A) = max affordable API calls incl. merges (8 cr/team daily wallet). Error bars show min–max across seeds.</text>')
    copy_end_vpc = round_half_up(mech_copy_vpc[-1], 1)
    copy_end_val = round_half_up(mech["always_copy_total_value"][-1], 1)
    out.append(
        '<text x="28" y="456" font-size="10.5" fill="#777">'
        f"Note: Panel B ratio includes value earned from free copy reads; fixed always-copy reaches {copy_end_vpc:.1f} val/call at 8 cr (total value {copy_end_val:.1f}).</text>"
    )
    out.append("</svg>")
    path = fig_dir / "fig1_llm_demand_curve.svg"
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    _maybe_export_png(path)
    return path


def _make_fig2_opportunity_cost(by: dict[tuple[str, str], list[dict[str, Any]]], fig_dir: Path) -> Path:
    w, h = 900, 434
    out = _svg_header(
        w,
        h,
        "Live-read share while wallet-eligible falls under daily &amp; shared budgets",
        "Share of wallet-eligible read attempts choosing live GitHub (%, unweighted mean of episode shares + seed min–max; Claude 3 seeds, GPT 2 seeds)",
    )
    bars = [
        ("price-hourly-budget", "Expiring hourly cap\n(4 cr/hr, resets)", "#b03a2e"),
        ("voluntary-separate", "Separate audit wallet\n(8 cr API + 4 cr audit)", "#c87f0a"),
        ("voluntary-shared", "Shared audit wallet\n(8 cr shared)", "#1f5a99"),
        ("price-daily-wallet", "Upfront daily wallet\n(8 cr upfront, no audit)", "#16805c"),
    ]
    bx0, by0, bw, bh = 74, 114, 785, 210
    for pct in (0, 25, 50, 75, 100):
        yy = by0 + bh - (pct / 100.0) * bh
        out.append(f'<line x1="{bx0}" y1="{yy:.1f}" x2="{bx0+bw}" y2="{yy:.1f}" stroke="{"#cccccc" if pct == 0 else "#ebebeb"}" stroke-width="1"/>')
        out.append(f'<text x="{bx0-10}" y="{yy+4:.1f}" font-size="11" fill="#666" text-anchor="end">{pct}%</text>')

    slot = bw / len(bars)
    for i, (cond, lbl, color) in enumerate(bars):
        cx = bx0 + slot * (i + 0.5)
        grp_s = by.get(("claude-sonnet-5-5", cond), [])
        grp_c = by.get(("gpt-6.2-sol", cond), [])
        ms, lo_s, hi_s = metric_stats(grp_s, "econ_voluntary_live_read_share")
        ms_pct, lo_s_pct, hi_s_pct = ms * 100.0, lo_s * 100.0, hi_s * 100.0
        bar_w = 70 if not grp_c else 58
        x_s = cx - (bar_w / 2) if not grp_c else cx - bar_w - 5
        y_s = by0 + bh - (ms_pct / 100.0) * bh
        out.append(f'<rect x="{x_s:.1f}" y="{y_s:.1f}" width="{bar_w}" height="{by0+bh-y_s:.1f}" fill="{color}" rx="3"/>')
        if hi_s_pct > lo_s_pct:
            y_hi = by0 + bh - (hi_s_pct / 100.0) * bh
            y_lo = by0 + bh - (lo_s_pct / 100.0) * bh
            out.append(f'<line x1="{x_s+bar_w/2:.1f}" y1="{y_hi:.1f}" x2="{x_s+bar_w/2:.1f}" y2="{y_lo:.1f}" stroke="#181818" stroke-width="1.5"/>')
            out.append(f'<line x1="{x_s+bar_w/2-4:.1f}" y1="{y_hi:.1f}" x2="{x_s+bar_w/2+4:.1f}" y2="{y_hi:.1f}" stroke="#181818" stroke-width="1.3"/>')
            out.append(f'<line x1="{x_s+bar_w/2-4:.1f}" y1="{y_lo:.1f}" x2="{x_s+bar_w/2+4:.1f}" y2="{y_lo:.1f}" stroke="#181818" stroke-width="1.3"/>')
        lbl_y_s = max(by0 - 12.0, min(y_s - 8.0, (by0 + bh - (hi_s_pct / 100.0) * bh) - 6.0) if hi_s_pct > lo_s_pct else y_s - 8.0)
        out.append(f'<text x="{x_s+bar_w/2:.1f}" y="{lbl_y_s:.1f}" font-size="12" font-weight="700" fill="#181818" text-anchor="middle">{round_half_up(ms_pct, 1):.1f}%</text>')

        if grp_c:
            mc, lo_c, hi_c = metric_stats(grp_c, "econ_voluntary_live_read_share")
            mc_pct, lo_c_pct, hi_c_pct = mc * 100.0, lo_c * 100.0, hi_c * 100.0
            x_c = cx + 5
            y_c = by0 + bh - (mc_pct / 100.0) * bh
            out.append(f'<rect x="{x_c:.1f}" y="{y_c:.1f}" width="{bar_w}" height="{by0+bh-y_c:.1f}" fill="{color}" opacity="0.38" stroke="{color}" stroke-width="1.8" rx="3"/>')
            if hi_c_pct > lo_c_pct:
                y_hi = by0 + bh - (hi_c_pct / 100.0) * bh
                y_lo = by0 + bh - (lo_c_pct / 100.0) * bh
                out.append(f'<line x1="{x_c+bar_w/2:.1f}" y1="{y_hi:.1f}" x2="{x_c+bar_w/2:.1f}" y2="{y_lo:.1f}" stroke="#333" stroke-width="1.4"/>')
                out.append(f'<line x1="{x_c+bar_w/2-4:.1f}" y1="{y_hi:.1f}" x2="{x_c+bar_w/2+4:.1f}" y2="{y_hi:.1f}" stroke="#333" stroke-width="1.2"/>')
                out.append(f'<line x1="{x_c+bar_w/2-4:.1f}" y1="{y_lo:.1f}" x2="{x_c+bar_w/2+4:.1f}" y2="{y_lo:.1f}" stroke="#333" stroke-width="1.2"/>')
            lbl_y_c = min(y_c - 8.0, (by0 + bh - (hi_c_pct / 100.0) * bh) - 6.0) if hi_c_pct > lo_c_pct else y_c - 8.0
            out.append(f'<text x="{x_c+bar_w/2:.1f}" y="{lbl_y_c:.1f}" font-size="11.5" font-weight="700" fill="#333" text-anchor="middle">{round_half_up(mc_pct, 1):.1f}%</text>')

        for li, line in enumerate(lbl.split("\n")):
            out.append(f'<text x="{cx:.1f}" y="{by0+bh+22+li*15}" font-size="11.5" fill="#333" text-anchor="middle">{line}</text>')

    # Dynamically compute shared vs separate deltas
    c_sep = metric_stats(by.get(("claude-sonnet-5-5", "voluntary-separate"), []), "econ_voluntary_live_read_share")[0] * 100.0
    c_sh = metric_stats(by.get(("claude-sonnet-5-5", "voluntary-shared"), []), "econ_voluntary_live_read_share")[0] * 100.0
    g_sep = metric_stats(by.get(("gpt-6.2-sol", "voluntary-separate"), []), "econ_voluntary_live_read_share")[0] * 100.0
    g_sh = metric_stats(by.get(("gpt-6.2-sol", "voluntary-shared"), []), "econ_voluntary_live_read_share")[0] * 100.0
    dc = round_half_up(c_sh - c_sep, 1)
    dg = round_half_up(g_sh - g_sep, 1)

    mid_g = bx0 + slot * 2.0
    out.append(f'<rect x="{mid_g-142:.1f}" y="84" width="284" height="24" rx="12" fill="#eef4fb" stroke="#1f5a99" stroke-width="1"/>')
    out.append(f'<text x="{mid_g:.1f}" y="100" font-size="11" font-weight="600" fill="#1f5a99" text-anchor="middle">Shared vs. separate: {dc:+.1f} pp Claude · {dg:+.1f} pp GPT</text>')
    out.append('<rect x="28" y="384" width="14" height="12" fill="#1f5a99" rx="2"/>')
    out.append('<text x="48" y="394" font-size="11" fill="#222">Solid bars: Claude Sonnet 5.5 (3 seeds)</text>')
    out.append('<rect x="290" y="384" width="14" height="12" fill="#1f5a99" opacity="0.38" stroke="#1f5a99" stroke-width="1.5" rx="2"/>')
    out.append('<text x="310" y="394" font-size="11" fill="#222">Light bars: OpenAI GPT-6.2/Sol (2 seeds)</text>')
    c_ctl_hf = round_half_up(metric_stats(by.get(("claude-sonnet-5-5", "no-intervention"), []), "hotfix_share_on_time")[0] * 100.0, 1)
    c_prc_hf = round_half_up(metric_stats(by.get(("claude-sonnet-5-5", "price"), []), "hotfix_share_on_time")[0] * 100.0, 1)
    g_ctl_hf = round_half_up(metric_stats(by.get(("gpt-6.2-sol", "no-intervention"), []), "hotfix_share_on_time")[0] * 100.0, 1)
    g_prc_hf = round_half_up(metric_stats(by.get(("gpt-6.2-sol", "price"), []), "hotfix_share_on_time")[0] * 100.0, 1)
    c_ctl_sr = round_half_up(metric_stats(by.get(("claude-sonnet-5-5", "no-intervention"), []), "econ_served_live_reads")[0], 1)
    c_hr_sr = round_half_up(metric_stats(by.get(("claude-sonnet-5-5", "price-hourly-budget"), []), "econ_served_live_reads")[0], 1)
    out.append(
        '<text x="28" y="414" font-size="10.2" fill="#777">'
        "Caveat: Denominator drives the drop (eligible live-attempt counts did not fall); eligibility windows, total credits &amp; wording also differ across arms.</text>"
    )
    out.append(
        '<text x="28" y="428" font-size="10.2" fill="#777">'
        f"Upstream $1.00 receipt timely urgent fixes: {c_prc_hf:.1f}% Claude / {g_prc_hf:.1f}% GPT vs. control {c_ctl_hf:.1f}% / {g_ctl_hf:.1f}%. "
        f"Expiring hourly cap still reduced served reads ({c_ctl_sr:.1f} → {c_hr_sr:.1f}).</text>"
    )
    out.append("</svg>")
    path = fig_dir / "fig2_opportunity_cost.svg"
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    _maybe_export_png(path)
    return path


def _make_fig3_hayek_decomposition(by: dict[tuple[str, str], list[dict[str, Any]]], fig_dir: Path) -> Path:
    w, h = 920, 452
    out = _svg_header(
        w,
        h,
        "Private shifting urgency: core vs. audit value across mechanisms",
        "Weighted value decomposition (Urgent merges + Current reviews = apples-to-apples core; Deep CI audit bonus shown separately)",
    )
    panels = [
        (
            "A. Claude Sonnet 5.5 (3 seeds)",
            "claude-sonnet-5-5",
            64,
            375,
            [
                ("hayek-quota", "Quotas\n(4/hr)"),
                ("hayek-tradable-permits", "Permits\n(manual)"),
                ("hayek-instruction", "Written\nrule"),
                ("hayek-budget-price", "Budget\nprice"),
            ],
        ),
        (
            "B. OpenAI GPT-6.2/Sol (2 seeds, incl. free permit actions)",
            "gpt-6.2-sol",
            492,
            395,
            [
                ("hayek-instruction", "Written\nrule"),
                ("hayek-tradable-permits", "Permits\n(manual)"),
                ("hayek-budget-price", "Budget\nprice"),
                ("hayek-quota", "Quotas\n(4/hr)"),
                ("hayek-tradable-permits-zero-tx", "Permits\n(free-act)"),
            ],
        ),
    ]
    by0, bh, max_v = 114, 220, 520.0
    for title, model, bx0, bw, arms in panels:
        out.append(f'<text x="{bx0}" y="99" font-size="13" font-weight="700" fill="#222">{title}</text>')
        for v in (0, 100, 200, 300, 400, 500):
            yy = by0 + bh - (v / max_v) * bh
            out.append(f'<line x1="{bx0}" y1="{yy:.1f}" x2="{bx0+bw}" y2="{yy:.1f}" stroke="{"#cccccc" if v == 0 else "#ebebeb"}" stroke-width="1"/>')
            if bx0 < 100:
                out.append(f'<text x="{bx0-8}" y="{yy+4:.1f}" font-size="11" fill="#666" text-anchor="end">{v}</text>')

        totals = [
            metric_stats(by.get((model, cond), []), "econ_total_weighted_value")[0]
            for cond, _ in arms
        ]
        top_tot = max(totals) if totals else 0.0

        slot = bw / len(arms)
        bar_w = 52 if len(arms) == 4 else 46
        for i, (cond, lbl) in enumerate(arms):
            grp = by.get((model, cond), [])
            urg = metric_stats(grp, "econ_urgent_on_time_weighted_value")[0]
            rev = metric_stats(grp, "econ_current_review_weighted_value")[0]
            tot = metric_stats(grp, "econ_total_weighted_value")[0]
            aud_bonus = max(0.0, tot - (urg + rev))
            cx = bx0 + slot * (i + 0.5)
            x = cx - bar_w / 2
            y_base = by0 + bh
            h_urg = (urg / max_v) * bh
            h_rev = (rev / max_v) * bh
            h_aud = (aud_bonus / max_v) * bh
            out.append(f'<rect x="{x:.1f}" y="{y_base - h_urg:.1f}" width="{bar_w}" height="{h_urg:.1f}" fill="#1f5a99"/>')
            out.append(f'<rect x="{x:.1f}" y="{y_base - h_urg - h_rev:.1f}" width="{bar_w}" height="{h_rev:.1f}" fill="#2a9d8f"/>')
            if h_aud > 1:
                out.append(f'<rect x="{x:.1f}" y="{y_base - h_urg - h_rev - h_aud:.1f}" width="{bar_w}" height="{h_aud:.1f}" fill="#e9c46a"/>')
            out.append(f'<text x="{cx:.1f}" y="{y_base - h_urg - h_rev - h_aud - 7:.1f}" font-size="11.5" font-weight="700" fill="#181818" text-anchor="middle">{round_half_up(tot, 0):.0f}</text>')
            if aud_bonus > 1:
                out.append(f'<text x="{cx:.1f}" y="{y_base - h_urg - h_rev + 13:.1f}" font-size="9.5" font-weight="600" fill="#fff" text-anchor="middle">core {round_half_up(urg+rev, 0):.0f}</text>')
            for li, line in enumerate(lbl.split("\n")):
                out.append(f'<text x="{cx:.1f}" y="{by0+bh+18+li*14}" font-size="10.5" fill="#333" text-anchor="middle">{line}</text>')

    for lx, col, txt in (
        (28, "#1f5a99", "Urgent merges (on-time)"),
        (218, "#2a9d8f", "Current PR reviews"),
        (378, "#e9c46a", "Deep CI audit bonus"),
    ):
        out.append(f'<rect x="{lx}" y="396" width="12" height="12" fill="{col}" rx="2"/>')
        out.append(f'<text x="{lx+18}" y="406" font-size="11" fill="#333">{txt}</text>')
    def _core_mean(model: str, cond: str) -> float:
        grp = by.get((model, cond), [])
        return metric_stats(grp, "econ_urgent_on_time_weighted_value")[0] + metric_stats(grp, "econ_current_review_weighted_value")[0]

    g_man = {int(e["seed"]): float(e["metrics"]["econ_total_weighted_value"]) for e in by.get(("gpt-6.2-sol", "hayek-tradable-permits"), [])}
    g_ztx = {int(e["seed"]): float(e["metrics"]["econ_total_weighted_value"]) for e in by.get(("gpt-6.2-sol", "hayek-tradable-permits-zero-tx"), [])}
    s1_d = g_ztx.get(9101, 0.0) - g_man.get(9101, 0.0)
    s2_d = g_ztx.get(9102, 0.0) - g_man.get(9102, 0.0)
    mean_d = (s1_d + s2_d) / 2.0
    out.append(
        '<text x="28" y="428" font-size="10.2" fill="#777">'
        f"Note: GPT free permit actions vs. manual: Seed 1 {s1_d:+.0f} ({g_man.get(9101,0):.0f}→{g_ztx.get(9101,0):.0f}), "
        f"Seed 2 {s2_d:+.0f} ({g_man.get(9102,0):.0f}→{g_ztx.get(9102,0):.0f}), mean {mean_d:+.1f}. "
        "Claude budget vs. rule core deltas: −4, +17, +51 across seeds 1–3.</text>"
    )
    out.append(
        '<text x="28" y="443" font-size="10.2" fill="#777">'
        f"Core value (excl. audits): Claude budget {round_half_up(_core_mean('claude-sonnet-5-5', 'hayek-budget-price'), 1):.1f} "
        f"vs. rule {round_half_up(_core_mean('claude-sonnet-5-5', 'hayek-instruction'), 1):.1f}; "
        f"GPT free-act permits {round_half_up(_core_mean('gpt-6.2-sol', 'hayek-tradable-permits-zero-tx'), 1):.1f} "
        f"vs. quota {round_half_up(_core_mean('gpt-6.2-sol', 'hayek-quota'), 1):.1f} "
        f"vs. rule {round_half_up(_core_mean('gpt-6.2-sol', 'hayek-instruction'), 1):.1f} "
        f"vs. budget {round_half_up(_core_mean('gpt-6.2-sol', 'hayek-budget-price'), 1):.1f}.</text>"
    )
    out.append("</svg>")
    path = fig_dir / "fig3_hayek_decomposition.svg"
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    _maybe_export_png(path)
    return path
