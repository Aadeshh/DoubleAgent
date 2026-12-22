# DoubleAgent architecture

The benchmark compares six detection methods on the same labeled artifacts. The scanner and benchmark share the sandbox interface. See the [threat model](THREAT_MODEL.md) before working with real artifacts.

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
