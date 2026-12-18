"""Legacy evidence envelopes and source labels."""

from __future__ import annotations

from pantheon_lab.evidence import canonical_json, EvidencePack as JsonPack
from datetime import datetime, timezone
from typing import Optional

from .models import EquityEvidence, EvidencePack, EvidenceProvenance, EvidenceSource
from .schemas.evidence import (
    EVIDENCE_GROUPS,
    EVIDENCE_SCHEMA_VERSION,
    PUBLIC_DEMO_ORIGIN,
)


def canonical_evidence_json(evidence: EquityEvidence) -> str:
    """Deterministic JSON for hashing — sorted keys, no insignificant whitespace."""
    return canonical_json(evidence.model_dump(), EVIDENCE_SCHEMA_VERSION).decode()


def compute_evidence_hash(evidence: EquityEvidence) -> str:
    return JsonPack(evidence.model_dump(), format=EVIDENCE_SCHEMA_VERSION).digest


def _build_sources(as_of: str) -> list[EvidenceSource]:
    """Emit one sanitized provenance row per evidence group."""
    labels = {
        "identity": "Company identity & business description",
        "valuation": "Valuation multiples",
        "quality": "Returns, margins & leverage",
        "growth_cashflow": "Growth, free cash flow & yield",
    }
    return [
        EvidenceSource(
            group=group,
            label=labels.get(group, group),
            origin=PUBLIC_DEMO_ORIGIN,
            as_of=as_of,
        )
        for group in EVIDENCE_GROUPS
    ]


def build_evidence_pack(
    evidence: EquityEvidence, as_of: Optional[str] = None
) -> EvidencePack:
    """Wrap raw evidence in a provenance envelope with a content hash."""
    now = datetime.now(timezone.utc).isoformat()
    as_of = as_of or now[:10]
    provenance = EvidenceProvenance(
        evidence_schema_version=EVIDENCE_SCHEMA_VERSION,
        evidence_hash=compute_evidence_hash(evidence),
        generated_at_utc=now,
        sources=_build_sources(as_of),
    )
    return EvidencePack(evidence=evidence, provenance=provenance)
