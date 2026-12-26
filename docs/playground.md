# The Playground

A static page that runs the Python checker inside your browser. It has no server side. [Open it](https://0xjacobzhao-byte.github.io/pantheon-research-lab/)

[False Alpha](false-alpha.md) is a separate page of the same site. It does not load the Python runtime, and the checker does not load False Alpha.

## Run it yourself

This needs Node.js 20 or later.

```sh
cd frontend
npm ci
npm run playground
```

Then open [localhost:5174](http://localhost:5174).

`npm run playground:build` writes the static site to `frontend/dist-playground`. It works from any folder on a web server, and needs no special headers. To serve it on your own computer, run this in that folder and open [localhost:8000](http://localhost:8000):

```sh
python3 -m http.server 8000
```

To pack the built site into one zip with these instructions, run `python scripts/package_playground.py` in the top folder. It writes `dist/pantheon-playground.zip` and its checksum.

Opening `index.html` directly does not work, because browsers do not load the Python runtime from `file:` addresses.

## Privacy

- Everything loads from the same site: the page, the fonts, the Python runtime and the rules.
- Once the checker has loaded, checks need no network, so they also work offline. A check that is stopped for taking too long restarts the checker, which may load its files again.
- Your text is not sent, stored, logged or put in the address bar. Reloading the page clears it.
- The page's security policy blocks connections from the page itself, and the worker that runs Python removes the usual network functions before it sees any text. Your text is only ever read as data and never run as code.
- There are no accounts, cookies, analytics or third-party requests. Whoever hosts the page can still see ordinary web server logs of page visits.

`Copy report` and `Download JSON` include your text. They act only when you press them.

## How it works

[Pyodide](https://pyodide.org) runs Python in a background worker. The page loads `verify.py` and the files it depends on straight from `backend/pantheon_lab`, so there is no second copy of the rules. The tests run all evaluation cases in that runtime and compare each full result with the one from ordinary Python.

The download is about 5 MB compressed, then cached. The example on the first screen shows a result made at build time by the same code. The line below the results says "Checked in this browser" once your browser has run the check itself.

## Adding an example

Edit `frontend/src/playground/examples.json`. Use invented companies. An example built from an evaluation case carries its `caseId` and must keep the same text. `note` is for what a careful reader would add, and the page says that the checker did not produce it. The build runs every example, so results are never typed in by hand.
