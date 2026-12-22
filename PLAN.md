# DoubleAgent implementation plan

Build a developer-facing supply-chain scanner and a reproducible benchmark that answers one question **under a fixed inference budget, does specialization improve malware detection over a single tool-using agent?**

## Where the project falls short

Baseline at commit `fc07975`. Preserve the [published outcomes](site/results.json) and [experiment notes](DEVLOG.md) as historical results.

| Priority | Gap | Why it matters | Work |
|---|---|---|---|
| P0 | One repeat, one model, 101 artifacts | Specialists detected 55/60 malicious samples with one false positive. The single agent detected 49/60 with zero false positives. The paired comparison was inconclusive (reported McNemar p = 0.18). | B1–B3 |
| P0 | Small, selected corpus | Only two benign MCP servers. Platform and dependency filters limit generalization. | B1 |
| P0 | Multiple differences between arms | Tools, verification, role assignments and actual spend may explain the F1 difference of 0.95 vs 0.90. | B2–B3 |
| P0 | Weak baseline configuration | Rules detected 2/60 malicious artifacts. GuardDog flagged 37/41 benign artifacts with the any-issue policy. | B2 |
| P0 | Incomplete experiment identity | Saved attempts can survive changes to prompts, model settings or artifact contents. | A2 |
| P0 | Incomplete assurance documentation | Reviewers need explicit isolation guarantees, test evidence and residual risks. | A1 |
| P0 | Binary verdicts and fragile citations | Incomplete execution can look reassuring. A documented reference-format mismatch discarded ten findings in one case. | A3–A4 |
| P0 | Difficult first run | The README and CLI make it hard to experience the system without infrastructure. | A5, D1 |
| P1 | Limited developer workflow | Users need individual scans, actionable evidence, automation and cost visibility. | C1–C2 |

## How to work from this file

1. Read [README](README.md), [repository guidance](CLAUDE.md), the latest [development notes](DEVLOG.md) and the handoff below. Check the working tree and preserve unrelated edits.
2. Start with the first unchecked task whose dependencies are complete. A task ID is a unit of review. If blocked, record the blocker and continue independent work.
3. Inspect existing code and tests before adding features. Extend the current harness, replay library, statistics and case viewer where possible.
4. Run targeted tests and the applicable checks below. Mark a task complete only when its acceptance criteria have evidence. Record skipped checks explicitly.
5. Update the handoff with changed paths, commands, outcomes, remaining budget if known and the next task. Keep published results separate from new experiments.

**Schedule** — Six weeks at 10–15 hours per week is a planning estimate. Prioritize P0 tasks. Corpus availability and model spend determine the feasible experiment size. Never treat a target as an achieved result.

### Operating constraints

- Keep untrusted artifacts archived outside the approved sandbox. Never unpack, install or run them on the host. Use harmless fixtures for development and CI. Real sandbox work requires the documented arm64 Linux VM and rootless Podman.
- Preserve offline sample execution. Document dependency acquisition separately from execution. Keep secrets, raw traces and unreviewed sample content out of logs, public reports and commits.
- Use Python 3.14 and uv. Set `PYTHONHASHSEED=0` before starting Python for recording and replay. Preserve existing schema contracts and sandbox run IDs.
- Follow the repository's OpenRouter-only and $50 total budget constraints. Establish remaining funds before live calls. The historical $4.32 test run is only part of prior spending. Default to offline replay when funding is unknown. This plan does not authorize spending or publication.

### Verification commands

Run from the repository root after `uv sync --locked`. In PowerShell set `$env:PYTHONHASHSEED = "0"` instead of using Bash export.

```bash
export PYTHONHASHSEED=0
uv run ruff check src tests site
uv run ruff format --check src tests site
uv run ty check src tests site
uv run pytest -q -m "not live and not podman" tests
```

On the prepared sandbox VM, follow the image setup in the [Podman workflow](.github/workflows/podman.yml) and run `uv run pytest -q -m "podman and not live" tests`. Use [check.sh](check.sh) for the repository's standard checks. A skipped integration test does not establish isolation.

## Week 1 — Establish trust and reproducibility

### A1 — Document and test isolation

- [x] Write `THREAT_MODEL.md` and `ARCHITECTURE.md`. Diagram the host, VM, dependency acquisition, container, simulated network, MCP tools, model provider and report exporter.
- [x] Map controls to tests for network isolation, filesystem boundaries, resource limits, cleanup, sensitive data handling and failed runs. Document unsupported platforms and remaining risks.
- [ ] Review [sandbox tests](tests/sandbox) and CI. Ensure relevant releases require passing isolation checks. Record any outstanding repository settings separately.

**Done when** every claimed guarantee links to a passing harmless-fixture test or is explicitly identified as an assumption. Verify a failed or missing required check blocks release.

Pages now depends on a reusable Podman workflow. Local synthetic gate tests passed. Actual arm64 probes and GitHub deployment enforcement remain unverified.

### A2 — Make experiments safe to resume

- [x] Extend [harness.py](src/doubleagent/eval/harness.py) and [test_harness.py](tests/eval/test_harness.py) with a versioned experiment manifest and deterministic fingerprint.
- [x] Include artifact and split digests, code revision and local changes, prompts, model IDs and settings, tool permissions, budgets, sandbox images, dependency state and scoring policy. Keep experiment identity separate from sandbox run identity.
- [x] Scope saved attempts by experiment, arm, sample and repeat. Preserve prior outputs. Require explicit legacy import for records without provenance.

**Done when** identical configurations resume without duplicate charges, changed inputs cannot reuse stale attempts, and tests cover corrupted records, paid failures and interrupted runs.

### A3 — Separate analysis coverage from verdicts

- [x] Add a scanner-facing decision layer over [schemas.py](src/doubleagent/schemas.py). Preserve historical binary labels and attempt outcomes for benchmark compatibility.
- [x] Define Malicious, Suspicious, No malicious behavior observed and Inconclusive. Document precedence for strong verified evidence during a partial run.
- [x] Track requested, attempted and completed phases, timeouts, missing dependencies, tool errors and invalid model responses. Keep confidence distinct from coverage.

**Done when** tests show that incomplete analysis alone cannot yield a reassuring verdict. Historical results still load and score identically. Publish abstention and error counts alongside detection metrics.

### A4 — Strengthen evidence verification

- [x] Add a regression fixture for the documented `source:` prefix mismatch in [test_evidence.py](tests/agents/test_evidence.py). Normalize only unambiguous references and preserve the original citation.
- [x] Update [evidence.py](src/doubleagent/agents/evidence.py) to enforce attempt-specific access to initial and follow-up reports. Test unrelated cached runs, missing quotes and invalid ranges.
- [x] Record accepted and rejected findings by reason. Review a blinded sample of claims for whether the evidence supports the interpretation. Track quote validity and claim correctness separately.

**Done when** valid references survive normalization, unrelated evidence is rejected, and a reviewed example shows how a correct quote can still support an incorrect conclusion.

See the [six-citation pilot](EVIDENCE_REVIEW.md) for the blinded quote review and its limitations.

### A5 — Provide an offline first run

- [x] Add `uv run doubleagent demo` to [cli.py](src/doubleagent/cli.py) with sanitized recorded fixtures. Label replay clearly. Include one benign, one concerning and one incomplete example.
- [x] Document the command near the top of the README. Show the verdict, supporting evidence, coverage and report location.

**Done when** after dependency setup a clean checkout runs the demo without keys, network, Podman or real samples. Test with external calls disabled.

## Weeks 2–3 — Build the benchmark

### B1 — Curate and freeze the dataset

- [ ] Audit [selection](src/doubleagent/eval/select.py), [builders](src/doubleagent/eval/builders.py) and [exclusions](data/manifests/exclusions.md). Publish a dataset card with provenance, label review, licensing, inclusion criteria and limitations.
- [ ] Deduplicate by digest and group related versions, forks and families before splitting. Separate synthetic and real cases. Check for label leakage in IDs, metadata, paths and prompts. Include a package-name masking sensitivity check.
- [ ] Add difficult benign examples, a benign-heavy evaluation and a temporal holdout where dates permit. Reserve a fresh test split because the original results have already informed design decisions.

| Ecosystem | Original malicious | Original benign | Proposed total |
|---|---:|---:|---:|
| npm | 23 | 18 | 200 |
| PyPI | 22 | 16 | 200 |
| MCP | 7 | 2 | 75 |
| Skills and extensions | 8 | 5 | 75 |
| Total | 60 | 41 | 550 |

**Done when** a validation command reproduces counts, detects overlap and verifies immutable split manifests. Document any shortfall against targets. Never inflate counts with near-duplicates or describe unsupported plugin formats as covered.

### B2 — Define fair comparisons

Depends on A2–A4. Use development data only for calibration.

- [ ] Preserve the six original arms. Audit GuardDog issues by rule and ecosystem, distinguish unsupported inputs and scan failures, and report calibrated results separately from the original policy.
- [ ] Add a deterministic behavioral baseline and a simple classifier over existing behavioral features. Fit preprocessing and thresholds on training/development data only. Add a combined static/dynamic baseline if feasible.
- [ ] Record model, prompts, available evidence, tool calls, token usage, actual cost, latency and follow-ups per arm. Match budgets and define how overruns and failures count.
- [ ] Freeze the primary comparison, scoring rules, sample-size rationale and analysis method before inspecting new test results.

**Done when** a fixture run produces a complete comparison table and a reviewer can identify each experimental difference. Never silently change an existing baseline.

### B3 — Run and publish reproducible measurements

Depends on A2, B1 and B2. Finalize the week 4 ablations before running any shared holdout.

- [ ] Extend [metrics.py](src/doubleagent/eval/metrics.py) and [test_metrics.py](tests/eval/test_metrics.py) where needed. Report confusion counts, precision, recall, F1, false-positive rate, coverage, invalids, errors and abstentions overall and per ecosystem.
- [ ] Report paired effects with 95% intervals. Resample whole artifacts or families, keeping repeats paired. Use exact McNemar for one prespecified binary outcome per independent pair. Document multiple-comparison handling.
- [ ] Estimate total cost from a development pilot. Aim for at least three independent repeats and two model families through OpenRouter. If unaffordable, prioritize the primary comparison, freeze a reduced design and document its limits before evaluation.
- [ ] Export sanitized per-attempt data, aggregate statistics, median and p95 latency, cost per artifact and cost per detection. Plot quality against actual cost and identify the best-performing options at each budget.

**Done when** a documented offline command regenerates all reported tables and figures from sanitized data. Reconcile every planned attempt with a result or explicit missing reason. Label a replay-only milestone separately from a completed live study.

## Week 4 — Isolate what helps

### B4 — Run controlled ablations

Depends on B2. Use B3's frozen protocol and budget. Run development pilots first.

| Comparison | Question |
|---|---|
| Single agent with source, behavior, or both | What does each evidence type contribute? |
| Single agent vs specialists with matched tools and verification | Does specialization improve decisions? |
| Each architecture with verification on and off | Does verification reduce unsupported claims or discard useful evidence? |
| Specialists with and without follow-ups | Do additional observations justify cost and latency? |
| Specialists vs matched-cost single-agent ensemble | Can additional inference explain the gain? |
| Same comparison across model families | Does the result depend on model choice? |

- [ ] Prioritize the matched specialization comparison. Treat other comparisons as secondary. Record any deviations, including prompt or tool differences.
- [ ] Review disagreements and representative false positives, misses, dropped citations and failed attempts. Track whether disagreement predicts errors.
- [ ] Write a short research report covering methods, effect sizes, uncertainty, costs, limitations and negative findings.

**Done when** every conclusion links to an experiment and a reproducible result. State clearly when the evidence is inconclusive.

## Week 5 — Deliver the scanner

### C1 — Developer CLI

Depends on A1, A3–A5. These are proposed interfaces. Keep existing `sandbox`, `data` and `eval` commands compatible.

- [ ] Implement `doubleagent scan` for supported npm, PyPI, MCP and skill inputs. Begin with a pinned artifact or local fixture. Validate supported formats and fail clearly when prerequisites are missing.
- [ ] Add `compare`, `report` and `benchmark` entry points that reuse the existing harness. Avoid duplicating evaluation logic.
- [ ] Provide versioned JSON, SARIF, configurable CI exit codes and a harmless GitHub Actions example. Distinguish operational failure from a policy finding.

**Done when** automated tests cover each supported input, output schema, verdict and exit code. A missing sandbox must never trigger host execution.

### C2 — Evidence-linked reports

Depends on C1. Extend [casefiles.py](site/casefiles.py) and the existing [case viewer](site/index.html).

- [ ] Show artifact identity, verdict, coverage, limitations, behavioral timeline, process tree, file and network observations, analyst disagreements, citations, cost and latency.
- [ ] Escape untrusted content, redact sensitive values and local paths, and defang external destinations. Keep public demonstrations limited to reviewed, precomputed examples.
- [ ] Add report regression tests in [tests/site](tests/site) and inspect representative complete, incomplete and failed examples.

**Done when** a reviewer can trace a verdict to its evidence and identify missing coverage without reading raw logs. Exported reports contain no active sample content or private data.

## Week 6 — Package the work for reviewers

### D1 — Documentation and release

- [ ] Lead the README with the research question, demo, quick start, architecture diagram, headline results and uncertainty. Link the threat model, dataset card, protocol, reproduction commands, case studies and limitations.
- [ ] Prepare a 60–90 second demo, interactive benchmark dashboard, concise engineering article and research report. Show at least one failure case and one cost-quality tradeoff.
- [ ] Document ownership and contributor attribution, including the course-provided replay library. Confirm licensing and redistribution rights. Prepare contribution guidance and release notes.
- [ ] Verify installation and demo from a clean checkout. Validate all links, reported numbers, CI results and sanitized release contents. Publish or tag only when authorized.
- [ ] Draft résumé bullets covering sandbox engineering, evidence-grounded orchestration and measured results. Use only verified individual contributions and completed experiments.

**Done when** a new reviewer can run the demo, reproduce a headline metric offline, inspect a cited finding and understand the project's limits without private context.

## Scope if time is limited

Keep A1–A5, the primary paired study in B1–B4, a minimal scanner and the README. Defer additional model families, larger sample targets, elaborate dashboards and integrations before compromising evidence quality. Cross-platform sandbox support, public uploads and additional architectures remain outside the initial release.

## Handoff

Replace this section after each work session. Keep detailed historical notes in [DEVLOG.md](DEVLOG.md).

| Field | Current state |
|---|---|
| Completed | A1 docs and local gate tests, A2 through A5 offline implementation. Published results unchanged. |
| Next | Verify A1 on arm64 Linux and confirm Pages blocks deployment on failure. Start B1 independently. |
| Changed paths | See [development log](DEVLOG.md) for implementation areas and test details. |
| Verification | 181 focused tests passed. Full offline Windows suite had 478 passes, 9 failures and 2 skips. Ruff and ty passed. |
| Blockers | No local Podman or arm64 Linux VM. No paid calls made. Remaining live budget unknown. |
| Evidence | [Threat model](THREAT_MODEL.md), [architecture](ARCHITECTURE.md), [review](EVIDENCE_REVIEW.md), [demo](README.md#try-the-offline-demo) |
