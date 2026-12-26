// The browser runs these files as they are. No checking rule is written in TypeScript.
import init from "../../../backend/pantheon_lab/__init__.py?raw";
import citations from "../../../backend/pantheon_lab/citations.py?raw";
import claims from "../../../backend/pantheon_lab/claims.py?raw";
import evidence from "../../../backend/pantheon_lab/evidence.py?raw";
import reading from "../../../backend/pantheon_lab/reading.py?raw";
import verify from "../../../backend/pantheon_lab/verify.py?raw";

const files = { __init__: init, citations, claims, evidence, reading, verify };

interface Python {
  FS: { mkdirTree(path: string): void; writeFile(path: string, text: string): void };
  runPython(code: string): unknown;
}

/** Installs the checker and returns a function that takes and returns plain text. */
export function install(python: Python) {
  python.FS.mkdirTree("/lab/pantheon_lab");
  for (const [name, text] of Object.entries(files)) {
    python.FS.writeFile(`/lab/pantheon_lab/${name}.py`, text);
  }
  return python.runPython(`
import json, sys
sys.path.insert(0, "/lab")
from pantheon_lab.verify import verify

def check(source, report, company):
    names = tuple(n.strip() for n in company.replace("，", ",").split(",") if n.strip())
    return json.dumps(verify(source, report, subject=names), ensure_ascii=False)

check
`) as (source: string, report: string, company: string) => string;
}
