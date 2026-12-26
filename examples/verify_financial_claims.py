from pantheon_lab import audit_claims

source = "FY2025 earnings were -$1.2 million."
for claim in (
    "FY2025 earnings were -$1,200,000.",
    "FY2025 earnings were $1.2 million.",
):
    result = audit_claims(claim, source, quote=source)
    print(result["findings"][0])

# A matching figure cannot clear the sentence next to it.
result = audit_claims(source + " Customer churn halved.", source, quote=source)
print(result["review"], result["coverage"])
