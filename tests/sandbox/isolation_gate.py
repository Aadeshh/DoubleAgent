"""Reject a green pytest exit with missing or skipped required Podman probes."""

import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

REQUIRED = {
    "test_private_network_bait_and_tracing": 1,
    "test_only_expected_mounts": 1,
    "test_guard_and_volume_limits": 1,
    "test_target_removed": 3,  # ordinary failure, exit 125 and timeout
    "test_followup_isolated_and_cached": 1,
    "test_hung_fixture_returns_partial_run": 1,
    "test_forkbomb_contained_by_pids_limit": 1,
}


def check(report: Path) -> None:
    passed = Counter()
    for case in ElementTree.parse(report).iter("testcase"):
        name = case.attrib["name"].partition("[")[0]
        if name in REQUIRED:
            if any(child.tag in {"skipped", "error", "failure"} for child in case):
                raise ValueError(f"Required probe did not pass: {name}")
            passed[name] += 1
    missing = Counter(REQUIRED) - passed
    if missing:
        raise ValueError(f"Missing required probes: {dict(missing)}")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
