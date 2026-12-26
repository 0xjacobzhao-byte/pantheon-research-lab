import { useEffect, useRef, useState } from "react";
import { HoldoutChart, NAMES, SearchChart, ShareChart, type Tallies, type Tally } from "./Charts";
import { type Choice, count, fromAddress, LAST_MARKET, percent, ratio, START, toAddress, WEAK } from "./format";
import {
  BUDGETS,
  type Check,
  CHECKS,
  type Detail,
  isReal,
  LIMIT,
  type Outcome,
  RAISED,
  REPLAYS,
  type Search,
  type Setup,
} from "./lab";
import reference from "./reference.json";
import { runMany, runOne } from "./runner";

const REPO = "https://github.com/0xjacobzhao-byte/pantheon-research-lab";
const DEMO = `${REPO}/blob/main/examples/false_alpha.py`;
const STUDY =
  "https://github.com/0xjacobzhao-byte/pantheon-research-overview/blob/main/docs/research/winning-strategy-no-alpha.md";
const BATCH = 40;
const SEARCHES: Search[] = ["adaptive", "random"];

type Both = { none: Tallies; weak: Tallies };

function recorded(trials: number): Both {
  const pick = (edge: number, search: Search): Tally => {
    const row = reference.setups.find((s) => s.edge === edge && s.trials === trials && s.search === search)!;
    return { ...row, markets: reference.markets };
  };
  const both = (edge: number) => ({ adaptive: pick(edge, "adaptive"), random: pick(edge, "random") });
  return { none: both(0), weak: both(WEAK) };
}

function tally(rows: Outcome[]): Tally {
  const counts = (test: (row: Outcome, check: Check) => boolean) =>
    Object.fromEntries(CHECKS.map((c) => [c, rows.filter((row) => test(row, c)).length])) as Record<Check, number>;
  const mean = (key: "shown" | "truth") => rows.reduce((sum, row) => sum + row[key], 0) / rows.length;
  return {
    markets: rows.length,
    shown: mean("shown"),
    truth: mean("truth"),
    passed: counts((row, c) => row.passed[c]),
    real: counts(isReal),
  };
}

export function FalseAlpha() {
  const [choice, setChoice] = useState<Choice>(() => fromAddress(window.location.hash));
  const [detail, setDetail] = useState<{ choice: Choice; part: Partial<Detail>; done: boolean } | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const follow = () => setChoice(fromAddress(window.location.hash));
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);

  useEffect(() => {
    setFailed(false);
    let part: Partial<Detail> = {};
    return runOne(
      choice,
      (next, done) => {
        part = { ...part, ...next };
        setDetail({ choice, part, done });
      },
      () => setFailed(true),
    );
  }, [choice, attempt]);

  const change = (next: Partial<Choice>) => {
    const to = { ...choice, ...next };
    window.history.replaceState(null, "", toAddress(to));
    setChoice(to);
  };
  const fresh = detail?.choice === choice;

  return (
    <>
      <header className="bar">
        <a className="brand" href={REPO}>
          Pantheon Research Lab
        </a>
        <nav aria-label="Project">
          <a href="../">Check a report</a>
          <a href="./" aria-current="page">
            False Alpha
          </a>
          <a href={REPO}>GitHub</a>
        </nav>
      </header>

      <main className="false-alpha">
        <div className="intro">
          <h1>Can you find alpha in a market with none?</h1>
          <p>
            Test enough trading rules and one will look brilliant, even when nothing can be predicted. Search a
            simulated market, then see which checks can tell luck from a real edge.
          </p>
        </div>

        <form className="setup" onSubmit={(event) => event.preventDefault()}>
          <Pick
            legend="Market"
            name="edge"
            value={choice.edge}
            options={[
              [0, "Nothing to find"],
              [WEAK, "A weak real edge"],
            ]}
            onPick={(edge) => change({ edge })}
          />
          <Pick
            legend="How to search"
            name="search"
            value={choice.search}
            options={[
              ["random", "At random"],
              ["adaptive", "Learn from the best"],
            ]}
            onPick={(search) => change({ search })}
          />
          <Pick
            legend="Rules to test"
            name="rules"
            value={choice.trials}
            options={BUDGETS.map((n) => [n, count(n)])}
            onPick={(trials) => change({ trials })}
          />
          <div className="draw">
            <span>Market {count(choice.market + 1)}</span>
            <button type="button" onClick={() => change({ market: (choice.market + 1) % LAST_MARKET })}>
              Draw another
            </button>
            <button type="button" disabled={toAddress(choice) === toAddress(START)} onClick={() => change(START)}>
              Reset
            </button>
          </div>
        </form>

        {failed ? (
          <div className="problem" role="alert">
            The simulation did not run. If this happens again, reload the page. <button onClick={() => setAttempt((n) => n + 1)}>Try again</button>
          </div>
        ) : detail ? (
          <OneMarket {...detail} fresh={fresh} onChange={change} />
        ) : (
          <p className="loading" role="status">
            Drawing 20 years of returns and searching them…
          </p>
        )}

        <ManyMarkets key={choice.trials} trials={choice.trials} />

        <section className="about">
          <div>
            <h2>Why counting is not enough</h2>
            <p>
              A thousand unrelated guesses and a thousand steps uphill are both a thousand tries. The steps start from
              earlier lucky results, so they climb much higher. The count cannot tell the two apart.
            </p>
            <p>
              <a href={STUDY}>Read the full study</a>, which has more markets and more checks.
            </p>
          </div>
          <div>
            <h2>What this is not</h2>
            <p>
              The search that learns is a small optimizer, not an AI agent. All percentages come from invented markets,
              so do not read them as error rates for real funds, traders or AI tools.
            </p>
          </div>
          <div>
            <h2>Run it in Python</h2>
            <p>
              One short file gives the same results for the same seeds. It needs only Python and numpy.{" "}
              <a href={DEMO}>Open false_alpha.py</a>
            </p>
          </div>
          <div>
            <h2>Privacy</h2>
            <p>Everything runs in this browser. No market data, account, analytics or server. The address holds only the settings above.</p>
          </div>
        </section>
      </main>

      <footer>
        <p>
          Simulated markets only. Nothing here is investment advice. Apache-2.0.{" "}
          <a href="../third-party-notices.txt">Third-party notices</a>
        </p>
      </footer>
    </>
  );
}

function Pick<T extends string | number>(props: {
  legend: string;
  name: string;
  value: T;
  options: (readonly [T, string])[];
  onPick(value: T): void;
}) {
  return (
    <fieldset>
      <legend>{props.legend}</legend>
      <div className="segments">
        {props.options.map(([value, label]) => (
          <label key={value}>
            <input type="radio" name={props.name} checked={value === props.value} onChange={() => props.onPick(value)} />
            <span>{label}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function OneMarket(props: {
  choice: Choice;
  part: Partial<Detail>;
  done: boolean;
  fresh: boolean;
  onChange(next: Partial<Choice>): void;
}) {
  const { choice, part, done, fresh, onChange } = props;
  const { t = 0, shown = 0, truth = 0, all = [], holdout, earlyTruth = 0 } = part;
  const tried = part.replays ?? [];
  const beaten = tried.length > 0 && tried[tried.length - 1] >= t;
  const tries = count(choice.trials);

  const verdicts: Record<Check, { passed?: boolean; real: boolean; reason: string }> = {
    backtest: {
      passed: t > LIMIT,
      real: truth > 0,
      reason: `Judged as if it were the only rule tried. It scores ${ratio(t)} and needs ${ratio(LIMIT)}.`,
    },
    count: {
      passed: t > RAISED[choice.trials],
      real: truth > 0,
      reason: `Raises the bar for ${tries} tries, as if the list had been fixed in advance. It scores ${ratio(t)} and needs ${ratio(RAISED[choice.trials])}.`,
    },
    replay: {
      passed: done ? !beaten : undefined,
      real: truth > 0,
      reason: `Subtracts the average return and gives each week a random sign, which removes any edge. Then runs the whole search again. ${
        !done && !beaten
          ? `Replay ${tried.length + 1} of ${REPLAYS}…`
          : beaten
            ? `Replay ${tried.length} found something at least as good, so luck is enough.`
            : `The winner beat all ${REPLAYS} replays.`
      }`,
    },
    holdout: {
      passed: holdout && holdout.t > LIMIT,
      real: earlyTruth > 0,
      reason: holdout
        ? `Searches the first 14 years only, then tests that winner, often a different rule, once on the last 6. It scores ${ratio(holdout.t)} and needs ${ratio(LIMIT)}.`
        : "Searches the first 14 years only, then tests that winner once on the last 6.",
    },
  };
  const approving = CHECKS.filter((c) => verdicts[c].passed).length;
  const next = suggestion(choice);

  return (
    <section className={fresh ? "one" : "one waiting"} aria-label="One market" aria-busy={!fresh || !done}>
      <div className="finding">
        <h2>
          {choice.edge
            ? "This market has a weak real edge. "
            : "This market has nothing to find. "}
          After {tries} tries, the winner’s backtest shows <strong>{ratio(shown)}</strong>. Its true value is{" "}
          <strong>{ratio(truth)}</strong>.
        </h2>
        <p className="unit">
          These are information ratios: yearly gain over simply holding the market at the same average size, after
          costs, divided by how much that gain varies. By a common yardstick, 0.5 is good and 1 is exceptional.{" "}
          {choice.edge ? `The best possible rule here is worth ${ratio(WEAK)}.` : "With no edge, a rule only loses the cost of trading it."}
        </p>
      </div>

      <div className="pair">
        <figure>
          <figcaption>
            <h3>The search</h3>
            <span>Backtest ratio of each rule, in the order tested</span>
          </figcaption>
          <SearchChart all={all} truth={truth} search={choice.search} />
        </figure>
        <figure>
          <figcaption>
            <h3>The years it never saw</h3>
            <span>Another search, on the first 14 years only. Its winner is tested on the last 6</span>
          </figcaption>
          {holdout ? (
            <HoldoutChart searched={holdout.searched} untouched={holdout.untouched} search={choice.search} />
          ) : (
            <div className="chart" />
          )}
        </figure>
      </div>

      <div className="checks">
        <h3 aria-live="polite">
          {done && fresh ? `${approving} of 4 checks approve` : "Checking the winner…"}
        </h3>
        {choice.edge > 0 && choice.search === "adaptive" && choice.trials >= 500 && (
          <p className="caution">
            The first two say yes to almost every winner of a search that learns, so their yes tells you little.
          </p>
        )}
        <ul>
          {CHECKS.map((c) => {
            const { passed, real, reason } = verdicts[c];
            const worth = ratio(c === "holdout" ? earlyTruth : truth);
            // With no edge, a check is right or fooled. With a weak one, one answer says little, so nothing is coloured.
            const kind = passed === undefined || choice.edge ? "" : passed ? "wrong" : "right";
            return (
              <li key={c} className={kind}>
                <div>
                  <h4>{NAMES[c]}</h4>
                  <p>{reason}</p>
                </div>
                <p className="ruling">
                  <strong>{passed === undefined ? "Running" : passed ? "Approves" : "Rejects"}</strong>
                  {passed !== undefined && (
                    <span>
                      {!choice.edge
                        ? passed
                          ? "Fooled by luck"
                          : "Correct"
                        : real
                          ? passed
                            ? `Its rule is really worth ${worth}`
                            : `Misses a rule worth ${worth}`
                          : passed
                            ? `Its rule is worth nothing (${worth})`
                            : `Right: its rule is worth nothing (${worth})`}
                    </span>
                  )}
                </p>
              </li>
            );
          })}
        </ul>
        <p className="next">
          {next.text}{" "}
          <button type="button" onClick={() => (next.change ? onChange(next.change) : jump())}>
            {next.label}
          </button>
        </p>
        <p className="small">
          Scores are t-statistics, and each check aims for at most 5% false approvals. If you look at the last 6 years and then change the
          search, they are no longer untouched. Here you can draw a new market. Real history comes only once.
        </p>
      </div>
    </section>
  );
}

/** Moves to the second part without touching the settings in the address. */
function jump() {
  const target = document.getElementById("many");
  target?.scrollIntoView();
  target?.focus({ preventScroll: true });
}

function suggestion({ edge, search, trials }: Choice): { text: string; label: string; change?: Partial<Choice> } {
  if (edge) return { text: "One market proves little.", label: "Compare many markets" };
  if (trials < 1000) return { text: "Same market, more tries.", label: "Test 1,000 rules", change: { trials: 1000 } };
  if (search === "adaptive") {
    return { text: "Counting the tries is not enough when the search learns. Try the same number without learning.", label: "Search at random", change: { search: "random" } };
  }
  return { text: "Without learning, counting the tries usually works. Would the checks notice a real edge?", label: "Add a weak real edge", change: { edge: WEAK } };
}

function ManyMarkets({ trials }: { trials: number }) {
  const [rows, setRows] = useState<{ setup: Setup; outcome: Outcome }[]>([]);
  const [goal, setGoal] = useState(0);
  const [state, setState] = useState<"idle" | "running" | "failed">("idle");
  const [live, setLive] = useState(false);
  const stop = useRef<() => void>();
  useEffect(() => () => stop.current?.(), []);

  // Markets of the last complete run. It stays on screen while more are added.
  const complete = state === "running" ? goal - BATCH : goal;
  const settled = state !== "running" && complete > 0;
  const goBack = (to: number, all: typeof rows) => {
    setRows(all.slice(0, to * 4));
    setGoal(to);
    setLive(to > 0);
  };
  const run = () => {
    const from = settled ? goal : 0;
    const kept = settled ? rows : [];
    const setups: Setup[] = [];
    for (let market = from; market < from + BATCH; market++) {
      for (const edge of [0, WEAK]) for (const search of SEARCHES) setups.push({ seed: 1, market, edge, trials, search });
    }
    const found = [...kept];
    setRows(kept);
    setGoal(from + BATCH);
    setState("running");
    stop.current = runMany(
      setups,
      (setup, outcome) => {
        found.push({ setup, outcome });
        setRows([...found]);
      },
      () => {
        setState("idle");
        setLive(true);
      },
      () => {
        goBack(from, found);
        setState("failed");
      },
    );
  };
  const cancel = () => {
    stop.current?.();
    goBack(goal - BATCH, rows);
    setState("idle");
  };

  const mine = live && complete > 0;
  const kept = rows.slice(0, complete * 4);
  const pick = (edge: number, search: Search) =>
    tally(kept.filter(({ setup }) => setup.edge === edge && setup.search === search).map(({ outcome }) => outcome));
  const both = (edge: number) => ({ adaptive: pick(edge, "adaptive"), random: pick(edge, "random") });
  const shares: Both = mine ? { none: both(0), weak: both(WEAK) } : recorded(trials);
  const { markets } = shares.none.adaptive;
  const was = mine
    ? `The charts still show your first ${count(markets)}.`
    : `The charts still show the ${count(markets)} computed in advance.`;

  return (
    <section className="many" id="many" tabIndex={-1} aria-labelledby="many-title">
      <h2 id="many-title">One market could be a fluke. Here are {count(markets)}.</h2>
      <p>
        A good check says no when there is nothing to find and yes when there is. Each search tests {count(trials)} rules
        in the same {count(markets)} markets.
      </p>
      <p className="key">
        <span className="adaptive">
          <svg width="12" height="12" aria-hidden="true">
            <circle className="mark" cx="6" cy="6" r="5" />
          </svg>
          Learns from the best
        </span>
        <span className="random">
          <svg width="12" height="12" aria-hidden="true">
            <rect className="mark" x="1.5" y="1.5" width="9" height="9" />
          </svg>
          At random
        </span>
        <span>Lines show the 95% sampling range.</span>
      </p>
      <div className="pair">
        <figure>
          <figcaption>
            <h3>Nothing to find: how often each check is fooled</h3>
            <span>Share of markets where it approves a worthless rule. Lower is better.</span>
          </figcaption>
          <ShareChart tallies={shares.none} of="passed" fivePercent />
        </figure>
        <figure>
          <figcaption>
            <h3>A weak real edge: how often each check finds it</h3>
            <span>Share of markets where it approves a rule with some true edge. Higher is better.</span>
          </figcaption>
          <ShareChart tallies={shares.weak} of="real" />
        </figure>
      </div>
      <p className="moral">
        Read the two charts together. A check that approves almost everything finds real edges too, but its yes means
        nothing. The checks that are hard to fool miss most real edges.
      </p>
      <div className="source">
        <p aria-live={state === "running" ? "off" : "polite"}>
          {state === "running"
            ? `Running here: ${count(rows.length)} of ${count(goal * 4)} searches done. ${was}`
            : state === "failed"
              ? `The run stopped because of an error. ${was}`
              : mine
                ? `Computed just now in this browser: markets 1 to ${count(complete)}.`
                : `Computed in advance with the Python file: ${count(markets)} markets for each setup, seed ${reference.seed}.`}
        </p>
        <div className="controls">
          {state === "running" ? (
            <button type="button" onClick={cancel}>
              Cancel
            </button>
          ) : (
            <button type="button" onClick={run}>
              {settled ? `Add ${BATCH} more markets` : `Run ${BATCH} markets here`}
            </button>
          )}
          {settled && (
            <button type="button" onClick={() => setLive(!live)}>
              {live ? "Show the 400 computed in advance" : "Show my run"}
            </button>
          )}
        </div>
      </div>
      <details>
        <summary>Show these results as a table</summary>
        <Table shares={shares} />
        {mine && (
          <p className="small">
            Check it in Python: <code>python examples/false_alpha.py --trials {trials} --histories {complete}</code>, and again with{" "}
            <code>--edge 0.5</code>. It prints approvals of any rule.
          </p>
        )}
      </details>
    </section>
  );
}

function Table({ shares }: { shares: Both }) {
  const columns = [
    ["No edge, learns", shares.none.adaptive],
    ["No edge, random", shares.none.random],
    ["Weak edge, learns", shares.weak.adaptive],
    ["Weak edge, random", shares.weak.random],
  ] as const;
  return (
    <div className="scroll" tabIndex={0} role="region" aria-label="Results as a table">
      <table>
        <thead>
          <tr>
            <th scope="col">Average or share of markets</th>
            {columns.map(([name]) => (
              <th scope="col" key={name}>
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Winner’s backtest ratio</th>
            {columns.map(([name, row]) => (
              <td key={name}>{ratio(row.shown)}</td>
            ))}
          </tr>
          <tr>
            <th scope="row">Winner’s true ratio</th>
            {columns.map(([name, row]) => (
              <td key={name}>{ratio(row.truth)}</td>
            ))}
          </tr>
          {CHECKS.flatMap((c) => [
            <tr key={c}>
              <th scope="row">{NAMES[c]}: approves any rule</th>
              {columns.map(([name, row]) => (
                <td key={name}>{percent(row.passed[c], row.markets)}</td>
              ))}
            </tr>,
            <tr key={`${c}-real`} className="sub">
              <th scope="row">approves a rule with some true edge</th>
              {columns.map(([name, row]) => (
                <td key={name}>{percent(row.real[c], row.markets)}</td>
              ))}
            </tr>,
          ])}
        </tbody>
      </table>
    </div>
  );
}
