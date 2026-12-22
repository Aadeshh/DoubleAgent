import runpy
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

gate = runpy.run_path(str(Path(__file__).with_name("isolation_gate.py")))


@pytest.mark.parametrize("problem", ["missing", "skipped", "error", "failure"])
def test_gate_requires_every_case(tmp_path, problem):
    report = tmp_path / "report.xml"
    suite = ET.Element("testsuite")
    for name, count in gate["REQUIRED"].items():
        for index in range(count):
            ET.SubElement(suite, "testcase", name=f"{name}[{index}]")
    ET.ElementTree(suite).write(report)
    gate["check"](report)
    if problem == "missing":
        suite.remove(suite[0])
    else:
        ET.SubElement(suite[0], problem)
    ET.ElementTree(suite).write(report)
    with pytest.raises(ValueError):
        gate["check"](report)
