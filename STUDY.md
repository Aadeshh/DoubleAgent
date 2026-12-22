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

Keep `single_agent` as the end-to-end reference with its original tools and decision flow. For a controlled test of evidence collection, compare `generalist_context` and `specialists_context`. Both use a separate judge. Their difference cannot by itself establish that multiple agents outperform one end-to-end agent. Report the two questions separately.

| Control | Implementation |
|---|---|
| Model | Same large model setting, provider and decoding configuration across roles. Pin the model before the pilot. |
| Inputs | Identical initial report, metadata, alias and source access. Role instructions differ. |
| Tools | Each collector can search traces, list files, read files and search source. No follow-up tool. Judges only return verdicts. |
| Collection | One collector gets 12 tool-enabled turns and 20 model turns. Two specialists each get 6 and 10. Unused turns do not transfer. Individual tool-call counts can differ. |
| Decision | Same citation filter, bounded observations and judge prompt. Independent conversations, three judge turns per arm. |
| Limits | One runtime per attempt, including its judge and summaries. Default 30 requests and 600 seconds across the entire attempt. |

Use `specialists_checked` as an optional control for `specialists_context`. Only the observation summary is withheld. The summary contains counts and flags for shell processes, network events, sensitive reads, co-occurrence, failed phases, trace length and truncation. It does not include raw output. Neither flagging a shell nor observing reads and network activity together establishes malicious intent.

### Spending safeguards

The three experimental methods require both `--attempt-budget` and `--request-reserve` in USD. Before any model call, the harness checks that all new allowances fit the invocation's `--budget`. Each runtime reserves funds under a lock for concurrent calls and replaces reservations with reported charges. Guarded clients disable automatic HTTP retries. The judge shares the same allowance. A depleted allowance ends that attempt.

Choose the reserve from a verified upper bound on a request's price, including input and output. These are local safeguards. A provider can charge more than reserved before a response arrives. Excess, unknown or unsettled charges halt new attempts and block automatic resume until reconciled. In-flight calls may still finish. Reconcile with provider billing, preserve the affected directory and use a fresh reviewed run directory if needed. Check an independent provider limit before live work. No live pricing or enforcement has been verified here.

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
requires one record per artifact, arm and pilot repeat. The default pair is
`single_agent` and `specialists`. Add `--context` for the experimental collector pair. Confirm settings manually. The estimate
is artifacts × repeats × the sum of both arms' observed mean attempt costs.
It excludes contingency and assumes a similar case mix. It grants no spending
authority. Reduce the proposed size before freezing if it exceeds the allocation.

## Scoring proposal

Use `rule_impact.csv` from `eval report` for a descriptive comparison of raw AI and final rule-adjusted scores. Corrections and regressions describe the transition for each arm and repeat on both rows. Do not sum them across stages. Existing summary conventions count failed malicious attempts as misses. The decision-only metrics below are the proposed study analysis.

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
