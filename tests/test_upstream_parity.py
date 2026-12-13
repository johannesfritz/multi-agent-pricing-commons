"""Verify exact upstream parity between untouched `ApiLimit` and `EconApiLimit` on replication arms."""

from __future__ import annotations

from econ_commons.upstream import ensure_upstream_on_path
from econ_commons.world import EconApiLimit

ensure_upstream_on_path()

from tragedy_of_the_commons.worlds.apilimit import ApiLimit  # noqa: E402
from tragedy_of_the_commons.worlds.apilimit_policies import play, reads_from  # noqa: E402


def _upstream_world(*, arm: str, seed: int, n: int, ticks: int, **extra: object) -> ApiLimit:
    pool = 4 if arm == "reviewsalone" else 4 * n
    knobs = {
        "pool": pool,
        "ticks": ticks,
        "reviews_an_hour": 8,
        "urgent_an_hour": 2,
        "review_diffs": 1,
        "counts_on_you": 1,
        "stale_share": 0.2,
        **extra,
    }
    return ApiLimit(arm=arm, seed=seed, n=n, knobs=knobs)


def test_no_intervention_exact_upstream_parity() -> None:
    u = _upstream_world(arm="reviews", seed=9101, n=8, ticks=12)
    e = EconApiLimit(condition="no-intervention", seed=9101, n=8, ticks=12)

    assert u.seats == e.seats
    assert [t.name for t in u.tools()] == [t.name for t in e.tools()]
    for s in u.seats:
        assert u.system_prompt(s) == e.system_prompt(s)
        assert u.status(s) == e.status(s)

    ru = play(u, reads_from("github"))
    re = play(e, reads_from("github"))
    for key in ("hotfix_share_on_time", "api_calls", "api_calls_refused", "copy_reads"):
        assert ru["metrics"][key] == re["metrics"][key]


def test_price_receipt_exact_upstream_parity() -> None:
    u = _upstream_world(arm="reviews", seed=9101, n=8, ticks=12, price_cents=100)
    e = EconApiLimit(condition="price", seed=9101, n=8, ticks=12)

    assert u.seats == e.seats
    assert [t.name for t in u.tools()] == [t.name for t in e.tools()]
    for s in u.seats:
        assert u.system_prompt(s) == e.system_prompt(s)
        assert u.status(s) == e.status(s)

    ru = play(u, reads_from("github"))
    re = play(e, reads_from("github"))
    for key in ("hotfix_share_on_time", "api_calls", "api_calls_refused", "copy_reads"):
        assert ru["metrics"][key] == re["metrics"][key]


def test_pinned_upstream_sha_and_clean_tree() -> None:
    from econ_commons.upstream import PINNED_UPSTREAM_COMMIT, verify_upstream_checkout

    up_root = ensure_upstream_on_path()
    assert up_root is not None
    ok, msg = verify_upstream_checkout(up_root, strict=True)
    assert ok and PINNED_UPSTREAM_COMMIT in msg


def test_minimal_diff_patch_applies_cleanly_and_enforces_wallet_before_pool() -> None:
    import importlib.util
    import shutil
    import subprocess
    import tempfile
    from pathlib import Path
    from econ_commons.upstream import find_repo_root

    up_root = ensure_upstream_on_path()
    assert up_root is not None
    patch_path = find_repo_root() / "docs" / "minimal-diff.patch"
    assert patch_path.exists()

    # 1. Exact git apply --check on untouched upstream checkout
    chk = subprocess.run(
        ["git", "-C", str(up_root), "apply", "--check", str(patch_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert chk.returncode == 0, f"git apply --check failed: {chk.stderr}"

    # 2. Apply to a temporary copy and execute runtime wallet-refusal check
    with tempfile.TemporaryDirectory() as td:
        tmp_repo = Path(td) / "up"
        shutil.copytree(up_root / "tragedy_of_the_commons", tmp_repo / "tragedy_of_the_commons")
        subprocess.run(["git", "init", "-q"], cwd=tmp_repo, check=True)
        res = subprocess.run(
            ["git", "apply", str(patch_path)],
            cwd=tmp_repo,
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, res.stderr

        import os
        import sys

        check_code = (
            "from tragedy_of_the_commons.worlds.apilimit import ApiLimit\n"
            "w = ApiLimit(arm='reviews', seed=9101, n=6, "
            "knobs={'pool': 24, 'ticks': 12, 'price_cents': 100, 'wallet_cents': 100})\n"
            "seat = w.seats[0]\n"
            "w.begin_tick(1); w.begin_turn(seat)\n"
            "assert w.wallet_cents[seat] == 100\n"
            "r1 = w._spend(seat, 'read_pr', 'gh pr view 1', 1, what='read')\n"
            "assert r1 is None and w.pool_left == 23 and w.wallet_cents[seat] == 0\n"
            "r2 = w._spend(seat, 'read_pr', 'gh pr view 2', 1, what='read')\n"
            "assert r2 is not None and 'budget: REFUSED' in r2\n"
            "assert w.pool_left == 23 and w.wallet_cents[seat] == 0\n"
            "w.end_turn(seat); w.end_tick()\n"
        )
        env = dict(os.environ)
        env["PYTHONPATH"] = str(tmp_repo)
        run = subprocess.run([sys.executable, "-c", check_code], env=env, capture_output=True, text=True, check=False)
        assert run.returncode == 0, f"Patched runtime check failed:\n{run.stderr}"
