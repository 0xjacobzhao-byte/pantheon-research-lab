"""Check financial statements against supplied evidence. Runs offline."""

from .citations import bind_quote
from .claims import audit_claims
from .evidence import EvidencePack
from .verify import verify

__all__ = ["EvidencePack", "audit_claims", "bind_quote", "compare_research", "verify"]


def __getattr__(name):
    # Only response comparison needs pydantic, so load it on first use.
    if name == "compare_research":
        from .comparison import compare_research

        return compare_research
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
