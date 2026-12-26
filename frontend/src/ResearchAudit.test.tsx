import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import ResearchAudit from "./ResearchAudit";

afterEach(() => { vi.unstubAllGlobals(); });

it("shows the selected model's citation separately from its figure checks", async () => {
  const data = {
    evidence: { text: "Revenue rose 5%." },
    responses: [{ provider: "A" }, { provider: "B" }],
    report: {
      evidence_status: "recomputed",
      disagreement_matrix: [],
      missing_evidence: { all_missing_evidence: [] },
      audits: {
        A: { citation: { status: "not_found" }, findings: [] },
        B: {
          citation: { status: "anchored", span: [13, 15] },
          findings: [{ metric: "revenue growth", source: "5%", claim: "6%", status: "discrepancy" }],
        },
      },
    },
  };
  vi.stubGlobal("fetch", async () => new Response(JSON.stringify(data)));
  render(<ResearchAudit />);
  expect(await screen.findByText("Quote anchored")).toBeInTheDocument();
  expect(screen.getByText("discrepancy")).toBeInTheDocument();
  expect(screen.getByText("5%", { selector: "mark" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "A" }));
  expect(screen.getByText("Quote not found")).toBeInTheDocument();
  expect(screen.queryByText("discrepancy")).toBeNull();
});

it("lists unchecked text beside a matching figure", async () => {
  const data = {
    evidence: { text: "Revenue rose 5%." },
    responses: [{ provider: "A" }, { provider: "B" }],
    report: {
      evidence_status: "recomputed",
      disagreement_matrix: [],
      missing_evidence: { all_missing_evidence: [] },
      audits: Object.fromEntries(["A", "B"].map(name => [name, {
        citation: { status: "anchored", span: [0, 16] },
        findings: [{ metric: "revenue growth", source: "5%", claim: "5%", status: "match", in_quote: true }],
        coverage: { unresolved: name === "B" ? [{ text: "Profit doubled" }] : [], note: "Partial check." },
      }])),
    },
  };
  vi.stubGlobal("fetch", async () => new Response(JSON.stringify(data)));
  render(<ResearchAudit />);
  expect(await screen.findByText("Profit doubled")).toBeInTheDocument();
  expect(screen.getByText(/1 not checked/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /B · check unchecked text/ })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /A · check/ })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "A" }));
  expect(screen.queryByText("Partial check.")).toBeNull();
});
