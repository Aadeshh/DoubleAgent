"""Private label reviews for a proposed holdout. Only aggregates leave this module."""

import hashlib
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from doubleagent.schemas import Label, Manifest


class Review(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, str_min_length=1
    )

    sha256: str = Field(pattern="^[a-f0-9]{64}$")
    label: Label
    origin: Literal["real", "synthetic"]
    source: str
    rights: str
    reviewer: str
    reviewed_on: date = Field(strict=True)
    label_basis: str
    # A rationale for every expected behavior that could trigger a false alarm.
    hard_benign: dict[Literal["shell", "config", "api", "other"], str] = Field(
        default_factory=dict
    )


def summarize_reviews(path: Path, candidate: Manifest, *, primary: bool) -> dict:
    raw = path.read_bytes()
    try:
        rows = TypeAdapter(list[Review]).validate_json(raw)
    except ValidationError as exc:
        # Pydantic errors can quote sensitive input values.
        location = exc.errors(include_input=False)[0]["loc"]
        index = location[0] if location and isinstance(location[0], int) else "?"
        raise ValueError(f"invalid review at row {index} (zero-based)") from None

    reviews = {row.sha256: row for row in rows}
    if len(reviews) != len(rows):
        raise ValueError("duplicate review digest")
    if set(reviews) != {s.sha256.lower() for s in candidate.samples}:
        raise ValueError("review digests must exactly cover the candidate manifest")

    counts: dict[str, dict[str, Counter[str]]] = {}
    for i, sample in enumerate(candidate.samples):
        row = reviews[sample.sha256.lower()]
        where = f"samples[{i}]"
        if row.label != sample.label:
            raise ValueError(f"review label disagrees with manifest at {where}")
        if (sample.redteam or sample.dataset == "own") and row.origin != "synthetic":
            raise ValueError(f"project fixtures require synthetic origin at {where}")
        if primary and row.origin != "real":
            raise ValueError(f"synthetic sample in real-only primary audit at {where}")
        if row.hard_benign and row.label != "Safe":
            raise ValueError(f"hard benign requires a Safe label at {where}")
        if sample.dataset == "benign-hard" and not row.hard_benign:
            raise ValueError(f"missing hard-benign rationale at {where}")
        bucket = counts.setdefault(sample.ecosystem, {}).setdefault(
            row.origin, Counter()
        )
        bucket[row.label] += 1
        if row.hard_benign:
            bucket["hard_benign"] += 1
            bucket.update(row.hard_benign.keys())
    return {"sha256": hashlib.sha256(raw).hexdigest(), "counts": counts}
