import sys

import pytest

from doubleagent.sandbox import runner


@pytest.fixture
def symlink_support(tmp_path):
    """Probe the fixture filesystem before tests that depend on real links."""
    if sys.platform != "win32":
        return
    probe = tmp_path / "symlink-probe"
    try:
        probe.symlink_to("probe-target")
    except OSError as exc:
        if exc.winerror != 1314:
            raise
        pytest.skip("Windows denied symlink creation (WinError 1314)")
    probe.unlink()


@pytest.fixture(autouse=True)
def built_image(request, monkeypatch):
    """Without podman, runs are made by one stand-in image."""
    if request.node.get_closest_marker("podman") is None:
        monkeypatch.setattr(runner, "_image_key", lambda: "test-image")
