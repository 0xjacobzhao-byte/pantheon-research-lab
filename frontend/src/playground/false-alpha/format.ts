import { BUDGETS, type Search } from "./lab";

export const START = { seed: 1, market: 0, edge: 0, trials: 1000, search: "adaptive" as Search };
export const LAST_MARKET = 9999;
export const WEAK = 0.5;
export type Choice = typeof START;

export const ratio = (value: number) => {
  const text = Math.abs(value).toFixed(2);
  return value < 0 && Number(text) ? `−${text}` : text;
};
export const count = (value: number) => value.toLocaleString("en-US");
/** Never says 0% or 100% unless it is exact. */
export const percent = (part: number, of: number) => {
  const share = (100 * part) / of;
  const text = share > 0 && share < 1 ? "<1" : share > 99 && share < 100 ? ">99" : String(Math.round(share));
  return `${text}%`;
};

/** Wilson 95% interval for a share, from 0 to 1. */
export function interval(part: number, of: number): [number, number] {
  const z = 1.96;
  const p = part / of;
  const middle = p + (z * z) / (2 * of);
  const half = z * Math.sqrt((p * (1 - p)) / of + (z * z) / (4 * of * of));
  const scale = 1 + (z * z) / of;
  return [Math.max(0, (middle - half) / scale), Math.min(1, (middle + half) / scale)];
}

/** Reads a setup from the address. Anything unknown falls back to the start. */
export function fromAddress(hash: string): Choice {
  const get = new URLSearchParams(hash.replace(/^#/, ""));
  const trials = Number(get.get("rules"));
  const market = Number(get.get("market"));
  return {
    ...START,
    edge: get.get("edge") === "weak" ? WEAK : 0,
    search: get.get("search") === "random" ? "random" : "adaptive",
    trials: (BUDGETS as readonly number[]).includes(trials) ? trials : START.trials,
    market: Number.isInteger(market) && market >= 1 && market <= LAST_MARKET ? market - 1 : 0,
  };
}

export const toAddress = ({ edge, search, trials, market }: Choice) =>
  `#edge=${edge ? "weak" : "none"}&search=${search}&rules=${trials}&market=${market + 1}`;
