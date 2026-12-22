# DoubleAgent

Multi-agent malware detection. Strands agents judge whether an npm or PyPI package, MCP server or agent skill is
Safe or Malicious from its behavior inside a no-network podman sandbox. We compare three multi-agent architectures
against single-agent, rules-only and GuardDog baselines.

Case files: https://joe2k.github.io/DoubleAgent/ (five packages through every method, step by step, plus every
test sample's result). Rebuilt with `site/casefiles.py`.

## Try the offline demo

With uv and Python 3.14, run these commands from the checkout.

```sh
uv sync --locked --python 3.14
uv run --offline doubleagent demo
```

After setup the demo needs no network, API keys, Podman or sample code. It replays
two reduced npm fixture recordings and one synthetic control with simulated model
answers. Inspect `runs/demo.json` or pass `--output PATH` for the full demo report.
These examples do not contribute to benchmark scores.

The scanner policy keeps coverage separate from model confidence. A canary at the
simulated network sink yields **Malicious** even if execution was partial. A file
canary or a model alert alone yields **Suspicious**. Missing phases, failures,
timeouts, truncated observations, an empty trace or a missing verdict otherwise
yield **Inconclusive**. **No malicious behavior observed** applies only to completed
requested phases with no such gaps or alerts. Historical benchmark labels remain binary.

See the [architecture](ARCHITECTURE.md) and [threat model](THREAT_MODEL.md).

## Check a proposed holdout

With locally prepared manifests, compare a candidate test split against previous
datasets before freezing it. This example uses illustrative paths.

```sh
uv run --offline doubleagent data audit candidate/test.json --against dev.json pilot.json historical/test.json --families families.json
```

The audit reads metadata only. It reports label counts, input digests and overlaps
by ID, artifact SHA-256, package name across versions and reviewed family. It checks
within the candidate and against each reference. Exit codes are 0 for no detected
conflicts, 1 for overlap and 2 for invalid input.

The family file maps each lowercase artifact SHA-256 to a reviewed family ID across
all inputs. Omitting it gives a preliminary check only. The audit cannot infer
unknown forks or establish label quality. It never changes or freezes a split.

For the proposed real-only study, add `--reviews runs/private/reviews.json --primary`.
See the [review format and comparison protocol](STUDY.md) for prerequisites,
cost estimation and limitations. The primary audit is opt-in and separate from
`data freeze`.

## Resuming evaluations

Use the same `--runs-dir` for `eval run` and `eval report`. Each split stores an
`experiment.json` fingerprint and an invocation log. Resume with matching inputs
to reuse completed attempts. Choose a fresh directory after configuration changes
or for a new run alongside legacy results. Legacy directories remain readable by
`eval report` and cannot be resumed automatically.

## Setup

- Sandbox work needs an arm64 Linux VM with rootless podman. Agents and eval work fine on macOS using the fake sandbox.
- `uv sync`
- `cp .env.example .env` and set `OPENROUTER_API_KEY` (never commit `.env`).
- `./check.sh` runs ruff check, ruff format --check, ty check and pytest (`live` tests are skipped by default).

## Layout

```
src/doubleagent/
  schemas.py   shared contracts (Sample, RunParams, BehaviorReport, Verdict, Attempt, ...)
  runtime.py   shared runtime helpers
  cli.py       `doubleagent` entry point
  sandbox/     Sandbox protocol, FakeSandbox, MCP server (run_sample, search_trace, ...)
  agents/      Strands agents: pipeline, specialists, followups
  eval/        dataset, baselines, runner, analysis
lib/llm-compat/  course LLM record/replay library (path dependency)
tests/
```
