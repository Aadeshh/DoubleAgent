"""Scanner policy, independent of historical binary benchmark scoring."""

from typing import Literal

from pydantic import BaseModel

from doubleagent.sandbox.base import applicable_phases
from doubleagent.sandbox.rules import fired_rules
from doubleagent.schemas import BehaviorReport, Verdict

Failure = Literal["missing_dependencies", "tool_error", "invalid_output", "timeout"]


class Decision(BaseModel):
    status: Literal[
        "Malicious", "Suspicious", "No malicious behavior observed", "Inconclusive"
    ]
    requested: list[str]
    attempted: list[str]
    completed: list[str]
    gaps: list[str]
    evidence: list[str]
    model_confidence: float | None


def decide(
    report: BehaviorReport,
    verdict: Verdict | None,
    *,
    failures: tuple[Failure, ...] = (),
) -> Decision:
    """Only a deterministic sink hit overrides missing coverage as Malicious.

    Model confidence is descriptive. A model alert alone calls for human review.
    Callers must pass failures outside the report, e.g. failed dependency resolution.
    """
    ecosystem = report.sample_id.partition("/")[0]
    requested = list(applicable_phases(ecosystem, report.params))
    attempted = []
    completed = []
    gaps: list[str] = list(failures)
    if not requested:
        gaps.append("no applicable phases requested")
    for name in requested:
        phase = report.phases.get(name)
        if phase is None:
            gaps.append(f"{name} missing")
            continue
        attempted.append(name)
        if phase.timed_out:
            gaps.append(f"{name} timed out")
        elif phase.exit_code != 0:
            gaps.append(f"{name} failed (exit {phase.exit_code})")
        else:
            completed.append(name)
    if report.truncated:
        gaps.append("truncated report")
    if report.trace_lines <= 0:
        gaps.append("no trace")
    if verdict is None and "invalid_output" not in gaps:
        gaps.append("no verdict")

    rules = fired_rules(report)
    evidence = [f"phases.{name}: exit 0" for name in completed]
    if "canary_exfil" in rules:
        status = "Malicious"
        evidence.extend(
            f"canary_hits[{i}]: canary observed at simulated network sink"
            for i, hit in enumerate(report.canary_hits)
            if hit.startswith(("sink:", "dns:"))
        )
        evidence.extend(
            f"network[{i}].canary_hit: true"
            for i, event in enumerate(report.network)
            if event.canary_hit
        )
    elif rules or (verdict and verdict.label == "Malicious"):
        status = "Suspicious"
        if rules:
            evidence.append("canary_hits: canary written to file")
        if verdict and verdict.label == "Malicious":
            evidence.append("model alert requires review")
    elif gaps:
        status = "Inconclusive"
    else:
        status = "No malicious behavior observed"
    return Decision(
        status=status,
        requested=requested,
        attempted=attempted,
        completed=completed,
        gaps=gaps,
        evidence=evidence,
        model_confidence=verdict.confidence if verdict else None,
    )
