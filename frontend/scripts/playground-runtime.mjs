// Prepares the files that let the Playground run the Python checker in a browser.
//
// 1. Loads Pyodide and the checker from backend/pantheon_lab.
// 2. Runs every example and evaluation case, then keeps only the standard-library
//    modules that were needed. This makes the download about 2 MB smaller.
// 3. Saves the example results, so the page can show them while Python loads.
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { loadPyodide } from "pyodide";

const here = path.dirname(fileURLToPath(import.meta.url));
const frontend = path.resolve(here, "..");
const repo = path.resolve(frontend, "..");
const pyodideDir = path.join(frontend, "node_modules", "pyodide");
const publicDir = path.join(frontend, ".playground");
const generated = path.join(frontend, "src", "playground", "generated.json");

export const MODULES = ["__init__", "citations", "claims", "evidence", "reading", "verify"];
const RUNTIME = ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "pyodide-lock.json"];

const engine = MODULES.map((name) => [
  name,
  fs.readFileSync(path.join(repo, "backend", "pantheon_lab", `${name}.py`), "utf8"),
]);
const examples = JSON.parse(
  fs.readFileSync(path.join(frontend, "src", "playground", "examples.json"), "utf8"),
);
const cases = fs
  .readFileSync(path.join(repo, "evaluation", "cases.jsonl"), "utf8")
  .split("\n")
  .filter(Boolean)
  .map((line) => JSON.parse(line));
const { version } = JSON.parse(fs.readFileSync(path.join(pyodideDir, "package.json"), "utf8"));

const hash = createHash("sha256");
hash.update(JSON.stringify([version, engine, examples, cases]));
hash.update(fs.readFileSync(fileURLToPath(import.meta.url)));
const key = hash.digest("hex").slice(0, 12);
const runtimeDir = path.join(publicDir, `runtime-${key}`);

if (fs.existsSync(path.join(runtimeDir, "python_stdlib.zip")) && fs.existsSync(generated)) {
  console.log(`Playground runtime ${key} is up to date.`);
  process.exit(0);
}

const python = await loadPyodide({ indexURL: pyodideDir });
python.FS.mkdirTree("/lab/pantheon_lab");
for (const [name, text] of engine) {
  python.FS.writeFile(`/lab/pantheon_lab/${name}.py`, text);
}
python.globals.set("examples_json", JSON.stringify(examples));
python.globals.set("cases_json", JSON.stringify(cases));
const results = python.runPython(`
import json, sys, traceback
sys.path.insert(0, "/lab")
from pantheon_lab.verify import verify

def names(text):
    return tuple(n.strip() for n in text.split(",") if n.strip())

for case in json.loads(cases_json):
    verify(case["source"], case["statement"])
results = {
    e["id"]: verify(e["source"], e["report"], subject=names(e.get("company", "")))
    for e in json.loads(examples_json)
}
try:
    verify(1, 2)
except Exception:
    traceback.format_exc()
json.dumps(results, ensure_ascii=False)
`);

const trimmed = python.runPython(`
import io, zipfile
archive = next(p for p in sys.path if p.endswith(".zip"))
used = {
    m.__file__[len(archive) + 1:]
    for m in list(sys.modules.values())
    if (getattr(m, "__file__", None) or "").startswith(archive)
}
full = zipfile.ZipFile(archive)
out = io.BytesIO()
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as small:
    for name in sorted(full.namelist()):
        if name in used:
            small.writestr(zipfile.ZipInfo(name), full.read(name), zipfile.ZIP_DEFLATED)
out.getvalue()
`);

fs.rmSync(publicDir, { recursive: true, force: true });
fs.mkdirSync(runtimeDir, { recursive: true });
fs.writeFileSync(path.join(runtimeDir, "python_stdlib.zip"), trimmed.toJs());
for (const name of RUNTIME) {
  fs.copyFileSync(path.join(pyodideDir, name), path.join(runtimeDir, name));
}
// The licences ask for their full text to travel with the software.
const licences = [
  ["React and Scheduler", "node_modules/react/LICENSE"],
  ["NumPy random generation", "licenses/numpy-random.txt"],
  ["Source Serif 4", "node_modules/@fontsource-variable/source-serif-4/LICENSE"],
  ["IBM Plex Sans", "node_modules/@fontsource/ibm-plex-sans/LICENSE"],
  ["Python", "licenses/python.txt"],
  ["Libraries compiled into Pyodide", "licenses/pyodide-libraries.txt"],
];
const notices = [fs.readFileSync(path.join(frontend, "THIRD_PARTY_NOTICES.md"), "utf8").trim()];
for (const [name, file] of licences) {
  notices.push(`${"=".repeat(72)}\n${name}\n${"=".repeat(72)}\n\n${fs.readFileSync(path.join(frontend, file), "utf8").trim()}`);
}
fs.writeFileSync(path.join(publicDir, "third-party-notices.txt"), `${notices.join("\n\n")}\n`);
fs.writeFileSync(
  generated,
  `${JSON.stringify({ runtime: `runtime-${key}/`, pyodide: version, results: JSON.parse(results) }, null, 1)}\n`,
);
const size = fs.statSync(path.join(runtimeDir, "python_stdlib.zip")).size;
console.log(`Playground runtime ${key} ready. Standard library: ${Math.round(size / 1024)} KB.`);
process.exit(0);
