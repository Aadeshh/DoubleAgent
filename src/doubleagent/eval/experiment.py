"""Bind one report directory to a reproducible configuration before any paid call."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from doubleagent import runtime
from doubleagent.eval import baselines
from doubleagent.sandbox import podman, runner
from doubleagent.sandbox.base import Sandbox
from doubleagent.sandbox.fake import FakeSandbox
from doubleagent.sandbox.real import RealSandbox
from doubleagent.schemas import Manifest, Sample

PACKAGE = Path(__file__).resolve().parents[1]
ROOT = PACKAGE.parents[1]


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _tree(root: Path, pattern: str = "*") -> str:
    files = {
        p.relative_to(root).as_posix(): _digest(p)
        for p in root.rglob(pattern)
        if p.is_file() and "__pycache__" not in p.parts
    }
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def _revision() -> str | None:
    if not (ROOT / ".git").exists():
        return None
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except OSError, subprocess.CalledProcessError:
        return None  # content hashes still cover uncommitted and installed code


def check_dependencies(
    directory: Path, sandbox: Sandbox, sample: Sample, *, record: bool = False
) -> None:
    """Pin staged bytes after first resolution, then verify before resuming."""
    if not isinstance(sandbox, RealSandbox):
        return
    marker = directory / "dependencies" / sample.sha256
    if not record and not marker.exists():
        return  # this sample hasn't completed a first run yet
    exact = runner.DEPS / sample.sha256
    # Full resolution may fall back to the exact cache.
    full = runner.DEPS / f"{sample.sha256}-full"
    roots = [exact, full] if sandbox.dependencies == "full" else [exact]
    digest = json.dumps([_tree(root) if root.is_dir() else None for root in roots])
    if marker.exists():
        if marker.read_text() != digest:
            raise ValueError(
                f"dependencies changed for {sample.id}; choose a new --runs-dir"
            )
    else:
        marker.parent.mkdir(parents=True, exist_ok=True)
        with marker.open("x") as f:
            f.write(digest)


def _backend(sandbox: Sandbox, manifest: Manifest, guarddog: bool) -> dict:
    info = {"type": type(sandbox).__qualname__}
    if isinstance(sandbox, FakeSandbox):
        info["fixtures"] = _tree(sandbox.root)
    if isinstance(sandbox, RealSandbox):
        for sample in manifest.samples:
            runner.artifact_path(sample)  # verify actual bytes even on resume
        info["dependencies"] = sandbox.dependencies
        for image in (podman.TARGET, podman.SINK):
            info[image] = podman.image_id(image)
    if guarddog:
        info[baselines.GUARDDOG_IMAGE] = podman.image_id(baselines.GUARDDOG_IMAGE)
    return info


def bind(
    directory: Path,
    manifest: Manifest,
    arms: list[str],
    sandbox: Sandbox,
    limits: runtime.Runtime | None,
    *,
    guarddog: bool,
    budget_usd: float,
    concurrency: int,
    repeats: int,
) -> None:
    """Invocation caps may change when resuming. Per-verdict limits may not."""
    lock = ROOT / "uv.lock"
    config = {
        "version": 1,
        "split": manifest.split,
        "split_digest": manifest.digest(),
        "artifacts": {s.id: s.sha256 for s in manifest.samples},
        "arms": sorted(arms),
        "revision": _revision(),
        "python": sys.version,
        "code": _tree(PACKAGE, "*.py"),
        "compat": _tree(Path(runtime.llm_compat.__file__).parent, "*.py"),
        "lock": _digest(lock) if lock.exists() else None,
        "prompts": _digest(PACKAGE / "agents/prompts.py"),
        "tools": _digest(PACKAGE / "agents/tools.py"),
        "scoring": _digest(PACKAGE / "eval/metrics.py"),
        "sandbox": _backend(sandbox, manifest, guarddog),
    }
    if limits is not None:
        runtime._load_dotenv_once()
        config["runtime"] = {
            "models": {
                size: os.getenv(f"DOUBLEAGENT_MODEL_{size.upper()}", "").strip()
                or default
                for size, default in runtime.MODELS.items()
            },
            "provider": runtime.OPENROUTER_PROVIDER,
            "requests": limits.request_limit,
            "attempt_usd": limits.attempt_usd,
            "request_reserve_usd": limits.request_reserve_usd,
            "followups": limits.followup_run_limit,
            "seconds": limits.deadline_seconds,
            "hash_seed": os.getenv("PYTHONHASHSEED"),
        }
    fingerprint = hashlib.sha256(
        json.dumps(config, sort_keys=True).encode()
    ).hexdigest()
    encoded = json.dumps(
        {"fingerprint": fingerprint, **config}, indent=2, sort_keys=True
    )
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "experiment.json"
    if path.exists():
        if path.read_text(encoding="utf-8") != encoded:
            raise ValueError(f"experiment mismatch at {path}; choose a new --runs-dir")
        for sample in manifest.samples:
            check_dependencies(directory, sandbox, sample)
    else:
        if any(directory.iterdir()):
            raise ValueError(
                f"unversioned results at {directory}; choose a new --runs-dir"
            )
        with path.open("x", encoding="utf-8") as f:
            f.write(encoded)
    with (directory / "invocations.jsonl").open("a", encoding="utf-8") as f:
        f.write(
            json.dumps(
                {
                    "budget_usd": budget_usd,
                    "concurrency": concurrency,
                    "repeats": repeats,
                }
            )
            + "\n"
        )
