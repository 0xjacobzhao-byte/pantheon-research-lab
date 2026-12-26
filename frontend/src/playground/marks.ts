import type { Finding, Result, Side, Span } from "./types";

export interface Mark {
  start: number;
  end: number;
  /** The finding or quotation this mark belongs to. Unchecked text has none. */
  keys: string[];
  label: string;
  tone: string;
}

export interface Piece {
  text: string;
  start: number;
  marks: Mark[];
}

/** Python counts code points and JavaScript counts UTF-16 units. */
export function toUtf16(text: string) {
  if (!/[\ud800-\udbff]/.test(text)) return (n: number) => n;
  const offsets = [0];
  for (const point of text) offsets.push(offsets[offsets.length - 1] + point.length);
  return (n: number) => offsets[Math.min(n, offsets.length - 1)];
}

const letters = (n: number): string =>
  (n >= 26 ? letters(Math.floor(n / 26) - 1) : "") + String.fromCharCode(65 + (n % 26));

export const findingKey = letters;
export const quoteKey = (index: number) => `Q${index + 1}`;

const sources = (finding: Finding): Side[] =>
  finding.source ? [finding.source] : finding.operands;

export function reportMarks(result: Result, text: string): Mark[] {
  const at = toUtf16(text);
  const mark = (span: Span, key: string, tone: string): Mark => ({
    start: at(span[0]),
    end: at(span[1]),
    keys: key ? [key] : [],
    label: key,
    tone,
  });
  return [
    ...result.findings.map((f, i) => mark(f.claim.span, findingKey(i), f.group)),
    ...result.quotes.map((q, i) =>
      mark(q.span, quoteKey(i), q.status === "anchored" ? "quote" : `quote ${q.status === "altered" ? "discrepant" : "unresolved"}`),
    ),
    ...result.unchecked.map((u) => mark(u.span, "", "unchecked")),
  ];
}

export function sourceMarks(result: Result, text: string): Mark[] {
  const at = toUtf16(text);
  const found = new Map<string, Mark>();
  const add = (span: Span, key: string, tone: string) => {
    const id = `${span.join("-")}${tone}`;
    const known = found.get(id);
    if (known) {
      if (!known.keys.includes(key)) known.keys.push(key);
      const more = known.keys.length - 3;
      known.label = known.keys.slice(0, 3).join(" ") + (more > 0 ? ` +${more}` : "");
    } else {
      found.set(id, { start: at(span[0]), end: at(span[1]), keys: [key], label: key, tone });
    }
  };
  result.findings.forEach((f, i) => {
    for (const side of sources(f)) add(side.span, findingKey(i), "evidence");
  });
  result.quotes.forEach((q, i) => {
    if (q.source_span) add(q.source_span, quoteKey(i), "quote");
  });
  return [...found.values()];
}

/** Cuts the text wherever a mark starts or ends. Marks may overlap. */
export function pieces(text: string, marks: Mark[]): Piece[] {
  const cuts = new Set([0, text.length]);
  for (const { start, end } of marks) cuts.add(start).add(end);
  const points = [...cuts].filter((n) => n >= 0 && n <= text.length).sort((a, b) => a - b);
  const sorted = [...marks].sort((a, b) => a.start - b.start);
  const open: Mark[] = [];
  let next = 0;
  return points.slice(0, -1).map((start, i) => {
    while (next < sorted.length && sorted[next].start <= start) open.push(sorted[next++]);
    for (let j = open.length - 1; j >= 0; j--) if (open[j].end <= start) open.splice(j, 1);
    return { text: text.slice(start, points[i + 1]), start, marks: [...open] };
  });
}

const minus = /^\s*[(（]?\s*[-−–]|^\s*[(（]/;
const cjk = /[\u3400-\u9fff]/;

/** The report with one figure replaced by the source figure, when both use one notation. */
export function withSourceFigure(finding: Finding, report: string): string | null {
  const { claim, source, status } = finding;
  if (status !== "discrepancy" || !source || claim.unit !== source.unit) return null;
  // A table cell inherits its unit and scale, so copying its digits is unsafe.
  if (source.period_from === "column") return null;
  if (cjk.test(claim.text) !== cjk.test(source.text)) return null;
  if (claim.text === source.text) return null;
  // "A loss of 20" is negative in words, so its digits alone would lose the sign.
  if (claim.value?.startsWith("-") !== source.value?.startsWith("-")) return null;
  if (minus.test(claim.text) !== minus.test(source.text)) return null;
  const at = toUtf16(report);
  return report.slice(0, at(claim.span[0])) + source.text + report.slice(at(claim.span[1]));
}
