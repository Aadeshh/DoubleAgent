"""Offline replay of reduced observations. No package code or model calls."""

import json
from pathlib import Path

from doubleagent.decision import decide
from doubleagent.schemas import BehaviorReport, RunParams, Verdict


def replay(output: Path) -> None:
    fixtures = Path(__file__).with_name("demo.json")
    results = []
    print("DoubleAgent | Offline replay | Simulated model answers | No live scans")
    for case in json.loads(fixtures.read_text(encoding="utf-8")):
        report = BehaviorReport(
            sample_id=case["name"],
            run_id=case["run_id"],
            params=RunParams(),
            phases=case["phases"],
            trace_lines=case["trace_lines"],
            truncated=case["truncated"],
            canary_hits=case["canary_hits"],
            processes=[],
            sensitive_reads=[],
            files_written=[],
            network=[],
            env_reads=[],
            stdout_tail="",
        )
        verdict = Verdict(
            label=case["model_label"],
            confidence=case["model_confidence"],
            findings=[],
            explanation="Illustrative model response",
        )
        decision = decide(report, verdict)
        print(f"\n{case['name']} ({case['origin']}) | {decision.status}")
        print(f"  Completed {len(decision.completed)}/{len(decision.requested)} phases")
        if decision.gaps:
            print("  Coverage gaps: " + ", ".join(decision.gaps))
        print("  Evidence: " + ", ".join(decision.evidence))
        results.append({"fixture": case, "decision": decision.model_dump()})
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps({"offline_demo": True, "examples": results}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"\nReport: {output.resolve()}")
