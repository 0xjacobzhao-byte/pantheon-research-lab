export type Group = "matched" | "discrepant" | "unresolved";
export type Span = [number, number];

export interface Side {
  text: string;
  span: Span;
  passage: Span;
  metric: string;
  kind: "level" | "change";
  value: string;
  unit: string;
  currency: string | null;
  period: string | null;
  period_from: string | null;
}

export interface Finding {
  status:
    | "match"
    | "discrepancy"
    | "unit_mismatch"
    | "period_mismatch"
    | "unsupported"
    | "ambiguous"
    | "review";
  group: Group;
  reason: string;
  claim: Side;
  source: Side | null;
  calculation: string | null;
  operands: Side[];
  source_context: string[];
  notes: string[];
}

export interface Quote {
  status: "anchored" | "altered" | "not_found" | "ambiguous" | "invalid";
  reason: string;
  text: string;
  span: Span;
  source_span: Span | null;
  source_text: string | null;
}

/** The result of `pantheon_lab.verify`, unchanged. Spans count code points. */
export interface Result {
  schema: string;
  outcome: "matched" | "discrepancy" | "unresolved" | "empty";
  subject: { names: string[]; from: "caller" | "source" } | null;
  summary: {
    statements: number;
    figures: number;
    matched: number;
    discrepant: number;
    unresolved: number;
    unchecked: number;
    quotes: number;
    source_unread: number;
    quotes_found: number;
  };
  findings: Finding[];
  quotes: Quote[];
  unchecked: { text: string; span: Span }[];
  references: string[];
  limits: string[];
}

export interface Inputs {
  source: string;
  report: string;
  company: string;
}

export interface Example extends Inputs {
  id: string;
  label: string;
  caseId?: string;
  note?: string;
}
