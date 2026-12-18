from pantheon_lab import bind_quote

source = "FY2025 earnings\n  reached $2 million."
for quote in ("earnings reached $2 million", "earnings doubled"):
    result = bind_quote(source, quote)
    print(result.status, result.span, repr(result.text))
