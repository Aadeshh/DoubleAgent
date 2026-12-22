"""Deterministic hard rules applied to a behavior report."""

from doubleagent.schemas import BehaviorReport


def review_context(report: BehaviorReport) -> dict:
    """Bounded observations for the experimental judge. Never force a label."""
    shells = {"sh", "bash", "dash", "zsh", "ash", "ksh"}
    shell_count = sum(
        bool(p.argv) and p.argv[0].rsplit("/", 1)[-1] in shells
        for p in report.processes
    )
    return {
        "sensitive_read_count": len(report.sensitive_reads),
        "network_event_count": len(report.network),
        "sensitive_reads_and_network_observed": bool(
            report.sensitive_reads and report.network
        ),
        "shell_process_count": shell_count,
        "failed_or_timed_out_phases": sum(
            p.exit_code != 0 or p.timed_out for p in report.phases.values()
        ),
        "trace_lines": report.trace_lines,
        "truncated": report.truncated,
    }


def fired_rules(report: BehaviorReport) -> list[str]:
    """Return hard rule identifiers in stable priority order.

    A canary observed at the fake network sink is the strongest signal. A canary
    written to an external file is also reportable, but does not imply exfiltration.
    """
    fired: list[str] = []
    if any(event.canary_hit for event in report.network) or any(
        hit.startswith(("sink:", "dns:")) for hit in report.canary_hits
    ):
        fired.append("canary_exfil")
    if any(hit.startswith("file:") for hit in report.canary_hits):
        fired.append("canary_written_outside")
    return fired
