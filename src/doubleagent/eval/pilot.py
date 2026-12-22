"""Estimate a study from saved development attempts. Never start a run."""

import math
from collections import Counter
from decimal import Decimal

from doubleagent.eval.harness import CONTEXT_ARMS
from doubleagent.schemas import Attempt, Manifest

ARMS = ("single_agent", "specialists")


def estimate(
    attempts: list[Attempt],
    dev: Manifest,
    *,
    pilot_repeats: int,
    artifacts: int,
    repeats: int,
    context: bool = False,
) -> dict:
    if min(pilot_repeats, artifacts, repeats) < 1:
        raise ValueError("artifact and repeat counts must be positive")
    labels = {s.id: s.label for s in dev.samples}
    if dev.split != "dev" or not labels or len(labels) != len(dev.samples):
        raise ValueError("expected a nonempty development manifest with unique IDs")

    expected = len(labels) * pilot_repeats
    stats = {}
    total = Decimal(0)
    arms = CONTEXT_ARMS if context else ARMS
    for arm in arms:
        rows = [a for a in attempts if a.arm == arm]
        if any(a.error and a.error.startswith("BillingError:") for a in rows):
            raise ValueError(f"{arm}: unresolved billing error")
        keys = {(a.sample_id, a.repeat) for a in rows}
        if (
            len(keys) != expected
            or len(rows) != expected
            or any(
                labels.get(a.sample_id) != a.label_true
                or not 0 <= a.repeat < pilot_repeats
                for a in rows
            )
        ):
            raise ValueError(f"{arm}: expected one attempt per dev sample and repeat")
        if any(not math.isfinite(a.cost_usd) or a.cost_usd < 0 for a in rows):
            raise ValueError(f"{arm}: invalid cost")
        spend = sum((Decimal(str(a.cost_usd)) for a in rows), Decimal(0))
        if not spend or not any(a.outcome in ("correct", "incorrect") for a in rows):
            raise ValueError(f"{arm}: need recorded spend and a completed verdict")
        total += spend
        stats[arm] = {
            "attempts": expected,
            "outcomes": Counter(a.outcome for a in rows),
            "requests": sum(a.requests for a in rows),
            "input_tokens": sum(a.input_tokens for a in rows),
            "output_tokens": sum(a.output_tokens for a in rows),
            "cost_usd": float(spend),
            "mean_attempt_usd": float(spend / expected),
        }
    return {
        "dev_digest": dev.digest(),
        "pilot": stats,
        "proposed_artifacts": artifacts,
        "proposed_repeats": repeats,
        "projected_attempts": artifacts * repeats * len(arms),
        "estimated_usd_before_contingency": float(
            total * artifacts * repeats / expected
        ),
    }
