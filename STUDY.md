# DoubleAgent matched comparison

**Draft for development review.** No holdout has been selected, no budget has been
allocated here and these commands do not run models. Record the final protocol,
commit, inputs and authorization before any holdout evaluation.

## Candidate review

Use a fresh labeled test manifest, distinct from the historical test, development,
pilot and unlabeled survey data. Assign related versions and forks to one family
before splitting. Keep separate private records for rejected candidates and reasons.
Exclude unresolved labels, unknown analysis rights and unsupported execution targets.
Never infer a label from a detector's output. Prioritize MCP servers and skills
whose legitimate operation could look suspicious. Include npm and PyPI for context.

Store reviews outside model inputs in an ignored directory such as `runs/private/`.
Each candidate digest requires one record in a JSON array. This invented example
illustrates the format only.

```json
[
  {
    "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "origin": "real",
    "label": "Safe",
    "source": "Example build tool, release 1.0, archived source record 123",
    "rights": "Private analysis permitted, redistribution excluded",
    "reviewer": "reviewer-01",
    "reviewed_on": "2026-12-22",
    "label_basis": "Review record 123 compares the release with the documented build workflow.",
    "hard_benign": {
      "shell": "The build command launches the configured compiler.",
      "config": "The tool reads the project's build settings."
    }
  }
]
```

Record a stable source reference and the evidence supporting the label.
Use `real` or `synthetic` and `Safe` or `Malicious`. Omit `hard_benign` on ordinary
examples. A hard benign example is a Safe artifact with documented legitimate
behavior that could trigger an alert. Explain every applicable category from
`shell`, `config`, `api` and `other`. Category counts overlap. The hard-benign
total counts each candidate once. Assign categories before inspecting predictions.

```sh
uv run --offline doubleagent data audit runs/private/test.json --against runs/private/dev.json runs/private/pilot.json runs/private/historical.json --families runs/private/families.json --reviews runs/private/reviews.json --primary
```

The proposed primary policy allows 0% synthetic artifacts per ecosystem. This
is an opt-in policy pending agreement. Leave off `--primary` for a descriptive
audit with separate real and synthetic counts. The family map must cover both
candidate and reference manifests when supplied. A successful check establishes
metadata consistency only. Reviewers must still verify the evidence, rights,
family assignments and digest against the actual artifact in the approved VM.
Save the audit output, verify input digests again at freeze, and record sampling
dates, exclusions, class counts, hard-benign counts and shortfalls by ecosystem.
Audit output contains local paths and needs review before release.

## Primary comparison

**Question.** With equal inference allowances, does specialization improve
artifact classification over a single agent with the same evidence and tools?

The existing arms are historical baselines. Before the pilot, implement and
test a matched mode. Freeze the following controls for both arms.

| Control | Proposed setting | Verification before the pilot |
|---|---|---|
| Model | One pinned OpenRouter model, provider and decoding configuration for every role | Compare resolved model settings and recorded usage |
| Inputs | Same initial report, package metadata, ID alias and source access | Compare input digests and tool inventory across arms |
| Tools | Trace search and source inspection only, zero extra runs | Remove the single agent's follow-up tool in matched mode. Assert neither side can request another run |
| Evidence | Same citation checks before the final decision and same hard-rule policy | Add an equivalent verification step for the single agent. Test rejected citations on both paths |
| Resources | Equal per-artifact, per-repeat inference ceiling, deadline and request limit | Aggregate all specialists, judge calls and retries against the same allowance as the single agent |

The current single agent receives a follow-up tool and its citations are checked
after the verdict. Specialists filter analyst citations before judgment. The
existing invocation-wide cost projection cannot enforce a per-attempt dollar
ceiling. Do not describe a run as matched until these differences are addressed.
Record residual differences in prompts, role routing and information flow.

## Pilot and sizing

Use only approved development examples and a separate run directory. Record
remaining project funds, provider credit, authorized pilot and primary limits,
and a reserve for retries and in-flight calls before spending. Verify the pilot
includes both classes and representative hard benign cases. Keep all attempts,
including paid failures. Reconcile recorded costs with provider billing.

For a completed pilot with one repeat, this **offline** example estimates a
proposed 150-artifact study with two repeats.

```sh
uv run --offline doubleagent eval estimate --runs-dir runs/pilot --manifest-dir runs/private/pilot --pilot-repeats 1 --artifacts 150 --repeats 2
```

The manifest directory must contain the exact pilot `dev.json`. The estimator
checks its digest against `dev/experiment.json` under the run directory and
requires one record per artifact, arm and pilot repeat. It uses only
`single_agent` and `specialists`. Confirm their settings manually. The estimate
is artifacts × repeats × the sum of both arms' observed mean attempt costs.
It excludes contingency and assumes a similar case mix. It grants no spending
authority. Reduce the proposed size before freezing if it exceeds the allocation.

## Scoring proposal

- Primary endpoint is the paired difference in correct-decision rates,
  specialists minus single agent. For each artifact average each arm's correctness
  across scheduled repeats, then average the paired differences across artifacts.
  Count invalid answers, timeouts, errors and abstentions as unsuccessful decisions.
  Record missing attempts separately. An incomplete schedule gets a descriptive
  report only. Never silently drop unmatched attempts.
- Use a paired bootstrap with 10,000 draws and seed 0 for the 95% percentile
  interval. Resample families together with both arms and every repeat. Report
  class composition and independent family count. Repeats do not increase that count.
- Secondary results include confusion counts, precision, recall, F1 and false
  positive rate among binary decisions, plus decision coverage over all scheduled
  attempts. Report hard-benign false positives separately, with denominators.
  Mark undefined rates explicitly. Report spend per artifact including failures.
- Before freezing, specify the minimum meaningful difference and precision target.
  For planning only, if 10% of independent pairs disagree and the expected
  difference is 5 percentage points, the approximate 95% half-width at 150 pairs
  is 5 percentage points (`1.96 × sqrt((0.10 − 0.05²) / 150)`). That design may
  leave the effect unresolved. Recalculate with development estimates and account
  for clustering. Record underpowering before opening the holdout.
- Publish uncertainty and adverse results alongside any improvements. Keep
  synthetic stress tests and unlabeled ecosystem observations separate. Additional
  ablations require remaining authorized funds and their own analysis labels.
