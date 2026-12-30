import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import generated from "./generated.json";
import { pieces, reportMarks, toUtf16, withSourceFigure } from "./marks";
import { Playground } from "./Playground";
import type { Inputs, Result } from "./types";
import { toMarkdown } from "./words";

const saved = generated.results as unknown as Record<string, Result>;
const engine = vi.hoisted(() => ({
  check: vi.fn(),
  load: vi.fn(),
  state: (_: string) => {},
}));
vi.mock("./engine", () => ({
  Engine: class {
    constructor(_: string, onState: (s: string) => void) {
      engine.state = onState;
    }
    load = engine.load;
    check = engine.check;
  },
}));

beforeEach(() => {
  window.location.hash = "";
  localStorage.clear();
  engine.load.mockReset().mockResolvedValue(undefined);
  engine.check.mockReset().mockImplementation(async ({ report }: Inputs) =>
    report.includes("21.3%") ? saved.digits : saved.clean,
  );
});

const research = () => screen.getByLabelText<HTMLTextAreaElement>("Research");

describe("Playground", () => {
  it("shows the first example with its finding", () => {
    render(<Playground />);
    expect(screen.getByRole("heading", { name: "1 figure disagrees with the source." })).toBeInTheDocument();
    expect(screen.getByText("Disagrees")).toBeInTheDocument();
    expect(screen.getByText(/Checked in advance with the same code/)).toBeInTheDocument();
  });

  it("never shows an old result as current after an edit", async () => {
    render(<Playground />);
    fireEvent.change(research(), { target: { value: "FY2025 revenue grew 99%." } });
    expect(screen.getByRole("heading", { name: "The text has changed. Check it again." })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "1 figure disagrees with the source." })).toBeNull();
    expect(screen.getByRole("button", { name: "Copy report" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Download JSON" })).toBeDisabled();
    expect(document.querySelectorAll("mark")).toHaveLength(0);
    expect(screen.queryByRole("button", { name: /in the research/ })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Check research" }));
    await waitFor(() => expect(engine.check).toHaveBeenCalledWith(expect.objectContaining({ report: "FY2025 revenue grew 99%." })));
    await screen.findByRole("heading", { name: "All 4 figures match the source." });
    expect(screen.getByText(/Checked in this browser/)).toBeInTheDocument();
  });

  it("puts the source figure in the research and checks again", async () => {
    render(<Playground />);
    fireEvent.click(screen.getByRole("button", { name: "Use 12.3% in the research" }));
    expect(research().value).toContain("grew 12.3%");
    await screen.findByRole("heading", { name: "All 4 figures match the source." });
    fireEvent.click(screen.getByRole("button", { name: "Restore example" }));
    expect(research().value).toContain("grew 21.3%");
  });

  it("keeps own text while examples are open, and clears it on request", () => {
    render(<Playground />);
    fireEvent.click(screen.getByRole("button", { name: "Your own text" }));
    expect(screen.getByRole("button", { name: "Check research" })).toBeDisabled();
    fireEvent.change(research(), { target: { value: "private canary" } });
    fireEvent.click(screen.getByRole("button", { name: "Mixed report" }));
    expect(document.body.innerHTML).not.toContain("private canary");
    fireEvent.click(screen.getByRole("button", { name: "Your own text" }));
    expect(research()).toHaveValue("private canary");
    expect(window.location.href).not.toContain("canary");
    expect(localStorage).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    expect(research()).toHaveValue("");
  });

  it("shows markup in user text as text", async () => {
    const report = "<img src=x onerror=alert(1)>";
    engine.check.mockResolvedValue({ ...saved.mixed, findings: [], quotes: [], unchecked: [{ text: report, span: [0, 28] }] });
    render(<Playground />);
    fireEvent.change(research(), { target: { value: report } });
    fireEvent.click(screen.getByRole("button", { name: "Check research" }));
    await waitFor(() => expect(screen.getAllByText(report).length).toBeGreaterThan(1));
    expect(document.querySelector("img")).toBeNull();
  });

  it("explains a checker that cannot load or stops", async () => {
    engine.check.mockRejectedValue(new Error("This took longer than 20 seconds and was stopped."));
    render(<Playground />);
    fireEvent.click(screen.getByRole("button", { name: "Check research" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("longer than 20 seconds");
    engine.state("failed");
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("could not load"));
  });

  it("labels the reader's note as not computed, and drops it after an edit", () => {
    window.location.hash = "#dividend";
    render(<Playground />);
    const note = screen.getByText("What a reader would add").closest("section")!;
    expect(within(note).getByText(/The checker did not produce it/)).toBeInTheDocument();
    fireEvent.change(research(), { target: { value: "Something else." } });
    expect(screen.queryByText("What a reader would add")).toBeNull();
  });
});

describe("marks", () => {
  it("converts code points to UTF-16 units", () => {
    const at = toUtf16("😀 5%");
    expect([at(0), at(1), at(2), at(4)]).toEqual([0, 2, 3, 5]);
  });

  it("keeps the text intact when marks overlap", () => {
    const text = "“Operating margin narrowed to 9.6%,” the company said. In Q3 2025, Tavrell Foods' operating margin rose to 11.2% and revenue increased 4% year on year.";
    const parts = pieces(text, reportMarks(saved.quote, text));
    expect(parts.map((p) => p.text).join("")).toBe(text);
    expect(parts.find((p) => p.text === "11.2%")?.marks[0].label).toBe("A");
  });

  it("offers a replacement only when both texts use one notation", () => {
    expect(withSourceFigure(saved.chinese.findings[0], "x")).toBeNull();
    const [finding] = saved.digits.findings.filter((f) => f.status === "discrepancy");
    const report = "Aster Works' FY2025 revenue grew 21.3%";
    expect(withSourceFigure(finding, report)).toContain("12.3%");
    // A figure that is negative only in words, such as a loss, cannot be copied over.
    const loss = { ...finding, source: { ...finding.source!, value: `-${finding.source!.value}` } };
    expect(withSourceFigure(loss, report)).toBeNull();
    const table = { ...finding, source: { ...finding.source!, text: "12.3", period_from: "column" } };
    expect(withSourceFigure(table, report)).toBeNull();
  });
});

it("escapes user text in the copied report", () => {
  const text = "[a](javascript:alert(1)) <b>";
  const result = { ...saved.clean, unchecked: [{ text, span: [0, 5] as [number, number] }] };
  expect(toMarkdown(result)).toContain("\\[a\\](javascript:alert(1)) \\<b\\>");
});
