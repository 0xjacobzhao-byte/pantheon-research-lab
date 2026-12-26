// @vitest-environment node
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { loadPyodide } from "pyodide";
import { beforeAll, describe, expect, it } from "vitest";
import examples from "./examples.json";
import generated from "./generated.json";
import { install } from "./python";

const evaluation = path.resolve(__dirname, "../../../evaluation");
const cases = fs
  .readFileSync(path.join(evaluation, "cases.jsonl"), "utf8")
  .split("\n")
  .filter(Boolean)
  .map((line) => JSON.parse(line));
const recorded = JSON.parse(fs.readFileSync(path.join(evaluation, "checker_results.json"), "utf8"));

describe("the browser runtime", () => {
  let check: ReturnType<typeof install>;

  beforeAll(async () => {
    // The same trimmed files that the page downloads.
    const runtime = path.resolve(__dirname, "../../.playground", generated.runtime);
    check = install(await loadPyodide({ indexURL: runtime }));
  }, 60_000);

  it("gives byte-identical results to Python for every evaluation case", () => {
    const seen = Object.fromEntries(
      cases.map((c) => [c.id, createHash("sha256").update(check(c.source, c.statement, "")).digest("hex")]),
    );
    const wanted = Object.fromEntries(Object.entries(recorded).map(([id, r]) => [id, (r as { sha256: string }).sha256]));
    expect(Object.keys(seen)).toHaveLength(110);
    expect(seen).toEqual(wanted);
  });

  it("agrees with the results saved for each example", () => {
    for (const e of examples) {
      expect(JSON.parse(check(e.source, e.report, "company" in e ? (e.company as string) : ""))).toEqual(
        generated.results[e.id as keyof typeof generated.results],
      );
    }
  });

  it("uses evaluation cases without changing them", () => {
    for (const e of examples.filter((x) => "caseId" in x)) {
      const found = cases.find((c) => c.id === (e as { caseId: string }).caseId);
      expect([e.source, e.report]).toEqual([found.source, found.statement]);
    }
  });

  it("handles odd input", () => {
    for (const text of ["", "   ", "\ud800 5%", "😀 Revenue was USD 5 million in FY2025.", "<img src=x onerror=alert(1)>"]) {
      expect(JSON.parse(check(text, text, ""))).toHaveProperty("outcome");
    }
  });
});
