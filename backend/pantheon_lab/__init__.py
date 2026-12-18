"""Offline financial research verification."""

from .citations import bind_quote
from .claims import audit_claims
from .comparison import compare_research
from .evidence import EvidencePack

__all__ = ["EvidencePack", "audit_claims", "bind_quote", "compare_research"]
