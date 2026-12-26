import { useEffect, useState } from "react";
import "./audit.css";

interface Finding {
  metric: string;
  claim: string;
  source: string | null;
  status: string;
  reason: string;
  in_quote: boolean;
  source_unread?: string[];
}

interface Result {
  evidence: { source: string; observed: string; text: string };
  responses: { provider: string; research: string; quote: string }[];
  report: {
    evidence_hash: string;
    evidence_status: string;
    audits: Record<string, {
      citation: { status: string; span?: number[] };
      findings: Finding[];
      coverage?: { unresolved: { text: string }[]; note: string };
    }>;
    disagreement_matrix: { factor: string; verdicts: Record<string, string> }[];
    missing_evidence: { all_missing_evidence: string[] };
  };
}

function Highlight({ text, span }: { text: string; span?: number[] }) {
  if (!span) return <>{text}</>;
  const chars = Array.from(text);
  return <>{chars.slice(0, span[0])}<mark>{chars.slice(span[0], span[1])}</mark>{chars.slice(span[1])}</>;
}

export default function ResearchAudit() {
  const [data, setData] = useState<Result>();
  const [index, select] = useState(1);
  const [error, setError] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/research-audit", { signal: controller.signal })
      .then(r => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then(setData)
      .catch(() => { if (!controller.signal.aborted) setError(true); });
    return () => controller.abort();
  }, []);

  if (error) return <p role="alert">Audit unavailable. Check the local API and reload.</p>;
  if (!data) return <p role="status">Checking synthetic responses…</p>;

  const { evidence, responses, report } = data;
  const response = responses[index];
  const { citation, findings, coverage } = report.audits[response.provider];
  const verified = report.evidence_status === "recomputed";
  const anchored = citation.status === "anchored";
  const unread = coverage?.unresolved ?? [];
  const differences = findings.filter(f => f.status !== "match");

  return <article className="audit">
    <div className="audit-head">
      <div>
        <small>Synthetic case &nbsp; / &nbsp; FY2025</small>
        <h2>Financial AI research audit</h2>
      </div>
      <a download="research-audit.json" href={"data:application/json;charset=utf-8," +
        encodeURIComponent(JSON.stringify(report, null, 2))}>Export JSON ↓</a>
    </div>
    <section className="sheet">
      <div className="papers">
        <div>
          <h3>Source evidence</h3>
          <p className="byline">{evidence.source}</p>
          <blockquote><Highlight text={evidence.text} span={citation.span} /></blockquote>
          <details>
            <summary>{verified ? "Evidence hash matched" : "Reported hash only"}</summary>
            Observed {evidence.observed}<br /><code>{report.evidence_hash}</code>
            <p>A digest checks content consistency. It cannot prove delivery to a model.</p>
          </details>
        </div>
        <div>
          <h3>Research response</h3>
          <div className="models">
            {responses.map((r, i) => <button key={r.provider} aria-pressed={i === index}
              onClick={() => select(i)}>{r.provider}</button>)}
          </div>
          <blockquote>{response.research}</blockquote>
          <details key={index}>
            <summary className={anchored ? "" : "issue"}>
              {anchored ? "Quote anchored" : "Quote " + citation.status.replace(/_/g, " ")}
            </summary>
            “{response.quote}”
            {citation.span && <p>Character range [{citation.span.join(", ")})</p>}
          </details>
        </div>
      </div>
      <div className="checks" aria-live="polite">
        <h3>Figure checks <span>{differences.length} {differences.length === 1 ? "discrepancy" : "discrepancies"}{unread.length > 0 && ` · ${unread.length} not checked`} · {response.provider}</span></h3>
        <table>
          <thead><tr><th>Metric</th><th>Source</th><th>Claim</th><th>Finding</th></tr></thead>
          <tbody>{findings.map(f => <tr key={f.metric}>
            <th scope="row">{f.metric}</th><td>{f.source ?? "—"}</td>
            <td className={f.status === "match" ? "" : "issue"}>{f.claim}</td>
            <td><details>
              <summary className={f.status === "match" ? "" : "issue"}>{f.status}</summary>
              {f.reason} {f.source_unread?.length ? `Source also says: ${f.source_unread.join("; ")}. ` : ""}
              {f.in_quote ? "Source figure in quote." : "No linked quote."}
            </details></td>
          </tr>)}</tbody>
        </table>
        {unread.length > 0 && <div role="note">
          <p className="issue">{coverage?.note}</p>
          <ul>{unread.map((gap, i) => <li key={i}>{gap.text}</li>)}</ul>
        </div>}
      </div>
    </section>
    <section className="conclusions">
      <div>
        <h3>Model disagreement</h3>
        {report.disagreement_matrix.map(row => <div key={row.factor}>
          <p>{row.factor.replace(/_/g, " ")}</p>
          {Object.entries(row.verdicts).map(([name, verdict]) =>
            <span key={name}>{name} <strong>{verdict}</strong></span>)}
        </div>)}
      </div>
      <div>
        <h3>Review findings</h3>
        {responses.map(({ provider }, i) => {
          const audit = report.audits[provider];
          const issues = audit.findings.filter(f => f.status !== "match").map(f => f.metric);
          if (audit.citation.status !== "anchored") issues.push("citation");
          if (audit.findings.some(f => f.source_unread?.length)) issues.push("source wording");
          if (audit.coverage?.unresolved.length) issues.push("unchecked text");
          return issues.length > 0 && <button key={provider} onClick={() => select(i)}>
            {provider} · check {issues.join(", ")}
          </button>;
        })}
        <p>Missing evidence · {report.missing_evidence.all_missing_evidence.join(", ")}</p>
      </div>
    </section>
    <p className="caveat">Synthetic responses for illustration. Matching figures and locating quotes cannot establish factual accuracy.</p>
  </article>;
}
