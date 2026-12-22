"""Compare evidence collection using independent sessions with a common judge."""

import asyncio
import json

from strands.models import Model
from strands.tools.mcp import MCPClient

from doubleagent.agents.evidence import validate_findings
from doubleagent.agents.graph import (
    ANALYST_REQUESTS,
    ANALYST_TURNS,
    INVESTIGATOR_REQUESTS,
    analyst_findings,
    cut_quotes,
    without_sample_id,
)
from doubleagent.agents.prompts import (
    COLLECTOR,
    CONTEXT_JUDGE,
    Findings,
    report_text,
    sample_metadata_text,
    source_prompt_extra,
    wrap_untrusted,
)
from doubleagent.agents.tools import sandbox_client, source_tools, trace_tools
from doubleagent.runtime import InvalidOutput, Runtime
from doubleagent.sandbox.base import Sandbox
from doubleagent.sandbox.rules import review_context
from doubleagent.schemas import BehaviorReport, Finding, Sample, Verdict

GENERAL = COLLECTOR + "\nInvestigate both source and runtime behavior."
TRACE = COLLECTOR + "\nPrioritize runtime behavior. Cross-check against the source."
CODE = COLLECTOR + "\nPrioritize source code. Cross-check against runtime behavior."


async def _run(
    sample: Sample,
    report: BehaviorReport,
    sandbox: Sandbox,
    runtime: Runtime,
    roles: tuple[str, ...],
    model: Model | None,
    *,
    include_context: bool = True,
) -> Verdict:
    if model is None and runtime.attempt_usd is None:
        raise ValueError("context arms require an attempt budget and request reserve")

    async def compare(client: MCPClient) -> Verdict:
        metadata = sample_metadata_text(sample, report, include_sample_id=True)
        prompt = f"{metadata}\nBehavior report:\n{report_text(report)}{source_prompt_extra(sample, sandbox)}"
        # Split the same aggregate number of tool-enabled turns and model calls.
        tool_turns = 2 * ANALYST_TURNS // len(roles)
        turns = 2 * ANALYST_REQUESTS // len(roles)

        async def collect(index: int, role: str) -> list[Finding]:
            agent = runtime.agent(
                f"collector_{index}",
                role,
                model_size="large",
                model=model,
                tools=[
                    *trace_tools(client, tool_turns),
                    *source_tools(client, tool_turns),
                ],
                structured_output_model=Findings,
            )
            return analyst_findings(await runtime.invoke(agent, prompt, turns=turns))

        tasks = [asyncio.create_task(collect(i, role)) for i, role in enumerate(roles)]
        try:
            batches = await asyncio.gather(*tasks)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        verified, _ = await asyncio.to_thread(
            validate_findings,
            [f for batch in batches for f in batch],
            sandbox,
            [report],
            stage="analyst",
        )
        findings = cut_quotes(without_sample_id(verified, sample.id))
        findings.sort(key=lambda f: (f.ref_kind, f.ref, f.quote, f.claim))
        evidence = wrap_untrusted(Findings(findings=findings).model_dump_json())
        context = (
            json.dumps(review_context(report), sort_keys=True)
            if include_context
            else "withheld"
        )
        judge = runtime.agent(
            "context_judge",
            CONTEXT_JUDGE,
            model_size="large",
            model=model,
            structured_output_model=Verdict,
        )
        result = await runtime.invoke(
            judge,
            f"{sample_metadata_text(sample, report)}\nObservations: {context}\nValid findings:\n{evidence}",
            turns=INVESTIGATOR_REQUESTS,
        )
        if not isinstance(result.structured_output, Verdict):
            raise InvalidOutput("judge produced no verdict")
        return result.structured_output

    with sandbox_client(sandbox, bound_id=sample.id) as client:
        return await runtime.run_with_limits(compare(client))


async def run_generalist(
    sample: Sample,
    report: BehaviorReport,
    sandbox: Sandbox,
    runtime: Runtime,
    *,
    model: Model | None = None,
) -> Verdict:
    return await _run(sample, report, sandbox, runtime, (GENERAL,), model)


async def run_specialists(
    sample: Sample,
    report: BehaviorReport,
    sandbox: Sandbox,
    runtime: Runtime,
    *,
    model: Model | None = None,
) -> Verdict:
    return await _run(sample, report, sandbox, runtime, (TRACE, CODE), model)


async def run_checked_only(
    sample: Sample,
    report: BehaviorReport,
    sandbox: Sandbox,
    runtime: Runtime,
    *,
    model: Model | None = None,
) -> Verdict:
    """Optional control for measuring the contribution of direct observations."""
    return await _run(
        sample, report, sandbox, runtime, (TRACE, CODE), model, include_context=False
    )
