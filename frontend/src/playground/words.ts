import { findingKey, quoteKey } from "./marks";
import type { Finding, Quote, Result, Side } from "./types";

export const STATUS: Record<Finding["status"], string> = {
  match: "Matches",
  discrepancy: "Disagrees",
  unit_mismatch: "Wrong unit",
  period_mismatch: "Different period",
  unsupported: "Not in the source",
  ambiguous: "Ambiguous",
  review: "Needs a reader",
};

export const QUOTE: Record<Quote["status"], string> = {
  anchored: "Found",
  altered: "Altered",
  not_found: "Not found",
  ambiguous: "Ambiguous",
  invalid: "Empty",
};

const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

export function headline(result: Result): string {
  const { discrepant, figures } = result.summary;
  const altered = result.quotes.filter((q) => q.status === "altered").length;
  const parts = [];
  if (discrepant) parts.push(`${count(discrepant, "figure disagrees", "figures disagree")} with the source`);
  if (altered) parts.push(`${count(altered, "quotation was", "quotations were")} altered`);
  if (parts.length) return `${parts.join(", and ")}.`;
  if (result.outcome === "matched") {
    return figures === 1 ? "The figure matches the source." : `All ${figures} figures match the source.`;
  }
  if (result.outcome === "empty") return "There is nothing here that the checker can read.";
  if (figures === 0 && result.quotes.length === 0) return "No figures or quotations were found to check.";
  return "No conflict was found, but this still needs a reader.";
}

export const measure = (side: Side) =>
  `${side.metric.charAt(0).toUpperCase()}${side.metric.slice(1)}${side.kind === "change" ? " change" : ""}`;

/** Discrepancies first, then open items, then matches. Letters follow the report's order. */
export function ordered(findings: Finding[]) {
  const rank = { discrepant: 0, unresolved: 1, matched: 2 };
  return findings
    .map((finding, index) => ({ finding, key: findingKey(index) }))
    .sort((a, b) => rank[a.finding.group] - rank[b.finding.group]);
}

const flat = (text: string) => text.replace(/\s+/g, " ").trim();
const safe = (text: string) => flat(text).replace(/([\\`*_[\]<>#|])/g, "\\$1");

export function toMarkdown(result: Result): string {
  const s = result.summary;
  const out = [
    "# Research check",
    "",
    headline(result),
    "",
    `${s.matched} matched, ${s.discrepant} discrepant, ${s.unresolved} unresolved, ${s.unchecked} not checked.`,
    "",
  ];
  for (const { finding: f, key } of ordered(result.findings)) {
    const period = f.claim.period ? ` (${f.claim.period})` : "";
    out.push(`- **${key}. ${STATUS[f.status]}.** ${safe(measure(f.claim))}${period}: ${safe(f.claim.text)}`);
    if (f.source) out.push(`  - Source: ${safe(f.source.text)}`);
    if (f.calculation) out.push(`  - Calculation: ${safe(f.calculation)}`);
    out.push(`  - ${safe(f.reason)}`);
    for (const text of f.source_context) out.push(`  - The source also says: ${safe(text)}`);
    for (const text of f.notes) out.push(`  - Note: ${safe(text)}`);
  }
  result.quotes.forEach((q, i) => {
    out.push(`- **${quoteKey(i)}. Quotation: ${QUOTE[q.status]}.** “${safe(q.text)}” ${safe(q.reason)}`);
    if (q.status === "altered" && q.source_text) out.push(`  - Source: ${safe(q.source_text)}`);
  });
  if (result.unchecked.length) {
    out.push("", "## Not checked", "");
    for (const { text } of result.unchecked) out.push(`- ${safe(text)}`);
  }
  out.push("", ...result.limits.map(safe), "", "Made with Pantheon Research Lab.", "");
  return out.join("\n");
}
