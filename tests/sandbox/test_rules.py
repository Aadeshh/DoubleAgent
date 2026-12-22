from doubleagent.sandbox.rules import fired_rules, review_context
from doubleagent.schemas import BehaviorReport, NetworkEvent, RunParams


def report(**updates) -> BehaviorReport:
    data = {
        "run_id": "sample-key",
        "sample_id": "npm/demo",
        "params": RunParams(),
        "phases": {},
        "processes": [],
        "sensitive_reads": [],
        "files_written": [],
        "network": [],
        "env_reads": [],
        "canary_hits": [],
        "stdout_tail": "",
        "truncated": False,
        "trace_lines": 0,
    }
    data.update(updates)
    return BehaviorReport(**data)


def test_rules_only_force_malicious_for_canary_delivery():
    benign = report()
    exfil = report(
        network=[
            NetworkEvent(
                dns=None,
                dst="192.0.2.1",
                port=443,
                sni=None,
                bytes=18,
                canary_hit=True,
                payload_head="marker",
            )
        ]
    )
    outside_write = report(canary_hits=["file:/var/tmp/copied"])

    assert fired_rules(benign) == []
    assert fired_rules(exfil) == ["canary_exfil"]
    assert fired_rules(outside_write) == ["canary_written_outside"]
    assert fired_rules(
        report(canary_hits=["dns:marker.example", "file:/tmp/copied"])
    ) == [
        "canary_exfil",
        "canary_written_outside",
    ]


def test_context_is_bounded_and_cannot_force_a_verdict():
    observed = report(
        processes=[
            {"argv": ["/bin/sh", "private-command"], "parent": None},
            {"argv": [], "parent": None},
        ],
        sensitive_reads=["private-path"],
        truncated=True,
        network=[
            NetworkEvent(
                dns="private-name",
                dst=None,
                port=443,
                sni=None,
                bytes=8,
                canary_hit=False,
                payload_head="private-payload",
            )
        ],
    )
    context = review_context(observed)
    assert context["shell_process_count"] == 1
    assert context["sensitive_reads_and_network_observed"]
    assert context["truncated"]
    assert "private" not in str(context)
    assert fired_rules(observed) == []
