import json

import pytest

from doubleagent.cli import main
from doubleagent.eval import dataset
from doubleagent.eval.audit import audit
from doubleagent.eval.dataset import NotFrozen
from doubleagent.schemas import Manifest, Sample

SAMPLE = Sample(
    id="npm/fmt-size",
    ecosystem="npm",
    name="fmt-size",
    version="1.0.3",
    label="Malicious",
    dataset="datadog",
    artifact="npm/fmt-size.zip",
    sha256="0" * 64,
    language="js",
)


def write(tmp_path, split: str, seed: int = 0) -> Manifest:
    manifest = Manifest.model_validate(
        {"split": split, "seed": seed, "samples": [SAMPLE]}
    )
    (tmp_path / f"{split}.json").write_text(manifest.model_dump_json())
    return manifest


def test_freeze_then_assert_frozen(tmp_path):
    manifest = write(tmp_path, "test")
    digest = dataset.freeze("test", tmp_path)
    assert digest == manifest.digest()
    dataset.assert_frozen(dataset.load("test", tmp_path), tmp_path)
    assert (tmp_path / "FROZEN").read_text() == f"test {digest}\n"


def test_assert_frozen_rejects_modified_manifest(tmp_path):
    write(tmp_path, "test")
    dataset.freeze("test", tmp_path)
    with pytest.raises(NotFrozen, match="changed"):
        dataset.assert_frozen(write(tmp_path, "test", seed=1), tmp_path)


def test_assert_frozen_rejects_unfrozen_split(tmp_path):
    write(tmp_path, "test")
    dataset.freeze("test", tmp_path)
    with pytest.raises(NotFrozen, match="not frozen"):
        dataset.assert_frozen(write(tmp_path, "redteam"), tmp_path)


def test_freeze_keeps_other_splits(tmp_path):
    write(tmp_path, "test")
    write(tmp_path, "redteam")
    dataset.freeze("test", tmp_path)
    dataset.freeze("redteam", tmp_path)
    lines = (tmp_path / "FROZEN").read_text().splitlines()
    assert [line.split()[0] for line in lines] == ["redteam", "test"]


def test_load_rejects_mismatched_split(tmp_path):
    (tmp_path / "dev.json").write_text(
        Manifest(split="test", seed=0, samples=[SAMPLE]).model_dump_json()
    )
    with pytest.raises(ValueError, match="says its split"):
        dataset.load("dev", tmp_path)


def test_audit_cli_reports_overlap_without_leaking_secrets(tmp_path, capsys):
    write(tmp_path, "dev")
    holdout = write(tmp_path, "test")
    holdout.samples[0].zip_password = "private-value"
    candidate = tmp_path / "test.json"
    candidate.write_text(holdout.model_dump_json())
    with pytest.raises(SystemExit) as exc:
        main(["data", "audit", str(candidate), "--against", str(tmp_path / "dev.json")])
    assert exc.value.code == 1
    output = capsys.readouterr().out
    assert "private-value" not in output
    result = json.loads(output)
    assert result["family_check"] == "not supplied"
    assert {c["kind"] for c in result["conflicts"]} == {"id", "sha256", "package"}
    assert not (tmp_path / "FROZEN").exists()


def test_audit_detects_family_across_names_and_versions_within_holdout(tmp_path):
    prior = tmp_path / "dev.json"
    candidate = tmp_path / "test.json"
    groups = tmp_path / "groups.json"
    write(tmp_path, "dev")
    samples = [
        SAMPLE.model_copy(
            update={
                "id": f"pypi/{i}",
                "ecosystem": "pypi",
                "name": name,
                "version": str(i),
                "sha256": str(i) * 64,
            }
        )
        for i, name in enumerate(["Example_pkg", "example.pkg"], start=1)
    ]
    candidate.write_text(
        Manifest(split="test", seed=1, samples=samples).model_dump_json()
    )
    groups.write_text(json.dumps({"0" * 64: "fork", "1" * 64: "Fork"}))
    with pytest.raises(ValueError, match="missing family"):
        audit(candidate, [prior], groups)
    groups.write_text(
        json.dumps({"0" * 64: "fork", "1" * 64: "Fork", "2" * 64: "other"})
    )
    result = audit(candidate, [prior, prior], groups)
    assert [c["kind"] for c in result["conflicts"]] == ["family", "package"]
    assert result["counts"] == {"pypi": {"Malicious": 2}}
    assert result["family_check"] == "checked"


def test_audit_disjoint_historical_test_is_read_only(tmp_path):
    historical = tmp_path / "old.json"
    historical.write_text(write(tmp_path, "test").model_dump_json())
    candidate = tmp_path / "test.json"
    sample = SAMPLE.model_copy(
        update={"id": "npm/new", "name": "new", "sha256": "a" * 64}
    )
    manifest = Manifest(split="test", seed=1, samples=[sample])
    candidate.write_text(manifest.model_dump_json())
    result = audit(candidate, [historical])
    assert not result["conflicts"]
    assert result["candidate_digest"] == manifest.digest()
    assert dataset.load("test", tmp_path) == manifest
