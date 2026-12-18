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
