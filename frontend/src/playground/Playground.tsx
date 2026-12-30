import { useEffect, useMemo, useRef, useState } from "react";
import { Engine, type EngineState } from "./engine";
import list from "./examples.json";
import generated from "./generated.json";
import { reportMarks, sourceMarks } from "./marks";
import { Results } from "./Results";
import { Sheet } from "./Sheet";
import type { Example, Inputs, Result } from "./types";
import { headline } from "./words";

const REPO = "https://github.com/0xjacobzhao-byte/pantheon-research-lab";
const LIMIT = 100_000;
const OWN = "own";
const examples = list as Example[];
const early = generated.results as unknown as Record<string, Result>;

interface Desk {
  inputs: Inputs;
  checked?: { inputs: Inputs; result: Result; origin: "browser" | "build" };
}

const same = (a: Inputs, b: Inputs) =>
  a.source === b.source && a.report === b.report && a.company === b.company;

function original(id: string): Desk {
  const example = examples.find((e) => e.id === id);
  if (!example) return { inputs: { source: "", report: "", company: "" } };
  const { source, report, company = "" } = example;
  const inputs = { source, report, company };
  return { inputs, checked: { inputs, result: early[id], origin: "build" } };
}

function fromAddress(): string {
  const id = window.location.hash.slice(1);
  return id === OWN || examples.some((e) => e.id === id) ? id : examples[0].id;
}

const ENGINE: Record<EngineState, string> = {
  waiting: "",
  loading: "Loading the checker, about 5 MB.",
  ready: "",
  failed: "",
};

export function Playground() {
  const [tab, setTab] = useState(fromAddress);
  const [desks, setDesks] = useState<Record<string, Desk>>({});
  const [selected, setSelected] = useState<string | null>(null);
  const [engineState, setEngineState] = useState<EngineState>("waiting");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const engine = useRef<Engine>();
  const verdict = useRef<HTMLDivElement>(null);
  const run = useRef(0);
  const [spoken, setSpoken] = useState("");

  engine.current ??= new Engine(new URL(generated.runtime, document.baseURI).href, setEngineState);

  const desk = desks[tab] ?? original(tab);
  const { inputs, checked } = desk;
  const example = examples.find((e) => e.id === tab);
  const stale = !!checked && !same(inputs, checked.inputs);
  const tooLong = Math.max(inputs.source.length, inputs.report.length) > LIMIT;
  const empty = !inputs.source.trim() || !inputs.report.trim();

  const put = (id: string, next: Desk) => setDesks((all) => ({ ...all, [id]: next }));

  async function check(next: Inputs, id: string, asked = true) {
    const turn = ++run.current;
    if (asked) {
      setBusy(true);
      setProblem("");
      setSpoken("");
    }
    try {
      const result = await engine.current!.check(next);
      if (turn !== run.current) return;
      setDesks((all) => ({
        ...all,
        [id]: { inputs: all[id]?.inputs ?? next, checked: { inputs: next, result, origin: "browser" } },
      }));
      if (asked) {
        setSpoken(headline(result));
        requestAnimationFrame(() => {
          verdict.current?.scrollIntoView?.({ block: "nearest" });
          // The button that asked may be gone, so keep the keyboard position.
          if (document.activeElement === document.body) document.getElementById("verdict")?.focus({ preventScroll: true });
        });
      }
    } catch (error) {
      if (turn === run.current && asked) setProblem((error as Error).message);
    } finally {
      if (turn === run.current) setBusy(false);
    }
  }

  // The browser only downloads the checker by itself when data saving is off.
  useEffect(() => {
    const { connection } = navigator as { connection?: { saveData?: boolean } };
    if (!connection?.saveData) engine.current!.load().catch(() => {});
    const follow = () => setTab(fromAddress());
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);

  // An untouched example is checked live as soon as that is possible.
  useEffect(() => {
    if (engineState === "ready" && checked?.origin === "build" && !stale && !busy) {
      void check(checked.inputs, tab, false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [engineState, tab]);

  // Bring the marked passages into view, first inside each box, then on the page.
  useEffect(() => {
    if (!selected) return;
    const found = [...document.querySelectorAll<HTMLElement>("mark.active")];
    for (const mark of found) {
      const box = mark.closest<HTMLElement>(".sheet-body")!;
      const offset = mark.getBoundingClientRect().top - box.getBoundingClientRect().top;
      if (offset < 0 || offset > box.clientHeight - 40) box.scrollTop += offset - box.clientHeight / 3;
    }
    const seen = (mark: HTMLElement) => {
      const { top, bottom } = mark.getBoundingClientRect();
      return top >= 0 && bottom <= window.innerHeight;
    };
    if (found.length && !found.every(seen)) document.querySelector(".desk")?.scrollIntoView?.({ block: "start" });
  }, [selected]);

  function open(id: string) {
    run.current++;
    setSpoken("");
    setBusy(false);
    setProblem("");
    setSelected(null);
    setTab(id);
    window.history.replaceState(null, "", `#${id}`);
  }

  const edit = (change: Partial<Inputs>) => {
    setSelected(null);
    put(tab, { ...desk, inputs: { ...inputs, ...change } });
  };
  const submit = () => {
    if (!busy && !tooLong && !empty) {
      setSelected(null);
      void check(inputs, tab);
    }
  };
  const reset = () => {
    run.current++;
    setBusy(false);
    setProblem("");
    setSelected(null);
    put(tab, original(tab));
  };
  const toggle = (key: string) => setSelected((now) => (now === key ? null : key));

  const current = checked && !stale ? checked.result : null;
  const left = useMemo(() => (current ? sourceMarks(current, inputs.source) : []), [current, inputs.source]);
  const right = useMemo(() => (current ? reportMarks(current, inputs.report) : []), [current, inputs.report]);
  const changed = tab === OWN ? !!(inputs.source || inputs.report || inputs.company) : !same(inputs, original(tab).inputs);

  return (
    <>
      <header className="bar">
        <a className="brand" href={REPO}>
          Pantheon Research Lab
        </a>
        <nav aria-label="Project">
          <a href="./" aria-current="page">
            Check a report
          </a>
          <a href="./false-alpha/">False Alpha</a>
          <a href={REPO}>GitHub</a>
        </nav>
      </header>

      <main>
        <div className="intro">
          <h1>Catch financial errors in AI-written research</h1>
          <p>
            Compare a report with its source. The checker matches figures, recalculates ratios and finds
            quotations. Your text stays in this browser.
          </p>
        </div>

        <div className="picker">
          <div className="tabs" role="group" aria-label="Examples">
            {examples.map((e) => (
              <button key={e.id} aria-pressed={tab === e.id} onClick={() => open(e.id)}>
                {e.label}
              </button>
            ))}
            <button className="own" aria-pressed={tab === OWN} onClick={() => open(OWN)}>
              Your own text
            </button>
          </div>
          <label className="menu">
            <span>Example</span>
            <select value={tab} onChange={(event) => open(event.target.value)}>
              <option value={OWN}>Your own text</option>
              {examples.map((e) => (
                <option key={e.id} value={e.id}>
                  {e.label}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className={`desk${selected ? " tracing" : ""}`}>
          <Sheet
            id="source"
            title="Source"
            hint="What the research is based on"
            placeholder="Paste the filing, release or data the research is based on."
            value={inputs.source}
            marks={left}
            selected={selected}
            limit={LIMIT}
            onChange={(source) => edit({ source })}
            onSelect={toggle}
            onSubmit={submit}
          />
          <Sheet
            id="report"
            title="Research"
            hint="The text to check"
            placeholder="Paste the AI-written summary or report."
            value={inputs.report}
            marks={right}
            selected={selected}
            limit={LIMIT}
            onChange={(report) => edit({ report })}
            onSelect={toggle}
            onSubmit={submit}
          />
        </div>

        {engineState === "failed" && (
          <p className="problem" role="alert">
            The checker could not load in this browser. The examples still show results made in advance. To
            check your own text, reload the page, use a current browser, or{" "}
            <a href={`${REPO}#readme`}>run the Python version</a>.
          </p>
        )}
        {problem && engineState !== "failed" && (
          <p className="problem" role="alert">
            {problem}
          </p>
        )}

        <div className="controls">
          <button className="primary" onClick={submit} disabled={busy || tooLong || empty}>
            {busy ? "Checking…" : "Check research"}
          </button>
          <button onClick={reset} disabled={!changed}>
            {tab === OWN ? "Clear" : "Restore example"}
          </button>
          {selected && (
            <button
              className="back"
              onClick={() => {
                const button = document.getElementById(`finding-${selected}`);
                button?.scrollIntoView({ block: "center" });
                button?.focus({ preventScroll: true });
              }}
            >
              Back to finding {selected}
            </button>
          )}
          <span className="engine" role="status">
            {ENGINE[engineState]}
          </span>
          <label className="company">
            <span>Company names, if the texts differ or one omits it</span>
            <input
              value={inputs.company}
              placeholder="Aster Works, Aster"
              autoComplete="off"
              spellCheck={false}
              title="Add these when the two texts name the company differently, or only one names it. Separate names with commas."
              onChange={(event) => edit({ company: event.target.value })}
              onKeyDown={(event) => event.key === "Enter" && submit()}
            />
          </label>
        </div>

        <p className="spoken" role="status">
          {spoken}
        </p>
        <div ref={verdict} className="verdict">
          {checked ? (
            <Results
              key={tab}
              result={checked.result}
              report={inputs.report}
              stale={stale}
              origin={checked.origin}
              note={!stale && same(inputs, original(tab).inputs) ? example?.note : undefined}
              selected={selected}
              onSelect={toggle}
              onFix={(report) => {
                const next = { ...inputs, report };
                put(tab, { ...desk, inputs: next });
                setSelected(null);
                void check(next, tab);
              }}
            />
          ) : (
            <p className="blank">
              Paste a source and the research based on it, then choose Check research. English and simplified
              Chinese both work, and the two texts can be in different languages.
            </p>
          )}
        </div>

        <section className="about">
          <div>
            <h2>What it can check</h2>
            <p>
              Stated figures for common measures such as revenue, margins, cash flow and dividends. It reads
              currency, scale, period and percentage points, recalculates 20 standard ratios and totals, and
              compares quotations word for word. It also reads monetary figures from simple Markdown source
              tables with explicit currency, scale and period.
            </p>
          </div>
          <div>
            <h2>What it cannot</h2>
            <p>
              Causes, forecasts and advice are listed as not checked. It leaves complex or ambiguous tables and report
              tables to you, does not know whether the source is genuine, and leaves unusual wording to you.
            </p>
          </div>
          <div>
            <h2>Privacy</h2>
            <p>
              The page has no account, analytics or server. It does not send or save your text, and reloading
              clears it.
            </p>
          </div>
          <div>
            <h2>Use it in Python</h2>
            <p>The same rules run in a library and a command line tool, with no API key.</p>
            <p>
              <a href={`${REPO}#readme`}>Install the package</a> or{" "}
              <a href={`${REPO}/blob/main/docs/verification.md`}>see how the checks work</a>
            </p>
          </div>
        </section>
      </main>

      <footer>
        <p>
          Examples use invented companies. Nothing here is investment advice. Apache-2.0.{" "}
          <a href="third-party-notices.txt">Third-party notices</a>
        </p>
      </footer>
    </>
  );
}
