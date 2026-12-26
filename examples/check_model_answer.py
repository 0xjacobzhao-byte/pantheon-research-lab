"""Check a model's answer against its source before anyone reads it.

Replace `write_summary` with a call to any model. Nothing else changes.
"""

from pantheon_lab import verify

SOURCE = (
    "Aster Works reported FY2025 revenue of SGD 3.4 billion, up 12.3% from a year "
    "earlier. Operating margin reached 18.5%."
)
DRAFTS = [
    "Aster Works' FY2025 revenue grew 21.3% to SGD 3.4 billion.",
    "Aster Works' FY2025 revenue grew 12.3% to SGD 3.4 billion.",
]


def write_summary(source, problems, attempt):
    """Stands in for your model. A real prompt would include `problems`."""
    return DRAFTS[attempt]


def main():
    problems = []
    for attempt in range(len(DRAFTS)):
        draft = write_summary(SOURCE, problems, attempt)
        result = verify(SOURCE, draft)
        print(f"Draft {attempt + 1}: {draft}")
        print(f"  {result['outcome']}")
        problems = [
            f"{f['claim']['text']}: {f['reason']}"
            for f in result["findings"]
            if f["group"] != "matched"
        ]
        problems += [f"Not checked: {u['text']}" for u in result["unchecked"]]
        for problem in problems:
            print(f"  {problem}")
        # Only "matched" is clean. Send "unresolved" to a person, not back to the model.
        if result["outcome"] != "discrepancy":
            break


if __name__ == "__main__":
    main()
