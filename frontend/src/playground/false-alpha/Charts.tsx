import { type PointerEvent, useEffect, useRef, useState } from "react";
import { count, interval, percent, ratio } from "./format";
import { type Check, CHECKS, type Search, TEST, WEEKS } from "./lab";

/** The width available to a chart, so that its text keeps one size on every screen. */
function useWidth() {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(640);
  useEffect(() => {
    const element = box.current;
    if (!element || typeof ResizeObserver === "undefined") return;
    const watch = new ResizeObserver(([entry]) => setWidth(Math.max(260, Math.round(entry.contentRect.width))));
    watch.observe(element);
    return () => watch.disconnect();
  }, []);
  return [box, width] as const;
}

function ticks(low: number, high: number, step: number) {
  const all = [];
  for (let i = Math.ceil(low / step - 1e-9); i * step <= high + 1e-9; i++) all.push(i * step);
  return all;
}

const path = (points: [number, number][]) => points.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join("");

const HEIGHT = 300;
const PAD = { top: 16, right: 14, bottom: 34, left: 42 };

/** Every rule in the order it was tested, the best so far, and what the winner is really worth. */
export function SearchChart({ all, truth, search }: { all: number[]; truth: number; search: Search }) {
  const [box, width] = useWidth();
  const [at, setAt] = useState<number | null>(null);
  const low = Math.min(-0.5, ...all);
  const high = Math.max(1.5, ...all);
  const right = width - PAD.right;
  const bottom = HEIGHT - PAD.bottom;
  const x = (i: number) => PAD.left + ((i + 0.5) / all.length) * (right - PAD.left);
  const y = (v: number) => bottom - ((v - low) / (high - low)) * (bottom - PAD.top);
  let top = -Infinity;
  const best = all.map((v) => (top = Math.max(top, v)));
  const steps: [number, number][] = [];
  best.forEach((v, i) => {
    if (i && v !== best[i - 1]) steps.push([x(i), y(best[i - 1])]);
    if (!i || v !== best[i - 1] || i === best.length - 1) steps.push([x(i), y(v)]);
  });
  const move = (event: PointerEvent<SVGSVGElement>) => {
    const from = event.currentTarget.getBoundingClientRect().left;
    const i = Math.floor(((event.clientX - from - PAD.left) / (right - PAD.left)) * all.length);
    setAt(Math.max(0, Math.min(all.length - 1, i)));
  };
  const shown = at === null || at >= all.length ? null : at;
  return (
    <div className="chart" ref={box}>
      <svg
        className={search}
        width={width}
        height={HEIGHT}
        role="img"
        aria-label={`${count(all.length)} rules tested. The best backtest reached ${ratio(top)}. The true value of that rule is ${ratio(truth)}.`}
        onPointerMove={move}
        onPointerDown={move}
        onPointerLeave={(event) => event.pointerType === "mouse" && setAt(null)}
      >
        {ticks(low, high, 0.5).map((v) => (
          <g key={v}>
            <line className={v ? "grid" : "axis"} x1={PAD.left} x2={right} y1={y(v)} y2={y(v)} />
            <text className="tick" x={PAD.left - 8} y={y(v) + 4} textAnchor="end">
              {v < 0 ? `−${-v}` : v}
            </text>
          </g>
        ))}
        <g className="dots">
          {all.map((v, i) => (
            <circle key={i} cx={x(i).toFixed(1)} cy={y(v).toFixed(1)} r={all.length > 200 ? 1.8 : 2.6} />
          ))}
        </g>
        <path className="best" d={path(steps)} />
        <line className="truth" x1={PAD.left} x2={right} y1={y(truth)} y2={y(truth)} />
        <text className="note halo" x={right} y={y(top) + (y(top) < 34 ? 20 : -9)} textAnchor="end">
          Best backtest {ratio(top)}
        </text>
        <text className="note halo" x={right} y={y(truth) + 18} textAnchor="end">
          True value of that rule {ratio(truth)}
        </text>
        <text className="tick" x={PAD.left} y={HEIGHT - 10}>
          First rule
        </text>
        <text className="tick" x={right} y={HEIGHT - 10} textAnchor="end">
          Rule {count(all.length)}
        </text>
        {shown !== null && (
          <g className="cursor">
            <line x1={x(shown)} x2={x(shown)} y1={PAD.top} y2={bottom} />
            <circle cx={x(shown)} cy={y(all[shown])} r="4.5" />
          </g>
        )}
      </svg>
      <p className="readout" aria-hidden="true">
        {shown === null
          ? "Each dot is one rule. The line is the best so far."
          : `Rule ${count(shown + 1)}: ${ratio(all[shown])}. Best so far: ${ratio(best[shown])}.`}
      </p>
    </div>
  );
}

/** The gains of the rule chosen on the early years, and what it earned in the years kept back. */
export function HoldoutChart({ searched, untouched, search }: { searched: number[]; untouched: number[]; search: Search }) {
  const [box, width] = useWidth();
  const [at, setAt] = useState<number | null>(null);
  const end = searched[searched.length - 1];
  const total = [0, ...searched, ...untouched.map((v) => v + end)].map((v) => v * 100);
  const low = Math.min(...total);
  const high = Math.max(...total);
  const right = width - PAD.right;
  const bottom = HEIGHT - PAD.bottom;
  const left = PAD.left + 10;
  const x = (week: number) => left + (week / WEEKS) * (right - left);
  const y = (v: number) => bottom - ((v - low) / (high - low)) * (bottom - PAD.top - (width < 580 ? 40 : 24));
  const split = WEEKS - TEST;
  const line = (from: number, to: number) => path(total.slice(from, to + 1).map((v, i) => [x(from + i), y(v)]));
  const step = high - low > 250 ? 100 : 50;
  const move = (event: PointerEvent<SVGSVGElement>) => {
    const from = event.currentTarget.getBoundingClientRect().left;
    setAt(Math.max(0, Math.min(WEEKS, Math.round(((event.clientX - from - left) / (right - left)) * WEEKS))));
  };
  const yearly = (part: number[], weeks: number) => `${signed((part[part.length - 1] * 100 * 52) / weeks)} a year`;
  const early = yearly(searched, split);
  const late = yearly(untouched, TEST);
  return (
    <div className="chart" ref={box}>
      <svg
        className={search}
        width={width}
        height={HEIGHT}
        role="img"
        aria-label={`The rule gained ${early} in the 14 years used by the search and ${late} in the 6 years kept back.`}
        onPointerMove={move}
        onPointerDown={move}
        onPointerLeave={(event) => event.pointerType === "mouse" && setAt(null)}
      >
        <rect className="kept" x={x(split)} y={PAD.top - 12} width={right - x(split)} height={bottom - PAD.top + 12} />
        {ticks(low, high, step).map((v) => (
          <g key={v}>
            <line className={v ? "grid" : "axis"} x1={left} x2={right} y1={y(v)} y2={y(v)} />
            <text className="tick" x={left - 8} y={y(v) + 4} textAnchor="end">
              {signed(v)}
            </text>
          </g>
        ))}
        <path className="best" d={line(0, split)} />
        <path className="after" d={line(split, WEEKS)} />
        <text className="note halo" x={left + 6} y={PAD.top + 4}>
          {width < 340 ? "Searched" : `Searched: ${early}`}
        </text>
        {width < 340 && (
          <text className="note halo" x={left + 6} y={PAD.top + 21}>
            {early}
          </text>
        )}
        <text className="note" x={right - 6} y={PAD.top + 4} textAnchor="end">
          {width < 580 ? "Kept back" : "Kept back:"} {width < 580 ? "" : late}
        </text>
        {width < 580 && (
          <text className="note" x={right - 6} y={PAD.top + 21} textAnchor="end">
            {late}
          </text>
        )}
        <text className="tick" x={left} y={HEIGHT - 10}>
          Year 1
        </text>
        <text className="tick" x={x(split)} y={HEIGHT - 10} textAnchor="middle">
          Year 15
        </text>
        <text className="tick" x={right} y={HEIGHT - 10} textAnchor="end">
          20
        </text>
        {at !== null && (
          <g className={at > split ? "cursor late" : "cursor"}>
            <line x1={x(at)} x2={x(at)} y1={PAD.top} y2={bottom} />
            <circle cx={x(at)} cy={y(total[at])} r="4.5" />
          </g>
        )}
      </svg>
      <p className="readout" aria-hidden="true">
        {at === null
          ? "Weekly gains after cost, added up, against a constant holding."
          : `Year ${Math.min(20, Math.floor(at / 52) + 1)}: ${signed(total[at])} in total.`}
      </p>
    </div>
  );
}

const signed = (v: number) => `${Math.round(v) < 0 ? "−" : Math.round(v) > 0 ? "+" : ""}${Math.abs(Math.round(v))}%`;

export interface Tally {
  markets: number;
  shown: number;
  truth: number;
  passed: Record<Check, number>;
  real: Record<Check, number>;
}
export type Tallies = Record<Search, Tally>;

export const NAMES: Record<Check, string> = {
  backtest: "The winner’s own backtest",
  count: "Count the tries",
  replay: "Replay the whole search",
  holdout: "Untouched years",
};

/** One row for each check and one mark for each search, from 0 to 100% of the markets. */
export function ShareChart({ tallies, of, fivePercent }: { tallies: Tallies; of: "passed" | "real"; fivePercent?: boolean }) {
  const [box, width] = useWidth();
  const right = width - 52;
  const x = (share: number) => 6 + share * (right - 6);
  const row = 66;
  const height = CHECKS.length * row + 26;
  return (
    <div className="chart" ref={box}>
      <svg
        width={width}
        height={height}
        role="img"
        aria-label={CHECKS.map(
          (c) =>
            `${NAMES[c]}: adaptive search ${percent(tallies.adaptive[of][c], tallies.adaptive.markets)}, random search ${percent(tallies.random[of][c], tallies.random.markets)}.`,
        ).join(" ")}
      >
        {[0, 0.5, 1].map((v) => (
          <g key={v}>
            <line className={v ? "grid" : "axis"} x1={x(v)} x2={x(v)} y1={4} y2={height - 24} />
            <text className="tick" x={x(v)} y={height - 7} textAnchor={v ? "middle" : "start"}>
              {v * 100}%
            </text>
          </g>
        ))}
        {fivePercent && (
          <>
            <line className="five" x1={x(0.05)} x2={x(0.05)} y1={4} y2={height - 24} />
            <text className="tick" x={x(0.05) + 14} y={height - 7}>
              5% target
            </text>
          </>
        )}
        {CHECKS.map((check, i) => (
          <g key={check}>
            <text className="row-name halo" x={x(0) + (fivePercent ? 0.05 * (right - 6) + 8 : 8)} y={i * row + 18}>
              {NAMES[check]}
            </text>
            {(["adaptive", "random"] as const).map((search, j) => {
              const { markets } = tallies[search];
              const part = tallies[search][of][check];
              const [from, to] = interval(part, markets);
              const at = y(i, j);
              return (
                <g key={search} className={search}>
                  <title>{`${search === "adaptive" ? "Adaptive" : "Random"} search: ${part} of ${markets} markets. 95% range ${Math.round(from * 100)} to ${Math.round(to * 100)}%.`}</title>
                  <rect className="hit" x={0} y={at - 9} width={width} height={18} />
                  <line className="range" x1={x(from)} x2={x(to)} y1={at} y2={at} />
                  {search === "adaptive" ? (
                    <circle className="mark" cx={x(part / markets)} cy={at} r="5" />
                  ) : (
                    <rect className="mark" x={x(part / markets) - 4.5} y={at - 4.5} width="9" height="9" />
                  )}
                  <text className="note halo" x={x(to) + 9} y={at + 4}>
                    {percent(part, markets)}
                  </text>
                </g>
              );
            })}
          </g>
        ))}
      </svg>
    </div>
  );

  function y(i: number, j: number) {
    return i * row + 32 + j * 18;
  }
}
