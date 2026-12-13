"""Locate Anthropic's untouched upstream `multi-agent-political-economy` repository.

Resolution order (zero edits to upstream source):
  1. `ECON_COMMONS_UPSTREAM` environment variable (path to cloned upstream repo)
  2. `<repo_root>/upstream/multi-agent-political-economy` (populated via `scripts/fetch_upstream.sh`)
  3. Already-importable `tragedy_of_the_commons` package on `sys.path`
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import warnings
from pathlib import Path

PINNED_UPSTREAM_COMMIT = "29170f74b16c08026b782281bc0ea0f052837132"


def find_repo_root() -> Path:
    """Return the root directory of this repository."""
    return Path(__file__).resolve().parents[2]


def verify_upstream_checkout(upstream_dir: Path, *, strict: bool = False) -> tuple[bool, str]:
    """Check whether `upstream_dir` is a clean git checkout at `PINNED_UPSTREAM_COMMIT`."""
    if not (upstream_dir / ".git").exists():
        msg = f"Upstream path {upstream_dir} is not a git checkout; commit SHA cannot be verified."
        if strict:
            raise RuntimeError(msg)
        return False, msg
    head = subprocess.run(
        ["git", "-C", str(upstream_dir), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    dirty = subprocess.run(
        ["git", "-C", str(upstream_dir), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    if head != PINNED_UPSTREAM_COMMIT:
        msg = f"Upstream HEAD {head!r} does not match pinned commit {PINNED_UPSTREAM_COMMIT!r}."
        if strict:
            raise RuntimeError(msg)
        return False, msg
    if dirty:
        msg = f"Upstream checkout at {upstream_dir} has uncommitted modifications."
        if strict:
            raise RuntimeError(msg)
        return False, msg
    return True, f"Verified clean upstream checkout at {PINNED_UPSTREAM_COMMIT}"


def ensure_upstream_on_path(*, verify: bool = True) -> Path | None:
    """Ensure `tragedy_of_the_commons` is importable; return upstream root path if local."""
    env_path = os.environ.get("ECON_COMMONS_UPSTREAM")
    candidates: list[Path] = []
    if env_path:
        candidates.append(Path(env_path).expanduser().resolve())
    candidates.append(find_repo_root() / "upstream" / "multi-agent-political-economy")

    for cand in candidates:
        if (cand / "tragedy_of_the_commons").is_dir():
            if verify:
                ok, msg = verify_upstream_checkout(cand, strict=False)
                if not ok:
                    warnings.warn(msg, RuntimeWarning, stacklevel=2)
            s = str(cand)
            if s not in sys.path:
                sys.path.insert(0, s)
            return cand

    if importlib.util.find_spec("tragedy_of_the_commons") is not None:
        return None

    raise RuntimeError(
        "Could not locate Anthropic's untouched upstream harness (`tragedy_of_the_commons`).\n"
        f"Run `./scripts/fetch_upstream.sh` (pins commit {PINNED_UPSTREAM_COMMIT[:7]}) "
        "or set `ECON_COMMONS_UPSTREAM=/path/to/multi-agent-political-economy`."
    )
