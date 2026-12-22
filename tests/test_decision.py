import json
import socket
import subprocess

import pytest

from doubleagent.cli import main
from doubleagent.decision import decide
from doubleagent.schemas import BehaviorReport, PhaseResult, RunParams, Verdict


@pytest.fixture
def report():
    params = RunParams()
    return BehaviorReport(
        sample_id="npm/control",
        run_id="control",
        params=params,
        phases={
            p: PhaseResult(exit_code=0, seconds=1, timed_out=False)
            for p in params.phases
        },
        processes=[],
        sensitive_reads=[],
        files_written=[],
        network=[],
        env_reads=[],
        canary_hits=[],
        stdout_tail="",
        trace_lines=100,
        truncated=False,
    )


SAFE = Verdict(label="Safe", confidence=1, findings=[], explanation="fixture")


@pytest.mark.parametrize(
    "failure", ["missing_dependencies", "tool_error", "invalid_output", "timeout"]
)
def test_failure_overrides_confident_safe(report, failure):
    result = decide(report, SAFE, failures=(failure,))
    assert result.status == "Inconclusive"
    assert result.gaps == [failure]
    assert result.model_confidence == 1


def test_phase_accounting_and_strong_evidence(report):
    report.phases.pop("execute")
    report.phases["install"].exit_code = 1
    report.phases["import"].timed_out = True
    result = decide(report, SAFE)
    assert result.requested == ["install", "import", "execute"]
    assert result.attempted == ["install", "import"]
    assert not result.completed
    assert result.status == "Inconclusive"
    report.canary_hits = ["file:example"]
    assert decide(report, SAFE).status == "Suspicious"
    report.canary_hits = ["sink:collector.example"]
    alert = decide(report, None)
    assert alert.status == "Malicious"
    assert "execute missing" in alert.gaps
    assert "canary_hits[0]" in alert.evidence[0]


def test_coverage_respects_driver_support(report):
    report.sample_id = "mcp/control"
    report.phases.pop("import")
    assert decide(report, SAFE).status == "No malicious behavior observed"
    report.sample_id = "skill/control"
    assert decide(report, SAFE).requested == ["execute"]
    report.params = RunParams(phases=("import",))
    assert decide(report, SAFE).status == "Inconclusive"


def test_model_alone_cannot_confirm_malware(report):
    assert decide(report, None).status == "Inconclusive"
    alert = SAFE.model_copy(update={"label": "Malicious"})
    assert decide(report, alert).status == "Suspicious"
    assert decide(report, SAFE).status == "No malicious behavior observed"
    report.trace_lines = 0
    assert decide(report, SAFE).status == "Inconclusive"


def test_demo_runs_without_network_keys_or_subprocesses(tmp_path, monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        pytest.fail("demo attempted network access or subprocess execution")

    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    main(["demo"])
    output = tmp_path / "runs/demo.json"
    data = json.loads(output.read_text())
    assert data["offline_demo"]
    assert [e["decision"]["status"] for e in data["examples"]] == [
        "No malicious behavior observed",
        "Malicious",
        "Inconclusive",
    ]
    assert str(output) in capsys.readouterr().out
    other = tmp_path / "custom.json"
    main(["demo", "--output", str(other)])
    assert other.read_bytes() == output.read_bytes()
