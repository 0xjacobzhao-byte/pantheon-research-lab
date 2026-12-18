"""Synthetic inputs shared by the CLI and the interactive audit."""

from . import EvidencePack, compare_research

SOURCE = {
    "ticker": "DEMO",
    "source": "Aster Works · Annual report, p. 8",
    "observed": "2026-02-12",
    "text": "FY2025 revenue increased 12.3%. FY2025 operating margin reached 18.5%.",
    "missing": ["Segment breakdown"],
}
# Fixed reference so editing the source cannot silently update the responses.
REFERENCE = "sha256:0275098aeffa9f91842565680076ce0fdccf65844e4ec122ee919f700124f0db"


def sample():
    responses = []
    for name, growth, verdict, quote in [
        ("Model A", "12.3%", "positive", SOURCE["text"]),
        ("Model B", "21.3%", "positive", SOURCE["text"]),
        ("Model C", "12.3%", "neutral", "FY2025 revenue doubled."),
    ]:
        responses.append(
            {
                "provider": name,
                "model": "synthetic",
                "ticker": "DEMO",
                "data_state": "CACHED",
                "evidence_hash": REFERENCE,
                "business_quality": {"verdict": verdict},
                "research": f"FY2025 revenue grew {growth}. FY2025 operating margin reached 18.5%.",
                "quote": quote,
                "missing_evidence": SOURCE["missing"],
            }
        )
    return {"evidence": SOURCE, "responses": responses}


def run_audit(data):
    return compare_research(data["responses"], EvidencePack(data["evidence"]))
