# DoubleAgent architecture

The benchmark preserves six original methods and adds three experimental methods on the same labeled artifacts. Open the [interactive comparison map](docs/architecture.html) in a browser from the checkout to trace one sample through two of those methods. The offline demo uses reduced observations and simulated answers. See the [threat model](THREAT_MODEL.md) before working with real artifacts.

```mermaid
flowchart TD
    Dev[Developer host] -->|controlled input| VM
    subgraph VM[Dedicated arm64 Linux VM]
        CLI[CLI and evaluation harness] --> Real[RealSandbox and runner]
        Real -->|validated dependency specs only| Resolver[Online resolver container]
        Resolver -->|lockfile or wheel report| Stage[Digest checked staging]
        Stage -->|offline dependencies| Target
        Real -->|read-only artifact| Target
        subgraph Net[Internal Podman network]
            Target[Target containers] -->|DNS and attempted connections| Sink[Simulated services]
        end
        Target -->|traces and logs| Report[Behavior report and run cache]
        Sink -->|connection records| Report
        Report --> Tools[MCP sandbox tools]
        CLI --> Agents[Agent graphs and single agent]
        Agents <-->|bounded observations and follow-ups| Tools
        Tools --> Real
        Agents --> Attempts[Verdicts and attempt records]
        CLI --> Baselines[Rules and offline GuardDog]
        Baselines --> Attempts
    end
    Resolver --> Registries[Public registries]
    Stage --> Registries
    Agents <-->|selected prompts and tool output| Provider[OpenRouter and model provider]
    Attempts --> Export[Metrics and case-file exporter]
    Export -->|reviewed static files| Site[Public site]
```

The diagram shows a recommended deployment. The operator supplies the VM boundary. The CLI does not provision or verify a hypervisor. External arrows represent separate trust boundaries. Public registry access and model requests occur outside the sample's execution network.

## Follow one attempt

1. The [CLI](src/doubleagent/cli.py) selects the split and arms. The [harness](src/doubleagent/eval/harness.py) schedules attempts, accounts for cost and records outcomes. GuardDog uses a separate offline container.
2. The [runner](src/doubleagent/sandbox/runner.py) checks the artifact and obtains the requested dependency set. In full mode the [resolver](src/doubleagent/sandbox/image/driver/resolve.py) receives a generated request. The [stager](src/doubleagent/sandbox/staging.py) downloads and verifies packages. Exact mode can still download pinned dependencies. Resolution failure can reduce coverage.
3. [Podman](src/doubleagent/sandbox/podman.py) starts a private sink and target containers. Install, import and execute phases can share scratch state within a run. A fresh follow-up can change conditions. Repeated identical requests may return cached observations.
4. The [report builder](src/doubleagent/sandbox/report.py) summarizes phase results and observations. The [MCP server](src/doubleagent/sandbox/server.py) exposes sandbox operations to analysts. This control interface is separate from any MCP server being inspected inside a target.
5. The [agents](src/doubleagent/agents) consume different evidence depending on the arm. Specialists verify cited quotes before judgment. The [runtime](src/doubleagent/runtime.py) accounts for model calls. Tool outputs and model conclusions remain untrusted.
6. [Metrics](src/doubleagent/eval/metrics.py) summarize attempt records. The [case-file exporter](site/casefiles.py) creates presentation data from private records. Keep raw records outside the published directory.

For development, [FakeSandbox](src/doubleagent/sandbox/fake.py) serves fixtures without starting the target. Replayed observations can test interpretation and reporting. They cannot demonstrate current container isolation.

## Where the evaluation changed

Consider a tool that launches a compiler. An analyst can cite the process event to support “a compiler ran.” That event alone cannot establish whether the user authorized it. Three decisions affect how the benchmark treats that distinction.

| Decision | Previous risk | Implemented change | Downstream effect |
|---|---|---|---|
| Review labels separately | A “hard benign” tag gave no reason to trust the label | The optional [audit](src/doubleagent/eval/audit.py) joins [private reviews](src/doubleagent/eval/reviews.py) to candidates by artifact digest | Reviewers can check the documented reason for the compiler launch. The model receives no review notes. The audit runs separately from freezing and evaluation. |
| Hide internal identifiers | Names such as `npm/npm-stealer` could suggest the answer | [Prompt construction](src/doubleagent/agents/prompts.py) and the [bound MCP server](src/doubleagent/sandbox/server.py) use `current` for the selected sample | The model can request source without seeing the internal ID. Scoring retains the real ID. Package names and evidence remain visible. |
| Restrict citation checks | A cached observation from another attempt could be accepted | [AttemptSandbox](src/doubleagent/agents/evidence.py) tracks the initial run and this attempt's follow-ups | A trace quote must come from an observed run. A matching quote still needs interpretation. |

## The timing problem in the current comparison

The [harness](src/doubleagent/eval/harness.py) shares the first report across methods for the same sample. Each method gets a separate attempt. The highlighted nodes show opportunities that differ between the two methods.

```mermaid
flowchart TD
    R[Shared initial behavior report] --> A[Single agent inspects source and trace]
    R --> B[Trace analyst]
    R --> C[Code analyst]
    A <-->|Optional extra observations| F[Follow-up tool]
    A --> D[Single agent verdict]
    B --> E[Check citations and discard rejected findings]
    C --> E
    E --> J[Investigator verdict]
    D --> V[Check final citations separately for each verdict]
    J --> V
    V --> S[Apply hard rules and score against private label]
    S --> M[Save attempt, evidence counts and cost]
    classDef difference fill:#ffe8b5,stroke:#a66b00,color:#392600
    class F,E difference
```

The [single agent](src/doubleagent/agents/single.py) can request another run. The standard [specialists](src/doubleagent/agents/specialists.py) cannot. The separate `followups` method is outside this diagram. Final validation counts supported quotes. Rejected quotes alone do not revise a verdict. Hard rules can independently override it.

## Controlled comparison of evidence collection

The [experimental collectors](src/doubleagent/agents/collectors.py) share a decision stage. The original single agent remains the end-to-end reference. A generalist collector followed by a judge is a two-stage system. Describe its result as a comparison of collection strategies. It cannot by itself establish whether multiple agents outperform one end-to-end agent.

```mermaid
flowchart TD
    P[Same model, initial evidence, tool access and total allowance] --> G[One generalist gathers findings]
    P --> T[Trace specialist]
    P --> C[Code specialist]
    T --> U[Combine specialist findings]
    C --> U
    G --> V[Same citation policy per arm]
    U --> V
    V --> J[Same judge prompt in independent sessions]
    R[Bounded behavior counts] --> J
    J --> S[Same scoring rules per arm]
    S --> M[Score raw and final decisions separately]
    classDef experimental fill:#d1f5e9,stroke:#08775c,color:#053b2d
    class G,V,J,R experimental
```

Shared boxes mean shared code. Each arm has independent findings, a separate judge session and its own allowance. Every collector receives the same four read-only tools and initial input. Specialization comes from instructions. No collector can rerun the sample. A generalist gets 12 tool-enabled turns, while each of two specialists gets six. A turn may include multiple tool calls.

The optional `specialists_checked` control withholds the behavior counts. Neither counts nor co-occurrence force a verdict. The initial canary rule still applies after the model answers. The [study protocol](STUDY.md) describes the spending safeguards and remaining limitations.
