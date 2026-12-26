import { useEffect, useState } from "react";
import { quoteKey, withSourceFigure } from "./marks";
import type { Finding, Result } from "./types";
import { headline, measure, ordered, QUOTE, STATUS, toMarkdown } from "./words";

interface Props {
  result: Result;
  report: string;
  stale: boolean;
  origin: "browser" | "build";
  note?: string;
  selected: string | null;
  onSelect(key: string): void;
  onFix(report: string): void;
}

function Tally({ result }: { result: Result }) {
  const s = result.summary;
  const figures: [string, number, string][] = [
    ["matched", s.matched, "match"],
    ["discrepant", s.discrepant, s.discrepant === 1 ? "disagrees" : "disagree"],
    ["unresolved", s.unresolved, "unresolved"],
  ];
  const items = [...(s.figures ? figures : []), ["unchecked", s.unchecked, "not checked"] as const];
  return (
    <ul className="tally" aria-label="Counts">
      {items.map(([tone, n, label]) => (
        <li key={tone} className={n ? tone : "none"}>
          <strong>{n}</strong> {label}
        </li>
      ))}
    </ul>
  );
}

function Why({ finding: f }: { finding: Finding }) {
  return (
    <div className="why">
      <p>{f.reason}</p>
      {f.source_context.map((text) => (
        <p key={text} className="context">
          The source also says: <q>{text}</q>
        </p>
      ))}
      {f.notes.map((text) => (
        <p key={text} className="note">
          {text}
        </p>
      ))}
    </div>
  );
}

function save(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function Results(props: Props) {
  const { result, report, stale, selected, onSelect } = props;
  const [copied, setCopied] = useState<"" | "yes" | "no">("");

  useEffect(() => setCopied(""), [result, stale]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(toMarkdown(result));
      setCopied("yes");
    } catch {
      setCopied("no");
    }
  }

  return (
    <section className={`results${stale ? " stale" : ""}`} aria-labelledby="verdict">
      <div className="results-head">
        <div>
          <h2 id="verdict" tabIndex={-1} className={stale ? undefined : result.outcome}>
            {stale ? "The text has changed. Check it again." : headline(result)}
          </h2>
          {stale && <p className="stale-note">The findings below are from the earlier text.</p>}
        </div>
        {!stale && <Tally result={result} />}
      </div>

      {result.findings.length > 0 && (
        <div className="ledger">
          <div className="row labels" aria-hidden="true">
            <span />
            <span>Research says</span>
            <span>Source says</span>
            <span>Finding</span>
          </div>
          <ol>
            {ordered(result.findings).map(({ finding: f, key }) => {
              const fixed = stale ? null : withSourceFigure(f, report);
              return (
                <li
                  key={key}
                  className={`row ${f.group}${selected === key ? " active" : ""}`}
                  onClick={(event) => {
                    if (!(event.target as HTMLElement).closest("button")) onSelect(key);
                  }}
                >
                  <button
                    className="ref"
                    id={`finding-${key}`}
                    aria-pressed={selected === key}
                    aria-label={`Show ${key} in the texts`}
                    onClick={() => onSelect(key)}
                  >
                    {key}
                  </button>
                  <div className="cell">
                    <span className="cell-label">Research says</span>
                    <strong className="figure">{f.claim.text}</strong>
                    <span className="what">
                      {measure(f.claim)}
                      {f.claim.period && `, ${f.claim.period}`}
                    </span>
                  </div>
                  <div className="cell">
                    <span className="cell-label">Source says</span>
                    {f.source ? (
                      <>
                        <strong className="figure">{f.source.text}</strong>
                        <span className="what">
                          {measure(f.source)}
                          {f.source.period && `, ${f.source.period}`}
                        </span>
                      </>
                    ) : f.calculation ? (
                      <>
                        <span className="sum">{f.calculation}</span>
                        <span className="what">Calculated from the source</span>
                      </>
                    ) : (
                      <span className="what">No single figure to compare</span>
                    )}
                  </div>
                  <div className="cell">
                    <strong className="status">{STATUS[f.status]}</strong>
                    <Why finding={f} />
                    {fixed && (
                      <button className="fix" onClick={() => props.onFix(fixed)}>
                        Use {f.source?.text} in the research
                      </button>
                    )}
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
      )}

      <div className="aside">
        {result.quotes.length > 0 && (
          <section>
            <h3>Quotations</h3>
            <ul>
              {result.quotes.map((q, i) => {
                const key = quoteKey(i);
                const tone = q.status === "anchored" ? "matched" : q.status === "altered" ? "discrepant" : "unresolved";
                return (
                  <li key={key} className={tone}>
                    <button
                      className="ref"
                    id={`finding-${key}`}
                      aria-pressed={selected === key}
                      aria-label={`Show ${key} in the texts`}
                      onClick={() => onSelect(key)}
                    >
                      {key}
                    </button>
                    <div>
                      <strong className="status">{QUOTE[q.status]}</strong>
                      <p className="quoted">“{q.text}”</p>
                      <p>{q.reason}</p>
                      {q.status === "altered" && q.source_text && (
                        <p className="context">
                          The source says: <span className="quoted">{q.source_text}</span>
                        </p>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>
          </section>
        )}
        {result.unchecked.length > 0 && (
          <section className="unchecked-list">
            <h3>Not checked</h3>
            <p>The checker cannot judge these passages. They may be right or wrong.</p>
            <ul>
              {result.unchecked.map((u) => (
                <li key={u.span.join("-")} className="quoted">
                  {u.text}
                </li>
              ))}
            </ul>
          </section>
        )}
        {props.note && (
          <section className="editor">
            <h3>What a reader would add</h3>
            <p>{props.note}</p>
            <p className="note">Written for this example. The checker did not produce it.</p>
          </section>
        )}
      </div>

      <div className="results-foot">
        <p>
          {props.origin === "browser"
            ? "Checked in this browser against the source above."
            : "Checked in advance with the same code. Your own checks run in this browser."}{" "}
          The source itself was not verified.
          {result.subject?.from === "source" && ` Both texts were read as being about ${result.subject.names[0]}.`}
        </p>
        <div className="exports">
          <button onClick={copy} disabled={stale}>Copy report</button>
          <button disabled={stale} onClick={() => save("research-check.json", `${JSON.stringify(result, null, 2)}\n`)}>
            Download JSON
          </button>
          <span role="status">
            {copied === "yes" && "Copied. It includes passages from your text."}
            {copied === "no" && "The browser did not allow copying. Use Download JSON."}
          </span>
        </div>
      </div>
    </section>
  );
}
