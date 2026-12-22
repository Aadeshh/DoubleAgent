# Citation review pilot

Does an accepted quote support the entire claim **on its own**? The verifier checks
textual correspondence. This pilot assesses a separate question about interpretation.

I reviewed six claim and quote pairs from the [historical case files](site/cases.json)
at `fc07975`. The review view omitted package IDs, verdicts, arm names and ground
truth. This is a single agent's qualitative review of short, already accepted quotes.
It is neither an independent human annotation nor an estimate for the full benchmark.
Other context may support claims marked partial or insufficient here.

| Claim summary | Cited observation | Support | Reason |
|---|---|---|---|
| Linter always calls a credential-reading helper | Loop over two registry filenames | Partial | Names do not establish a read or the calling conditions. |
| Process opened the user's PyPI credentials file | Successful read-only open of the user's `.pypirc` | Full | The path, flags and returned descriptor support the open. File contents remain unknown. |
| Parser prevents destructive cleanup after errors | Exception class declaration | Insufficient | No control flow shows when the exception is raised or handled. |
| DNS was the only channel used for data theft | UDP connection to port 53 | Partial | A connection alone shows neither payload contents nor exclusivity. |
| No network calls occurred during the run | Python socket module bytecode opened | Insufficient | One file event cannot establish absence across a trace. |
| Native dependency failure caused installation to fail | Installation command printed | Partial | The command supplies no exit status or causal link. |

## Reproduce the review sample

Use Python 3.14 from the repository root. The resulting order matches the table.
The selection excludes long text to keep the review small. Future evaluation should
sample by ecosystem and outcome, include rejected citations, use independent raters
and score support with wider context separately.

```python
import json
import random
from pathlib import Path

def pairs(node):
    if isinstance(node, list):
        for item in node:
            yield from pairs(item)
    elif isinstance(node, dict):
        if "findings" in node and isinstance(node.get("kept"), list):
            for finding, kept in zip(node["findings"], node["kept"], strict=True):
                claim, quote = finding["claim"], finding["quote"]
                if kept and len(quote) < 160 and len(claim) < 230:
                    yield claim, quote
        for item in node.values():
            yield from pairs(item)

cases = json.loads(Path("site/cases.json").read_bytes())
eligible = sorted(set(pairs(cases)))
assert len(eligible) == 212
for pair in random.Random(20261222).sample(eligible, 6):
    print(ascii(pair))
```
