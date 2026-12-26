"""Pack the built Playground into a zip that anyone can unpack and serve.

Run `npm run playground:build` in `frontend` first. Dates, order and permissions
are fixed, so the same build gives the same file.
"""

import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "frontend" / "dist-playground"
NAME = "pantheon-playground"

README = """\
Pantheon Research Lab Playground

To start it, open a terminal in this folder and run:

    python3 -m http.server 8000

On Windows, use "py -m http.server 8000". Then open http://localhost:8000
in a current browser. False Alpha is at http://localhost:8000/false-alpha/

Opening index.html directly does not work, because browsers do not load the
checker from file addresses.

Your text is checked inside the browser. It is not sent or stored.

Guide: https://github.com/0xjacobzhao-byte/pantheon-research-lab/blob/main/docs/playground.md
The licence is in LICENSE. Other software is listed in third-party-notices.txt.
"""


def main():
    if not (BUILD / "index.html").is_file():
        raise SystemExit("Run `npm run playground:build` in frontend first.")
    files = {
        path.relative_to(BUILD).as_posix(): path.read_bytes()
        for path in BUILD.rglob("*")
        if path.is_file()
    }
    files["README.txt"] = README.encode()
    files["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    target = ROOT / "dist" / f"{NAME}.zip"
    target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target, "w") as archive:
        for name in sorted(files):
            info = zipfile.ZipInfo(f"{NAME}/{name}", (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, files[name], compresslevel=9)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    target.with_name("SHA256SUMS.txt").write_text(f"{digest}  {target.name}\n")
    print(f"{digest}  {target.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
