# Contributing

Small, tested changes are easiest to review. Useful places to start:

- **Something the checker misread.** Open an issue with a short invented source and report, what you expected and what you got. A wrong match matters most.
- **An evaluation case.** See [how to add one](evaluation/README.md#add-a-case).
- **The Playground.** Accessibility, layout and clearer wording. See [how it is built](docs/playground.md).
- **Documentation**, in English or Chinese.

## Set up

```sh
git clone https://github.com/0xjacobzhao-byte/pantheon-research-lab.git
cd pantheon-research-lab
python -m venv .venv
source .venv/bin/activate
python -m pip install -e . pytest
python -m pytest -q tests
```

For the Playground, use Node.js 20 or later:

```sh
cd frontend
npm ci
npm test
npm run playground
```

Changes to the older web workspace also need the [backend](backend/README.md) checks.

## Changing the checker

The rules are in `backend/pantheon_lab/reading.py` and `verify.py`.

- Wording the rules do not understand must show up as `review` or `unchecked`. It must never disappear.
- Declining is acceptable. Accepting a wrong statement is not. `tests/data/verify_pairs.jsonl` holds about 1,000 pairs written to cause that mistake.
- Add a test for the case you fix and one for a close case that should stay the same.
- After an intended change, run `python evaluation/update_results.py` and explain any answer that moved. Never edit a label to suit the checker.

`backend/pantheon_lab/claims.py` is also bundled with a Skill, and a test keeps the two copies identical. Please leave it and the `skills` folder alone unless your change is about them.

## Before you open a pull request

- Use invented companies and figures. Do not commit private documents, credentials or licensed data.
- Say what the change does, how you tested it, and what it still cannot do.
- Contributions are accepted under the [Apache-2.0 licence](LICENSE).

For a security problem, use GitHub's private vulnerability reporting if the Security tab offers it. Otherwise open an issue that asks for a contact and leaves out the details.
