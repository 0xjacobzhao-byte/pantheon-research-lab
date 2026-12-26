import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { FalseAlpha } from "./FalseAlpha";
import { fromAddress, percent, ratio, START, toAddress } from "./format";
import { examine, outcome, type Detail, type Outcome, type Setup } from "./lab";

interface One { setup: Setup; onPart(part: Partial<Detail>, done: boolean): void; onFail(): void; stop: () => void }
interface Many { setups: Setup[]; onRow(setup: Setup, outcome: Outcome): void; onDone(): void; onFail(): void; stop: () => void }
const ones: One[] = [];
const manys: Many[] = [];

// jsdom has no workers. The page gets the real calculation, one step at a time.
vi.mock("./runner", () => ({
  runOne: (setup: Setup, onPart: One["onPart"], onFail: One["onFail"]) => {
    const stop = vi.fn();
    ones.push({ setup, onPart, onFail, stop });
    return stop;
  },
  runMany: (setups: Setup[], onRow: Many["onRow"], onDone: Many["onDone"], onFail: Many["onFail"]) => {
    const stop = vi.fn();
    manys.push({ setups, onRow, onDone, onFail, stop });
    return stop;
  },
}));

const finish = ({ setup, onPart } = ones[ones.length - 1]) =>
  act(() => {
    const steps = examine(setup);
    for (;;) {
      const { done, value } = steps.next();
      onPart(value, !!done);
      if (done) return;
    }
  });
const checks = () => screen.getByRole("heading", { name: /checks approve$/ }).closest(".checks") as HTMLElement;

beforeEach(() => {
  ones.length = 0;
  manys.length = 0;
  window.history.replaceState(null, "", "/");
});

describe("False Alpha", () => {
  it("opens with the first market of seed 1, a learning search and 1,000 rules", () => {
    render(<FalseAlpha />);
    expect(ones[ones.length - 1].setup).toEqual({ seed: 1, market: 0, edge: 0, trials: 1000, search: "adaptive" });
    finish();
    // python: false_alpha market 0, seed 1
    const heading = screen.getByRole("heading", { name: /nothing to find/ });
    expect(heading).toHaveTextContent("After 1,000 tries, the winner’s backtest shows 1.12. Its true value is −0.04.");
    expect(screen.getByRole("heading", { name: "2 of 4 checks approve" })).toBeInTheDocument();
    expect(within(checks()).getAllByText("Fooled by luck")).toHaveLength(2);
    expect(within(checks()).getAllByText("Correct")).toHaveLength(2);
    expect(screen.getByRole("img", { name: /1,000 rules tested. The best backtest reached 1.12/ })).toBeInTheDocument();
  });

  it("changes one setting at a time, keeps the market, and records the setup in the address", () => {
    render(<FalseAlpha />);
    finish();
    const first = ones[ones.length - 1];
    fireEvent.click(screen.getByRole("radio", { name: "At random" }));
    expect(first.stop).toHaveBeenCalled();
    expect(ones[ones.length - 1].setup).toMatchObject({ market: 0, search: "random", trials: 1000 });
    expect(window.location.hash).toBe("#edge=none&search=random&rules=1000&market=1");
    expect(screen.getByRole("heading", { name: "Checking the winner…" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Draw another" }));
    expect(ones[ones.length - 1].setup.market).toBe(1);
    fireEvent.click(screen.getByRole("button", { name: "Reset" }));
    expect(ones[ones.length - 1].setup).toMatchObject(START);
  });

  it("does not call one lucky yes correct when an edge is real", () => {
    window.history.replaceState(null, "", "#edge=weak&search=adaptive&rules=200&market=1");
    render(<FalseAlpha />);
    finish();
    expect(screen.getByRole("heading", { name: /weak real edge\. After 200 tries/ })).toBeInTheDocument();
    const { truth, passed } = outcome(ones[ones.length - 1].setup);
    expect(truth > 0 && !passed.replay).toBe(true);
    expect(within(checks()).getAllByText(/^Misses a rule worth/).length).toBeGreaterThan(0);
    expect(within(checks()).queryByText("Correct")).toBeNull();
    expect(checks().querySelector(".right, .wrong")).toBeNull();
  });

  it("offers another try when the calculation fails", () => {
    render(<FalseAlpha />);
    act(() => ones[ones.length - 1].onFail());
    const before = ones.length;
    fireEvent.click(within(screen.getByRole("alert")).getByRole("button", { name: "Try again" }));
    expect(ones.length).toBe(before + 1);
    finish();
    expect(checks()).toBeInTheDocument();
  });

  it("labels recorded results, then the visitor's own", () => {
    window.history.replaceState(null, "", "#rules=40");
    render(<FalseAlpha />);
    expect(screen.getByText(/Computed in advance with the Python file: 400 markets/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Run 40 markets here" }));
    const job = manys[0];
    expect(job.setups).toHaveLength(160);
    // The same markets for both searches.
    expect(new Set(job.setups.map((s) => `${s.edge} ${s.market}`)).size).toBe(80);
    act(() => job.setups.slice(0, 159).forEach((s) => job.onRow(s, { ...outcome({ ...s, market: 0 }) })));
    expect(screen.getByText("Running here: 159 of 160 searches done. The charts still show the 400 computed in advance.")).toBeInTheDocument();
    act(() => {
      job.onRow(job.setups[159], outcome(job.setups[159]));
      job.onDone();
    });
    expect(screen.getByText("Computed just now in this browser: markets 1 to 40.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /Here are 40\./ })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Add 40 more markets" }));
    expect(manys[1].setups[0].market).toBe(40);
    expect(screen.getByText("Running here: 160 of 320 searches done. The charts still show your first 40.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /Here are 40\./ })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(manys[1].stop).toHaveBeenCalled();
    // Cancelling keeps the run that had finished.
    expect(screen.getByText("Computed just now in this browser: markets 1 to 40.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Show the 400 computed in advance" }));
    expect(screen.getByText(/Computed in advance/)).toBeInTheDocument();
  });

  it("drops a run when the number of rules changes", () => {
    render(<FalseAlpha />);
    fireEvent.click(screen.getByRole("button", { name: "Run 40 markets here" }));
    fireEvent.click(screen.getByRole("radio", { name: "200" }));
    expect(manys[0].stop).toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Run 40 markets here" })).toBeInTheDocument();
  });

  it("ignores settings it does not know", () => {
    expect(fromAddress("#edge=weak&search=random&rules=200&market=12")).toEqual({ ...START, edge: 0.5, search: "random", trials: 200, market: 11 });
    expect(fromAddress("#edge=9&search=x&rules=1e9&market=-3")).toEqual(START);
    expect(fromAddress(toAddress(START))).toEqual(START);
  });

  it("does not round a share to certainty", () => {
    expect(percent(399, 400)).toBe(">99%");
    expect(percent(400, 400)).toBe("100%");
    expect(percent(1, 400)).toBe("<1%");
    expect(ratio(-0.001)).toBe("0.00");
  });
});
