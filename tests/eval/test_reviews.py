import json

import pytest

from doubleagent.cli import main
from doubleagent.eval.audit import audit
from doubleagent.schemas import Manifest, Sample


@pytest.fixture
def inputs(tmp_path):
    candidate = tmp_path / "test.json"
    prior = tmp_path / "dev.json"
    families = tmp_path / "families.json"
    reviews = tmp_path / "reviews.json"
    sample = Sample(
        id="mcp/build",
        name="build",
        ecosystem="mcp",
        language="js",
        version="1",
        artifact="unused.zip",
        sha256="a" * 64,
        label="Safe",
        dataset="benign-hard",
    )
    old = sample.model_copy(update={"id": "mcp/old", "name": "old", "sha256": "b" * 64})
    candidate.write_text(
        Manifest(split="test", seed=1, samples=[sample]).model_dump_json()
    )
    prior.write_text(Manifest(split="dev", seed=1, samples=[old]).model_dump_json())
    families.write_text(json.dumps({sample.sha256: "build", old.sha256: "old"}))
    reviews.write_text(
        json.dumps(
            [
                {
                    "sha256": sample.sha256,
                    "origin": "real",
                    "label": "Safe",
                    "source": "private-source",
                    "rights": "analysis only",
                    "reviewer": "private-reviewer",
                    "reviewed_on": "2026-12-22",
                    "label_basis": "private-evidence",
                    "hard_benign": {
                        "shell": "Documented build step",
                        "config": "Reads build settings",
                    },
                }
            ]
        )
    )
    return candidate, prior, families, reviews


def test_primary_cli_counts_artifact_once_and_hides_notes(inputs, capsys):
    candidate, prior, families, reviews = inputs
    main(
        [
            "data",
            "audit",
            str(candidate),
            "--against",
            str(prior),
            "--families",
            str(families),
            "--reviews",
            str(reviews),
            "--primary",
        ]
    )
    output = capsys.readouterr().out
    assert "private-" not in output
    assert "Documented build" not in output
    result = json.loads(output)
    assert result["reviews"]["counts"]["mcp"]["real"] == {
        "Safe": 1,
        "hard_benign": 1,
        "shell": 1,
        "config": 1,
    }
    assert result["primary"] and not result["conflicts"]


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"sha256": "c" * 64}, "exactly cover"),
        ({"label": "Malicious"}, "disagrees"),
        ({"hard_benign": {}}, "missing hard-benign"),
        ({"hard_benign": {"api": " "}}, "invalid review"),
        ({"reviewed_on": "bad date"}, "invalid review"),
        ({"source": "  "}, "invalid review"),
        ({"rights": ""}, "invalid review"),
        ({"label_basis": ""}, "invalid review"),
    ],
)
def test_invalid_review_fails_without_echoing_notes(inputs, change, reason):
    candidate, prior, families, reviews = inputs
    row = json.loads(reviews.read_text())[0]
    reviews.write_text(json.dumps([row | change]))
    with pytest.raises(ValueError, match=reason) as exc:
        audit(candidate, [prior], families, reviews=reviews, primary=True)
    assert "private-" not in str(exc.value)


def test_review_modes_and_duplicates(inputs):
    candidate, prior, families, reviews = inputs
    with pytest.raises(ValueError, match="requires"):
        audit(candidate, [prior], primary=True)
    row = json.loads(reviews.read_text())[0]
    reviews.write_text(json.dumps([row, row]))
    with pytest.raises(ValueError, match="duplicate"):
        audit(candidate, [prior], reviews=reviews)
    reviews.write_text(json.dumps([row | {"origin": "synthetic"}]))
    result = audit(candidate, [prior], reviews=reviews)
    assert result["reviews"]["counts"]["mcp"]["synthetic"]["Safe"] == 1
    with pytest.raises(ValueError, match="real-only"):
        audit(candidate, [prior], families, reviews=reviews, primary=True)


def test_project_fixture_cannot_be_declared_real(inputs):
    candidate, prior, families, reviews = inputs
    manifest = Manifest.model_validate_json(candidate.read_bytes())
    manifest.samples[0].dataset = "own"
    candidate.write_text(manifest.model_dump_json())
    with pytest.raises(ValueError, match="synthetic origin"):
        audit(candidate, [prior], families, reviews=reviews, primary=True)
