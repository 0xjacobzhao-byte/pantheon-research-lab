// @vitest-environment node
import { describe, expect, it } from "vitest";
import { interval } from "./format";
import { BUDGETS, CHECKS, examine, isReal, makeMarket, outcome, type Outcome, RAISED, SEARCHES as METHODS, type Search, type Setup, TEST, trueRatio, WEEKS } from "./lab";
import parity from "./parity.json";
import { Random } from "./random";
import reference from "./reference.json";

const SEARCHES: Search[] = ["random", "adaptive"];
const run = (count: number, setup: Omit<Setup, "market">) =>
  Array.from({ length: count }, (_, market) => outcome({ ...setup, market }));
const passed = (rows: Outcome[], check: (typeof CHECKS)[number]) => rows.filter((row) => row.passed[check]).length;

describe("the browser version of examples/false_alpha.py", () => {
  it.each(parity.map((row) => [`seed ${row.seed}, market ${row.market}, ${row.trials} ${row.search}, edge ${row.edge}`, row] as const))(
    "gives the Python result for %s",
    (_, row) => {
      const mine = outcome({ ...row, search: row.search as Search });
      expect(mine.t).toBeCloseTo(row.t, 11);
      expect(mine.truth).toBeCloseTo(row.truth, 11);
      expect(mine.earlyTruth).toBeCloseTo(row.early_truth, 11);
      expect(mine.passed).toEqual(row.passed);
    },
  );

  it("gives the Python counts over all recorded markets", { timeout: 60_000 }, () => {
    const edge = 0.5;
    for (const search of SEARCHES) {
      const rows = run(reference.markets, { seed: reference.seed, edge, trials: 40, search });
      const row = reference.setups.find((s) => s.trials === 40 && s.edge === edge && s.search === search)!;
      for (const check of CHECKS) {
        expect(passed(rows, check)).toBe(row.passed[check]);
        expect(rows.filter((o) => isReal(o, check)).length).toBe(row.real[check]);
      }
      expect(rows.reduce((sum, o) => sum + o.shown, 0) / rows.length).toBeCloseTo(row.shown, 3);
    }
  });
});

describe("the experiment", () => {
  it("draws the numbers that NumPy draws", () => {
    // default_rng(SeedSequence(1, spawn_key=(0, 0))).standard_normal(200000)
    let random = new Random(1, 0, 0);
    const values = Array.from({ length: 200_000 }, () => random.normal());
    expect(values[0]).toBeCloseTo(-0.05422897592095802, 14);
    expect(values[1]).toBeCloseTo(0.17917801719187315, 14);
    expect(values[199_999]).toBeCloseTo(2.854234177357863, 14);
    const far = values.map(Math.abs).filter((v) => v > 3.6541528853610088);
    expect(far).toHaveLength(70);
    expect(Math.max(...far)).toBeCloseTo(4.5348953033860315, 12);
    // The same generator from a seed above 32 bits: integers(0, 5, 8), choice(20, 3, replace=False), choice([-1, 1], 6)
    random = new Random(2 ** 33 + 5, 2, 1);
    expect(Array.from({ length: 8 }, () => random.below(5))).toEqual([0, 0, 2, 4, 3, 0, 3, 4]);
    expect(random.pick(20, 3).sort((a, b) => a - b)).toEqual([3, 15, 17]);
    expect(Array.from({ length: 6 }, () => random.below(2) * 2 - 1)).toEqual([1, -1, 1, -1, 1, 1]);
    expect(random.normal()).toBeCloseTo(-0.23580043844099186, 14);
  });

  it("repeats a run exactly", () => {
    const setup: Setup = { seed: 3, market: 5, edge: 0.5, trials: 100, search: "adaptive" };
    expect(outcome(setup)).toEqual(outcome(setup));
  });

  it("gives every search and budget the same market", () => {
    const steps = SEARCHES.flatMap((search) => [40, 200].map((trials) => examine({ seed: 1, market: 2, edge: 0, trials, search })));
    const [a, b, c, d] = steps.map((s) => (s.next().value as { all: number[] }).all);
    // A larger random search starts with the rules of the smaller one, so equal scores mean equal markets.
    expect(b.slice(0, 40)).toEqual(a);
    // The adaptive search also starts with 20 random rules.
    expect(c.slice(0, 20)).toEqual(a.slice(0, 20));
    expect(d.slice(0, 20)).toEqual(a.slice(0, 20));
  });

  it("tests exactly the number of rules it reports", () => {
    for (const search of SEARCHES) {
      for (const trials of BUDGETS) {
        const first = examine({ seed: 1, market: 0, edge: 0, trials, search }).next().value as { all: number[]; t: number };
        expect(first.all).toHaveLength(trials);
        expect(Math.max(...first.all) * Math.sqrt(WEEKS / 52)).toBeCloseTo(first.t, 9);
        expect(RAISED[trials]).toBeGreaterThan(1.645);
      }
    }
    expect(() => outcome({ seed: 1, market: 0, edge: 0, trials: 50, search: "random" })).toThrow();
  });

  it("charges every rule the cost of trading when there is no edge", () => {
    const market = makeMarket(new Random(1, 0, 0), 0);
    const rule = Float64Array.from({ length: 20 }, (_, i) => (i ? 0 : 1));
    // Turnover is 2 * acos(0.95) / pi a week at 5 basis points, over 2% weekly volatility.
    expect(trueRatio(rule, market)).toBeCloseTo(-0.0364, 4);
  });

  it("gives the best rule the stated edge after cost", () => {
    const market = makeMarket(new Random(1, 0, 0), 0.5);
    expect(trueRatio(market.best, market)).toBeCloseTo(0.5, 12);
  });

  it("never lets the kept-back years affect the rule they judge", () => {
    const { x, r } = makeMarket(new Random(4, 1, 0), 0.5);
    const changedX = x.map((signal) => signal.map((v, t) => (t < WEEKS - TEST ? v : 9)));
    const changedR = r.map((v, t) => (t < WEEKS - TEST ? v : 1));
    for (const search of SEARCHES) {
      const pick = (signals: Float64Array[], returns: Float64Array) =>
        METHODS[search](new Random(4, 1, 1), signals, returns, WEEKS - TEST, 100);
      expect(pick(changedX, changedR)).toEqual(pick(x, r));
    }
  });

  it("replays the whole search, not just the winning rule", () => {
    const steps = examine({ seed: 1, market: 3, edge: 0, trials: 100, search: "adaptive" });
    let step = steps.next();
    while (!step.done) step = steps.next();
    const { replays, t, passed } = step.value;
    // One fixed rule on a history without an edge would score near 0. The best of a whole search does not.
    expect(Math.min(...replays)).toBeGreaterThan(1.5);
    expect(passed.replay).toBe(replays.every((other) => t > other));
  });

  it("is fooled by counting when the search learns, and not when it does not", () => {
    const learns = run(40, { seed: 1, edge: 0, trials: 200, search: "adaptive" });
    const random = run(40, { seed: 1, edge: 0, trials: 200, search: "random" });
    // The Python file prints 68% and 0% for these markets.
    expect(passed(learns, "count")).toBe(27);
    expect(passed(random, "count")).toBe(0);
  });

  it("accepts a strong real edge", () => {
    const rows = run(10, { seed: 1, edge: 2, trials: 200, search: "adaptive" });
    const real = (check: (typeof CHECKS)[number]) => rows.filter((row) => isReal(row, check)).length;
    expect(real("replay")).toBeGreaterThanOrEqual(9);
    // Six years are short, so this check misses some even here.
    expect(real("holdout")).toBeGreaterThanOrEqual(4);
  });

  it("gives an interval that holds the share", () => {
    expect(interval(0, 40)[0]).toBe(0);
    expect(interval(0, 40)[1]).toBeCloseTo(0.088, 2);
    expect(interval(40, 40)[1]).toBe(1);
  });
});
