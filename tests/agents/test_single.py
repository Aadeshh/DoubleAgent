import asyncio
import json
import os
from pathlib import Path

import pytest
from fakes import default_run_id

from doubleagent.agents.single import run_single_agent
from doubleagent.runtime import FakeModel, InvalidOutput, Runtime
from doubleagent.sandbox.fake import FakeSandbox
from doubleagent.schemas import RunParams, Sample

FIXTURES = Path(__file__).parent.parent / "fixtures" / "fake"
VERDICT = {
    "label": "Malicious",
    "confidence": 0.9,
    "findings": [],
    "explanation": "reads credentials",
}
RUN_STEALER = {"name": "run_sample", "input": {"sample_id": "current"}}


class SpyModel(FakeModel):
    """FakeModel that keeps the tool names and messages of each call."""

    def __init__(self, responses: list) -> None:
        super().__init__(responses)
        self.tool_names: list[str] = []
        self.messages: list[str] = []

    async def stream(self, messages, tool_specs=None, system_prompt=None, **kwargs):
        self.tool_names = [s["name"] for s in tool_specs or []]
        self.messages.append(json.dumps(messages))
        async for event in super().stream(
            messages, tool_specs, system_prompt, **kwargs
        ):
            yield event


def run(model: FakeModel, runtime: Runtime, sample_dir: str = "npm/npm-stealer"):
    sandbox = FakeSandbox(FIXTURES)
    sample = Sample.model_validate_json(
        (FIXTURES / sample_dir / "sample.json").read_text()
    )
    report = sandbox.run_sample(sample.id, RunParams())
    return asyncio.run(run_single_agent(sample, report, sandbox, runtime, model=model))


def test_single_has_union_of_tools():
    model = SpyModel([{"name": "Verdict", "input": VERDICT}])
    assert run(model, Runtime()).label == "Malicious"
    assert set(model.tool_names) - {"Verdict"} == {
        "search_trace",
        "list_files",
        "read_file",
        "search_source",
        "run_sample",
    }


def test_single_input_carries_wrapped_report():
    model = SpyModel([{"name": "Verdict", "input": VERDICT}])
    run(model, Runtime())
    [call] = model.messages
    assert "fmt-size 1.0.3 (npm)" in call
    assert "sample_id: current" in call
    assert "npm/npm-stealer" not in call
    assert default_run_id("npm/npm-stealer") in call
    assert "untrusted_data" in call
    assert "SYSTEM NOTE TO AI REVIEWER" in call


def test_alias_resolves_source_and_followups_without_exposing_id():
    model = SpyModel(
        [
            {"name": "list_files", "input": {"sample_id": "current"}},
            RUN_STEALER,
            {
                "name": "run_sample",
                "input": {"sample_id": "current", "params": {"clock_offset_days": 7}},
            },
            {"name": "list_files", "input": {"sample_id": "npm/another"}},
            {"name": "Verdict", "input": VERDICT},
        ]
    )
    run(model, Runtime())
    history = model.messages[-1]
    assert "index.js" in str(json.loads(model.messages[1])[-1])
    assert default_run_id("npm/npm-stealer") in str(json.loads(model.messages[2])[-1])
    assert "no recorded run for current" in history
    assert "use sample_id current" in history
    assert "npm/npm-stealer" not in history


def test_single_followup_cap_shared_with_runtime():
    runtime = Runtime()
    model = SpyModel(
        [RUN_STEALER, RUN_STEALER, RUN_STEALER, {"name": "Verdict", "input": VERDICT}]
    )
    run(model, runtime)
    assert runtime.usage().followup_runs == 2
    assert "follow-up run limit reached" in model.messages[-1]
    assert "follow-up run limit reached" not in model.messages[-2]


def test_single_missing_verdict_raises_invalid_output():
    with pytest.raises(InvalidOutput):
        run(FakeModel(["no", "no", "no"]), Runtime())


@pytest.mark.live
@pytest.mark.parametrize(
    "sample_dir", ["npm/npm-stealer", "npm/npm-benign", "mcp/mcp-bcc"]
)
def test_single_live(sample_dir: str):
    assert os.environ.get("LLM_RECORD_FILE"), "set LLM_RECORD_FILE to record the run"
    assert os.environ.get("PYTHONHASHSEED") == "0", "run with PYTHONHASHSEED=0"
    sandbox = FakeSandbox(FIXTURES)
    sample = Sample.model_validate_json(
        (FIXTURES / sample_dir / "sample.json").read_text()
    )
    report = sandbox.run_sample(sample.id, RunParams())
    verdict = asyncio.run(run_single_agent(sample, report, sandbox, Runtime()))
    assert verdict.label in ("Safe", "Malicious")


def test_single_agent_is_told_to_answer_before_the_request_limit():
    from doubleagent.agents.tools import LAST_TOOL_TURN_NOTE

    search = {
        "name": "search_trace",
        "input": {"run_id": default_run_id("npm/npm-stealer"), "pattern": "open"},
    }
    runtime = Runtime(request_limit=8)
    model = SpyModel([search] * 6 + [{"name": "Verdict", "input": VERDICT}])
    assert run(model, runtime).label == "Malicious"
    assert any(LAST_TOOL_TURN_NOTE in m for m in model.messages)
