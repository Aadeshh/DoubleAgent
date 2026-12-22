# DoubleAgent threat model

## Scope

The protected assets are the operator's machine, credentials, other runs, network peers and the integrity of published evidence. Treat archives, dependency metadata, source, MCP responses, process output and model-generated requests as hostile. Assume a trusted operator, reviewed checkout and images, patched hypervisor, Linux kernel, rootless Podman, and functioning cgroup controllers.

Use a dedicated, disposable arm64 Linux VM with no personal files, forwarded agents, privileged sockets or unrelated credentials. The operator supplies and isolates this VM. Containers share its kernel. The project does not establish resistance to kernel compromise or support arbitrary public uploads. Windows and macOS hosts cannot directly provide the tested execution environment. Unsupported binaries and unmet dependencies can leave behavior unobserved.

## Boundaries and evidence

The [architecture diagram](ARCHITECTURE.md) distinguishes execution traffic from acquisition, inference and publication. Each link below names a regression probe. Check CI for the specific revision before relying on it. A probe tests a bounded example, never every possible input.

| Boundary | Intended control | Test evidence and remaining assumptions |
|---|---|---|
| Artifact to VM | Keep samples archived outside containers. Verify identity and constrain input paths. | [Runner](tests/sandbox/test_runner.py) `test_artifact_identity_and_location`, [reader](tests/sandbox/test_reader.py) `test_driver_rejects_path_escape_and_bad_regex`. Trust the manifest source and independently review labels. |
| Registry to VM | Online resolution receives generated specs without the sample or bait. Staging restricts hosts and checks digests. | [Staging](tests/sandbox/test_staging.py) tests redirects, spec restrictions and digest checks. Registry integrity, resolver implementation and the network policy for the online resolver remain assumptions. Digests alone do not establish benign behavior. |
| Target to network | Use a private internal network with simulated DNS and connection collection. | [Isolation](tests/sandbox/test_isolation.py) `test_private_network_bait_and_tracing` checks a direct connection attempt, sink routing, planted data, tracing and selected environment variables. Review VM egress policy independently. |
| Target to host | Rootless containers, unprivileged user, read-only root, dropped capabilities, seccomp, no new privileges and temporary writable storage. | [Isolation](tests/sandbox/test_isolation.py) `test_only_expected_mounts` and `test_private_network_bait_and_tracing` check example mounts, socket absence and write restrictions. Other flags are configuration in [podman.py](src/doubleagent/sandbox/podman.py). Kernel and runtime enforcement are assumed. |
| Resource exhaustion | Set CPU, memory and process limits, bounded evidence volumes and phase deadlines. | [Runner](tests/sandbox/test_runner.py) `test_forkbomb_contained_by_pids_limit`, [storage](tests/sandbox/test_evidence_storage.py) `test_guard_and_volume_limits`, [boundaries](tests/sandbox/test_run_boundaries.py) `test_hung_fixture_returns_partial_run`. CPU and memory enforcement and aggregate host disk capacity need separate monitoring. |
| Failure and reuse | Remove failed or timed-out targets. Separate changed follow-ups and reuse completed runs. | [Isolation](tests/sandbox/test_isolation.py) `test_target_removed` and [boundaries](tests/sandbox/test_run_boundaries.py) `test_followup_isolated_and_cached`. A VM crash or forced termination can interrupt cleanup. |
| Evidence to model | Restrict sandbox tools and check quoted evidence in specialist flows. | [Tool tests](tests/agents/test_tools.py) and [citation tests](tests/agents/test_evidence.py). Text can contain prompt injection, fabricated events or confidential material. Citation matches do not prove the interpretation. |
| Private records to public site | Exporter screens for known key patterns and host paths and defangs common URLs. | [Exporter tests](tests/site/test_casefiles.py) cover selected leaks and defanging. Human review remains necessary for unknown formats, sensitive content and manual edits. |

## Operating procedure

- Keep host credentials out of the VM except the minimal service credentials required by the controller. Use synthetic bait only. Never expose credentials to sample processes or include keys in prompts.
- Before a live analysis, confirm that sharing selected source, metadata, traces and outputs with OpenRouter and downstream providers is permitted. A private target network cannot protect data intentionally sent by the controller. Use sanitized offline fixtures for confidential demonstrations.
- Treat `runs/`, `data/samples/`, caches and model recordings as private. Restrict access, track disk use and set a retention period before collection. Automated expiry is not assumed. Review every file under `site/` before deployment.
- On timeout, partial observations or failed cleanup, preserve the failure status. Stop new work if containment is uncertain, disconnect the VM, preserve necessary restricted records, revoke potentially exposed credentials and rebuild from a trusted image. Do not reuse suspect caches.

## Release checks

[Pages](.github/workflows/pages.yml) calls the [Podman workflow](.github/workflows/podman.yml) on the deployment revision. Deployment depends on that job succeeding. Pytest failures stop the job. The [report gate](tests/sandbox/isolation_gate.py) also rejects missing or skipped required probes, including all three cleanup cases. [Gate tests](tests/sandbox/test_isolation_gate.py) use synthetic reports. The live arm64 run and GitHub deployment policy require independent verification.

For other releases, run the Podman workflow on the exact revision and require a successful result before tagging. No tag publisher is configured here. Repository administrators must configure any required branch checks and protected environments. The path-filtered development workflow alone cannot serve as an unconditional merge check. A skipped workflow supplies no assurance.
