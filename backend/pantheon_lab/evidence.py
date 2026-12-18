"""Explicit JSON digest formats. Hash the payload, never its envelope."""

import hashlib
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path


def _validate(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError("Expected string keys")
            _validate(key)
            _validate(item)
    elif isinstance(value, list):
        for item in value:
            _validate(item)
    elif isinstance(value, str):
        value.encode("utf-8")
    elif value is not None and type(value) not in (bool, int, float):
        raise ValueError("Expected JSON data")


def canonical_json(value, format="utf8-v1") -> bytes:
    if format not in ("utf8-v1", "evidence-1.0"):
        raise ValueError("Unknown serialization format")
    _validate(value)
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=format == "evidence-1.0",
        allow_nan=False,
    ).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return result


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique)


@dataclass(frozen=True)
class EvidencePack:
    payload: dict
    declared: str | None = None
    format: str = "utf8-v1"

    def __post_init__(self):
        if not isinstance(self.payload, dict) or not self.payload:
            raise ValueError("Expected a nonempty evidence object")
        canonical_json(self.payload, self.format)
        for key in ("text", "source", "observed"):
            if key in self.payload and not isinstance(self.payload[key], str):
                raise ValueError(f"Expected string for {key}")
        if "observed" in self.payload:
            date.fromisoformat(self.payload["observed"])
        missing = self.payload.get("missing", [])
        if not isinstance(missing, list) or not all(
            isinstance(m, str) for m in missing
        ):
            raise ValueError("Expected a list of missing fields")

    @classmethod
    def from_json(cls, path, **kwargs):
        return cls(load_json(path), **kwargs)

    @property
    def digest(self):
        return "sha256:" + sha256_bytes(canonical_json(self.payload, self.format))

    def verify(self, reference=None):
        """Check every supplied identifier, including the original declaration."""
        hashes = [h for h in (self.declared, reference) if h is not None]
        if not hashes:
            return "missing"
        digest = self.digest
        return "matched" if all(h == digest for h in hashes) else "mismatch"

    def quality(self, *, as_of: date, max_age_days: int):
        if max_age_days < 0:
            raise ValueError("Negative age limit")
        observed = self.payload.get("observed")
        freshness = "unknown"
        if observed:
            age = (as_of - date.fromisoformat(observed)).days
            freshness = (
                "future" if age < 0 else "stale" if age > max_age_days else "current"
            )
        missing = set(self.payload.get("missing", []))
        missing.update(
            k for k in ("source", "observed", "text") if not self.payload.get(k)
        )
        return {"missing": sorted(missing), "freshness": freshness}
