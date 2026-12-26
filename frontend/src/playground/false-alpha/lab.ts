// A port of examples/false_alpha.py, which is the reference. With the same seed, both
// give the same markets, searches and verdicts. Tests compare them market by market.
import { Random } from "./random";

export const WEEKS = 1040;
export const SIGNALS = 20;
export const TEST = 312;
export const REPLAYS = 19;
const VOL = 0.02;
const MEMORY = 0.95;
const COST = 0.0005;
const BATCH = 20;
const TRADING = (COST * 2 * Math.acos(MEMORY)) / Math.PI / VOL;
export const LIMIT = 1.6448536269514722;

export const BUDGETS = [40, 100, 200, 500, 1000] as const;
/** One-sided 5% limits after dividing by the number of rules tested. */
export const RAISED: Record<number, number> = {
  40: 3.023341439739154,
  100: 3.2905267314919255,
  200: 3.480756404346212,
  500: 3.719016485455709,
  1000: 3.8905918864131207,
};

export type Search = "random" | "adaptive";
export const CHECKS = ["backtest", "count", "replay", "holdout"] as const;
export type Check = (typeof CHECKS)[number];

export interface Setup {
  seed: number;
  /** Counts from 0. The page shows it from 1. */
  market: number;
  /** Net information ratio of the best possible rule. 0 means that none exists. */
  edge: number;
  trials: number;
  search: Search;
}

export interface Market {
  x: Float64Array[];
  r: Float64Array;
  best: Float64Array;
  k: number;
}

export function makeMarket(random: Random, edge: number): Market {
  const x = Array.from({ length: SIGNALS }, () => new Float64Array(WEEKS));
  const fresh = Math.sqrt(1 - MEMORY ** 2);
  for (let t = 0; t < WEEKS; t++) {
    for (let j = 0; j < SIGNALS; j++) {
      const z = random.normal();
      x[j][t] = t ? MEMORY * x[j][t - 1] + fresh * z : z;
    }
  }
  const best = new Float64Array(SIGNALS);
  let k = 0;
  if (edge) {
    for (const j of random.pick(SIGNALS, 3)) best[j] = 1 / Math.sqrt(3);
    k = (edge / Math.sqrt(52) + TRADING) / Math.sqrt(2 / Math.PI);
  }
  const r = new Float64Array(WEEKS);
  const rest = Math.sqrt(1 - k * k);
  for (let t = 0; t < WEEKS; t++) {
    let signal = 0;
    if (k) for (let j = 0; j < SIGNALS; j++) signal += x[j][t] * best[j];
    r[t] = VOL * (k * signal + rest * random.normal());
  }
  return { x, r, best, k };
}

const score = new Float64Array(WEEKS);
const gain = new Float64Array(WEEKS);

/** t of a rule's weekly return after cost, against constant exposure with the same average. */
function judgeRule(rule: Float64Array, x: Float64Array[], r: Float64Array, from: number, to: number) {
  score.fill(0, from, to);
  for (let j = 0; j < SIGNALS; j++) {
    const weight = rule[j];
    const signal = x[j];
    for (let t = from; t < to; t++) score[t] += weight * signal[t];
  }
  const n = to - from;
  let long = 0;
  for (let t = from; t < to; t++) if (score[t] > 0) long++;
  const mean = (2 * long - n) / n;
  let sum = 0;
  let last = 0;
  for (let t = from; t < to; t++) {
    const position = score[t] > 0 ? 1 : -1;
    const value = (position - mean) * r[t] - (t > from && position !== last ? 2 * COST : 0);
    gain[t] = value;
    sum += value;
    last = position;
  }
  const average = sum / n;
  let spread = 0;
  for (let t = from; t < to; t++) spread += (gain[t] - average) ** 2;
  return (average / Math.sqrt(spread / n)) * Math.sqrt(n);
}

/** Running total of the rule's weekly returns, in the same terms as its t. */
export function curve(rule: Float64Array, x: Float64Array[], r: Float64Array, from: number, to: number) {
  judgeRule(rule, x, r, from, to);
  let total = 0;
  return Array.from(gain.subarray(from, to), (value) => (total += value));
}

function unit(rule: Float64Array) {
  let sum = 0;
  for (const w of rule) sum += w * w;
  const size = Math.sqrt(sum);
  for (let j = 0; j < SIGNALS; j++) rule[j] /= size;
  return rule;
}

export interface Found {
  rule: Float64Array;
  t: number;
  /** t of every rule, in the order they were tested. */
  all: Float64Array;
}

function randomSearch(random: Random, x: Float64Array[], r: Float64Array, weeks: number, trials: number): Found {
  const rules = Array.from({ length: trials }, () => unit(Float64Array.from({ length: SIGNALS }, () => random.normal())));
  return winner(rules, Float64Array.from(rules, (rule) => judgeRule(rule, x, r, 0, weeks)));
}

/** Breeds each batch from the five best rules so far. A plain optimizer, not an AI agent. */
function adaptiveSearch(random: Random, x: Float64Array[], r: Float64Array, weeks: number, trials: number): Found {
  const rules: Float64Array[] = [];
  const t: number[] = [];
  const steps = trials / BATCH;
  for (let s = 0; s < steps; s++) {
    const step = 0.8 * (0.2 / 0.8) ** (s / (steps - 1));
    const fresh = Array.from({ length: BATCH }, () => Float64Array.from({ length: SIGNALS }, () => random.normal()));
    if (rules.length) {
      const top = t.map((_, i) => i).sort((a, b) => t[b] - t[a]).slice(0, 5);
      const parents = fresh.map(() => rules[top[random.below(5)]]);
      fresh.forEach((rule, i) => {
        for (let j = 0; j < SIGNALS; j++) rule[j] = parents[i][j] + (step / Math.sqrt(SIGNALS)) * rule[j];
      });
    }
    for (const rule of fresh) {
      rules.push(unit(rule));
      t.push(judgeRule(rule, x, r, 0, weeks));
    }
  }
  return winner(rules, Float64Array.from(t));
}

function winner(rules: Float64Array[], all: Float64Array): Found {
  let best = 0;
  for (let i = 1; i < all.length; i++) if (all[i] > all[best]) best = i;
  return { rule: rules[best], t: all[best], all };
}

export const SEARCHES = { random: randomSearch, adaptive: adaptiveSearch };

/** The exact expected information ratio of a rule, known because the market is made up. */
export function trueRatio(rule: Float64Array, { best, k }: Market) {
  let overlap = 0;
  for (let j = 0; j < SIGNALS; j++) overlap += rule[j] * best[j];
  return (k * Math.sqrt(2 / Math.PI) * overlap - TRADING) * Math.sqrt(52);
}

export const toRatio = (t: number, weeks = WEEKS) => t * Math.sqrt(52 / weeks);

export interface Outcome {
  t: number;
  /** Information ratio a year in the backtest that chose the rule. */
  shown: number;
  /** Its true information ratio a year. */
  truth: number;
  /** True ratio of the rule found on the early years, which the untouched years judge. */
  earlyTruth: number;
  passed: Record<Check, boolean>;
}

/** Whether a check approved a rule whose true value is above zero. */
export const isReal = (o: Outcome, check: Check) => o.passed[check] && (check === "holdout" ? o.earlyTruth : o.truth) > 0;

export interface Detail extends Outcome {
  all: number[];
  /** The replays that ran. They stop at the first one that does as well. */
  replays: number[];
  holdout: { t: number; searched: number[]; untouched: number[] };
}

/** Follows judge() in the Python file, including the order in which random numbers are drawn. */
export function* examine({ seed, market: index, edge, trials, search }: Setup): Generator<Partial<Detail>, Detail> {
  if (trials < 40 || trials % BATCH) throw new Error("The number of rules must be a multiple of 20, from 40.");
  const market = makeMarket(new Random(seed, index, 0), edge);
  const { x, r } = market;
  const random = new Random(seed, index, 1);
  const run = SEARCHES[search];
  const found = run(random, x, r, WEEKS, trials);
  const truth = trueRatio(found.rule, market);
  const first = { t: found.t, shown: toRatio(found.t), truth, all: Array.from(found.all, (t) => toRatio(t)) };
  yield first;

  const split = WEEKS - TEST;
  const early = run(random, x, r, split, trials);
  const holdout = {
    t: judgeRule(early.rule, x, r, split, WEEKS),
    searched: curve(early.rule, x, r, 0, split),
    untouched: curve(early.rule, x, r, split, WEEKS),
  };
  const earlyTruth = trueRatio(early.rule, market);
  yield { holdout, earlyTruth };

  let mean = 0;
  for (const value of r) mean += value / WEEKS;
  const flipped = new Float64Array(WEEKS);
  const replays: number[] = [];
  while (replays.length < REPLAYS && replays.every((t) => found.t > t)) {
    for (let t = 0; t < WEEKS; t++) flipped[t] = (r[t] - mean) * (random.below(2) ? 1 : -1);
    replays.push(run(random, x, flipped, WEEKS, trials).t);
    yield { replays: [...replays] };
  }
  const passed = {
    backtest: found.t > LIMIT,
    count: found.t > RAISED[trials],
    replay: replays.every((t) => found.t > t),
    holdout: holdout.t > LIMIT,
  };
  return { ...first, holdout, earlyTruth, replays, passed };
}

export function outcome(setup: Setup): Outcome {
  const steps = examine(setup);
  for (;;) {
    const { done, value } = steps.next();
    if (done) return { t: value.t, shown: value.shown, truth: value.truth, earlyTruth: value.earlyTruth, passed: value.passed };
  }
}
