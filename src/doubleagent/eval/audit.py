"""Read-only holdout checks. Never access artifact paths or print manifest secrets."""

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from pydantic import ValidationError

from doubleagent.eval.reviews import summarize_reviews
from doubleagent.schemas import Manifest


def _read(path: Path) -> Manifest:
    try:
        manifest = Manifest.model_validate_json(path.read_bytes())
    except ValidationError:
        raise ValueError(f"invalid manifest: {path}") from None
    if not manifest.samples:
        raise ValueError(f"empty manifest: {path}")
    return manifest


def audit(
    candidate: Path,
    against: list[Path],
    families: Path | None = None,
    *,
    reviews: Path | None = None,
    primary: bool = False,
) -> dict:
    """Compare a proposed test split with itself and all supplied prior splits.

    Prior splits can overlap each other (for example, a pilot drawn from dev).
    Family assignments are reviewed metadata keyed by lowercase artifact SHA-256.
    """
    if not against:
        raise ValueError("supply at least one reference manifest")
    if primary and (families is None or reviews is None):
        raise ValueError("--primary requires --families and --reviews")
    holdout = _read(candidate)
    if holdout.split != "test":
        raise ValueError("candidate must be a test manifest")
    groups = None
    family_digest = None
    if families is not None:
        raw = families.read_bytes()
        family_digest = hashlib.sha256(raw).hexdigest()
        groups = json.loads(raw)
        if not isinstance(groups, dict):
            raise ValueError("expected a JSON object mapping sha256 to family")

    seen: dict[tuple[str, ...], str] = {}
    conflicts = []
    counts: dict[str, Counter[str]] = {}
    references = []
    for position, path in enumerate([*against, candidate]):
        # Use position rather than filename or split name to distinguish older tests.
        current = position == len(against)
        manifest = holdout if current else _read(path)
        if not current:
            references.append(manifest.digest())
        for index, sample in enumerate(manifest.samples):
            location = f"{path} samples[{index}]"
            digest = sample.sha256.lower()
            name = sample.name.strip().casefold()
            if (
                not re.fullmatch("[0-9a-f]{64}", digest)
                or not name
                or not sample.id.strip()
            ):
                raise ValueError(f"invalid sample identity at {location}")
            if sample.ecosystem == "pypi":
                name = re.sub(r"[-_.]+", "-", name)
            keys: list[tuple[str, ...]] = [
                ("id", sample.id),
                ("sha256", digest),
                ("package", sample.ecosystem, name),
            ]
            if groups is not None:
                family = groups.get(digest)
                if not isinstance(family, str) or not family.strip():
                    raise ValueError(f"missing family at {location}")
                keys.append(("family", family.strip().casefold()))
            for key in keys:
                if current and key in seen:
                    conflicts.append(
                        {"kind": key[0], "first": seen[key], "second": location}
                    )
                seen.setdefault(key, location)
            if current:
                counts.setdefault(sample.ecosystem, Counter())[sample.label] += 1
    return {
        "candidate_digest": holdout.digest(),
        "reference_digests": references,
        "counts": counts,
        "family_check": "checked" if groups is not None else "not supplied",
        "family_map_digest": family_digest,
        "primary": primary,
        "reviews": summarize_reviews(reviews, holdout, primary=primary)
        if reviews is not None
        else None,
        "conflicts": conflicts,
    }
